import datetime as dt
import json, math, os, pathlib, time, urllib.request, urllib.parse
from zoneinfo import ZoneInfo
TZ=ZoneInfo("America/Sao_Paulo")
LAT,LON=-24.13,-49.56
DATA=pathlib.Path("data")
DAILY={"temperature_2m_min":(-60,60,"°C"),"temperature_2m_max":(-60,65,"°C"),"precipitation_sum":(0,1000,"mm"),"precipitation_probability_max":(0,100,"%"),"wind_gusts_10m_max":(0,300,"km/h"),"et0_fao_evapotranspiration":(0,30,"mm"),"shortwave_radiation_sum":(0,60,"MJ/m²"),"weather_code":(0,99,"wmo code")}
CURRENT={"temperature_2m":(-60,65,"°C"),"relative_humidity_2m":(0,100,"%"),"wind_speed_10m":(0,300,"km/h"),"wind_gusts_10m":(0,300,"km/h")}
TIPS={1:"Trovoadas: suspenda trabalho exposto a raios e procure abrigo seguro.",2:"Frio: monitore culturas sensiveis e confira temperatura local.",3:"Vento: reavalie operacoes e confira rajadas no campo.",4:"Chuva: inspecione drenagem e reavalie trafego de maquinas.",5:"Calor: monitore estresse hidrico e condicoes de trabalho.",6:"Confira janela meteorologica antes das operacoes.",8:"Umidade elevada: inspecione sinais de doencas.",10:"ET0 elevada: monitore demanda hidrica; nao e dose de irrigacao.",11:"Confira solo, cultura, equipamento e previsao antes das operacoes.",14:"Consulte imediatamente os avisos oficiais da Defesa Civil."}
def get(url,params):
    req=urllib.request.Request(url+"?"+urllib.parse.urlencode(params),headers={"User-Agent":"APU-PREDICT/1.0","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=35) as r:
        body=r.read(1500001)
    if len(body)>1500000: raise ValueError("oversize")
    return json.loads(body)
def num(v,lo,hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError("invalid value")
    return float(v)
def lev(x,a,b,c): return 3 if x>=c else 2 if x>=b else 1 if x>=a else 0
def dc_status(d,n):
    try:
        if d["schema"]!=1 or d["source"]!="IDAP_CAP" or d["municipio"]!="4126306" or not -60<=n-num(d["stamp"],1,4102444800)<=900: return -1
        c,s=d["count"],d["severity"]
        if type(c) is not int or type(s) is not int: return -1
        if c==s==d["expires"]==d["id"]==0: return 0
        if 1<=c<=100 and 1<=s<=4 and d["expires"]>n and d["id"]>0 and d["event"]: return s
    except (ValueError,KeyError,TypeError): pass
    return -1
def analyse(raw,dc,nasa,n):
    today=dt.datetime.fromtimestamp(n,TZ).date()
    if raw["timezone"]!="America/Sao_Paulo" or abs(num(raw["latitude"],-90,90)-LAT)>.3 or abs(num(raw["longitude"],-180,180)-LON)>.3: raise ValueError("location")
    d,c=raw["daily"],raw["current"]
    if d["time"]!=[(today+dt.timedelta(days=i)).isoformat() for i in range(7)]: raise ValueError("dates")
    ct=dt.datetime.fromisoformat(c["time"]).replace(tzinfo=TZ).timestamp()
    if not -1800<=n-ct<=7200: raise ValueError("stale")
    v={}
    for k,(lo,hi,u) in DAILY.items():
        if raw["daily_units"][k]!=u or len(d[k])!=7: raise ValueError("units or length "+k)
        v[k]=[num(x,lo,hi) for x in d[k]]
    for k,(lo,hi,u) in CURRENT.items():
        if raw["current_units"][k]!=u: raise ValueError("units "+k)
        v[k+"_now"]=num(c[k],lo,hi)
    if any(a>b for a,b in zip(v["temperature_2m_min"],v["temperature_2m_max"])): raise ValueError("min max")
    lo,hi=v["temperature_2m_min"][0],v["temperature_2m_max"][0]
    rain,prob=v["precipitation_sum"][0],v["precipitation_probability_max"][0]
    gust=max(v["wind_gusts_10m_max"][0],v["wind_gusts_10m_now"])
    frost,heat,wind,wet=lev(-lo,-5,-2,0),lev(hi,30,35,40),lev(gust,25,40,60),lev(rain,10,25,50)
    storm=3 if v["weather_code"][0] in (96,99) else 2 if v["weather_code"][0]==95 else 0
    official=dc_status(dc,n)
    risks=[frost,heat,wind,wet,storm]
    score=max(0,100-8*sum(risks)-(15 if prob>=70 else 7 if prob>=40 else 0))
    if max(risks): score=min(score,{1:59,2:39,3:19}[max(risks)])
    if official>0: score=min(score,19)
    tip=14 if official>0 else 1 if storm>=2 else 2 if frost>=2 else 3 if wind>=2 else 4 if wet>=2 else 5 if heat>=2 else 6 if prob>=40 else 8 if v["relative_humidity_2m_now"]>=85 else 10 if v["et0_fao_evapotranspiration"][0]>=5 else 11
    plant=2 if official>0 or storm>=2 or frost>=2 or wet>=2 else 1 if frost or wet or prob>=40 else 0
    spray=2 if official>0 or storm>=2 or gust>=15 or prob>=40 else 1 if gust>=10 or v["relative_humidity_2m_now"]<55 or hi>=30 else 0
    harvest=2 if official>0 or storm>=2 or wet>=2 else 1 if prob>=40 or v["relative_humidity_2m_now"]>=85 else 0
    a={"schema":1,"source":"APU_CLOUD","municipio":"4126306","stamp":n,"day":today.isoformat(),"score":score,"dc":official,"tip":tip,"risk":max(risks+[min(3,max(0,official))]),"plant":plant,"spray":spray,"harvest":harvest,"rain_mm":round(rain,1),"max_c":round(hi,1),"gust_kmh":round(gust,1)}
    b={**a,"frost":frost,"storm":storm,"wind":wind,"heat":heat,"rain_risk":wet,"forecast":{"min_c":lo,"prob_pct":prob,"rain7_mm":round(sum(v["precipitation_sum"]),1),"et0_mm":v["et0_fao_evapotranspiration"][0],"radiation_mj_m2":v["shortwave_radiation_sum"][0]},"current_model":{"temp_c":v["temperature_2m_now"],"humidity_pct":v["relative_humidity_2m_now"],"wind_kmh":v["wind_speed_10m_now"]},"nasa_history":nasa,"advice":TIPS[tip],"limitations":"Estimativas indicativas. Confirmar no campo, consultar bula e agronomo. Sem alerta no feed nao significa seguranca."}
    return a,b
def history(raw,today,n):
    p=raw["properties"]["parameter"]["PRECTOTCORR"]
    rows=[]
    for k,v in p.items():
        day=dt.datetime.strptime(k,"%Y%m%d").date()
        if today-dt.timedelta(days=21)<=day<today:
            try: rows.append((day,num(v,0,1000)))
            except ValueError: pass
    rows.sort()
    r=rows[-7:]
    if len(r)!=7 or (today-r[-1][0]).days>10 or any((b[0]-a[0]).days!=1 for a,b in zip(r,r[1:])): raise ValueError("NASA gaps")
    return {"checked":n,"through":r[-1][0].isoformat(),"rain7_mm":round(sum(v for _,v in r),1)}
def read(path):
    try: return json.loads(path.read_text())
    except (OSError,ValueError): return {}
def write(path,obj):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=True,separators=(",",":"),allow_nan=False)+"\n")
    os.replace(tmp,path)
def main():
    n=int(time.time())
    today=dt.datetime.fromtimestamp(n,TZ).date()
    raw=get("https://api.open-meteo.com/v1/forecast",{"latitude":LAT,"longitude":LON,"timezone":"America/Sao_Paulo","forecast_days":7,"wind_speed_unit":"kmh","daily":",".join(DAILY),"current":",".join(CURRENT)})
    old=read(DATA/"boletim.json").get("nasa_history")
    nasa=None
    try:
        if isinstance(old,dict) and 0<=n-old["checked"]<86400 and 0<(today-dt.date.fromisoformat(old["through"])).days<=10: nasa=old
        else: nasa=history(get("https://power.larc.nasa.gov/api/temporal/daily/point",{"parameters":"PRECTOTCORR","community":"AG","latitude":LAT,"longitude":LON,"start":(today-dt.timedelta(days=21)).strftime("%Y%m%d"),"end":(today-dt.timedelta(days=1)).strftime("%Y%m%d"),"format":"JSON","time-standard":"LST"}),today,n)
    except Exception as e: print("NASA indisponivel:",type(e).__name__)
    a,b=analyse(raw,read(DATA/"defesa_civil.json"),nasa,n)
    DATA.mkdir(exist_ok=True)
    write(DATA/"inteligencia.json",a);write(DATA/"boletim.json",b)
    print("APU Cloud validado",a["day"],a["stamp"],"DC",a["dc"],"NASA",nasa is not None)
if __name__=="__main__": main()
