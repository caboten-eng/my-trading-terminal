# 業種出遅れ株 v1：名簿と日次検証の接続

2026-12-14 JST。公開日と受付日の翌営業日以降にのみ時点名簿を候補判定に使用し、価格未取得の証券IDは名簿の母数に残す。公式営業日の列と、独立して識別子・株式分割等を監査した日足を外部入力とする。名簿なし、指数足不足、有効銘柄不足を区別し、開発と保留期間をまたぐ保有窓は除外する。

人工データで追加4件、既存分込み34件合格。実際の成績、日付ブロックごとの不確実性は未算出。次はSOXXを用いて取得できた価格と比較可能日数を確認する。仮想口座・本番変更なし。

再現: `cd demo-lab && python -m unittest test_lab test_jp_shortlist test_industry_inputs test_industry_identity test_industry_laggard test_industry_replay`。
