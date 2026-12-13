import unittest
from datetime import date
from industry_identity import isolate_mapping
from industry_bar_audit import sessions_in_pilot

def cover(extra=""):
    return ('''<ix:nonNumeric name="dei:EntityRegistrantName" contextRef="i">Example Corp.</ix:nonNumeric>
<ix:nonNumeric name="dei:Security12bTitle" contextRef="a">Common Stock</ix:nonNumeric>
<ix:nonNumeric name="dei:TradingSymbol" contextRef="a">EXMP</ix:nonNumeric>
<ix:nonNumeric name="dei:SecurityExchangeName" contextRef="a">The NASDAQ Stock Market LLC</ix:nonNumeric>'''+extra).encode()
D=date(2025,5,28)
F=date(2025,5,27)

class Identity(unittest.TestCase):
    def test_exact_issuer_and_common_class(self):
        x,err=isolate_mapping(cover(),"Example Corporation","EXMP",F,D)
        self.assertIsNone(err)
        self.assertEqual(x["ticker"],"EXMP")
        self.assertIsNotNone(isolate_mapping(cover().replace(b"Example Corp.",b"Example Corp /DE"),"Example Corporation","EXMP",F,D)[0])
        self.assertIsNone(isolate_mapping(cover(),"Not Example Corporation","EXMP",F,D)[0])

    def test_classes_and_contexts_do_not_mix(self):
        blob=cover().replace(b'contextRef="a">EXMP',b'contextRef="b">EXMP')
        self.assertIsNone(isolate_mapping(blob,"Example Corporation","EXMP",F,D)[0])
        second=cover().decode().splitlines()[1:]
        two=cover("\n".join(second).replace('contextRef="a"','contextRef="b"').replace("EXMP","EXMB"))
        self.assertIsNone(isolate_mapping(two,"Example Corporation","EXMP",F,D)[0])

    def test_future_and_old_filings_rejected(self):
        for fd in (D,date(2025,5,29),date(2024,1,1)):
            self.assertIsNone(isolate_mapping(cover(),"Example Corporation","EXMP",fd,D)[0])

    def test_pilot_sessions(self):
        s=sessions_in_pilot()
        self.assertEqual(len(s),23)
        self.assertNotIn(date(2025,6,19),s)

if __name__=="__main__":unittest.main()
