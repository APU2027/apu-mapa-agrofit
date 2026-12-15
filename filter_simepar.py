"""Coleta complementar da tabela publica oficial do SIMEPAR.
Sem login/chave, sem contornar bloqueios; falha conserva o ultimo JSON.
"""
import json
import re
import time
import unicodedata
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

URL = "https://www.simepar.br/"
STATION = "24134940"
UA = "APU-PREDICT/1.0"
OUT = Path("data/simepar.json")
MAX_AGE = 1800
TZ = ZoneInfo("America/Sao_Paulo")

def get(url, limit):
    with urlopen(Request(url, headers={"User-Agent": UA,
                                       "Accept": "text/html,text/plain",
                                       "Cache-Control": "no-cache"}), timeout=20) as r:
        if urlsplit(r.geturl()).hostname != "www.simepar.br":
            raise ValueError("Redirecionamento fora da fonte oficial")
        raw = r.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("Resposta grande demais")
        return raw.decode(r.headers.get_content_charset() or "utf-8", errors="strict")

def check_robots():
    try:
        body = get(URL + "robots.txt", 128000)
    except HTTPError as e:
        if e.code == 404:
            return
        raise
    rp = RobotFileParser()
    rp.parse(body.splitlines())
    if not rp.can_fetch(UA, URL):
        raise PermissionError("robots.txt nao permite a coleta")
    delay = rp.crawl_delay(UA)
    if delay and delay > 300:
        raise PermissionError("Intervalo permitido superior a cinco minutos")

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))

class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
        self.row = None
        self.cell = None
        self.links = []
        self.matches = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if self.skip:
            return
        if tag == "tr":
            self.row = []
            self.links = []
            self.cell = None
        elif tag == "td" and self.row is not None:
            self.cell = []
        elif tag == "a" and self.row is not None:
            self.links.append(dict(attrs).get("href", ""))
    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == "td" and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if any(re.search(r"/dados_estacoes/" + STATION + r"(?:[/?#]|$)", link)
                   for link in self.links):
                self.matches.append((self.row, " ".join(self.text)))
            self.row = None
            self.cell = None
    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)
            if self.cell is not None:
                self.cell.append(data)

def number(value, unit, lo, hi):
    value = value.strip().replace(",", ".")
    if value in ("---", "--", "-", "—", ""):
        return None
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*" + unit, value)
    if not m:
        raise ValueError("Unidade ou valor inesperado: " + value)
    x = float(m[1])
    if not lo <= x <= hi:
        raise ValueError("Valor fora do intervalo fisico")
    return x

def parse(html, now):
    p = Table()
    p.feed(html)
    if len(p.matches) != 1:
        raise ValueError("Estacao ausente ou duplicada")
    cells, prefix = p.matches[0]
    if len(cells) != 7 or norm(cells[0]) != "jaguariaiva":
        raise ValueError("Layout/estacao inesperado")
    dates = re.findall(r"Atualizado\s+em\s+(\d{2}:\d{2})\s*-\s*(\d{2}/\d{2}/\d{4})",
                       prefix, re.I)
    if not dates:
        raise ValueError("Horario oficial ausente")
    h, d = dates[-1]
    stamp = int(datetime.strptime(d+" "+h, "%d/%m/%Y %H:%M").replace(tzinfo=TZ).timestamp())
    if not -60 <= now-stamp <= MAX_AGE:
        raise ValueError("Medicao antiga ou futura: " + d + " " + h)
    temp, feel, humidity, rain, wind, gust = [
        number(v,u,l,r) for v,(u,l,r) in zip(cells[1:], [
            (r"[°˚]\s*C",-40,65),(r"[°˚]\s*C",-60,80),
            (r"%",0,100),(r"mm",0,2000),(r"km/h",0,400),(r"km/h",0,400)])]
    if all(v is None for v in (temp,humidity,rain,wind,gust)):
        raise ValueError("Nenhuma medicao disponivel")
    return dict(schema=1,source="SIMEPAR",station_id=STATION,station="Jaguariaiva",
                source_url=URL,stamp=stamp,temperature_c=temp,feels_like_c=feel,
                humidity_pct=humidity,rain_mm=rain,wind_kmh=wind,gust_kmh=gust,
                status="valid")

def main():
    check_robots()
    result = parse(get(URL, 4000000), int(time.time()))
    if OUT.exists():
        prior = json.loads(OUT.read_text())
        if prior.get("stamp",0) > result["stamp"]:
            raise ValueError("Fonte retornou medicao anterior a ultima publicada")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, separators=(",",":"), allow_nan=False)+"\n")
    tmp.replace(OUT)
    print("SIMEPAR: medicao oficial",datetime.fromtimestamp(result["stamp"],TZ).isoformat())

if __name__ == "__main__":
    main()
