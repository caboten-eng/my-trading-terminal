# VCP formation shadow v1: strict overlay is too sparse

On 2026-12-21, ran the [frozen method](vcp-formation-shadow-v1-method.md) with fresh 5-year Yahoo input (+ price-quality checks, frozen venue grids), 15 currently selected symbols each, 2024 through 2026-12-11. Data are survivorship/selection biased and shape is not independently human-labeled. Predetermined 15-session volume-attended breakout before losing support is a forward proxy, not true VCP precision or strategy performance. The ranks are within these panels, not Terminal's full universe.

| Market | Rule | First appearances | Measurable matured | Proxy successes |
|---|---|---:|---:|---:|
| Japan | Current analogue | 108 | 95 | 43 |
| Japan | Both short-window cues | 72 | 63 | 25 |
| Japan | V1 geometry | 2 | 2 | 1 |
| US | Current analogue | 129 | 123 | 53 |
| US | Both short-window cues | 74 | 70 | 27 |
| US | V1 geometry | 3 | 3 | 1 |

Only one V1 US first appearance was new relative to the same-day current first appearances, and it did not meet the proxy. Japan produced no additional first appearances. READY appeared once across both markets and missed the proxy. Zero mature unknowns, but 13 Japan and 6 US legacy first appearances purged at year-end boundaries. Coverage Japan 2024 often 8–9 due to overly demanding contiguous-valid input for some stocks; US 15/15. Suppression of candidate volume is not an improvement. **Do not replace any production rule with V1.** Keep legacy breadth and test strength of structural evidence separately at an equal display capacity, on a fresh or broader validation set, including blinded charts. Cases IOT (10/16, 12/03–04) and 285A (12/16–18) were not included in the metrics; this strict pattern did not mark them as forming. Do not force a special exception for a known winner.

Reproduce from `demo-lab`: `python -m unittest -v test_vcp_formation` (9 passing); `python fetch.py --cache /tmp/vcp-cache --range 5y --jp 2026-12-11 --us 2026-12-11`; `python vcp_formation_study.py --cache /tmp/vcp-cache --output /tmp/vcp-study.json`. Counts and input hashes are in the companion JSON. No raw data redistribution, live rule changes or trading.
