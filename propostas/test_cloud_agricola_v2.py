import unittest
import datetime as dt
import cloud_agricola as base
from propostas import cloud_agricola_v2 as candidate
from test_cloud_agricola import fixture, NOW

def dc_clear():
    return {"schema":1,"source":"IDAP_CAP","municipio":"4126306","stamp":NOW,"count":0,"severity":0,"expires":0,"id":0}

class CandidateTests(unittest.TestCase):
    def test_unknown_dc(self):
        a,b=candidate.analyse(fixture(),{},None,NOW)
        self.assertEqual(a["dc"],-1)
        self.assertEqual(a["score"],59)
        self.assertTrue(all(a[k]>=1 for k in ("plant","spray","harvest")))
        self.assertEqual(a["risk"],0)
        self.assertEqual(b["quality"]["status"],"atencao")
    def test_known_clear_same_schema_and_values(self):
        raw=fixture()
        original,_=base.analyse(raw,dc_clear(),None,NOW)
        a,b=candidate.analyse(raw,dc_clear(),None,NOW)
        self.assertEqual(a,original)
        self.assertEqual(b["quality"]["status"],"dados_validos")
    def test_official_preserved(self):
        d=dict(dc_clear(),count=1,severity=3,expires=NOW+600,id=1,event="ALERTA")
        a,_=candidate.analyse(fixture(),d,None,NOW)
        self.assertEqual(a["tip"],14)
        self.assertEqual(a["risk"],3)
        self.assertLessEqual(a["score"],19)
    def test_stale_input_capped(self):
        raw=fixture()
        raw["current"]["time"]="2026-12-15T10:30"
        a,b=candidate.analyse(raw,dc_clear(),None,NOW)
        self.assertEqual(a["score"],59)
        self.assertEqual(b["quality"]["current_age_seconds"],5400)
    def test_missing_meteo_rejected(self):
        raw=fixture()
        raw["daily"]["temperature_2m_max"][0]=None
        with self.assertRaises(ValueError):
            candidate.analyse(raw,dc_clear(),None,NOW)
    def test_storm_preserved(self):
        raw=fixture();raw["daily"]["weather_code"][0]=99
        x,_=base.analyse(raw,{},None,NOW)
        a,_=candidate.analyse(raw,{},None,NOW)
        self.assertEqual((a["tip"],a["risk"]),(x["tip"],x["risk"]))
        self.assertLessEqual(a["score"],x["score"])
if __name__=="__main__":unittest.main()
