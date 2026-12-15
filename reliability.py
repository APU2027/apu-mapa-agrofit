"""Reliability utilities; retain the last valid JSON on collection failure."""
import json
import os
import pathlib
import sys
import tempfile
import time

def retry_collect(fn, attempts=3):
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            print(f"Tentativa {attempt}/{attempts}: {type(exc).__name__}: {exc}", flush=True)
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)

def atomic_json(path, payload):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = json.loads(payload)
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if new["stamp"] < old["stamp"]:
            raise ValueError("timestamp anterior ao ultimo registro valido")
    with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=path.parent,
                                     prefix="."+path.name, delete=False) as f:
        tmp = pathlib.Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)

def malformed_allowed(seen, malformed):
    # At most five malformed rows and at most 0.001% of the total.
    return seen >= 100000 and 0 <= malformed <= 5 and malformed * 100000 <= seen + malformed

def health(path, limit, now=None):
    now = int(time.time()) if now is None else now
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != 1 or type(data.get("stamp")) is not int:
        raise ValueError("schema ou timestamp invalido")
    age = now - data["stamp"]
    return age, -60 <= age <= limit

def report(path, limit):
    try:
        age, ok = health(path, limit)
        message = f"{path}: idade {age} s; limite {limit} s; " + ("COLETA RECENTE" if ok else "DADOS DESATUALIZADOS OU RELOGIO INVALIDO")
    except Exception as exc:
        ok = False
        message = f"{path}: dados indisponiveis ou invalidos ({exc})"
    print(message)
    if not ok:
        print("::warning::" + message)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(message + "\n\n")
    return ok

if __name__ == "__main__":
    sys.exit(0 if report(sys.argv[1], int(sys.argv[2])) else 1)
