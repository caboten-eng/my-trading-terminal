# NEC point-in-time input pilot: November 2026 JPX Prime membership

Audit on 2026-12-22 JST, no rankings, return calculation or production change. This checks one month of market membership, independently of the existing technical and forward-fundamental tests.

## First-party reconciliation
- [TSE end-November listed issues](https://www.jpx.co.jp/markets/statistics-equities/misc/01.html), [dated XLSX](https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx): all rows dated 20261130; file SHA-256 `7a8fbb1aa53fc7a5f50ae1735dabc58d5104597b4cee7d51c2d8b7767ff7d822`. The URL is mutable: validate the embedded date and hash; never silently replace the input.
- The domestic Prime category has 1,551 unique issues, not 1,551 domestic ordinary issuers. Seven rows were checked by their instrument descriptions: Ito En preference share 25935, bond-type classes 50765, 75505, 92015, 92025, 94345 and 94346. Exclude those seven; also exclude the separately labeled foreign Prime issue. Do not treat four-characters-only as a general class filter; 446A is a valid ordinary issue. Result: 1,544 unique domestic common shares, agreeing with [statistical report 04](https://www.jpx.co.jp/markets/statistics-equities/monthly/e89ag20000003197-att/04_jikaso2611.pdf) and [JPX company counts](https://www.jpx.co.jp/listing/co/index.html) (1,545 minus one foreign). Domestic roster digest: `0b77caa84a4644daa6d7b3eb629d8a34053825967445c3c41b11176dcaadb5ad`, SHA-256 of sorted UTF-8 codes newline-separated with final LF.
- [JPX report 16](https://www.jpx.co.jp/markets/statistics-equities/monthly/e89ag20000003197-att/16_idou2611.pdf) and [transfer list](https://www.jpx.co.jp/listing/stocks/transfers/index.html) give four effective Prime transfers in November. No Prime additions via new listing or removals via delisting in that month in report 16.

| Effective date | Code | Change | Reconstructed domestic Prime total |
|---|---|---|---:|
| October month-end | — | Reverse all four events from the November endpoint | 1,546 |
| 2026-11-02 | 4574 | Prime to Standard | 1,545 |
| 2026-11-06 | 7038 | Prime to Standard | 1,544 |
| 2026-11-25 | 446A | Growth to Prime | 1,545 |
| 2026-11-27 | 7600 | Prime to Standard | 1,544 |

Reversal produces October 1,546 (official 1,547 minus one foreign), digest `f7a01e72dfedc721f5774d4bbfea73e1887bf47930821b38ec626c5d8afa9f97`. Forward application reproduces the November set byte-for-byte in sorted-code form. This is a count cross-check, not an independent verification of every historical symbol. Aggregate agreement alone cannot detect offsetting errors.

## Boundaries for a future replay
Treat the effective-date membership, first public notice timestamp, and extract availability as separate fields. The latest month-end sheet is replaced monthly and published only after month-end; the retrospective report is also delayed. Never use either publication's retrieval time as a listing effective date or claim a point-in-time source before it was public. A backfilled effective roster can be used for retrospective diagnostics; require contemporaneous notices or archived feeds for a tradable historical simulation. Do not present a current listed-issue row as evidence that it was already eligible earlier. Report missing delisted OHLC and terminal proceeds as unknown separately from true failures. JPX [monitoring and delisting designations](https://www.jpx.co.jp/listing/market-alerts/supervision/index.html) are a distinct field from market membership, not an invented month-end removal. Next: verify original notices for transfers and repeat for one independent month with a dated anchor; only then start extended period assembly. Earnings availability remains separate: [TDnet](https://www.jpx.co.jp/equities/listing/disclosure/tdnet/index.html) documents public timestamps and individual issuer archive coverage; use first-published PDFs, not latest summary/revised values. No new technical or earnings-trading adoption from this audit.
