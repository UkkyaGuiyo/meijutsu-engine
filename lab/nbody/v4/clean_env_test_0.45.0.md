# クリーン環境試験 (v0.45.0 リリース候補、2026-12-07)

公開前条件 (notes/license_distribution_decision_2026-12-07.md) の確認記録。
v0.44.0 と同手順で、新規 venv (~/workspace/.mj-release-scratch/clean_venv_045、
中身は meijutsu-engine 0.45.0 と pip のみ、numpy / scipy 無し) を使用。

## 手順と結果

0. リリース候補から wheel を構築:
   `meijutsu_engine-0.45.0-py3-none-any.whl` (598,344 バイト) を
   新規 venv へインストール成功。
1. 最終 ZIP をインストール済みパッケージの data ディレクトリへ配置:
   `clean_venv_045/lib/python3.12/site-packages/meijutsu_engine/astronomy/ephemeris/data/planets_v4.zip`
   (wheel には data ディレクトリ自体が含まれないため、README の
   指示どおり利用者側で配置する形を再現した)
2. ハッシュ照合: 配置した ZIP の SHA-256 は
   `a7bc8fd11fdc8b5cd85fcc92cc983e15481fec0394718b180a775dd732403bb4`、
   サイズ 35,008,874 バイトで、README・PROVENANCE 記載値と一致。
3. README の利用例を公開 API 経由で実行 (venv の python、作業
   ディレクトリは /tmp にしてリポジトリ側コードが混入しない条件):
   - 金星 (JD 2451545.0 = J2000.0): 黄経 241.5767073859373 度、
     黄緯 2.0661808546408476 度、距離 1.1376890768924823 AU、
     status = CalculationStatus.CALCULATED、
     model_id = `nbody-cheb/4.0` (照合一致)。
   - 月 (JD 2451545.0 = J2000.0): 黄経 223.31893152434225 度、
     黄緯 5.170863219336338 度、距離 0.0026902032009316346 AU、
     status = CalculationStatus.CALCULATED、
     model_id = `nbody-cheb/4.0` (照合一致)。
     v0.44.0 では CALCULATION_UNAVAILABLE だった月が、本版から
     CALCULATED で返ることを確認した。
   - 追加確認: 冥王星も CALCULATED、範囲外の時刻 (1500-01-01) は
     OUT_OF_RANGE を状態付き結果で返した。

## 判定

**合格**。リリース候補からクリーン環境へインストールし、
最終 ZIP のハッシュとモデル ID を照合したうえで、README の例が
公開 API 経由で動くこと (金星・月とも CALCULATED) を確認した。
公開に進んでよい。
