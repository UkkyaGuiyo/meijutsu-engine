# クリーン環境スポット確認 (v0.45.2 リリース候補、2026-12-07)

監査 #24 是正再監査の条件 (v3 データセット互換性) への対応確認。
v0.45.1 と同手順で、新規 venv
(~/workspace/.mj-release-scratch/clean_venv_0452、中身は
meijutsu-engine 0.45.2 と pip のみ、numpy / scipy 無し) を使用。

本版の是正点は provider のデータセット互換性である。是正再監査で
彼女が独立実行により確認した2件: (1) model_id が MODEL_ID
(nbody-cheb/4.0) 固定で、v3 データセット使用時にも結果へ
nbody-cheb/4.0 と誤表示されていた。(2) データセットに未収録の
天体を確認せず係数を参照するため、v3 で月を問い合わせると
CALCULATION_UNAVAILABLE ではなく KeyError: 'moon' になっていた
(v0.44.0 の provider にあった明示処理が v4 化の際に落ちていた)。
v0.45.2 では彼女の推奨する方式Bを採用した: model_id は読み込んだ
データセットの meta.json から取得し、未収録天体は
CALCULATION_UNAVAILABLE を状態付き結果で返す。データセット ZIP
は係数・meta とも v0.45.1 から不変。

本確認では、インストール済みパッケージの data ディレクトリへ
planets_v3.zip のみを配置した配布条件でスポット確認を行った。

## 手順と結果

0. リリース候補から wheel を構築:
   `meijutsu_engine-0.45.2-py3-none-any.whl` (599,439 バイト) を
   新規 venv へインストール成功。`meijutsu_engine.__version__`
   は 0.45.2 を返した。
1. wheel には data ディレクトリ自体が含まれないため、README の
   指示どおり利用者側で配置する形を再現し、planets_v3.zip のみ
   を配置した (data ディレクトリの中身は planets_v3.zip のみ)。
2. ハッシュ照合: 配置した planets_v3.zip の SHA-256 は
   `a8658a3e17824b51f7a264df731fab43e00feb0686a2be6f3875638f007346d5`、
   サイズ 25,969,952 バイトで、README・PROVENANCE 記載値
   (v0.45.1 の再生成値) と一致。データセットは本版でも不変。
3. 公開 API 経由で実行 (venv の python、作業ディレクトリは
   /tmp、data_path に配置した planets_v3.zip を指定):
   - 金星 (JD 2451545.0 = J2000.0): 黄経 241.5767073859373 度、
     status = CALCULATED、**model_id = `nbody-cheb/3.0`**
     (是正前は nbody-cheb/4.0 と誤表示されていた)。
     誤差予算: total = 0.07005893217752089 秒角、
     components = {chebyshev_interpolation: 0.006311248770320505,
     model_vs_de440_600y_max: 0.06374768340720038}。
     v3 自身の検証値が使われており、値は v0.45.1 の記録と一致。
   - 火星 (JD 2451545.0): 黄経 327.9748826172488 度、
     status = CALCULATED、model_id = `nbody-cheb/3.0`。
     誤差予算: total = 0.07034351631555909 秒角。
   - 月 (JD 2451545.0): **status = CALCULATION_UNAVAILABLE**、
     model_id = `nbody-cheb/3.0`。例外 (KeyError) は発生せず、
     理由「データセット nbody-cheb/3.0 には未収録の天体です
     (body=moon)」を注記として返した。
   - 追加確認: 範囲外の時刻 (JD 2300000.0) の金星は従来どおり
     OUT_OF_RANGE を状態付き結果で返した。

## 判定

**合格**。v3 データセットのみを配置した配布条件で、金星・火星が
CALCULATED かつ model_id = nbody-cheb/3.0 で返り、未収録の月が
例外ではなく CALCULATION_UNAVAILABLE で返ることを確認した。
全テスト (1,397 件、うち新規の回帰テスト 4 件を含む) も合格済み。
公開に進んでよい。
