# クリーン環境試験 (v0.45.1 リリース候補、2026-12-07)

監査 #24 フォローアップの次回提出条件 (位置だけでなく誤差予算まで
確認すること) への対応記録。v0.45.0 と同手順で、新規 venv
(~/workspace/.mj-release-scratch/clean_venv_0451、中身は
meijutsu-engine 0.45.1 と pip のみ、numpy / scipy 無し) を使用。

本版の是正点は誤差予算の DE440 差成分の供給経路である。従来は
data/planets_vX.validation.json (ZIP・wheel のどちらにも含まれ
ない) から読んでいたため、配布条件では成分が欠落し予算が過少に
なっていた (監査 #24 フォローアップで E.L.I.S. が発見。v4 の月で
欠落時 0.780763 秒角 / 完備時 15.800808 秒角)。v0.45.1 では検証
サマリをデータセットの meta.json に埋め込み
(validation_max_abs_dlon_arcsec)、プロバイダは埋め込みを正と
して読む。本試験では ZIP のみを配置した条件で、位置と誤差予算
(total_arcsec と components) の両方を確認した。

## 手順と結果

0. リリース候補から wheel を構築:
   `meijutsu_engine-0.45.1-py3-none-any.whl` (598,771 バイト) を
   新規 venv へインストール成功。
1. 最終 ZIP をインストール済みパッケージの data ディレクトリへ
   配置 (wheel には data ディレクトリ自体が含まれないため、
   README の指示どおり利用者側で配置する形を再現した)。
2. ハッシュ照合: 配置した planets_v4.zip の SHA-256 は
   `940217a4615af55dcd4a0802fd4a3ccaed8fc1e5adeab145f4ff1f8b170541cc`、
   サイズ 35,009,018 バイトで、README・PROVENANCE 記載値 (本版の
   再生成値) と一致。再生成にあたって係数ペイロード (.npy
   22 件) が従来 ZIP とバイト単位で同一であることは
   embed_validation_v0451.json で確認済み。
3. README の利用例を公開 API 経由で実行 (venv の python、作業
   ディレクトリは /tmp):
   - 金星 (JD 2451545.0 = J2000.0): 黄経 241.5767073859373 度、
     黄緯 2.0661808546408458 度、距離 1.1376890768924817 AU、
     status = CALCULATED、model_id = `nbody-cheb/4.0`。
     **誤差予算: total = 0.05521424089480745 秒角**、
     components = {chebyshev_interpolation: 0.006311248928492135,
     model_vs_de440_600y_max: 0.04890299196631531}、
     kind = empirical_upper_estimate。v0.45.0 (JSON あり) の
     実測と一致。
   - 月 (JD 2451545.0): 黄経 223.31893152434225 度、
     黄緯 5.170863219336338 度、距離 0.0026902032009316346 AU、
     status = CALCULATED、model_id = `nbody-cheb/4.0`。
     **誤差予算: total = 15.80080763305558 秒角**、
     components = {chebyshev_interpolation: 0.7807625649742364,
     model_vs_de440_600y_max: 15.020045068081345}。
     彼女の実測した完備時の値 15.800808 秒角と一致し、欠落時の
     0.780763 秒角 (補間成分のみ) にはならないことを確認した。
   - 追加確認: 冥王星も CALCULATED (誤差予算 total =
     0.24149740210098744 秒角)、範囲外の時刻 (JD 2300000.0) は
     OUT_OF_RANGE を状態付き結果で返した。
4. v3 データセット (nbody-cheb/3.0) も同じ条件で確認した。
   planets_v3.zip のみを置いたディレクトリ (/tmp/mj_v3_only、
   validation JSON は存在しない) を data_path に指定:
   - SHA-256 は
     `a8658a3e17824b51f7a264df731fab43e00feb0686a2be6f3875638f007346d5`、
     サイズ 25,969,952 バイト (再生成値と一致。係数ペイロード
     .npy 20 件の同一性も確認済み)。
   - 金星: 黄経 241.5767073859373 度、status = CALCULATED。
     **誤差予算: total = 0.07005893217752089 秒角**、
     components = {chebyshev_interpolation: 0.006311248770320505,
     model_vs_de440_600y_max: 0.06374768340720038}。
     v3 自身の検証値が使われている (旧実装は v4 の外部 JSON を
     誤って読み、金星で 0.048903 秒角を返していた)。
   - 火星: 黄経 327.9748826172488 度、status = CALCULATED。
     **誤差予算: total = 0.07034351631555909 秒角**、
     components = {chebyshev_interpolation: 0.0036674378203388003,
     model_vs_de440_600y_max: 0.06667607849522028}。

## 判定

**合格**。ZIP 単体の配布条件で、位置 (金星・月とも CALCULATED、
値は v0.45.0 と同一) に加えて、誤差予算が DE440 差成分を含む
完全な形で返ることを v3 / v4 の両データセットで確認した。
公開に進んでよい。
