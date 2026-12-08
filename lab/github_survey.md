# GitHub 資産調査 ― N体数値積分による自前暦路線で使えるオープンソース

状態: 調査完了（読み取り調査のみ。クローン・コード実行はしていない）
調査日時: 2026-12-06 23:20〜23:35 JST
確認手段: GitHub コネクタ（`search_repositories` で候補抽出、`get_file_contents` で各リポジトリの
LICENSE ファイル実物・README・ドキュメント・ディレクトリ構成を確認）。
本報告書に載せたリポジトリはすべて実在とライセンスを実物で確認したものだけである。
「リポジトリ更新日」は GitHub メタデータの `updated_at`（UTC）を JST 表記にせずそのまま転記した。

## 判定区分（製品方針に基づく）

- **製品同梱可**: 商用利用・再配布が可能なライセンス（MIT/BSD/Apache/MPL 等）で、製品へ組み込める
- **検証専用のみ**: ライセンス（GPL 系）または精度・出自の理由で製品には入れられないが、
  検証オラクル・参照実装・粗い独立照合には使える
- **不適／保留**: ライセンス未確認、または係数の出自が未解決問題 U-1（IMCCE 係数の商用利用権）に触れる

前提の再確認: VSOP87・ELP・TOP2013 の係数を内部データとして持つ実装は、
コードのライセンスが許容的でも係数の出自の問題が残るため、製品には使わない（E.L.I.S. #19 の U-1）。

---

## 1. 高精度 N 体積分器

### REBOUND ― hannorein/rebound
- URL: https://github.com/hannorein/rebound （更新 2026-12-06、stars 1168）
- ライセンス: **GPL-3.0**（LICENSE 実物確認）
- 内容: C99 + Python（`pip install rebound`）。積分器 IAS15（高精度・適応刻み）、
  WHFast、MERCURIUS 等を内蔵。任意の ODE との連成（潮汐・スピン）も可能
- 判定: **検証専用のみ** ― IAS15 は我々の積分器の照合相手・精度ベンチマークとして最適だが、
  GPL のため製品同梱は不可

### REBOUNDx ― dtamayo/reboundx
- URL: https://github.com/dtamayo/reboundx （更新 2026-11-30、stars 128）
- ライセンス: **GPL-3.0**（LICENSE 実物確認）
- 内容: REBOUND へ物理効果を追加するライブラリ。`doc/effects.rst` と `src/` で実在を確認した効果:
  潮汐（tides_constant_time_lag / tides_dynamical / tides_spin）、
  重力高調波 gravitational_harmonics（J2/J4、J2 の使用例あり）、
  相対論補正（gr / gr_full / gr_potential）、Lense-Thirring 等
- 判定: **検証専用のみ** ― 月の改良で必要になる物理（潮汐散逸・地球 J2）の
  実装の手本として最重要級。GPL のため製品には入れない

### ASSIST ― matthewholman/assist
- URL: https://github.com/matthewholman/assist （更新 2026-11-25、stars 47）
- ライセンス: **GPL-3.0**（LICENSE 実物確認）
- 内容: REBOUND/IAS15 の拡張。DE440 を読み、太陽・月・惑星＋16 個の重い小惑星の場で
  暦品質の積分を行う。定数として **地球の J2・J3・J4（J2E/J3E/J4E）と太陽 J2** を持ち、
  力モデルで一貫して使う設計（README 実物確認）
- 判定: **検証専用のみ** ― 「DE440 初期条件＋物理モデルで暦を作る」という我々と同型の構成で、
  しかも我々に欠けている地球高次重力項まで含む。製品化設計の参照実装として最も価値が高い

### heyoka.py ― bluescarni/heyoka.py
- URL: https://github.com/bluescarni/heyoka.py （更新 2026-11-27、stars 95）
- ライセンス: **MPL-2.0**（LICENSE 実物確認）
- 内容: Taylor 法による ODE 積分（LLVM JIT）。Python バインディング。高精度積分の別系統
- 判定: **製品同梱可** ― MPL-2.0 はファイル単位のコピーレフトで商用利用・同梱が可能
  （改変した当該ファイルの公開義務に注意）。DOP853 の代替・併用候補としてベンチマーク価値がある

### Tudat / tudatpy ― tudat-team/tudatpy
- URL: https://github.com/tudat-team/tudatpy （更新 2026-11-20、stars 106）
- ライセンス: **BSD 系**（LICENSE 実物確認。TU Delft の 3 条項 BSD 形式）
- 内容: 宇宙力学の総合基盤（Python）。重力場モデル・潮汐モデル・環境モデルを内蔵する重量級基盤
- 判定: **製品同梱可** ― ただし重量級で、全面採用ではなくモデル実装の参照＋部分利用が現実的

---

## 2. 月の運動改良の資産（重力場・潮汐・係数データ）

### GMAT の重力係数データ ― nasa/GMAT
- URL: https://github.com/nasa/GMAT （更新 2026-12-05、stars 162）
- ライセンス: **Apache-2.0**（`License.txt` 実物確認）
- 内容: NASA のミッション解析ツール本体（C++）よりも、**同梱データが本命**。
  `application/data/gravity/` に実在を確認:
  - `luna/grgm900c.cof` ― **GRAIL GRGM900C 月重力場係数**、および `luna/grgm900c.tide`（潮汐関連ファイル）
  - `luna/LP165P.cof` ― Lunar Prospector 系の月重力場モデル
  - `earth/EGM96.cof`、`earth/JGM2.cof`、`earth/JGM3.cof` 等 ― 地球重力場係数
- 判定: **製品同梱可（データ資産として）** ― Apache-2.0 明記のリポジトリ内の NASA 公開モデル。
  月の重力場係数の第一候補。係数の原典表記（NASA GSFC / GRAIL ミッション）を製品側に保持すること

### tudat-resources ― tudat-team/tudat-resources
- URL: https://github.com/tudat-team/tudat-resources （更新 2026-01-27、stars 4）
- ライセンス: **リポジトリ内に LICENSE ファイルなし（未確認）**
- 内容: `resource/gravity_models/Moon/` に `glgm3150.txt`（GLGM-3 の月重力場係数）、
  `lpe200.txt`。`Earth/` に `egm96.txt`、`ggm02c.txt`、`ggm02s.txt`、`GOCO05c.txt`
- 判定: **保留** ― データ自体は公開モデル由来だが、リポジトリのライセンス明記がない。
  採用するなら各モデルの原典の公開条件を確認してから。第一候補は GMAT 側（Apache 明記）

### SHTOOLS ― SHTOOLS/SHTOOLS
- URL: https://github.com/SHTOOLS/SHTOOLS （更新 2026-11-19、stars 430）
- ライセンス: **BSD-3-Clause**（`LICENSE.txt` 実物確認）
- 内容: 球面調和解析の標準ツールキット（Fortran + Python の pyshtools）。
  重力場係数ファイルの評価・合成・変換に使える
- 判定: **製品同梱可** ― GMAT 等から得た係数を自前積分器へ食わせる際の評価コード候補。
  係数データ自体は含まないので、上記データ資産と組み合わせる

### Orekit ― CS-SI/Orekit
- URL: https://github.com/CS-SI/Orekit （更新 2026-12-05、stars 320。本体は GitLab が正本で GitHub はミラー）
- ライセンス: **Apache-2.0**（`LICENSE.txt` 実物確認）
- 内容: Java の宇宙力学ライブラリ。重力場（ICGEM 形式の係数ファイル読み込み）、
  固体潮汐を含む力モデルの実装が厚い。Python 利用は JPype 経由のラッパー生態系がある
- 判定: **製品同梱可（Java スタック採用時のみ）／現行 Python 構成では検証・参照用** ―
  潮汐・重力場の力モデル実装の参照として有用

### GeographicLib ― geographiclib/geographiclib
- URL: https://github.com/geographiclib/geographiclib （更新 2026-12-04、stars 496）
- ライセンス: **MIT**（`LICENSE.txt` 実物確認）
- 内容: EGM84/96/2008 の重力モデル評価（GravityModel）。係数データは NGA 公開の EGM を別途取得する形
- 判定: **製品同梱可** ― 地球の低次係数（J2〜J4 等）の取得・評価の補助として

### pyTMD ― pyTMD/pyTMD
- URL: https://github.com/pyTMD/pyTMD （更新 2026-12-04、stars 215）
- ライセンス: **MIT**（LICENSE 実物確認）
- 内容: 潮汐予測（海洋潮汐・荷重潮汐）。モデルデータ（GOT/FES 等）は別途で各々の条件に従う
- 判定: **製品同梱可だが用途限定的** ― これは「潮汐の高さ」の予測であり、
  月軌道の潮汐散逸モデルそのものではない。潮汐パラメータの参照程度に留める

### PySolid ― insarlab/PySolid
- URL: https://github.com/insarlab/PySolid （更新 2026-11-10、stars 92）
- ライセンス: **GPL-3.0**（LICENSE 実物確認）
- 内容: 固体地球潮汐の計算ラッパー（地殻変動量）
- 判定: **検証専用のみ** ― 軌道力学の潮汐とは対象が異なる。参照程度

---

## 3. Chebyshev 暦の生成・読み込み

### SpiceyPy ― AndrewAnnex/SpiceyPy
- URL: https://github.com/AndrewAnnex/SpiceyPy （更新 2026-12-05、stars 497）
- ライセンス: **MIT**（LICENSE 実物確認）
- 内容: NAIF CSPICE の Python ラッパー。SPK カーネルの読み込みに加え、
  CSPICE のカーネル書き出し関数（Type 2/3 の Chebyshev セグメント生成を含む）を呼べる
- 判定: **製品同梱可** ― 自前積分 → Chebyshev 係数化 → SPK 形式で配布する
  製品パイプラインの生成側の第一候補。CSPICE 本体は NAIF の配布条件（無償利用可・出典表示）が
  別途ある点に注意

### jplephem ― brandon-rhodes/python-jplephem
- URL: https://github.com/brandon-rhodes/python-jplephem （更新 2026-08-04、stars 126）
- ライセンス: **MIT**（`LICENSE.txt` 実物確認）
- 内容: SPK カーネル（Chebyshev セグメント含む）の純 Python 読み込み。
  現行プロトタイプでも DE440 の読み出しに使用済み
- 判定: **製品同梱可** ― 生成した自前カーネルの読み込み・検証側として実績あり

### ANISE ― nyx-space/anise
- URL: https://github.com/nyx-space/anise （更新 2026-12-04、stars 299）
- ライセンス: **MPL-2.0**（LICENSE 実物確認）
- 内容: SPICE の現代的な代替（Rust + Python バインディング anise-py）。
  SPK/BPC をそのまま読み込み可能で、月ミッションでの使用実績を謳う
- 判定: **製品同梱可** ― 自前カーネルの独立読み込み検証（jplephem と別系統の実装で突き合わせる）や、
  将来の配布形式の選択肢として有望

### CALCEPH ―（本体は GitHub 外）
- GitHub 上にあるのはラッパーのみ（例: JuliaAstro/CALCEPH.jl、更新 2026-07-28）。
  本体 C ライブラリは IMCCE のサイト（imcce.fr/inpop/calceph）で配布され、INPOP/JPL/SPICE を読む
- 判定: **保留（不適寄り）** ― 本体ライセンスを配布物で確認できていないことと、
  IMCCE 系資産であることから、U-1 の整理が付くまで採用しない

---

## 4. 許容的ライセンスの位置計算ライブラリ

### Astronomy Engine ― cosinekitty/astronomy
- URL: https://github.com/cosinekitty/astronomy （更新 2026-12-05、stars 1140）
- ライセンス: **MIT**（LICENSE 実物確認）
- 内容: 太陽・月・惑星位置を **±1 分角**の精度で計算（README 実物確認）。
  理論の出所は **VSOP87 と NOVAS C 3.1**（README 明記）。C/C#/JS/Python の多言語実装で、
  JPL Horizons との突き合わせテストが厚い
- 判定: **検証専用のみ** ― 精度（分角級）が我々の目標（惑星 1 秒角・月 60 秒角）に届かず、
  内部データが VSOP87 由来のため U-1 の観点でも製品には使わない。粗い独立照合には有用

### Skyfield ― skyfielders/python-skyfield
- URL: https://github.com/skyfielders/python-skyfield （更新 2026-12-02、stars 1818）
- ライセンス: **MIT**（LICENSE 実物確認）
- 内容: JPL 暦カーネルを読み込む Python 天文計算基盤。現行エンジンでも照合に使用中
- 判定: **検証専用のみ** ― 位置の出所が JPL カーネルそのものなので、自前暦の検証オラクル専用

### PyERFA ― liberfa/pyerfa
- URL: https://github.com/liberfa/pyerfa （更新 2026-11-11、stars 51）
- ライセンス: **BSD-3-Clause**（`LICENSE.rst` 実物確認）
- 内容: IAU SOFA 系ルーチンの Python バインディング（歳差・章動・座標変換）。
  Phase 0 で検証オラクルとして使用済み
- 判定: **製品同梱可** ― ライセンス上は同梱も可能。ただし自前実装した座標変換の
  独立照合相手としての位置づけが主

### PyMeeus ― architest/pymeeus
- URL: https://github.com/architest/pymeeus （更新 2026-12-01、stars 79）
- ライセンス: **LGPL-3.0**（`LICENSE.txt` に GPL-3 本文＋`COPYING.LESSER` 併置を確認）
- 内容: Jean Meeus『Astronomical Algorithms』の実装（切り詰めた VSOP87/ELP 系、分角級の精度）
- 判定: **検証専用のみ** ― 粗い照合用。精度・ライセンス両面で製品には入れない

### python-novas ― brandon-rhodes/python-novas
- URL: https://github.com/brandon-rhodes/python-novas （更新 2026-11-28、stars 48）
- ライセンス: **リポジトリルートに LICENSE ファイルなし（未確認）**
  NOVAS 本体は米国海軍天文台の政府著作物だが、この Python 移植の条件はリポジトリから確定できなかった
- 判定: **保留** ― 採用する場合は条件確認が前提

### kepler ― Shiva-Iyer/kepler
- URL: https://github.com/Shiva-Iyer/kepler （更新 2026-04-12、stars 9）
- ライセンス: **GPL-3.0**（`COPYING` 実物確認）
- 内容: VSOP87（惑星）＋ ELP 2000-82B（月）の C/Python 実装
- 判定: **検証専用のみ** ― GPL に加え、係数の出自が IMCCE 理論のため製品には二重に使えない

---

## 5. その他（検証データ等）

### astropy-iers-data ― astropy/astropy-iers-data
- URL: https://github.com/astropy/astropy-iers-data （更新 2026-11-09）
- ライセンス: **BSD-3-Clause**（`LICENSE.rst` 実物確認。データ自体は IERS の公開データ）
- 内容: IERS の地球回転データ（EOP）の自動更新ミラー
- 判定: **製品同梱可（検証データとして）** ― ΔT・地球回転の検証データの取得元として適切

### GMAT の検証資産（再掲）
- nasa/GMAT には重力係数のほか、惑星係数・時刻系データ（`application/data/` 配下）も同梱されており、
  Apache-2.0 の範囲で検証データとして引き出せる

### 範囲外の一次資料（GitHub 外だが記録）
- GRAIL 月重力場の原典データは NASA GSFC / PDS が一次配布元。GitHub 上では上記 GMAT 同梱分が
  最も扱いやすい形で実在した
- JPL DE440 カーネル本体は NAIF のサイト配布（GitHub 公式ミラーは本調査では確認できず）

---

## 採用推奨の優先順位

1. **参照実装として ASSIST＋REBOUND/REBOUNDx を lab で使う**（いずれも GPL-3.0 のため検証専用）。
   ASSIST の地球 J2/J3/J4 力モデルと REBOUNDx の潮汐・重力高調波は、
   月の物理モデル改良（E.L.I.S. 監査 #21 の REVISE 対応）の設計の手本として最適。
   IAS15 は DOP853 の精度照合相手にもなる
2. **月の重力場係数は GMAT 同梱の GRGM900C（grgm900c.cof）を第一候補**にし、
   評価コードは SHTOOLS（BSD-3）を使う。地球側は同じく GMAT の EGM96/JGM3、
   補助に GeographicLib（MIT）。tudat-resources の GLGM-3 はライセンス確認が取れたら予備候補
3. **Chebyshev 製品化は SpiceyPy（MIT）で SPK を書き出し、jplephem（MIT）＋ANISE（MPL-2.0）の
   2 系統で読み込み検証**する構成が、既存資産だけで組める
4. **heyoka.py（MPL-2.0）を積分器の評価対象に入れる**。製品同梱可能な高精度積分器は
   本調査ではこれが唯一の候補。DOP853（現行）との精度・速度比較を行い、
   製品側の積分器（係数生成用）の選定材料にする
5. **ΔT/EOP の検証データは astropy-iers-data** を使う
6. Astronomy Engine・PyMeeus は分角級の粗照合専用に留め、**VSOP87/ELP 係数由来の実装は
   ライセンスが許容的でも製品に採用しない**方針を維持する（U-1）

## 調査の限界
- ライセンスは各リポジトリの LICENSE ファイル実物で確認したが、データファイル個別の条件
  （特に GMAT 同梱の重力係数と tudat-resources のデータ）は原典の公開条件の確認が別途必要
- 保守状況は GitHub の更新日と stars で判断した。コミット頻度の精査はしていない
- CALCEPH 本体・NOVAS Python 移植は GitHub 上の情報だけではライセンスを確定できず保留とした
