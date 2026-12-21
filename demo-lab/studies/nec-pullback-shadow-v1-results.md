# NEC type: first historical shadow results (2026-12-21 JST)

Compared the preregistered [technical surrogate](nec-pullback-shadow-v1-method.md) against a moving-average-only pullback, separately from VCP, earnings, and the live NEC task. Yahoo confirmed daily input through Dec 18 for all fixed Japan 14 / US 15 symbols plus 1306.T/IWB, regular sessions only; NEC 6701 excluded. Historical surviving panel, not the historical Prime/Russell membership. No point-in-time fundamentals. Not a portfolio backtest, trade recommendation, or confirmed profitability.

| Market | Fold | Covered market dates | Core→NEC appearances | Paired dates | 10-day breakout rate core→NEC | 10-day ETF excess after 10bp/side core→NEC |
|---|---|---:|---:|---:|---:|---:|
| JP | 2024 | 245/245 | 136→33 | 15 | 40.0→40.0% | 1.58→1.31% |
| JP | 2025 | 243/243 | 116→26 | 11 | 18.2→45.5% | -2.71→-1.96% |
| JP | 2026 | 144/234 | 57→20 | 7 | 71.4→71.4% | 0.14→3.93% |
| US | 2024 | 252/252 | 119→48 | 14 | 35.7→28.6% | 0.60→0.17% |
| US | 2025 | 250/250 | 94→31 | 13 | 76.9→57.7% | 3.01→2.02% |
| US | 2026 | 243/243 | 94→20 | 10 | 50.0→30.0% | 2.38→-0.31% |

The NEC rules return fewer candidates. With the exact same per-date number of slots, no consistent improvement: Japan 2025 broke out more often but was still negative in net ETF excess; Japan 2026 held the same breakout rate and had better net ETF excess, but only seven paired dates, five outcome-informative, and 90/234 sessions failed coverage following the 1306 benchmark's late-March split-scale discontinuities on 2026-03-30 and 2026-04-01. Do not extrapolate. The US rates and ETF-relative returns were lower in all three folds; keep as a negative pilot result, not a market-wide rejection. Same conclusions at 20bp/side in this sample. Too few independent 20-session blocks per fold, so no interval or significance claim. NEC-only *days* can occur because raw core can have entered earlier (first appearance cooldown per arm); report that timing tradeoff and coverage. Some paired slots are shared. Full denominators and per-symbol input digests are in [results JSON](nec-pullback-shadow-v1-results.json). 

Inputs and code: [fixed roster](nec-pullback-shadow-v1-universe.json), [runner](../nec_pullback_study.py), [tests](../test_nec_pullback_study.py), 5 synthetic tests passed. Calendar references [JPX](https://www.jpx.co.jp/english/corporate/about-jpx/calendar/) and [NYSE](https://www.nyse.com/markets/hours-calendars); official session counts and extra-date rejection used, including the US Carter closure. No raw history redistributed. From demo-lab use `python -m unittest -v test_nec_pullback_study` and `python nec_pullback_study.py --cache /path/to/yahoo-cache --universe studies/nec-pullback-shadow-v1-universe.json --output /tmp/nec-results.json`. The cache format is the existing fetch.py format; use the study roster for 1306.T/IWB and both cutoffs 2026-12-18 in an isolated fetch directory.

Next: qualify independent same-date JP benchmark or apply the already individually audited 1306 correction only after reproducing the exact bad-scale rows; preregister any such sensitivity separately. Expand to more symbols with dated membership and keep a genuine forward log before outcomes, with point-in-time issuer data as a separate incremental test. Do not change NEC alerts, VCP screening, live terminal, or demo holdings.
