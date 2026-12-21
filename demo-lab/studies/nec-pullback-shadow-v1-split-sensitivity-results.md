# NEC technical screen: JP split sensitivity S1 results

2026-12-21 JST. Same frozen 14-name Japan panel, rank and outcome; only 1306.T input changed. Both Yahoo hosts matched all seven fingerprint bars and the Tokyo-date split flag. [Nomura action](https://nextfunds.jp/news/2026/pd_260330a.html), [JPX ratio](https://www.jpx.co.jp/markets/equities/rights/archives-08.html), [independent history](https://s.kabutan.jp/stocks/1306/historical_prices/daily/?page=6) corroborate continuity: Mar 31 close 371.4 after scaling, Apr 1 389.2. Independent Apr 1 volume differed by one share; it is not used to modify that row. Only Mar 30–31 OHLC×10 and volume÷10, with original cache untouched. The re-fetched raw rerun including all input digests exactly matches the prior results, and 2024/2025 outputs are unchanged. Existing v1 unit tests 5/5; split-guard refusal cases 4/4. US unaffected and not reevaluated.

| 2026 Japan | Raw | Guarded research benchmark |
|---|---:|---:|
| Covered market dates | 144/234 | 234/234 |
| Core / NEC signal appearances | 57 / 20 | 93 / 23 |
| Core / NEC same-date full-outcome observations | 7 / 7 | 9 / 9 |
| Core / NEC ten-day breakout counts | 5 / 5 | 5 / 5 |
| Core / NEC ETF excess at 10bp per side | +0.14% / +3.93% | −0.38% / +2.57% |
| Core / NEC ETF excess at 20bp per side | −0.06% / +3.72% | −0.58% / +2.36% |

Four of nine slots select the same stock. Nine pairs are too few to infer added value, notwithstanding the apparent ETF excess difference. Same breakout rate. The split issue explains calendar coverage loss, but **not** the scarcity of matching signals. Next prioritize larger dated listed-name cohorts and distinguish first-appearance timing from selectivity; do not loosen thresholds to manufacture results. Broader dates and forward earnings tagging are separate experiments. No live screener or demo account changes.

[Methods](nec-pullback-shadow-v1-split-sensitivity-method.md) · [Aggregate and digests](nec-pullback-shadow-v1-split-sensitivity.json) · [Runner](../nec_split_sensitivity.py)
