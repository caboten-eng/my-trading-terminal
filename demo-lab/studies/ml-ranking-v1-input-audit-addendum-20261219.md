# ML ranking v1 — input-only split and calendar addendum (2026-12-19 JST)

Parent: [blind audit](ml-ranking-v1-input-audit.md) and [registered method](ml-ranking-v1-method.md). No fit, labels, candidate ranking, trades, or performance evaluated. No ledger or production edits. Main examined at `1087d230bcceeec3560b2945a3e8d94f6ccb6603`; paper state unchanged.

## JP benchmark: documented split, two already ex-rights rows adjusted again

[Nomura Asset Management](https://nextfunds.jp/news/2026/pd_260330a.html) documents 1306's 1-to-10 split, March 31 record date and April 1 legal effective date, and notes its own history is already adjusted. [Independent cash market history](https://minkabu.jp/stock/1306/daily_bar?page=9) shows March 27 at the old unit, March 30 onward at the new unit. Yahoo chart's event is March 30 Tokyo, 10:1 in all four requests.

Tested query1 and query2, both interval=1d/events=div,splits/range=10y and exact short period 1774450800–1775228400. Four responses agree. The seven exchange sessions March 26–April 3 match reference OHLCV after:
- Normalizing the independent tape's pre-ex rows March 26–27 to post-split units (prices ÷10 and volume ×10).
- Correcting **only** chart rows March 30–31 in the evaluated responses (OHLC ×10; volume ÷10), not the prior history or the April rows. The other five chart rows agree as-is with split-normalized tape. Each assertion covered all four prices (tolerance ¥0.0001) and exact volume; 28 date/response comparisons passed.
- As a scale example, March 30 chart close 37.64 becomes 376.4; March 27 chart close 382.7 needs no change. March 31 close likewise goes from 37.14 to 371.4, while April 1 close already stands at 389.2. Adjusted-close incorporates distributions and is not the price-only input or an independent source.

This is a reproducible, narrow two-row anomaly, not evidence for a broad split rule. Keep raw bytes intact. Before model scoring, stage a versioned derived benchmark series only if the split identity and all known date/field fingerprints match, reject changed or unexpected values, preserve venue calendar and raw/derived digests, and rerun the full feature/label coverage gates. Do not apply a blanket split based on legal date or a second split to issuer history. The original comparison, 65 quarantined signal dates, and all production data remain untouched pending that validation.

## US SPY: four exchange-date boundaries verified

Daily chart exchange-local dates passed 10 asserted presence/absence checks: 2018-12-05 absent and adjacent sessions present; 2021-12-31 present; 2022-06-20 absent and June 17/21 present; 2025-01-09 absent and January 8/10 present. Official ICE references: [Bush closure](https://ir.theice.com/press/news-details/2018/New-York-Stock-Exchange-to-Honor-President-George-H-W-Bush/default.aspx), [2022–24 calendar](https://ir.theice.com/press/news-details/2021/NYSE-Group-Announces-2022-2023-and-2024-Holiday-and-Early-Closings-Calendar/default.aspx) (June 20 Juneteenth and no New Year observation the preceding Friday), [Carter closure](https://ir.theice.com/press/news-details/2024/The-New-York-Stock-Exchange-Will-Close-Markets-on-January-9-to-Honor-the-Passing-of-Former-President-Jimmy-Carter-on-National-Day-of-Mourning/default.aspx). These are point checks, not yet a full session audit. Next compare the complete dated official calendar against SPY within the frozen research window, independently of the observed returns.
