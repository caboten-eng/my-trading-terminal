# SOXX：四半期名簿で新たに現れた4証券の同定

2026-12-15 JST、米12月14日の確定足まで。これはデータ監査であり、仮説の候補・収益は未計算。名簿の加入日は指数への実際の採用日ではなく、[前回の公開名簿監査](industry-laggard-soxx-quarter-audit.md)で確定したこの実験上の初回利用日。

| SOXX証券ID（CUSIP） | 上場株式 | 名簿初回利用日（ET） | 裏付け |
|---|---|---|---|
| 04626A103 | ALAB（Astera Labs、Nasdaq普通株） | 2025-11-28 | [2025年9月期10-Q](https://www.sec.gov/Archives/edgar/data/1736297/000173629725000147/R1.htm)の商号・銘柄、[同年9月末を基準とする13G/A](https://www.sec.gov/Archives/edgar/data/1736297/000147083125000319/xslSCHEDULE_13G_X01/primary_doc.xml)の同社普通株ID。 |
| 55405Y100 | MTSI（MACOM、Nasdaq普通株） | 2025-11-28 | [2025年10月3日終了期10-K](https://www.sec.gov/Archives/edgar/data/1493594/000149359425000054/mtsi-20251003.htm)の一意の上場普通株、[別ファンドN-PORT](https://www.sec.gov/Archives/edgar/data/1424958/000119312525333788/xslFormNPORT-P_X01/primary_doc.xml)のIDとティッカーの組。 |
| 750917106 | RMBS（Rambus、Nasdaq普通株） | 2025-11-28 | [2025年9月期10-Q](https://www.sec.gov/Archives/edgar/data/917273/000119312525253472/R1.htm)の一意の上場普通株と元のSOXX明細を照合。[2025年末を基準とする13G](https://www.sec.gov/Archives/edgar/data/917273/000008025526000245/xslSCHEDULE_13G_X01/primary_doc.xml)は事後のID照合にのみ使用。2026-11-30の公開名簿切替から新規候補の母数外。 |
| 15675D103 | CBRS（Cerebras Systems、Nasdaq Class A普通株） | 2026-11-30 | [発行体の上場開始発表](https://www.cerebras.ai/press-release/cerebras-systems-announces-closing-of-initial-public-offering)と[SECの13G](https://www.sec.gov/Archives/edgar/data/2021728/000149315226038435/xslSCHEDULE_13G_X02/primary_doc.xml)が同じClass Aを特定。上場開始は2026-05-14、Class Bと混同しない。 |

## 日足採否

- CBRS：[ChartExchangeの公開日足](https://chartexchange.com/symbol/nasdaq-cbrs/historical/)で、上場初日から12月14日まで[NYSE公式日程](https://ir.theice.com/press/news-details/2024/NYSE-Group-Announces-2025-2026-and-2027-Holiday-and-Early-Closings-Calendar/default.aspx)の148/148営業日が重複なし、正の出来高と整合するOHLC。公表名簿に入る直前の63/63営業日（8月31日〜11月27日）と加入後11/11営業日（11月30日〜12月14日）を含む。IPO後・名簿加入前の足は、加入後の特徴量準備にのみ使う。加入後は20営業日の成果を評価できる長さにまだ達していない。12月15日米確定足は未出で除外。
- これは日付・妥当性の確認に限る。このHTMLのOHLCと出来高に対する分割調整の定義と、配当込み調整終値は未検証。検証計算に投入しない。Yahoo日足は今回CBRS・ALAB・MTSI・RMBS・対照SPYの全件がHTTP 429で取得できず、別ソースの数値で穴を埋めていない。ALAB、MTSI、RMBSは銘柄IDのみ確認、足は保留。
- 再現：上記HTMLの歴史価格表で日付の重複を除外し、全OHLCが正、Low ≤ min(Open, Close)、max(Open, Close) ≤ High、出来高が正の行を数える。2026-05-14以降の平日から5/25、6/19、7/3、9/7、11/26を除く。11/27は短縮取引日として含める。取得HTML SHA-256: `6923eeade0d34777f5409e51cd6cd39e4acac500be5d9a81fe5b69c5963cc20c`。価格表そのものは保存・再配布しない。
- 次は4証券を既存23証券の時点同定と統合し、スプリット・分配を条件に前期間の価格取得率を判定する。QRVOの不足日は開発側に残す。未使用期間の境界と、日ごとのカバー率判定を先に固定する。前向き台帳・本番・取引ルールは変更なし。既存テスト34件合格。
