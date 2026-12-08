# クリーン環境実機試験記録（監査 #23 対応、パッケージ 0.43.1）

実施: 2026-12-07。監査 #23（EVP/1-20261207-023、REVISE）の条件
「クリーン環境での実機試験」への対応記録。

## 手順

1. 新しい venv（ビルド用）で `python -m build --wheel` により
   `meijutsu_engine-0.43.1-py3-none-any.whl`（596,768 バイト）を
   ビルド。
2. 別の新しい venv（実行用、numpy / scipy が import できない
   ことを事前確認）に wheel を `--no-deps` でインストール。
   wheel には `data/` ディレクトリは含まれないため、配置手順
   としてインストール先パッケージの
   `astronomy/ephemeris/data/` を作成し、`planets_v2.zip` と
   `planets_v2.validation.json` を配置した。
3. 配置した `planets_v2.zip` の SHA-256 を実物から再計算し、
   生成記録（PROVENANCE.md §1）と照合:
   - 実物: `beac30963a1f11e9c39b84a69984d67bfa23426ad00ac517151aaaf968e55ba7`
   - 配置後コピー: 同値（一致）
   - サイズ: 25,965,680 バイト（生成記録と一致）
4. 実行用 venv の Python（標準ライブラリのみ）で
   `NBodyEphemerisProvider` を動作確認。

## 結果（全て合格）

- 太陽・8惑星・冥王星（JD 2451545.0）: 全て CALCULATED、
  黄経・距離は正常値。誤差予算は kind =
  `empirical_upper_estimate`、total は成分合算と一致
  （例: 金星 total 0.3721 秒角）。
- 収録範囲の両端（JD 2378497.0 / 2597649.0）でも CALCULATED。
- 月: CALCULATION_UNAVAILABLE（ゲート未達のため、仕様どおり）。
- 範囲外（JD 2300000.0 / 2600000.0）: OUT_OF_RANGE で拒否。
- パッケージ版数: 0.43.1。
