"""Publica referências oficiais BCB/PTAX e DERAL/SIMA, sem dados inventados."""
import datetime as dt, io, json, math, pathlib, re, unicodedata
from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo
import openpyxl

ROOT="https://www.agricultura.pr.gov.br/"
LIST=ROOT+"Cotacao-Diaria-SIMA"
BCB="https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/"
OUT=pathlib.Path("data/mercado.json")
TZ=ZoneInfo("America/Sao_Paulo")
CROPS={"soja":"soja industrial tipo 1", "milho":"milho amarelo tipo 1", "feijao":"feijao carioca tipo 1", "trigo":"trigo pao ph 78"}
def norm(x):
    return " ".join(unicodedata.normalize("NFKD", str(x or "")).encode("ascii","ignore").decode().lower().split())
def read(url,cap):
    with urlopen(Request(url,headers={"User-Agent":"APU-Predict/1.0 (consulta de dados publicos)"}), timeout=35) as r:
        b=r.read(cap+1)
    if len(b)>cap:raise ValueError("arquivo grande")
    return b
def localstamp(d):
    return int(d.replace(tzinfo=TZ).timestamp())
def positive(x):
    return isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and 0<x<100000
def bcb():
    today=dt.datetime.now(TZ).date()
    start=today-dt.timedelta(days=12)
    u=BCB+"CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinalCotacao=@dataFinalCotacao)?@dataInicial='"+start.strftime("%m-%d-%Y")+"'&@dataFinalCotacao='"+today.strftime("%m-%d-%Y")+"'&$format=json"
    records=json.loads(read(u,100000))["value"]
    days={}
    for r in records:
        date=dt.datetime.fromisoformat(r["dataHoraCotacao"])
        buy,sell=r["cotacaoCompra"],r["cotacaoVenda"]
        if date.date()>today or not (positive(buy) and positive(sell) and buy<=sell and sell<100):continue
        if date.date() not in days or date>days[date.date()][0]:days[date.date()]=(date,buy,sell)
    keys=sorted(days,reverse=True)
    if len(keys)<2:raise ValueError("PTAX: historico insuficiente")
    d,b,s=days[keys[0]];prev=days[keys[1]][2]
    if today-d.date()>dt.timedelta(days=10):raise ValueError("PTAX antiga")
    return {"date":d.date().isoformat(),"stamp":localstamp(d),"buy":b,"sell":s,"change":round((s/prev-1)*100,4)}
def parse_deral(blob,expected):
    w=openpyxl.load_workbook(io.BytesIO(blob),read_only=True,data_only=True)
    target=expected.strftime("%d-%m-%Y")
    if target not in w.sheetnames:raise ValueError("aba da data ausente")
    ws=w[target]
    rows=list(ws.iter_rows(min_row=1,max_row=min(ws.max_row,120),max_col=min(ws.max_column,100),values_only=True))
    date=expected.strftime("%d/%m/%Y")
    if date not in [str(v) for v in rows[0]]:raise ValueError("data do relatorio divergente")
    if not any("cotacao de compra pelos atacadistas paranaenses" in norm(v) for row in rows[:4] for v in row):raise ValueError("mercado divergente")
    cols=[i for i,v in enumerate(rows[4]) if norm(v)=="diaria" and norm(rows[3][i])=="media"]
    prevs=[i for i,v in enumerate(rows[4]) if norm(v)=="dia anterior" and norm(rows[3][i])=="media"]
    if len(cols)!=1 or len(prevs)!=1:raise ValueError("coluna media nao confirmada")
    col,pr=cols[0],prevs[0]
    prices={}
    for i,row in enumerate(rows[:-1]):
        label=norm(row[0])
        for key,name in CROPS.items():
            if label==name+" sc 60 kg" and norm(rows[i+1][1])=="m_c":
                a,b=rows[i+1][col],rows[i+1][pr]
                if key in prices:raise ValueError("produto duplicado")
                if positive(a):prices[key]={"price":round(a,2),"change":round((a/b-1)*100,4) if positive(b) else None}
    w.close()
    if set(prices)!=set(CROPS):raise ValueError("cotacao incompleta")
    return {"date":expected.isoformat(),"stamp":localstamp(dt.datetime.combine(expected,dt.time())),"unit":"BRL/60KG","market":"ATACADO_PR","prices":prices}
def deral(old):
    page=read(LIST,2000000).decode("utf-8")
    links=re.findall(r'href="(/Pagina/Cotacao-Diaria-SIMA-\d+)"',page,re.I)
    if not links:raise ValueError("lista SIMA vazia")
    p=read(urljoin(ROOT,links[0]),2000000).decode("utf-8")
    matches=re.findall(r'href="([^"]+/(\d{2}-\d{2}-\d{4})[^"/]*\.xlsx)"',p,re.I)
    if not matches:raise ValueError("planilha SIMA ausente")
    href,datestr=matches[0];d=dt.datetime.strptime(datestr,"%d-%m-%Y").date()
    today=dt.datetime.now(TZ).date()
    if d>today or today-d>dt.timedelta(days=10):raise ValueError("data SIMA antiga ou futura")
    url=urljoin(ROOT,href)
    if urlparse(url).netloc!=urlparse(ROOT).netloc:raise ValueError("origem divergente")
    if old and old.get("date")==d.isoformat():return old
    res=parse_deral(read(url,10000000),d);res["source_url"]=url;return res
def main():
    old=json.loads(OUT.read_text()) if OUT.exists() else {}
    result={"schema":1,"bcb":old.get("bcb"),"deral":old.get("deral")}
    successes=0
    for key,func in [("bcb",bcb),("deral",lambda:deral(old.get("deral")))]:
        try:
            value=func()
            if not result[key] or value["stamp"]>=result[key]["stamp"]:result[key]=value
            successes+=1
        except Exception as exc:print(key,"falhou:",exc)
    if not successes:raise SystemExit("Fontes indisponiveis; cache anterior preservado")
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps(result,ensure_ascii=True,indent=2,sort_keys=True)+"\n")
    print("Dados validados:",[k for k in ("bcb","deral") if result[k]])
if __name__=="__main__":main()
