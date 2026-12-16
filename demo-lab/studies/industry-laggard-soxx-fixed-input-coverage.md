# SOXX v1：固定期間の価格入力監査（2026-12-16 JST）

[事前固定した期間と判定](industry-laggard-soxx-replay-window.md)を維持。四半期ごとに実際の公表を過ぎた証券IDを割り当て、[既存23件](industry-laggard-soxx-identity.json)と[追加4件](industry-laggard-soxx-added-identities.md)を統合。価格を確認しただけで、候補・損益・勝率は未計算。日米デモ台帳はともに12月15日確定足まで記録済みで新規確定足はなし。変更なし。

| 日付・OHLCV上の入力確認 | 開発 | 保留 |
|---|---:|---:|
| 時点名簿の営業日／証券×日 | 200／4,578 | 251／5,260 |
| 当日と前日の有効足 | 4,389 | 5,260 |
| 直前20営業日の連続した有効足 | 4,389 | 5,260 |
| 当日・21・63営業日前の有効足 | 4,389 | 5,260 |
| 上記すべてとSPYの順位計算日付が揃う | 4,389 | 5,260 |
| 上記に加え翌寄り・5日目引けが区間内に揃う | 4,284 | 5,160 |
| 上記に加え翌寄り・20日目引けが区間内に揃う | 3,960 | 4,851 |

- Yahoo Finance Chart v8 の日足（range=5y, interval=1d, events=div,splits）を米東部日付に直し、2024-11-25〜2026-12-14の固定営業日に限定。日付の重複なし、正のOHLC・出来高・調整終値、Low ≤ min(Open, Close) ≤ max(Open, Close) ≤ High。日付指定方式で単一の期間外行しか返さないレスポンスは採用しなかった。SPYは準備日を含む514/514日。全28系列の応答SHA-256を末尾に記載、価格データ自体は再配布しない。
- QRVOがYahooで返ったのは2026-10-02のみ。開発名簿にいる189日は分母に維持。[ChartExchange](https://chartexchange.com/symbol/nasdaq-qrvo/historical/)の通常足は最古2025-04-14で、189日のうち当日足158日、前20日と21/63日前の足まで揃うのは95日。配当調整が未確認のため上表に合算しない。[合併完了の公式FAQ](https://ir.qorvo.com/investor-faqs)は2026-10-05。価格をSWKSにつながない。
- CBRSはYahooでも上場から12月14日まで148日。保留の名簿初回利用以降は11日で、20日保有では対象日なし。RMBSの除外後も保有終点に必要な価格は連続。
- [KLAC公式発表](https://ir.kla.com/sec-filings/all-sec-filings/content/0001193125-26-212093/d116682dex991.htm)の6月12日寄りからの10:1分割とYahooのイベント日が一致。6月11日Yahoo終値241.164・出来高17,694,000は、[日足の別表示](https://www.quiverquant.com/stock/KLAC/historical-prices/)の分割前終値2,411.64・出来高1,769,402に対して、それぞれ1/10と丸め誤差内の10倍。売買代金は概ね同じで、さらに10倍補正しない。6月12日は同一尺度。全銘柄・全期間の分配調整は別途確認。
- 日付監査は候補数ではない。前20日の売買代金の閾値、同業80%かつ10銘柄、同日対照、開催日間の欠測、分配調整とコストは未評価。次はQRVO併合前の欠損と分配を照合し、足を補えない日はSPY超過率の上下限を出す。固定条件も口座も変更しない。既存34テスト合格。

```text
ADI 476842c39a4d3d69552349da7aa921ea954447d6ed6567c618f12e1495d75653
ALAB 039a52a2a7f6934fc1e252744b2b9d9112f6954d0f0f92e28a35fa87c53023b2
AMAT a2ad0aaee2909f7fb3244ee9422f100413193bdfb7050bc3c9db7f8dd43e32ea
AMD c0a618160d4d86ebdaab168c5fdaa8e428eee396c3da566b29528115e6c29164
AVGO 4918afc1e6d1ba7162da33d45ea15bac5fc4ffa7ef17746767f641e319006652
CBRS d9c0f267eeddf46b3cb8ffd722f1ed2047e5760ea5e76c45c5a495202c3ced86
ENTG 6ee3db6918b0d88095c7b1b8ad179b0898b399d88974197e8e518fcb8a6d941c
INTC 1a823b9d40ba0de9f0b7aa14228137384cc77e005cfcecd2427a935db025d755
KLAC 594d8b7b0c1910335723d9fbac4cc047abbfbe223e1d22ff6370ec2d08b29f53
LRCX 7a12c0a7c85abf7f0c4ca8fbb25c5aa183e603e26cc81a8ae0f5896e9b5fce19
LSCC 7aaeea4e27b171701ee330ef7c5033859d4492230dcec4784ad004bab081b0bd
MCHP 1b66e7df6224c35b3120dc5267a83279682f46b0fbc1a405440cc37bcb7da7e5
MKSI f56013608a410da39d90057fd36a3acbfc644ae05fbb4faf1e16db40caec9b2d
MPWR 337c52a7a422a4e9095af1ca5d32357aa871189560da61f0d06e9c8166e726f5
MRVL 5600b93420e07a7a454f831b4aa2bc318808e9b728e6dc34f2fe4ff1e7b8dc0e
MTSI 6424272ca4a1c424823c8f0b5b604a6af39eba17aaa4e989ef368705baf432ec
MU e06dc2faa58088ad2f507612f646d89770f98efb815104ba655a962956fb92d9
NVDA 7143660ec0d3989d4a85505da67c111e64eb1d0bd7aa6c44717cde7393dacd8b
OLED 743ac35abd500a408ef4a7f6d8fb21efc3d66cb8c5d787fd28e04ecd5b093d3f
ON fb50eea6b2d6236465c365b437c8ae5c74be4c97cdfbb0950f02cc462483fe86
ONTO 14e4c45af7c4ba53c4185b131c219b6d22d5026893cb2f5c601fa76cb508c746
QCOM 9e5aad7ce0fe138d5fbc4eab47aa1d13626fe9d7d3747ab6aa726cd7e16086a3
QRVO 20f6e760c6473df0b45428d3f807661635a8190b95a8cf35438442f3d08bc022
RMBS 52b0a1119eda4be8271dc52795ef878150f41ab2c59b939aebe12cc9d787c179
SPY 0ea6e363f88e8d650e76644a964cf00e3dfe925c9dc79196c86f1472a2759ae2
SWKS d50e8b51b0798a8b5a2e906b1e71f907dc604c0ffba08a57ecb2a4a4263ef476
TER cf304340001a70352fada2222073bec7b9a19201f5760d80535bb88081814077
TXN 03a1cda61c79139f8e762ea00384bba759d0e4c2a7f1d3243db528e9abea64ed
```
