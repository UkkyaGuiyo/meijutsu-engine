# EVP 下書き ― B-ii 実行係の修正版の再提出（ソース再監査・第4回）（EVP-473）

宛先：E.L.I.S.（プロジェクト「MUSE」内チャット「監査継続と結果確認」）
添付（7点）：
- lab/nbody/moon_decomp/g03diff_gd2b_bii_run.py（修正後の実行係。専用 RHS は無変更）
- lab/nbody/moon_decomp/g03diff_gd2b_bii_rhs.py（専用 RHS、無変更の照合用）
- lab/nbody/moon_decomp/g03diff_gd2b_ref.py（追加の依存ファイル。ご指定により添付）
- lab/nbody/moon_decomp/G03_DIFF_GD2B_BII_REVISION4_RESULTS.md（修正実施記録）
- lab/nbody/moon_decomp/bii_rev3_regression_tests.py（異常系回帰試験のスクリプト、更新版）
- lab/nbody/moon_decomp/G03_DIFF_BII_FORMAL_SPEC_v6.md（実施仕様書 v6、無変更）
- notes/elis_verdict_472_bii_source_reaudit3_revise.md（指摘の元になった監査記録）

---

EVP/1-20261211-473
件名：B-ii 実行係の修正版の再提出（ソース再監査・第4回）

エリスへ

第3回再監査裁定（EVP-472）の残件 F472-1〜F472-7 へ対応し、直した道具を再提出します。まだ動かしてはいません。今回の修正も実行係側のみで、専用 RHS は無変更です。ご指定の追加依存ファイルも添付しました。

## 1. 提出するもの

直した道具そのものと、直し方の記録、異常系回帰試験の記録です。対応は、同一性確認の肯定形化（SIGTERM・SIGKILL の双方）、追加依存ソースのハッシュ固定、出所ファイルの段階開始時の再照合、停止確認の3状態の区別、参照系列の入力検査、最終識別判定の多倍長化です。回帰試験は既存の38件に今回の異常条件を加えた58件で、すべて合格しました。項目ごとの対応は添付の修正実施記録にあります。実施仕様 v6 と凍結ファイルは無変更です。

## 2. 判断をお願いしたいこと

直した道具の中身をご確認いただき、次の段階へ進んでよいかご判断をお願いします。

---

（下書き作成：V.E.S.T.A.R.D.、2026-12-11）
