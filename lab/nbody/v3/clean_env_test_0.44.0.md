# クリーン環境試験 (v0.44.0 リリース候補、2026-12-07)

公開前条件 (notes/license_distribution_decision_2026-12-07.md) の確認記録。
前段で構築した新規 venv (~/workspace/.mj-release-scratch/clean_venv、
中身は meijutsu-engine 0.44.0 と pip のみ、numpy / scipy 無し) を使用。

## 手順と結果

1. 最終 ZIP をインストール済みパッケージの data ディレクトリへ配置:
   `clean_venv/lib/python3.12/site-packages/meijutsu_engine/astronomy/ephemeris/data/planets_v3.zip`
   (wheel には data ディレクトリ自体が含まれないため、README の
   指示どおり利用者側で配置する形を再現した)
2. ハッシュ照合: 配置した ZIP の SHA-256 は
   `431de43713a5ac5fa9995c86b3848954dec45733e7148e0e54ed385ab75a5f92`、
   サイズ 25,969,806 バイトで、README・PROVENANCE 記載値と一致。
3. README の利用例を公開 API 経由で実行 (venv の python、作業
   ディレクトリは /tmp にしてリポジトリ側コードが混入しない条件):
   - 金星 (JD 2451545.0 = J2000.0): 黄経 241.5767073859373 度、
     黄緯 2.0661808546408476 度、距離 1.1376890768924823 AU、
     status = CalculationStatus.CALCULATED、
     model_id = `nbody-cheb/3.0` (照合一致)。
   - 追加確認: 月は CALCULATION_UNAVAILABLE、範囲外の時刻は
     OUT_OF_RANGE を状態付き結果で返した。冥王星も CALCULATED。

## 判定

**合格**。リリース候補のコミットからクリーン環境へインストールし、
最終 ZIP のハッシュとモデル ID を照合したうえで、README の例が
公開 API 経由で動くことを確認した。公開に進んでよい。
