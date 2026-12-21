# VCP v2: explainable ranking tested; no production adoption

2026-12-21 JST. V2 scores actual price contractions, right-edge tightness, volume and proximity to the unbroken pivot without cutting the existing list. See [frozen method](vcp-formation-shadow-v2-method.md), [broader coverage gate](vcp-formation-shadow-v2-broad-method.md), [fixed roster](vcp-formation-shadow-v2-broad-manifest.json), [aggregate results and input hashes](vcp-formation-shadow-v2-results.json) and [blind review method](vcp-formation-shadow-blind-check-method.md).

## Same number of displayed slots

Fresh Yahoo Chart daily bars retrieved for all 120 fixed names, 60 each disjoint from the original 30. No substitution; present-day survivors, not historical index membership. At most two candidates per date, baseline RS vs v2, no missing exposure reallocation. Return proxy below is percentage of paired dates' slots crossing the frozen 20-day high on at least 1.3× trailing volume within 15 sessions before breaking the frozen support; date weighted. Not actual profit or actual pattern precision.

| Market | Year | Calendar dates below 48-name coverage | Paired dates | RS proxy % | V2 proxy % | V2−RS pp |
|---|---:|---:|---:|---:|---:|---:|
| JP | 2024 | 225/245 | 13 | 53.85 | 50.00 | −3.85 |
| JP | 2025 | 28/243 | 161 | 45.96 | 41.30 | −4.66 |
| JP | 2026 | 0/229 | 161 | 32.30 | 30.75 | −1.55 |
| US | 2024 | 0/252 | 206 | 28.88 | 33.01 | +4.13 |
| US | 2025 | 0/250 | 178 | 42.13 | 40.73 | −1.40 |
| US | 2026 | 0/238 | 154 | 42.53 | 39.94 | −2.60 |

20-session block 95% intervals available for JP 2025 [−9.09,−0.26] pp, US 2024 [+0.69,+9.57], US 2025 [−4.69,+2.65]; other rows have fewer than 20 informative dates under the fixed rule. Uncorrected, overlapping windows, multiple comparisons, no claim of generalizability. JP 2024 not reliable. US advantage does not repeat. Rounded endpoints can differ by 0.01 pp from direct difference in the JSON.

## Performed blind spot check: shape rather than trade outcome

24 charts with 80 normalized daily bars; reviewer did not see date, ticker, market, group or any future bar while labeling. Labels frozen before opening key (SHA-256 e3256a17ccb74c7605d04c68cf640186eaf01ec629dae07760fb2023abe0ec1d). Single internal reviewer, small diagnostic sample from different selection dates only; not a population precision/recall estimate.

| Selection | Clear | Ambiguous | Not pattern |
|---|---:|---:|---:|
| RS-only | 1 | 5 | 4 |
| V2-only | 2 | 4 | 4 |
| Common | 0 | 1 | 3 |

Japan: RS-only and v2-only each 1 clear/5; US: 0/5 vs 1/5. Both systems confused a quiet range after a sharp jump, a single handle, or a new shelf without sequential contractions with a forming VCP. The sample does not establish higher detection precision. Treat V2 as a documented experiment; no production change. Next isolated variant should distinguish a one-time gap/price-level shift and a one-pullback shelf from repeated shallower pullbacks, while retaining a separate early-watch bucket so young patterns are not discarded. Preregister any changed score on distinct research dates and maintain blind review, not a sample-optimized filter.

Reproduce from demo-lab/ with tests `python -m unittest -q test_vcp_formation test_vcp_formation_rank test_jp_shortlist` (19 passed). For the broad replay, download 5y bars using fetch.py/manifest's universe in an isolated directory, cutoff 2026-12-11, then run `python vcp_formation_rank_study.py --manifest studies/vcp-formation-shadow-v2-broad-manifest.json --cache /path/to/cache --output /tmp/vcp-rank-broad.json`. Raw charts and source OHLCV not redistributed. No trading/fills/rules changed.
