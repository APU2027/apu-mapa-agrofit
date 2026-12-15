import datetime as dt
import unittest
import cloud_agricola as a
NOW=int(dt.datetime(2026,12,15,12,tzinfo=a.TZ).timestamp())
def fixture():
    d={"time":[(dt.date(2026,12,15)+dt.timedelta(days=i)).isoformat() for i in range(7)]}
    for k,x in zip(a.DAILY,[15,27,0,10,12,4,20,0]): d[k]=[x]*7
    return {"latitude":a.LAT,"longitude":a.LON,"timezone":"America/Sao_Paulo","daily":d,"daily_units":{k:v[2] for k,v in a.DAILY.items()},"current":{"time":"2026-12-15T12:00","temperature_2m":24,"relative_humidity_2m":70,"wind_speed_10m":6,"wind_gusts_10m":12},"current_units":{k:v[2] for k,v in a.CURRENT.items()}}
class Tests(unittest.TestCase):
    def test_valid(self):
        x,b=a.analyse(fixture(),{},None,NOW);self.assertEqual(x["score"],100);self.assertEqual(x["dc"],-1);self.assertIsNone(b["nasa_history"])
    def test_unit(self):
        f=fixture();f["daily_units"]["precipitation_sum"]="inch"
        with self.assertRaises(ValueError): a.analyse(f,{},None,NOW)
    def test_missing(self):
        f=fixture();f["daily"]["temperature_2m_min"][0]=None
        with self.assertRaises(ValueError): a.analyse(f,{},None,NOW)
    def test_storm(self):
        f=fixture();f["daily"]["weather_code"][0]=95
        x,_=a.analyse(f,{},None,NOW);self.assertEqual(x["tip"],1);self.assertLessEqual(x["score"],39)
    def test_dc(self):
        d={"schema":1,"source":"IDAP_CAP","municipio":"4126306","stamp":NOW,"count":1,"severity":3,"expires":NOW+600,"id":1,"event":"ALERTA"}
        x,_=a.analyse(fixture(),d,None,NOW);self.assertEqual(x["tip"],14);self.assertLessEqual(x["score"],19)
        d["stamp"]-=901;self.assertEqual(a.dc_status(d,NOW),-1)
    def test_stale(self):
        f=fixture();f["current"]["time"]="2026-12-15T08:00"
        with self.assertRaises(ValueError): a.analyse(f,{},None,NOW)
    def test_nasa(self):
        with self.assertRaises(ValueError): a.history({"properties":{"parameter":{"PRECTOTCORR":{}}}},dt.date(2026,12,15),NOW)
if __name__=="__main__": unittest.main()
