# Prospective daily input quality guard — 2026-12-19

## Reproduction and source audit

The frozen forward ledger dated JP Dec 18 / US Dec 17 was not modified. At the 06:30 JST check the Dec 18 CAT Yahoo daily bar placed the opening price below the low. At the 10:30 JST check both Yahoo endpoints on the five-day response showed a null daily close despite a regularMarketPrice metadata field. The unmodified fetch.py (2y/5y fallback; both hosts) retrieved 15 JP symbols and benchmark, and prior FX, but **0/15 US stock inputs and no SPY daily file**. Nasdaq's public historical API returned HTTP 503 for CAT, AVGO and SPY. The web history views and individual aggregators also differ on open/close (e.g. AVGO Yahoo and Twelve Data open 385.40, Stock Analysis 385.59, ChartExchange 385.39; Yahoo/Twelve Data/Stock Analysis close 391.05 vs ChartExchange 391.32). This is a data-source discrepancy rather than evidence of bad execution. Do not use metadata as a replacement for the daily OHLCV close, combine open/close from multiple sources into an invented bar, or fill from a historical web snippet.

Sources: https://finance.yahoo.com/quote/CAT/history/ ; https://stockanalysis.com/stocks/cat/history/ ; https://finance.yahoo.com/quote/AVGO/history/ ; https://stockanalysis.com/stocks/avgo/history/ ; https://twelvedata.com/markets/812838/stock/nasdaq/avgo/historical-data ; https://chartexchange.com/symbol/nasdaq-avgo/historical ; https://finance.yahoo.com/quote/SPY/history/ ; https://stockanalysis.com/etf/spy/history/ . State Street reported SPY gross distribution $2.336525 (Dec 18 ex-date, Jan 29 payment); price-only benchmark retained. No investment performance inferred.

## Additional risk and mitigation

A synthetic 15-symbol run of unmodified paper.step showed that 14/15 eligible histories can let a pending BUY with an inconsistent open/low bar fill, or missing current input can expire a pending order. The current book correctly requires valid bars for held symbols, but pending buy execution only tests positive open/volume to avoid using future high/low as a *trading signal*. The integrity gate is distinct: it pauses an offline data replay, not an order based on later intraday price movements. The benchmark also needs structural integrity, not merely a positive close. Do not retrospectively change a legitimate trade because of its price action.

Added standalone read-only `daily_input_preflight.py` and seven synthetic regression tests. The guard checks the next session only, current structurally valid benchmark, held/pending bars, 80% current coverage, and strictly prior FX. Existing paper.py, prices, strategies, history, and scanner untouched. In a multi-session catch-up apply once per session before a local replay; preserve published state until complete validation. Its structural pass does not certify quote provenance, historical coverage, event completeness, exchange close, or liquidity; existing safeguards and external checks remain required.

```
python -m unittest -v test_lab test_public_altdata test_daily_input_preflight
python daily_input_preflight.py --cache cache --market US --target 2026-12-18
```

21 total tests passed. Live check yielded blocked for US (0/15, pending AVGO absent, SPY absent), already_processed for JP. No new fills, no state write, no production changes. Next scheduled run re-fetch, apply guard, independently corroborate opening prices and benchmark, then advance only when reliable. The 80% threshold permits excluding clearly invalid *nonheld/nonpending* names, not corrupt held or pending orders. No paid source or permissions requested.
