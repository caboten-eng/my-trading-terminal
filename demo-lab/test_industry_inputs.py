import unittest
from datetime import date
from dataclasses import replace
from industry_inputs import audit, eligible_filing, parse_filing

HEADER="""<edgarSubmission xmlns="http://www.sec.gov/edgar/nport"><headerData><submissionType>NPORT-P</submissionType><isConfidential>false</isConfidential></headerData><formData>
<genInfo><seriesId>S123</seriesId><repPdDate>2025-03-31</repPdDate>
<repPdEnd>2025-09-30</repPdEnd></genInfo>"""
STOCK="""<invstOrSec><assetCat>EC</assetCat><issuerCat>CORP</issuerCat>
<payoffProfile>Long</payoffProfile><invCountry>US</invCountry><curCd>USD</curCd>
<units>NS</units><isRestrictedSec>N</isRestrictedSec><cusip>007903107</cusip>
<identifiers><isin value="US0079031078"/></identifiers><pctVal>5.0</pctVal></invstOrSec>"""
ARGS=dict(accepted_et="2025-05-28 18:13:00",filed_date="2025-05-28",index_report_date="2025-03-31",
          expected_series="S123",source="index fixture")
def fixture(*rows, **kw):
    return parse_filing((HEADER+"".join(rows)+"</formData></edgarSubmission>").encode(),**(ARGS|kw))

class FilingInputs(unittest.TestCase):
    def test_use_holding_date_and_verify_index(self):
        f=fixture(STOCK)
        self.assertEqual(f.report_date,date(2025,3,31))
        self.assertEqual(f.fiscal_period_end,date(2025,9,30))
        with self.assertRaises(ValueError):
            fixture(STOCK,index_report_date="2025-09-30")
        with self.assertRaises(ValueError):
            fixture(STOCK,expected_series="S456")

    def test_excludes_cash_nonus_bad_identity_and_aggregates_duplicates(self):
        f=fixture(STOCK,STOCK,STOCK.replace("EC","STIV"),STOCK.replace(">US<",">NL<"),
                  STOCK.replace("US0079031078","US3300000008"))
        self.assertEqual(f.members,(("007903107",10.),))
        self.assertEqual(audit(f)["excluded"],{"duplicate_id_rows_aggregated":1,
            "outside_us_common_equity_proxy":2,"missing_or_inconsistent_security_id":1})

    def test_do_not_look_ahead_or_allow_stale_filings(self):
        f=fixture(STOCK)
        self.assertIsNone(eligible_filing([f],"S123",date(2025,5,28)))
        self.assertEqual(eligible_filing([f],"S123",date(2025,5,29)),f)
        self.assertIsNone(eligible_filing([f],"S123",date(2025,10,1)))
        self.assertIsNone(eligible_filing([f],"S456",date(2025,6,1)))

    def test_wait_until_after_both_dates(self):
        f=fixture(STOCK,filed_date="2025-05-29")
        self.assertIsNone(eligible_filing([f],"S123",date(2025,5,29)))
        self.assertEqual(eligible_filing([f],"S123",date(2025,5,30)),f)

    def test_old_amendment_does_not_replace_newer_report(self):
        f=fixture(STOCK)
        older=replace(f,report_date=date(2024,12,31),accepted_et=f.accepted_et.replace(day=29))
        self.assertEqual(eligible_filing([f,older],"S123",date(2025,5,30)),f)

if __name__=="__main__":unittest.main()
