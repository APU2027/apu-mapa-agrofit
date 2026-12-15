import unittest
from datetime import datetime
from filter_simepar import parse, TZ

NOW=int(datetime(2026,12,15,13,50,tzinfo=TZ).timestamp())
HTML="""<p>Atualizado em 13:45 - 15/12/2026</p><table><tr>
<td><a href="/simepar/dados_estacoes/24134940">Jaguariaiva</a></td>
<td>26.6˚C</td><td>29˚C</td><td>73%</td><td>0.0 mm</td><td>---</td><td>---</td>
</tr></table>"""
class Tests(unittest.TestCase):
    def test_valid(self):
        d=parse(HTML,NOW)
        self.assertEqual(d["temperature_c"],26.6)
        self.assertEqual(d["humidity_pct"],73)
        self.assertIsNone(d["wind_kmh"])
        self.assertEqual(d["stamp"],NOW-300)
    def test_stale(self):
        with self.assertRaises(ValueError): parse(HTML,NOW+3600)
    def test_wrong_station(self):
        with self.assertRaises(ValueError): parse(HTML.replace("24134940","123"),NOW)
    def test_wrong_units(self):
        with self.assertRaises(ValueError): parse(HTML.replace("73%","73 mm"),NOW)
    def test_missing_timestamp(self):
        with self.assertRaises(ValueError): parse(HTML.replace("Atualizado em",""),NOW)
if __name__=="__main__":
    unittest.main()
