# G03-DIFF GD-2b B-ii F476-1 確認記録 兼 丸め量補足訂正記録

- 作成日：2026-12-11
- 根拠：E.L.I.S. 裁定 EVP-476 の残件 F476-1（推移的依存ソースの同一性固定）への確認、および同裁定で指示された丸め量転記誤りの補足訂正
- 範囲：確認と記録のみ。prestart の再実行・授権 JSON の作成・正式時間積分はいずれも行っていない。既存のマニフェスト（`g03diff_gd2b_bii_manifest.json`）・prestart 実施記録・凍結ファイル・仕様書 v6・ソースはすべて変更していない。対応方法の確定は E.L.I.S. の判断を仰ぐ
- 確認方法：対象ソースの静的解析（import 文・呼び出し関係・AST によるモジュール top-level 構成の確認）、SHA-256 の実測、実行係の `FIXED_HASHES` および実行前マニフェストの `fixed_inputs` との突合

## 1. 前提の確認

- 実行係 `g03diff_gd2b_bii_run.py` の `FIXED_HASHES` は18点（実施仕様 v6、EVP-438 裁定記録、`g03diff_gd2b_core.py`、`g03diff_gd2b_taylor.py`、`g03diff_gd2b_r4.py`、`g03diff_gd2b_r5.py`、`g03diff_gd2b_gate.py`、`g03diff_gd2b_gate2.py`、`g03diff_gd2b_run.py`、`g03diff_bii_audit.py`、gate／gate2／監査の各結果・マニフェスト、ケース表、`g03diff_gd2b_ref.py`）。実行前マニフェストの `fixed_inputs` はこの18点の写しであり、対象4ファイルは含まれていない。
- prestart 実施記録の条件3（リーフ性確認）で列挙された依存12ファイルは、実行係を起点とする推移的 import 閉包（AST 解析による静的閉包で、関数内 import も含む）である。対象4ファイルはこの静的閉包に含まれるために一覧に載った。ただし、静的閉包に含まれることと、実行時に実際に import され実行されることは同義ではない。以下、ファイルごとに実態を分けて記す。

## 2. ファイルごとの確認結果

### 2.1 g03diff_gd2a_driver.py ― 実際に使用される（実行経路の中核）

| 項目 | 内容 |
|---|---|
| サイズ | 10,034 B |
| SHA-256 | `cd6056a288e996ca6ebda9099b1484248ea7fb92ae81b1b5ecc442069cf8a69a` |
| FIXED_HASHES | 含まれていない |

- GD-2a 段階で作られた汎用ブロック積分ドライバ（`BlockStepper` クラスと `native_error_norm` 関数）であり、出自は旧段階である。しかし B-ii の実行経路が現にこれへ依存している。
- import 経路はいずれもモジュール top-level で、import 元はすべて固定済みファイルである：`g03diff_gd2b_run.py` 29行（`from g03diff_gd2a_driver import BlockStepper, native_error_norm`）、`g03diff_gd2b_gate.py` 28行、`g03diff_gd2b_gate2.py` 209行、`g03diff_gd2b_r5.py` 72行（r5 はモジュール level で `drv.SAFETY` 等の定数も参照している。r5 の85–88行）。
- 実際の使用：実行係が呼ぶ `run.exec_two_arm` は `run.run_block` を経て `BlockStepper` を生成する（`g03diff_gd2b_run.py` 90行）。実行係が呼ぶ `gate.augmented_grid` 自身も `BlockStepper` を使用する（`g03diff_gd2b_gate.py` 137行）。すなわち正式積分の実行時にこのファイルのコードが実行される。
- モジュール構成はクラス1・関数1・定数代入4のみで、import 時に計算は走らないが、積分の中核クラスを提供する点で実体のある依存である。
- 結論：B-ii の「使用するコードファイル」に該当する。

### 2.2 g03diff_gd2b_r1.py ― B-ii 実行経路では import されない（静的閉包のみ）

| 項目 | 内容 |
|---|---|
| サイズ | 48,542 B |
| SHA-256 | `576dfe2a697ae194f673804d7ff4ac152868b85a3f209f51da0e45bc8d0dbcf3` |
| FIXED_HASHES | 含まれていない |

- GD-2b B-i 段階の R1 参照生成プログラム（`LADDERS`、`build_references_r1`、`ref_self_floor` 等）。
- 静的閉包に入った理由：`g03diff_gd2b_gate.py` の関数内 import（`stage_f1()` 内の687行、`stage_bii_audit()` 内の1003行）と、`g03diff_gd2b_gate2.py` の top-level import（214行）。
- 実態：実行係が gate から呼ぶのは `augmented_grid` と `reference_checks_pass` のみであり、`stage_f1` / `stage_bii_audit` は呼ばない。gate2 モジュールは実行係から import されず、その結果・マニフェストの JSON が読み取られるのみである。したがって B-ii の prestart および各段階の実行で r1 が import される経路は存在しない。
- 付記：監査プログラム `g03diff_bii_audit.py` は自身の入力表に r1 と gd2a_driver のパスを保持する（328–331行）が、これは EVP-428／429 で実施済みの監査プログラム自身の同一性管理であり、B-ii 実行係の経路とは別である。gate.py 自身の `prestart()`（327行〜）も r1 の結果・マニフェストを自プログラムの固定表に含めるが、これも B-i ゲートプログラム側の手続きで、実行係からは呼ばれない。

### 2.3 g03diff_gd2b_r2.py ― r5 経由で import はされるが、関数は呼ばれない

| 項目 | 内容 |
|---|---|
| サイズ | 24,147 B |
| SHA-256 | `e85965324d809355c55d33cc9c73e83c7c39d4900fab93b9b966187539e01c5c` |
| FIXED_HASHES | 含まれていない |

- GD-2b B-i 段階の R2 プログラム（多倍長フロー写像 `_phi` 等）。
- import 経路：`g03diff_gd2b_r5.py` 77行が top-level で import する。r5 は実行係のユニット群が直接 import するファイル（`CanonicalStepper`、`coef_canon_ld`、`coef_canon_mp`、`local_checks_native`、`investigate_rb_native`、`samples_full_strings` 等を使用）であるため、B-ii の実行時には r2 モジュールも実際に読み込まれる。
- ただし `r2mod` の使用箇所は `r5.decompose_all()` 内の `_phi` 呼び出し（830–832行）のみであり、`decompose_all` は `r5.build_references()`（1105行）からのみ呼ばれ、`build_references` は r5 自身の `stage_run()`（1300行）からのみ呼ばれる。実行係は r5 の `build_references` / `decompose_all` を呼ばない。よって B-ii 経路では r2 の関数は実行されず、読み込まれるのはモジュール top-level の定数代入と定義のみである（`__main__` ガード付きで、import 時に計算は実行されない）。
- 結論：実行時にロードされるコードではあるが、B-ii の数値計算には関与しない。

### 2.4 g03diff_gd2b_r3.py ― r2 と同型（ロードされるが関数は呼ばれない）

| 項目 | 内容 |
|---|---|
| サイズ | 50,494 B |
| SHA-256 | `f8d5022212358b0b435ac0ce753849c442ada3a977fe4c27f4d2c020770d259f` |
| FIXED_HASHES | 含まれていない |

- GD-2b B-i 段階の R3 プログラム（多倍長参照軌道 `reference_trajectory_mp`、`energy_record`、定数 `A_SEMI` / `S_U` 等）。
- import 経路：`g03diff_gd2b_r5.py` 78行が top-level で import する（r5 の import に伴い B-ii 実行時にも読み込まれる）。ほかに `g03diff_gd2b_r4.py` の `stage_run()` 内の関数内 import（1072行）があるが、`r4.stage_run` は B-ii 経路から呼ばれない（r4 モジュール自体は r5／gate2 からの top-level import で読み込まれるものの、その関数内 import は発動しない）。
- `r3mod` の使用箇所は `r5._norms_ru()`（797–798行、定数参照）、`r5.decompose_all()`（844行）、`r5.build_references()`（1074・1103行）であり、いずれも上記のとおり B-ii 経路からは到達しない。r4 側の使用（1095行〜）も `r4.stage_run` 内のみである。
- 結論：r2 と同じく、ロードはされるが B-ii の数値計算には関与しない。

## 3. 固定対象との関係と、対応方法の判定

- 仕様 v6 §1.6 の要求は、実行前マニフェストで「使用する全コードファイル」のハッシュを固定し、「各段階の開始時に実行環境と固定ファイルを再照合し、不一致なら積分開始前に停止する」ことである。
- 実行係の再照合機構（`verify_fixed_hashes`）が対象とするのは `FIXED_HASHES` の18点だけであり、実行前マニフェストの `fixed_inputs` もその写しである。実行係が補足マニフェスト（別ファイル）を読み込む経路は存在しない。したがって補足マニフェストは記録にはなっても段階開始時の再照合には接続されず、それ単独では §1.6 の要求を満たさない。
- ファイルごとの判定は次のとおりである。
  - **g03diff_gd2a_driver.py：補足マニフェストでは不十分であり、FIXED_HASHES への追加（実行係のコード変更）が必要と判断する。** 実際に実行される中核依存であり、段階開始時の再照合の対象に含めるべき実体がある。変更に伴い実行係自身のハッシュ（マニフェストの `sources_under_audit` に記録）と固定内容が変わるため、prestart マニフェストの再生成（prestart 再実施に相当する手続き）の要否は E.L.I.S. の判断を仰ぐ。
  - **g03diff_gd2b_r1.py：補足記録で足りると判断する。** B-ii 経路では import されず、本記録により「静的閉包に現れるが実行されない」ことを明記すれば、固定対象との関係は明確になる。なお gate.py は §1.6 の凍結ファイルであり、その関数内 import 自体を除去することはできない。将来 gate の `stage_f1` 等が再利用される場合は、その時点で固定が必要になることを注記する。
  - **g03diff_gd2b_r2.py / g03diff_gd2b_r3.py：中間的な位置づけであり、扱いの確定は E.L.I.S. の判断を仰ぐ。** 実行時にモジュールとして読み込まれる以上、「使用する全コードファイル」に含める解釈も成り立ち、§1.6 の文面に忠実なのは FIXED_HASHES へ追加する側である。一方で数値計算には関与せず、追加すれば gd2a_driver と同じく実行係の変更とマニフェスト再生成の問題が生じるため、補足マニフェストにハッシュを記録して「ロードされるが数値計算に関与しない」ことを明記する代替もある。当係の見解は、ロードされる以上は固定側に倒すのが安全だが、関与しない2ファイルを理由に prestart 全体をやり直すかどうかは比例の判断であり、彼女の裁定に従う。
- 4ファイルとも、現時点の実測ハッシュは本記録の第2節に固定した。いずれの対応方法が選ばれても、この実測値が照合の基準になる。

## 4. 丸め量の転記誤りの補足訂正

- 訂正対象：`G03_DIFF_GD2B_BII_PRESTART_RESULTS.md` の「prestart 実行結果の要約」表における「加速度の独立丸め照合」行の記述「無次元丸め量は最大でも 5.9e-30 級」。
- 正しい値：一次記録である実行前マニフェスト（`g03diff_gd2b_bii_manifest.json`）の `prestart.anchor.ap_rounding_dimless_by_g0` は、X：`2.8462631308699713e-31`、Y：`-1.8334137392479768e-29`、Z：`-5.86370525300512e-30`（いずれも無次元）であり、**最大絶対値は Y 成分の 1.83341374e-29** である。
- 誤りの内容：記載された 5.9e-30 は Z 成分の絶対値（5.86370525e-30）の概数であり、最大値ではない。実施記録の要約作成時に成分を取り違えた転記誤りである。
- 影響：丸め量は合否判定の対象外であり、prestart の PASS 判定（方法Aのビット完全一致）には影響しない。マニフェスト側の一次記録は正しく、本訂正は実施記録の要約文のみに関するものである。
- 本補足訂正は新規ファイルとしての記録であり、実施記録とマニフェストは指示どおり変更していない。

## 5. 本記録の位置づけ

- 本記録は F476-1 への確認結果と、丸め量の補足訂正を1ファイルに収めたものである。実行係のコード変更、補足マニフェストの発行、prestart の再実施は行っていない。これらの実施要否と方法の確定は、E.L.I.S. の次回裁定を仰ぐ。
