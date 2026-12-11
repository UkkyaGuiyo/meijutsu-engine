# 年月日紋譜 Phase 1 検証環境

このディレクトリは、年月日紋譜サイトの Phase 1（検証環境での実装）の作業領域である。
本番公開は行わない。公開は所有者の別途承認を要する。

## 正本

- 実装計画書：`../notes/nenmon_phase1_implementation_plan.md`
- 正式設計（優先順位順）：裁定 EVP-459 ＞ 正誤表 `../notes/nenmon_errata_addendum_2026-12-11.md` ＞ 改訂補遺 v2 `../notes/nenmon_formal_design_v2_addendum_v2.md` ＞ 設計補遺（初版）`../notes/nenmon_formal_design_v2_addendum.md` ＞ 正式設計書 v2 `../notes/nenmon_formal_design_v2.md`
- 専門仕様：基本式独立仕様書 v1 `../notes/nenmon_monpu_basic_spec_v1.md`、第20命術登録定義案 v1 `../notes/nenmon_monpu_registration_v1.md`
- 凍結正本（読み取り参照のみ、変更禁止）：`../site/index.html`、`../reading/content_data.json`、`../notes/phase0-baseline/` 一式

## 構成

| パス | 内容 |
|---|---|
| `data/registry.json` | 命術登録簿（P1-03） |
| `data/content/` | コンテンツ資源の移行先（P1-08） |
| `data/resources/` | 言語資源の配置先（P1-08） |
| `src/contracts/` | 6データ契約の型定義と検証（P1-02） |
| `src/calc/` | 計算層（P1-04） |
| `src/monpu/` | 紋譜命術の基本式（P1-05・P1-06） |
| `src/permission/` | 許可の解決と監査（P1-07） |
| `src/narrative/` | 言語資源・計画・文章生成（P1-08〜P1-10） |
| `src/report/` | 報告の組み立て（P1-08 以降） |
| `src/ui/` | 画面と表示（P1-11） |
| `build/` | ビルド過程（P1-11） |
| `dist/` | ビルド成果物（P1-11） |
| `tests/` | 試験ハーネスと動作確認 |
| `records/` | 実施記録・付番記録・ハッシュ固定記録 |

空のディレクトリには `.gitkeep` が置かれている。後続パッケージの成果物が入るまでは placeholder である。

## 動作確認

外部依存は無く、Node.js のみで動作する。

```sh
cd phase1
npm run test:harness   # 凍結正本の照合＋第1段階の動作確認
npm run test:smoke     # 動作確認のみ
npm run check:frozen   # 凍結正本の照合のみ
```

- `tests/frozen_check.mjs`：凍結対象25ファイル（基準マニフェストの target_files・artifacts の24ファイルと、マニフェスト自体）を、基準マニフェストの記載値と `records/frozen_hashes.json` の固定記録の双方と照合する。
- `tests/smoke.mjs`：登録簿の読み込み・紋譜命術エントリの取得と、6データ契約の正常系・異常系の検証。
- `tests/harness.mjs`：上記の集約実行。回帰試験（基準7ケース）と日英一致試験は P1-12 で本ハーネスへ組み込む。

## 凍結正本の保全

- 凍結対象は読み取り専用で参照し、書き込みは行わない。
- ハッシュの固定記録は `records/frozen_hashes.json`。照合に失敗した場合は作業を止め、原因を確認すること。
