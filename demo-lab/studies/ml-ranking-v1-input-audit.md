# ML ranking v1 — blind input feasibility audit, 2026-12-19 JST

Method was registered in commit `1b74faa915fb435aa9747305e1e1abb90ba6243c`. Source code and frozen universe retrieved from `04eec4bb4c3874ebe68105014f5e95acf6a1e267`, using `python fetch.py --cache cache --range 10y --jp 2026-12-11 --us 2026-12-11`. All 30 names and two benchmarks returned the requested date. FX downloaded by existing fetch tool but not used. No scores, fitted coefficients, forward returns, realized outcome or trade generated.

## Important data discovery: fake dates on Japanese exchange holidays

1306.T contains 2,457 rows, including 21 non-session rows in 2017–18, and 14 preexisting stock symbols have 22 non-session rows, with two dates also appearing for 9434.T. For example, 2018-01-01/02/03 appear with invalid OHLCV. A simple benchmark-date lookback would contaminate or exclude many legitimate 64-day windows and mis-index horizons. The [Cabinet Office historical holiday CSV](https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv) (SHA-256 `cec37a743c96995cdb9cb52b685c9003634682a9b0e1a640a6b9b96881fe964a`), [JPX cash session rules](https://www.jpx.co.jp/equities/trading/domestic/01.html) (weekends, national holidays, January 1–3 and December 31), and [2020-10-01 full-session trading halt](https://www.jpx.co.jp/news/1030/20201001-04.html) reconcile all benchmark dates to **2,436 executed sessions**. There are no remaining expected JP dates missing from the benchmark. This uses externally determined non-session dates, not a return-based exclusion; never drop valid trading days just because a bar is inconvenient.

- Raw benchmark exclusions are exactly 2017-08-11, 09-18, 10-09, 11-03, 11-23; 2018-01-01/02/03/08, 02-12, 03-21, 04-30, 05-03/04, 07-16, 09-17/24, 10-08, 11-23, 12-24/31. Stocks also have 2017-07-17. Both April and March 2026 anomalous 1306 scales remain excluded, not rescaled; a 64-session lookback excludes 65 signal dates. No inference of price from future bars.
- Several positive-volume security bars are implausibly single-price (e.g. 2024-01-25 7203.T and 2024-02-07 8306.T). Exclude rather than assume intraday range was genuine; the method's price and volume gate and coverage must be enforced.
- US SPY 2,509 rows, with every fixed security sharing the same dates and no single-price/zero-volume or >1.8x/<0.55x adjacent scale jumps in this sample. Independent full historical US session calendar and events/adjustment-factor audit are still required before performance testing; benchmark agreement is not proof of the market calendar.

## Coverage gate before computing labels

Audit is intentionally conservative: within each 64-session lookback require all benchmark and security OHLCV positive, finite, high/low contain open/close, high > low; adjacent open/prior close and close/prior close in [0.55,1.8]. Require 12 securities. This purely historical input count has not tested future trade/exit eligibility or applied 5-day boundary purge yet. Warmup from limited December 2016 start removes first 54 sessions in both markets. Without calendar reconciliation, JP training would have had only 1,006/1,485 scoreable dates (67.74%); official-calendar reconciliation, not a looser price filter, resolves this.

| Market | Signal split | Sessions | Scoreable before label gate | Coverage |
|---|---|---:|---:|---:|
| JP | 2017–22 | 1,464 | 1,410 | 96.31% |
| JP | 2023–24 | 491 | 436 | 88.80% |
| JP | 2025–2026-12-11 | 472 | 407 | 86.23% |
| US | 2017–22 | 1,510 | 1,456 | 96.42% |
| US | 2023–24 | 502 | 502 | 100.00% |
| US | 2025–2026-12-11 | 488 | 488 | 100.00% |

Preliminary feature-input gate met in both markets after independently verifying the Japanese calendar. JP name coverage as low as nine on certain dates due to overlapping invalid price windows; those dates remain excluded. 9434.T only has history from December 2018. US data are provisionally complete, not independently price-validated. Split and dividend events were retrieved for audit, not applied to label returns. Next: verify complete US calendar, confirm split adjustment and distribution events, then implement deterministic date-weighted ridge comparison with no score/return inspection until method/tests are complete. Keep prior research frozen. A separate audit should check legacy historical tests for the holiday-row issue before interpreting their outcomes, without overwriting old results or touching production.

## Cache input digests (SHA-256 of `fetch.py` JSON bytes, not republished raw data)

```json
{
  "1306.T": "0d60c3cf87f762defce82359967ee59d02d987bfafd03ecc1ca5373e118c8240",
  "1605.T": "bc0a9bfcdd87589d0800483a69b063e0da2095aa51cf86cb09bb02c6e9acba2f",
  "1928.T": "8895603049636aaa7e0efafc1672cef93c39adad0821ca0922ddd0daf82e0ef3",
  "2502.T": "694eff46156cdf43515634f823e0874694ca9290e828020e5867af75f58b5033",
  "4502.T": "3444200f860b246f869747110991a401dc2c45205029328577a5073d98564ef4",
  "5803.T": "7beacae1626ddfe554506ff460f1b99f72754618694e6fe84efb82a4a1758cbb",
  "6501.T": "124f447a75f7c90f4c1fe66384a80d997b3c233938ba24845f71a5e67145e783",
  "6701.T": "6ed3fb2bcdfb561bd57fff7467b128090aec800d14ceb36fbdf837e47a8f8f80",
  "6758.T": "6d9422547b170a28ce41e0479f3dd0ad53f89d0c597b7e2eb80ad2ab5fd1219b",
  "6857.T": "1f11150447ef34aeb2f5d66647219347c0f19471a58dfa4644eaa7c1cfa4d80a",
  "7011.T": "360f6260c9921ec362fc671eae4d6859c852587846b8941d756ce08a5a72629c",
  "7203.T": "377cba8f6dc859f1aa4cf3a8fd0eccbeea466733ddf4130fdf23fd3f7cfa06a0",
  "7751.T": "1d95d1a157e962ad5c49dfcfafdb879a669be8e26a5426d24ccf948819a55796",
  "8035.T": "e6d186044b238d4391d4dc2e28d92e15d7c21a9ad67c6672a2f90686d483608a",
  "8306.T": "3679708170f605b535ef8d0a2a3d10103976e440c550afd2cb4bcf1d28b86b2a",
  "9434.T": "8b4830c11891262ce08aeca7ae903b543519787d25c648c880a284ceb65932f3",
  "AAPL": "62b0405377136f5ff1ce4e8c28dd9c553eacae95c909aafc1e4544da8e0c9465",
  "AMD": "18ba286912f2e6f56a365c0c09e2d08441ea203902af7dcaf610e75ec482bc1f",
  "AMZN": "6ef4cdf48fba03690dc507535ce8dedb2838d895d61c3505be235081dd06dc42",
  "AVGO": "9b01a5af36fe38e862a0e51133a6e5eece73749c972ab474707e97de22a61463",
  "CAT": "59d44a11f209e7133b74a33a8dc3036f0a48bcc1b8d1107db30e40e7becb39bf",
  "COST": "4c103ec224bb26b4388c61c92226cda6b2657a9c34397675edd0980f639b5550",
  "GLW": "dd2833b79d2bbd1ecb4f5719737da7d724d2e107e47a7779f798e5d4ac8392c4",
  "GOOGL": "3cc33ac900de3559f7a1741bd9acf3141dd57396795e89632182b914a21dd33f",
  "JPM": "212861cdd67e41debf88605be888cb9e229833a97937b888dcbbbc7a8e0e4256",
  "JPY=X": "9144f8b0b9183fa18816ef86200cbb1542eb0bd7f340cc473ffb8eb4c88c3f5a",
  "META": "06c3598858e444eb6d7128c26e11baff21b15bc38c737127f9a48eab80efec37",
  "MSFT": "edce2817566217539f6add3cc6534750c35c74f934d0c2b767d5b5fbd27e59cf",
  "MU": "53dd1811ff139fd2c7e0ac6521a891965c5bb7036953ac6e6188ce3e97b55d3b",
  "NVDA": "5d3d5c579e3e792a9bbb463a3d0161cb516b7382a621635126746857960643dd",
  "PWR": "8acc0ec71bbecf2bea411f82893a77dd58bad9bcc9116bb3cfc05a15ea4aed99",
  "SPY": "1810c9ebf3c9b0ead4d01e6534d9d48055fc3053fe030ff1a20195559b20a9e3",
  "UNH": "eaeab0bf95dcdf61043542495d121e139aec4641a2339b309ec2a80291252453"
}
```
