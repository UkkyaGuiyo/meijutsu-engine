# 年月日紋譜 限定訂正 実施記録 ― EVP-458 R458-1〜R458-3 対応

- 実施日：2026-12-11
- 根拠：EVP/1-20261211-458（E.L.I.S. の自称 458-R）§6〜§8・§11。不成立時の方式Aは所有者が承認して確定済み。
- 実施内容：既存ファイルは一切変更せず、新規ファイル「限定訂正記録兼追加設計補遺」を作成し、仕様書 v1・改訂補遺・設計書 v2 に対する訂正を、差し替え文と追加規定の形で記録した。

## 成果物

| 成果物 | ファイル | サイズ | SHA-256 |
|---|---|---|---|
| 限定訂正記録兼追加設計補遺 | `notes/nenmon_errata_addendum_2026-12-11.md` | （マニフェストに記録） | （マニフェストに記録） |
| 提出物マニフェスト | `notes/nenmon_errata_submission_manifest.json` | 自己参照を避けるため対象外 | — |
| 本実施記録 | `notes/nenmon_errata_results_2026-12-11.md` | （マニフェストに記録） | （マニフェストに記録） |

サイズと SHA-256 の確定値は `notes/nenmon_errata_submission_manifest.json` に収録し、自己照合 ALL PASS を確認した。

## 実測で確認した事項

1. **emphasis_cap の所在（M05）**：`site/index.html` 全文で `emphasis_cap` の出現は1箇所のみ（321行目、埋め込みデータ定義 `var CONTENT` の assembly.reinforcement.fields 内、「count==3 -> reinforced=true, emphasis_cap=2」）。実行コード内の出現は0箇所。`reading/content_data.json` でも出現は同じ1箇所のみ。
2. **件数3の文章分岐（M05）**：`site/index.html` 644行目に `else if (counts[concernCode].count >= 3)` の分岐と専用文「この属性は、三つの主軸すべてに現れる最も強い力です。…」が存在する。同文は基準成果物 G2 の `expected/G2.reading.txt`（55行目）と `G2.result.json` にも実在する。したがって仕様書 v1 M05 の「文面が件数で変化しない」という説明は成立しない。
3. **単一要素内の競合（M06）**：正本 `reading/content_data.json` の element_texts.life_path を実測した。
- ライフパス2の属性：**COOP・OBSERVE・REFLECT・SOCIAL**（4件）
- ライフパス11の属性：**EXPLORE・EXPRESS・REFLECT・SOCIAL**（4件）
- REFLECT は意識方向（axis_code: awareness）の極A、SOCIAL は同軸の極B（attributes の定義で確認）。両要素とも、単独で意識方向の両極を含む。仕様書 v1 M06 の「各要素の属性リストに同一軸の両極が同時に入ることはない」という記述は実データと一致しない。
4. **裁定文との相違（M06）**：EVP-458 §6.2 の列挙は「ライフパス2：COOP、OBSERVE」「ライフパス11：EXPLORE、EXPRESS」と、両極以外の2件のみを挙げ、両極を括弧内に示していた。実物では両極の属性コード自体も属性リストに含まれ、各要素の属性は4件である。**相違として記録し、実測した属性一覧を正本の記録とした。** 裁定の実質（単一要素内に両極が存在する）については実測と一致する。
5. **attribute_concerns の構造（M11）**：`reading/content_data.json` の age_stages.attribute_concerns は、16属性コードをキーとし、各値が direction・concern_text・remedy_text の3項目を持つ表である。年齢区分の次元は無い。実コードの参照は `site/index.html` 564行目の `AGE_STAGES.attribute_concerns[concernCode]` で、属性コードのみで引かれる。仕様書 v1 M11.3 の「年齢区分別の attribute_concerns」という記述は実物と一致しない。
6. **競合分岐文の軸名（M11）**：`site/index.html` 543〜548行目で concernIsConflict は「いずれかの競合軸で両極とも出現件数2以上」の場合に立ち、選定属性が当事者かには依存しない。一方、643行目の分岐文で名指しされる軸は `concernAttr.axis`、すなわち選定された課題属性の所属軸名であり、両極が強化された軸ではない。現行挙動として記録し、Phase 1 では修正しないことを明記した。
7. **不成立契約の前提（R458-2）**：改訂補遺 §3.1 の項目定義では completion_status は enum（"completed"／"not_established"）、basis_certainty は enum（"exact"／"conditional"）で「必須（欠落時拒否）」とされていた。方式Aの確定に伴い、不成立時は basis_certainty に `null` を明示値として保持することを、欠落による拒否の例外として正誤表 §4.3 に明記した。一般規則の所在は設計書 v2 §4.3（contributing_systems が2件以上の場合にのみ「複数命術の統合」と呼ぶ）であり、基本式への不適用と拡張式への適用を優先関係として明記した。
8. **適用範囲（R458-3）**：設計書 v2 §7.3 の原文（「結果の主役は常に統合された人物像（紋譜）であり、命術別の結果はその裏付けである」）と §11 の5層構成を確認し、適用範囲を紋譜命術の鑑定結果に限定する規定を正誤表 §5 に一段落で追加した。
9. **旧基準マニフェストの本文書式（軽微な訂正）**：`notes/phase0-baseline/manifest.json` の `reading_txt_rendering_rule` の実物は「各章は見出し行「{title}」の後に段落を空行区切りで並べる。章と章の間も空行で区切る。ファイル末尾は改行1つ。」である。当方の訂正記録（訂正事項2）の引用「{title}」は不正確であり、その旨を正誤表 §6 に記録した。なお、当方の裁定記録（`notes/elis_verdict_458_revision_review.md`）の要点要約4もこの点の転記が実物および彼女の返答全文 §8 と異なっていたため、本記録に併せて明記する（裁定記録の原本は書き換えていない）。

## 未確認のまま残した事項

- 強調上限（emphasis_cap=2）が意味的に（文章の強さの上限として）達成されているかどうかは未確認のままとした（U2-07 として追跡継続。正誤表 §1.3 に明記）。
- EVP-458 §6.3 が挙げた入力候補（生年月日 1901-07-20 等）による軸名の不一致の実例は、彼女の Python 独立計算による確認候補であり、当方では JavaScript の再実行による再確認は行っていない。正誤表では挙動の記述（コード実読に基づく）に留め、特定入力での発現は未確認として扱う。

## 既存ファイルの無変更確認

作業前後で次のファイルの SHA-256 を照合し、全件一致（無変更）を確認した。確定値は提出物マニフェストの `unchanged_existing_files` に収録する。

- `notes/nenmon_monpu_basic_spec_v1.md`（仕様書 v1）
- `notes/nenmon_formal_design_v2_addendum_v2.md`（改訂補遺）
- `notes/nenmon_formal_design_v2.md`（設計書 v2）
- `notes/nenmon_phase0_corrections_note_2026-12-11.md`（訂正記録）
- `reading/content_data.json`
- `site/index.html`
- `notes/phase0-baseline/manifest.json`（基準マニフェスト）

計算規則・属性データ・文章生成処理・基準成果物への変更は行っていない。Phase 1 の実装着手・公開作業は行っていない。

---

（作成：V.E.S.T.A.R.D.、2026-12-11）
