from datetime import datetime, timezone
import unittest
from public_altdata import parse_perp, parse_macro

T=datetime(2026,12,18,tzinfo=timezone.utc)
C="xyz:KIOXIA"
def fixtures():
    ctx=[{"universe":[{"name":C}]},[{
        "midPx":"60","oraclePx":"60","markPx":"60.1","funding":"0.001",
        "dayNtlVlm":"1000","openInterest":"10"}]]
    book={"coin":C,"time":int(T.timestamp()*1000),
          "levels":[[{"px":"59.99"}],[{"px":"60.01"}]]}
    return ctx,book

class TestPublicAltdata(unittest.TestCase):
    def test_price_and_timestamp(self):
        ctx,b=fixtures(); r=parse_perp(ctx,b,C,T)
        self.assertEqual(r["mid"],60)
        self.assertIn("not cash stock",r["instrument"])
    def test_stale(self):
        ctx,b=fixtures(); b["time"]-=121000
        with self.assertRaises(ValueError):parse_perp(ctx,b,C,T)
    def test_wrong_contract(self):
        ctx,b=fixtures(); b["coin"]="xyz:MU"
        with self.assertRaises(ValueError):parse_perp(ctx,b,C,T)
    def test_crossed(self):
        ctx,b=fixtures(); b["levels"][0][0]["px"]="61"
        with self.assertRaises(ValueError):parse_perp(ctx,b,C,T)
    def macro(self):
        def value(period,seasonal,value):
            return {"VALUE":{"@indicator":"A","@regionCode":"00000","@cycle":"1",
                "@time":period,"@isSeasonal":seasonal,"$":value,"@stat":"S",
                "@unit":"U","@isProvisional":"0"}}
        return {"GET_STATS":{"RESULT":{"status":"0"},"STATISTICAL_DATA":{"DATA_INF":{
            "DATA_OBJ":[value("20261000","1","102.9"),value("20261000","2","102.8")]}}}}
    def test_seasonal_not_mixed(self):
        x=parse_macro(self.macro(),"A","2",T)
        self.assertEqual(x["latest_observations"][0]["value"],102.8)
        self.assertEqual(x["observed_utc"],T.isoformat())
    def test_duplicate(self):
        q=self.macro(); l=q["GET_STATS"]["STATISTICAL_DATA"]["DATA_INF"]["DATA_OBJ"];l.append(l[-1])
        with self.assertRaises(ValueError):parse_macro(q,"A","2",T)

if __name__=="__main__":unittest.main()
