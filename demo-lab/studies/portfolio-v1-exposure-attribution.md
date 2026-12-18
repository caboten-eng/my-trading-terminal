# Portfolio v1: lagged exposure diagnostic (pre-analysis protocol, 2026-12-18)

Use the immutable published 10 bp/side replay curve and summary for 2026-04-02–12-11. This is **descriptive attribution**, not a new predictive rule, an independent holdout, or a change to the forward ledger. No new price observations, no optimization, neither new constituent selection nor trade sizing. All four books, complete common dates only.

For each date, compute previous-close risky weight `w = 1 - cash / NAV` (initially zero) and market price return `r = B[t]/B[t-1] - 1` (initial index 100). Compare compounded book NAV return with hypothetical cash plus lagged-weight ETF `prod(1 + w*r)-1`. Also report same-period fully invested ETF return, each drawdown, and average prior-close risky weight. Initial book NAV is 5m JPY / 5m JPY-equivalent at 161.24. Validate positive NAV/index, cash bounds, sorted unique dates, same benchmark values for both sleeves, same final date, and terminal return reconciliation to published summary. No transaction costs for hypothetical allocation, no cash yield or benchmark distribution, and no dollar FX conversion. All results based on the original fixed surviving roster.

This comparator is a **prior-close exposure proxy** only: opening fills, exiting at open, intraday fills, security beta and sector mix, ETF costs and distributions are not represented. A positive residual is not security-selection alpha or risk-adjusted outperformance. In particular, first trade-day returns can include an opening-to-close return while the proxy has zero exposure. Report this limitation and the number of days with changed position count (not an exact turnover measure). No performance threshold or rule adoption from this diagnostic. Next study may require independently verified benchmark open and split/distribution histories to match actual holding intervals.

## Result (2026-12-18 10:39 JST)

Input SHA-256: curve CSV `7fc88fecab7bbef5f302d408fdedde649feb7fd9219ece0cf2e4191be0e9a036`, summary JSON `81a7788e870927fe465b11e05fc60a5ebdef90cd3a2c220f0598f7a407362dc8`. All validation checks passed, including the terminal returns/index reconciled to the published summary within 0.000001 return units. Dates: 170 JP, 176 US.

| Market / strategy | Prior-close mean risk weight | Book return | Lagged ETF + cash | Full ETF | Residual (pp) | Book / proxy / full ETF max drawdown | Days position count changed |
|---|---:|---:|---:|---:|---:|---:|---:|
| JP absorption | 4.61% | +0.082% | +2.756% | +1.978% | −2.675 | −2.53% / −0.67% / −12.31% | 14 |
| JP trend200 | 29.32% | +0.453% | −3.246% | +1.978% | +3.699 | −7.10% / −7.54% / −12.31% | 34 |
| US absorption | 1.38% | +5.006% | +0.781% | +7.638% | +4.225 | −1.77% / −0.26% / −11.46% | 4 |
| US trend200 | 37.49% | −2.500% | −1.025% | +7.638% | −1.475 | −11.14% / −4.79% / −11.46% | 16 |

Interpretation: In this narrow exploratory period, the lower JP/US absorption drawdowns coincide with little invested capital and do not establish superior risk-adjusted performance. The JP trend200 sleeve had a positive residual vs the lagged allocation but badly timed passive market exposure; US trend200 underperformed even that exposure proxy. US absorption's positive residual must be read together with the earlier entry-date concentration audit (one GLW entry-date contribution +6.054 pp); it is not independent evidence. The lower prior-close weight is not the actual intraday investment amount. Do not select strategies from these numbers. An exact same-entry-open, same-exit-open/close comparator with verified benchmark events is a worthwhile next test; before execution fix the exact rules for overlapping positions, fee treatment and observed benchmark price units. No ledger, strategy or production changes.

SPY's issuer [distribution schedule](https://www.ssga.com/library-content/products/fund-data/etfs/us/distribution/SPDR_Dividend_Distribution_Schedule.pdf#page=3) lists December 18 as ex-date and January 29 payment. Its [historical distribution table](https://www.ssga.com/us/en/intermediary/resources/documents/etf-dividend-distributions) still most recently lists September 18 as checked before the Dec 18 US regular session. Do not assume a December distribution amount; confirm after the actual US session. Price-only comparison remains clearly labeled.
