"""IDAP CAP monitor complementar; ausencia no feed nao prova ausencia de perigo."""
import datetime as dt
import hashlib
import json
import pathlib
import re
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from reliability import atomic_json, retry_collect

URL = "https://idapfile.mdr.gov.br/idap/api/rss/cap"
CAP = "{urn:oasis:names:tc:emergency:cap:1.2}"
ATOM = "{http://www.w3.org/2005/Atom}"
DEST = pathlib.Path("data/defesa_civil.json")
LIMIT = 32 * 1024 * 1024
def ascii_text(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
def val(e,k):
    return (e.findtext(CAP+k) or "").strip()
def epoch(s):
    d=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("timestamp sem fuso")
    return int(d.timestamp())
def relevant(info):
    for a in info.findall(CAP+"area"):
        for g in a.findall(CAP+"geocode"):
            if val(g,"value")=="4126306": return True
        if re.search(r"\bsenges\b",ascii_text(val(a,"areaDesc")).lower()): return True
    return False
def main():
    now=int(time.time())
    with urllib.request.urlopen(urllib.request.Request(URL,headers={"User-Agent":"APU-IDAP/1.0"}),timeout=45) as r:
        body=r.read(LIMIT+1)
        if len(body)>LIMIT: raise ValueError("feed excede limite")
        if r.headers.get("Content-Length") and len(body)!=int(r.headers["Content-Length"]): raise ValueError("feed truncado")
    root=ET.fromstring(body)
    if root.tag not in (ATOM+"feed", "rss", CAP+"alert"): raise ValueError("formato inesperado")
    alerts=[root] if root.tag==CAP+"alert" else root.findall(".//"+CAP+"alert")
    if not alerts: raise ValueError("sem elementos CAP; cobertura nao confirmada")
    cancelled=set()
    candidates={}
    for a in alerts:
        if val(a,"status")!="Actual" or val(a,"scope")!="Public": continue
        if val(a,"msgType") in ("Cancel","Update"):
            for ref in val(a,"references").split():
                fields=ref.split(",")
                if len(fields)==3: cancelled.add((fields[0],fields[1]))
        if val(a,"msgType") not in ("Alert","Update"): continue
        sender,ident=val(a,"sender"),val(a,"identifier")
        if not sender or not ident: continue
        sent=epoch(val(a,"sent"))
        if sent>now+60: continue
        for info in a.findall(CAP+"info"):
            if not relevant(info): continue
            sev={"Minor":1,"Moderate":2,"Severe":3,"Extreme":4}.get(val(info,"severity"))
            if not sev: continue
            expiry=val(info,"expires")
            if not expiry or epoch(expiry)<=now: continue
            if val(info,"effective") and epoch(val(info,"effective"))>now: continue
            event=" ".join(ascii_text(val(info,"event")).split())[:78]
            if not event: continue
            item=(sev,sent,epoch(expiry),event,sender,ident)
            key=(sender,ident)
            if key not in candidates or item>candidates[key]: candidates[key]=item
    candidates={k:v for k,v in candidates.items() if k not in cancelled}
    # Feed is a rolling window, not a complete registry. Never signal all-clear.
    if len(candidates)>100: raise ValueError("muitos alertas")
    result={"schema":1,"source":"IDAP_CAP","municipio":"4126306","stamp":now,"expires":0,"count":len(candidates),"severity":0,"id":0,"event":""}
    if candidates:
        sev,sent,expires,event,sender,ident=max(candidates.values())
        key=int.from_bytes(hashlib.sha256((sender+"|"+ident).encode()).digest()[:4],"big") or 1
        result.update(severity=sev,expires=expires,event=event,id=key)
    DEST.parent.mkdir(exist_ok=True)
    atomic_json(DEST, json.dumps(result,ensure_ascii=True,separators=(",",":"))+"\n")
    print("CAP recebidos:",len(alerts),"correspondencias Sengés:",len(candidates))
if __name__=="__main__": retry_collect(main)
