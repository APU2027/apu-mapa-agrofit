import csv, json, time, unicodedata, collections, sys, urllib.request, pathlib, tempfile, os, re
from reliability import atomic_json, malformed_allowed, retry_collect
URL="https://dados.agricultura.gov.br/dataset/6c913699-e82e-4da3-a0a1-fb6c431e367f/resource/d30b30d7-e256-484e-9ab8-cd40974e1238/download/agrofitprodutosformulados.csv"
KEYS=("soja","milho","feijao","aveia")
def norm(s):
    return unicodedata.normalize("NFKD",s).encode("ascii","ignore").decode().strip()
def main():
    csv.field_size_limit(16*1024*1024)
    with tempfile.TemporaryDirectory() as tmp:
        src=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path(tmp)/"agrofit.csv"
        if len(sys.argv)==1:
            with urllib.request.urlopen(urllib.request.Request(URL,headers={"User-Agent":"APU-AGROFIT/1.0"}),timeout=120) as r, src.open("wb") as f:
                total=0
                while True:
                    b=r.read(1024*1024)
                    if not b: break
                    total+=len(b)
                    if total>1024**3: raise ValueError("CSV excede 1 GB")
                    f.write(b)
                if r.headers.get("Content-Length") and total!=int(r.headers["Content-Length"]): raise ValueError("download incompleto")
        sets={k:set() for k in KEYS}
        acts={k:collections.Counter() for k in KEYS}
        weeds={k:collections.Counter() for k in KEYS}
        seen=0
        malformed=0
        with src.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f,delimiter=";",strict=True)
            required={"NR_REGISTRO","CLASSE","CULTURA","SITUACAO","INGREDIENTE_ATIVO","PRAGA_NOME_CIENTIFICO","PRAGA_NOME_COMUM"}
            if not required.issubset(reader.fieldnames or []): raise ValueError("cabecalho inesperado")
            for row in reader:
                if None in row or any(row[k] is None for k in required):
                    malformed+=1
                    continue
                seen+=1
                k=norm(row["CULTURA"]).lower()
                if k not in sets or "herbicida" not in norm(row["CLASSE"]).lower() or row["SITUACAO"].strip().upper()!="TRUE": continue
                reg=row["NR_REGISTRO"].strip()
                if not reg: continue
                sets[k].add(reg)
                for ingredient in row["INGREDIENTE_ATIVO"].split(" + "):
                    name=norm(ingredient.split(" (")[0]).strip()
                    if name and len(name)<34: acts[k][name]+=1
                common=norm(row["PRAGA_NOME_COMUM"])
                scientific=norm(row["PRAGA_NOME_CIENTIFICO"])
                weed=common+" / "+scientific
                if common and scientific and len(weed)<54: weeds[k][weed]+=1
        result={"schema":1,"stamp":int(time.time()),"crops":{}}
        for k in KEYS:
            if not sets[k] or len(sets[k])>65535 or len(acts[k])<4 or len(weeds[k])<4: raise ValueError("dados insuficientes: "+k)
            result["crops"][k]={"count":len(sets[k]),"active":[x for x,n in acts[k].most_common(4)],"weed":[x for x,n in weeds[k].most_common(4)]}
        if not malformed_allowed(seen, malformed): raise ValueError("CSV invalido: linhas validas="+str(seen)+" invalidas="+str(malformed))
        if malformed: print("::warning::AGROFIT: "+str(malformed)+" linha(s) estruturalmente invalida(s) ignorada(s), dentro da tolerancia")
        print("Linhas invalidas:",malformed)
        if seen<100000: raise ValueError("CSV suspeitamente pequeno")
        dest=pathlib.Path("data/agrofit.json")
        dest.parent.mkdir(exist_ok=True)
        if dest.exists():
            old=json.loads(dest.read_text())
            for k in KEYS:
                if result["crops"][k]["count"]<0.7*old["crops"][k]["count"]: raise ValueError("queda de registros exige revisao: "+k)
        payload=json.dumps(result,ensure_ascii=True,separators=(",",":"))+"\n"
        if len(payload)>10000: raise ValueError("JSON grande")
        atomic_json(dest, payload)
        print("Linhas:",seen,"JSON:",len(payload),"Totais:",{k:len(v) for k,v in sets.items()})
if __name__=="__main__":
    if len(sys.argv)>1: main()
    else: retry_collect(main)
