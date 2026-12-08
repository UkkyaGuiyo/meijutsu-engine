"""流派分岐 (確度B) を保持する設定。

分岐をコードに埋め込まず、必ずこの設定を経由させる (E.L.I.S. 仕様 §1.2)。
"""
from __future__ import annotations

from dataclasses import dataclass

# 大運の起運年齢の計算方式 (内部名)。
# - "three_day": 三日一歳法。古典方式 (典拠: 淵海子平・三命通会)。
# - "jie_interval_proportional_10y": 期間比例法。出生を挟む前節 J0 → 次節 J1 の
#   実期間 (その節月自体の長さ) を 10 年に対応させる現代方式。
#   古典の三日一歳法ではない (E.L.I.S. 確認済み・訂正あり)。
#   古典的典拠は「なし・未確認」。現代の参照実装は FateTell 公開計算仕様。
#   三日一歳法とは独立した計算プロファイルとして区別する。
LUCK_START_THREE_DAY = "three_day"
LUCK_START_JIE_INTERVAL_PROPORTIONAL_10Y = "jie_interval_proportional_10y"
LUCK_START_METHODS = (
    LUCK_START_THREE_DAY,
    LUCK_START_JIE_INTERVAL_PROPORTIONAL_10Y,
)
# 後方互換 alias: 旧名 "proportional" は期間比例法の正規名
# "jie_interval_proportional_10y" へ正規化される (値を受け付けた後、
# 設定・結果には正規名だけが残る)。
LUCK_START_METHOD_ALIASES = {
    "proportional": LUCK_START_JIE_INTERVAL_PROPORTIONAL_10Y,
}

# ---------------------------------------------------------------------------
# 紫微斗数 (Phase 7) の流派分岐。出典仕様: notes/elis_research_02_ziwei.md
# (E.L.I.S. 調査 #02 の回収済み裁定)
# ---------------------------------------------------------------------------
# 年界: "lunar_new_year" = 農暦正月初一 (初期値) / "lichun" = 立春
ZIWEI_YEAR_BOUNDARIES = ("lunar_new_year", "lichun")
# 閏月の扱い:
# - "WHOLE_NEXT_MONTH": 閏月を次月扱い (原典準拠・初期値)
# - "WHOLE_SAME_MONTH": 閏月を本月扱い
# - "SPLIT_15": 十五日分割 (閏月の前半=本月 / 後半=次月)。
#   いずれの方式でも紫微星の配置に使う出生日は実際の農暦日を維持する。
ZIWEI_LEAP_MONTH_MODES = ("WHOLE_NEXT_MONTH", "WHOLE_SAME_MONTH", "SPLIT_15")
# 火星・鈴星の配置方式:
# - "COUNT_FROM_ZI_FORWARD": 年支三合グループで決まる起点から、子時を 0 として
#   出生時辰まで順行させる (古典の通常方式)
# - "FIXED_START": 起点の宮にそのまま置く (時辰で動かさない)
ZIWEI_FIRE_BELL_MODES = ("COUNT_FROM_ZI_FORWARD", "FIXED_START")
# 生年四化のプロファイル。"basic" が基本表。流派プロファイルは
# 「基本表 + 行 (干ごとの化) の上書き」で表現できる範囲だけを収録する
# (ziwei.constants.SIHUA_PROFILE_OVERRIDES)。上書きで表現できない流派差は
# 作らず、README の残件に記録する。
ZIWEI_SIHUA_PROFILES = ("basic", "zhongzhou", "jielan", "modern")
# 天魁・天鉞の対応表プロファイル。異本分岐は設定として分離するが、
# 初期実装は現代通行形 ("modern") のみ。他の値は未実装として明示的に拒否する。
ZIWEI_KUAI_YUE_PROFILES = ("modern",)
# 流年四化の算出基準 (Phase 8・時間軸):
# - "year_stem": 流年の年干を基準にする (初期値)
# - "ming_palace_stem": 流年命宮 (太歳地支の宮) の宮干を基準にする (飛星系)
# 三合系と飛星系で流年四化の起点が異なる場合があるため、同じ変数に統合せず
# 設定で切り替える (E.L.I.S. 仕様 #02 §2-5)。
ZIWEI_ANNUAL_SIHUA_BASES = ("year_stem", "ming_palace_stem")
# 殺破狼格の判定対象範囲 (Phase 9・格局判定):
# - "ming": 命宮の三方四正だけを対象にする (初期値)
# - "ming_and_shen": 命宮に加えて身宮の三方四正も対象にする
# 対象範囲は流派・判定仕様で割れるため設定化する (E.L.I.S. 仕様 #02 §4-4)。
ZIWEI_SHA_PO_LANG_SCOPES = ("ming", "ming_and_shen")

# ---------------------------------------------------------------------------
# 算命学 (Phase 11) の流派分岐。出典仕様: notes/elis_research_03_sanmeigaku.md
# (E.L.I.S. 調査 #03 の回収済み裁定)
# ---------------------------------------------------------------------------
# 年・月の境界ポリシー:
# - "whole_civil_date": 日付方式 (算命学の基本・初期値)。年柱は立春の日付、
#   月柱は12節の節入り日で切り替える (節入り日になった時点で新しい月)。
#   出生時刻は使わない。
# - "astronomical_instant": 四柱推命方式。節入りの瞬間と出生時刻を比較する。
#   出生時刻が無く境界日に当たる場合は年柱・月柱が一意に決まらないため、
#   計算側で明示エラーにする (正午などで代用しない)。
SANMEI_BOUNDARY_POLICIES = ("whole_civil_date", "astronomical_instant")
# 二十八元の蔵干選択プロファイル。初期実装は高尾学館方式 ("takao") のみ。
# 朱学院方式 ("shugakuin") は節入り日の数え方が異なるが、境界の表データが
# 未確定のため、プロファイル枠だけ用意し未実装として明示的に拒否する。
SANMEI_HIDDEN_STEM_PROFILES = ("takao",)
SANMEI_HIDDEN_STEM_PROFILES_UNIMPLEMENTED = ("shugakuin",)
# 算命学大運の起運年齢の丸め方式 (Phase 12):
# - "round_half_up": 高尾学館方式 (初期値)。対象節までの日数 ÷ 3 を四捨五入する。
# - "ceil": 朱学院方式。同じく日数 ÷ 3 を切り上げる。
# どちらの方式でも、丸め後の補正 (結果が 0 歳なら 1 歳運、11 歳なら 10 歳運)
# を適用する (E.L.I.S. 調査 #03 §5-1)。
SANMEI_LUCK_ROUNDINGS = ("round_half_up", "ceil")

# ---------------------------------------------------------------------------
# 西洋占星術 (Phase 14) の流派分岐。出典仕様: notes/elis_research_04_western_astrology.md
# (E.L.I.S. 調査 #04 の回収済み裁定)
# ---------------------------------------------------------------------------
# ハウスシステム。カスプ生成は Swiss Ephemeris に委ね、所属判定はエンジン側。
# - "placidus": 初期値 (現代西洋占星術の標準的な利用環境)
# - "whole_sign": ホールサイン (伝統占星術との互換のため必須実装)
# - "equal": イコールハウス
# - "koch" / "regiomontanus" / "campanus" / "porphyry": ライブラリ委任で対応。
#   "porphyry" は高緯度フォールバック先としても使う。
WESTERN_HOUSE_SYSTEMS = (
    "placidus",
    "whole_sign",
    "equal",
    "koch",
    "regiomontanus",
    "campanus",
    "porphyry",
)
# 月ノードの種類: "true" (真ノード・初期値) / "mean" (平均ノード)
WESTERN_NODE_TYPES = ("true", "mean")
# オーブプロファイル。数値は western.constants.ORB_PROFILES に持つ。
# 初期値は "standard" (E.L.I.S. 調査 #04 §3-4 の検証用標準プロファイル。
# 唯一の正解ではなく流派で割れるため、プロファイルとして分離する)。
WESTERN_ORB_PROFILES = ("standard",)
# トリプリシティの方式 (Phase 15):
# - "dorotheus": ドロテウス方式 (初期値)。E.L.I.S. 調査 #04 §6-2 の表を使う。
# - "ptolemaic": プトレマイオス方式。方式の存在は確認されているが表が
#   未確定のため、プロファイル枠だけ用意し未実装として明示的に拒否する。
WESTERN_TRIPLICITY_SYSTEMS = ("dorotheus",)
WESTERN_TRIPLICITY_SYSTEMS_UNIMPLEMENTED = ("ptolemaic",)
# 太陽との関係 (カジミ / コンバスト / アンダー・ザ・ビームス) の閾値
# プロファイル。数値は western.constants.SOLAR_RELATION_PROFILES に持つ。
# 閾値は流派で割れる (E.L.I.S. 調査 #04 §6-6) ためプロファイル化する。
WESTERN_SOLAR_RELATION_PROFILES = ("traditional_lilly",)
# ソーラーアークの方式 (Phase 15):
# - "true": 真のソーラーアーク (プログレス太陽 − 出生太陽)
# - "naibod": Naibod キー (年齢 × 0.98564733 度)
WESTERN_SOLAR_ARC_METHODS = ("true", "naibod")

# ---------------------------------------------------------------------------
# インド占星術 (Phase 17) の流派分岐。出典仕様: notes/elis_research_05_vedic_astrology.md
# (E.L.I.S. 調査 #05 の回収済み裁定)
# ---------------------------------------------------------------------------
# アヤナムシャ。Swiss Ephemeris のサイデリアルモード ID への対応は
# vedic.constants.AYANAMSHA_SWE_IDS に持つ。
# - "lahiri": チトラパクシャ (初期値)。インド暦改革委員会に由来。
# - "raman": B. V. Raman 系 / "krishnamurti": KP 占星術 /
#   "fagan_bradley": 西洋サイデリアル
VEDIC_AYANAMSHA_MODES = ("lahiri", "raman", "krishnamurti", "fagan_bradley")
# ラーフ (月ノード) の種類:
# - "mean": 平均ノード (初期値。ジョーティシャの標準採用)
# - "true": 真ノード
# 西洋占星術の western_node_type (初期値 "true") とは初期値が逆である
# ことに注意。体系ごとに別設定として持つ。
VEDIC_NODE_TYPES = ("mean", "true")
# ヴィムショッタリ・ダシャー (Phase 18) の出生時残量の按分方式:
# - "angle": 角度比例法 (初期値)。ナクシャトラ内の月の経過割合で按分する。
#   現代のソフトウェアで広く採用される方式
# - "time": 時間比例法。月がそのナクシャトラに滞在した実時間で按分する。
#   パラシャラ本文の照合用 (E.L.I.S. 調査 #05 §5-2)
# 両方式は月の角速度が一定でないため完全には一致しない。分岐として設定化する。
VEDIC_DASHA_BALANCE_METHODS = ("angle", "time")
# ダシャーの「1 年」の長さの方式 (同 §5-3)。統一された実装慣行が無いため
# 分岐として設定化する:
# - "julian_365_25": 365.25 日 (初期値)
# - "savana_360": 360 日
# - "gregorian_365_2425": 365.2425 日 (グレゴリオ暦の平均年)
# - "calendar_year": 暦年 (単純な日数乗算ではなく暦上の年数加算で実装する)
VEDIC_DASHA_YEAR_MODELS = (
    "julian_365_25",
    "savana_360",
    "gregorian_365_2425",
    "calendar_year",
)
# ラーフ・ケートゥのアスペクト (ドリシュティ) の扱い (同 §6-12)。
# パラシャラの基本規則ではノードはアスペクトしないが、5・9 番目を見る
# 説等の流派差がある。設定の枠だけ用意し、方式は未確定として
# "none" 以外の値は未実装として明示的に拒否する。
VEDIC_NODE_ASPECT_MODES = ("none",)
VEDIC_NODE_ASPECT_MODES_UNIMPLEMENTED = ("five_nine",)

# ---------------------------------------------------------------------------
# 宿曜占星術 (Phase 20) の流派分岐。出典仕様: notes/elis_research_06_sukuyo.md
# (E.L.I.S. 調査 #06 の回収済み裁定)
# ---------------------------------------------------------------------------
# 月初宿テーブル (旧暦月の初日に割り当てる宿) のプロファイル:
# - "jp27_standard": 標準プロファイル (初期値)。国立天文台の配当表
#   (1月=室・2月=奎・3月=胃・4月=畢・5月=参・6月=鬼・7月=張・8月=角・
#   9月=氐・10月=心・11月=斗・12月=虚)
# - "jp27_variant_a": 別表 (1月=室・2月=奎・3月=婁・4月=昴・5月=畢・
#   6月=参・7月=鬼・8月=張・9月=角・10月=氐・11月=心・12月=斗)。
#   3月以降が標準表とずれる別系統の配当表として設定で分離する。
SUKUYO_MONTH_TABLE_PROFILES = ("jp27_standard", "jp27_variant_a")
# 三九の秘法の距離区分 (現代の鑑定方式であり、原典の確定規則ではない):
# - "A": 環状の最短距離 (初期値)。近=1〜4 / 中=5〜8 / 遠=10〜13。
#   距離 0・9・18 (命・業・胎) は距離区分を持たない。
# - "B": 順方向の距離。近=1〜8 / 中=10〜17 / 遠=19〜26。
#   距離 0・9・18 は同じく距離区分を持たない。
SUKUYO_DISTANCE_METHODS = ("A", "B")

# ---------------------------------------------------------------------------
# 九星気学 (Phase 22) の流派分岐。出典仕様: notes/elis_research_07_kyusei.md
# (E.L.I.S. 調査 #07 の回収済み裁定。基準は園田真次郎 1930・1934)
# ---------------------------------------------------------------------------
# 至に最も近い甲子日の選択境界 (至の日の干支番号 K の上限):
# - 29 (初期値): K <= 29 なら至より前の甲子、K >= 30 なら次の甲子
# - 28: 癸巳 (K=29) から次の甲子を選ぶ方式。切り替え日が 1 日ずれる
#   場合があるため設定として分離する (調査 #07 §2-4)。
KYUSEI_JIAZI_CUTOFFS = (29, 28)
# 日盤の日界:
# - "midnight" (初期値): 午前 0 時。園田 1930 方式。
# - "hour_23": 23 時から翌日の日盤に切り替える方式。
# 時盤の子刻開始 (23 時) とは独立した設定であり、混同しないこと
# (調査 #07 §2-3 の明示)。
KYUSEI_DAY_BOUNDARIES = ("midnight", "hour_23")
# 置閏 (九星の閏) のプロファイル。初期実装は園田 1930 方式
# ("sonoda_1930") のみ。前遠後近置閏法・青柳 1913 方式・無位真人
# 1915 方式など別方式の存在は確認されているが、配置規則の詳細が
# 本仕様では確定していないため、プロファイル枠は作らず README の
# 残件に記録する (推測で規則を作らない)。
KYUSEI_LEAP_PROFILES = ("sonoda_1930",)
# 時盤の子刻 (23 時台) の日付帰属:
# - "next_day" (初期値): 23 時台は翌日の子刻として扱う
# - "same_day": 23 時台を当日の子刻として扱う
KYUSEI_HOUR_DAY_ATTRIBUTIONS = ("next_day", "same_day")
# 傾斜宮の同星特例 (本命星 = 月命星 の場合) のプロファイル (Phase 23):
# - "centered" (初期値): 中宮傾斜として扱う
# - "opposite_home_palace": 自分の九星の定位の裏卦を採用する
#   (東洋運勢学会方式。五黄はこの方式では傾斜なし)
# - "gender_specific": 五黄・五黄のみ男女別表 (男性=兌宮/女性=乾宮、
#   八雲院方式)、その他の同星は裏卦方式と同じ
# 詳細は調査 #07 §1-4。
KYUSEI_KEISHA_PROFILES = ("centered", "opposite_home_palace", "gender_specific")
# 破 (歳破・月破・日破・時破) の対象範囲:
# - "palace" (初期値): 冲する支が属する八方位の宮全体を対象にする
# - "branch_30deg": 冲する支の 30 度セクターのみを対象にする
# 破の範囲は流派差があるため設定として分離する (調査 #07 §4-1)。
KYUSEI_BREAK_SCOPES = ("palace", "branch_30deg")
# 月命殺・月命的殺の採用モード:
# - "reference" (初期値): 判定はするが参考表示とし、凶方位には含めない
# - "active": 凶方位として扱う
# - "disabled": 判定自体をしない
# 月命殺を採用しない流派もあるため設定として分離する (調査 #07 §4-2)。
KYUSEI_GETSUMEI_SATSU_MODES = ("reference", "active", "disabled")
# 定位対冲の扱い:
# - "reference" (初期値): 検出フラグとして返すのみで、凶方位には含めない
# - "bad": 凶方位として扱う
# - "disabled": 検出しない
# 定位対冲を凶とするかどうかは流派差がある (調査 #07 §4-3)。
KYUSEI_POSITION_OPPOSITION_MODES = ("reference", "bad", "disabled")
# 五行関係の名称 (本命星から見た方位の星との関係)。
# 生気=相手が自分を生む (大吉) / 比和=同じ五行 (吉) /
# 退気=自分が相手を生む (吉) / 殺気=相手が自分を剋す (凶) /
# 死気=自分が相手を剋す (凶)。評価の付け方には流派差がある
# (調査 #07 §4-4)。最大吉方の「吉」に含める関係は設定で選ぶ。
KYUSEI_RELATION_NAMES = ("生気", "比和", "退気", "殺気", "死気")


# ---------------------------------------------------------------------------
# 数秘術 (Phase 25) の流派分岐。出典仕様: notes/elis_research_08_numerology.md
# (E.L.I.S. 調査 #08 の回収済み裁定)
# ---------------------------------------------------------------------------
# ライフパスの計算方式:
# - "component" (初期値): 月・日・年を個別に還元してから合計する
# - "full_digits" : 生年月日の全桁を一括で合計し、その合計から還元を始める
# 両方式は同じ生年月日でも結果が変わりうる (例: 1990-09-05 は個別方式で
# 6、全桁方式で 33)。計算ミスではなく還元の流派差として分離する。
NUMEROLOGY_LIFE_PATH_METHODS = ("component", "full_digits")
# マスターナンバー (還元を止める数) を保持する段階:
# - "final_only": 最終合計の還元のときだけマスターで止める。
#   構成要素 (月・日・年、名前のパーツ) は数字根まで完全還元する
# - "components" (初期値): 構成要素の還元でもマスターで止め、最終合計
#   でも止める (例: 11 月は 11 のまま合計に使う、年 1975 は 22 で止める)
# - "all_stages": 上記に加え、名前の全体合計など合成の途中段階でも止める
# マスターナンバーは「還元を停止する規則」であり、カルミックデット
# (還元前の複合数を保存するだけの規則) とは独立に扱う (調査 #08 §1)。
NUMEROLOGY_MASTER_RETENTION_SCOPES = ("final_only", "components", "all_stages")
# カルミックデット (13・14・16・19) の検出範囲:
# - "final": 各数の最終合計 (複合数) だけを判定する
# - "final_and_pinnacles" (初期値): 最終合計に加え、ピナクルの複合数も
#   判定する (カルミックピナクル)
# - "all": 構成要素・名前のパーツ・還元の途中段階もすべて判定する
# カルミックデットは還元を止めない。複合数を保存して併記するだけである。
NUMEROLOGY_KARMIC_DEBT_SCOPES = ("final", "final_and_pinnacles", "all")
# カルミックデットとして扱う複合数 (現代西洋数秘術の代表的な 4 種)
NUMEROLOGY_KARMIC_DEBT_NUMBERS = (13, 14, 16, 19)
# 名前の文字変換表:
# - "pythagorean" (初期値): A=1..I=9, J=1.. の循環対応。20 世紀初頭の
#   Balliett (1908) に先行例が確認できる表であり、古代ピタゴラス本人の
#   作と断定はできない (調査 #08 §3-1)
# - "chaldean": Cheiro が普及させた方式。文字の値は 1〜8 で、9 は文字に
#   割り当てない。還元前の複合数を重視する (調査 #08 §3-2)
NUMEROLOGY_NAME_CHARTS = ("pythagorean", "chaldean")
# 名前の合計方法:
# - "per_part" (初期値): 名・姓などのパーツごとに還元してから合計する
# - "whole": 全文字を一括で合計してから還元する
# 数字根は両方式で一致するが、マスター・カルミックデットの判定段階が
# 変わるため設定として分離する。
NUMEROLOGY_NAME_REDUCTION_METHODS = ("per_part", "whole")
# Y の母音判定 (Soul Urge / Personality の振り分け):
# - "phonetic" (初期値): Decoz 方式。Y が音節の母音の役割を果たす位置
#   でのみ母音とする (LYNN の Y は母音、KYLE・YOLANDA・MAYA の Y は子音)。
#   機械判定できない位置は保留とし、両方の結果を候補として併記する
# - "strict": 常に子音として扱う
# - "always_vowel": 常に母音として扱う
NUMEROLOGY_Y_VOWEL_POLICIES = ("phonetic", "strict", "always_vowel")
# パーソナルイヤーの切り替わり:
# - "jan1" (初期値): 対象年の 1 月 1 日に切り替わる
# - "birthday": 本人の誕生日に切り替わる (誕生日より前は前年の数を使う)
NUMEROLOGY_PERSONAL_YEAR_BOUNDARIES = ("jan1", "birthday")
# 名前の役割 (出生名を正とする)。出生名以外の名前で計算した数は、
# 出生名の数と区別して記録する (調査 #08 §5-3)。
NUMEROLOGY_NAME_ROLES = ("birth", "current", "renamed", "stage", "nickname")
# 日本語名のローマ字表記方式の記録値。ローマ字化自体が一つの選択であり
# 統一規則は無いため、採用した表記を隠さず記録する (調査 #08 §2-6)。
NUMEROLOGY_ROMANIZATION_SYSTEMS = ("hepburn", "kunrei", "passport", "user_supplied")


# ---------------------------------------------------------------------------
# 七政四余 (Phase 27) の流派分岐。出典仕様: notes/elis_research_09_shichisei.md
# (E.L.I.S. 調査 #09 の回収済み裁定)
# ---------------------------------------------------------------------------
# 計算プロファイル。初期実装は清代後期の時憲書方式のみ。
# 乾隆期方式・現代方式は未実装として明示的に拒否する (残件)。
SHICHISEI_PROFILES = ("qing_late_classical",)
# 羅睺・計都 (月の交点) の計算方式:
# - "true" (初期値): 真交点 (SE_TRUE_NODE)。清代後期の時憲書方式
# - "mean": 平均交点 (SE_MEAN_NODE)
SHICHISEI_NODE_METHODS = ("true", "mean")
# 羅睺がどちらの交点を取るか。羅睺・計都の名称対応は時代によって逆転する
# 歴史があるため、交点の計算方式とは独立に設定する (調査 #09)。
# - "descending" (初期値): 羅睺=降交点・計都=昇交点 (清代後期)
# - "ascending": 羅睺=昇交点・計都=降交点 (逆転した対応を取る時代・流派用)
SHICHISEI_RAHU_NODES = ("descending", "ascending")
# 月孛 (月の遠地点) の計算方式:
# - "mean" (初期値): 平均遠地点 (SE_MEAN_APOG)
# - "osculating": 瞬時 (接触) 遠地点 (SE_OSCU_APOG)
SHICHISEI_APOGEE_METHODS = ("mean", "osculating")
# 紫気のモデル。紫気は実在天体ではなく、歴史的な計算点である。
# - "datong_hongwu_1384" (初期値): 大統暦法モデル。洪武十七年甲子 (1384) を
#   基準とし、周積 10227.179 日・度率 28 日/度・至後策 8194.9623 日で
#   箕宿初度からの進行角を求める。定数は E.L.I.S. が史料から現代式に整理
#   したもので、原典の分秒単位との照合は未了 (調査 #09)
# - "disabled": 紫気を計算しない。紫気の位置は返さず、依存項目は判定保留
# - "unresolved": モデル未確定として扱う。disabled と同じく位置は返さない
#   (0 度で誤魔化さない)
SHICHISEI_ZIQI_MODELS = ("datong_hongwu_1384", "disabled", "unresolved")
# 身宮の決め方:
# - "moon_palace" (初期値): 太陰 (月) の所在宮
# - "opposite_moon_palace": 太陰所在宮の対宮
SHICHISEI_BODY_PALACE_METHODS = ("moon_palace", "opposite_moon_palace")
# 出生時刻の基準:
# - "civil_clock" (初期値): 入力された民用時 (時計の時刻) をそのまま使い、
#   UTC への変換は tz_offset_hours で行う。時支も時計の時刻から取る
# - "local_mean_time": 入力時刻を地方平均太陽時とみなす。UTC 変換には
#   出生地経度が必要。時支は地方平均太陽時から取る
# - "true_solar_time": UTC 変換は civil_clock と同じだが、時支は視太陽時
#   (経度補正 + 均時差) から取る。出生地経度が必要
# - "shichen_direct": 時支を入力で直接指定する (hour_branch 必須)。
#   位置計算の瞬間は civil_clock と同じ変換を使う
SHICHISEI_TIME_BASES = (
    "civil_clock",
    "local_mean_time",
    "true_solar_time",
    "shichen_direct",
)
# 二十八宿の距星カタログ:
# - "yixiang_kaocheng_1744" (初期値): 清代『儀象考成』(1744) の距星対応
SHICHISEI_MANSION_CATALOGS = ("yixiang_kaocheng_1744",)
# 命主の決定方式 (Phase 28・判断規則):
# - "degree_ruler" (初期値): 命点 (命宮の中の命度) がある宿の度主を命主とする。
#   『星命溯源』『張果星宗』に確認できる度主重視の方式 (調査 #09)
# - "palace_ruler": 命宮の宮主を命主とする
# 命主を度主で取るか宮主で取るかは議論があるため設定として分離する。
SHICHISEI_LIFE_RULER_METHODS = ("degree_ruler", "palace_ruler")
# 廟旺の規則セット (Phase 28):
# - "sanchentongzai_general" (初期値): 『三辰通載』総論系の表
# 同じ『三辰通載』には五惑星について別の配置を示す別表
# (「廟樂旺順留伏逆」の節) が併存し、総論系と配置が異なる。別表は
# ルールセット "sanchentongzai_five_planets" として後から追加できる
# 構造にするが、今回は未実装として明示的に拒否する。
SHICHISEI_DIGNITY_RULESETS = ("sanchentongzai_general",)
SHICHISEI_DIGNITY_RULESETS_UNIMPLEMENTED = ("sanchentongzai_five_planets",)
# 宮の強弱 (七強五弱) の規則セット (Phase 28):
# - "xingxue_dacheng" (初期値): 『星学大成』系。強宮に遷移、弱宮に財帛
# - "zhangguo_xingzong": 『張果星宗』系。強宮に財帛、弱宮に遷移
# 両系で財帛と遷移が入れ替わる (調査 #09)。なお七強五弱は人事十二宮の
# 名前に対する分類であり、人事宮の並び (命宮からの順行・逆行) は本仕様
# では確定していないため、地支宮への適用は行わない (analysis 側で
# 未確定として明示する)。
SHICHISEI_PALACE_STRENGTH_RULESETS = ("xingxue_dacheng", "zhangguo_xingzong")

# ---------------------------------------------------------------------------
# 河洛命理 (Phase 30) の流派分岐。出典仕様: notes/elis_research_11_karaku.md
# (E.L.I.S. 調査 #11 の回収済み裁定)
# ---------------------------------------------------------------------------
# 計算プロファイル。初期実装は原典系のみ:
# - "shiyingxuan_1632" (初期値): 現存する早い版本 (1632 年序刊) に基づく
#   原典系プロファイル。『河洛理数』は伝・陳摶撰／邵雍述と表示されるが、
#   宋代成立は文献学的に確定していない。伝統的帰属と文献学的な成立
#   (明末) は分けて記録する (調査 #11)。
KARAKU_PROFILES = ("shiyingxuan_1632",)

# ---------------------------------------------------------------------------
# 奇門遁甲 (Phase 32) の流派分岐。出典仕様: notes/elis_research_12_sanshiki.md
# (E.L.I.S. 調査 #12 の回収済み裁定)
# ---------------------------------------------------------------------------
# 局数の決定方式:
# - "chaibu" (初期値): 拆補法。節気の交代の実瞬間を境界とし、その節気の
#   期間に入った日から新しい局を使う。
# - "zhiyun": 置閏法。方式として存在するが、境界規則 (閏を置く位置) が
#   典籍で割れるため、プロファイル名だけ登録し未実装として明示的に拒否
#   する (推測で実装しない)。
QIMEN_JU_METHODS = ("chaibu",)
QIMEN_JU_METHODS_UNIMPLEMENTED = ("zhiyun",)
# 命理レイヤーのプロファイル:
# - "qimen_zhigui" (初期値): 清末『奇門旨帰』の推命総法系。年干を命主
#   とし、本命の位置は年干が地盤にある宮とする。
# 『奇門旨帰』の本命識別と現代諸流派の命宮定義が同一とは限らないため、
# プロファイルとして分離する。他の定義は未実装 (残件)。
QIMEN_MINGLI_PROFILES = ("qimen_zhigui",)

# ---------------------------------------------------------------------------
# 大六壬 (Phase 33) の流派分岐。出典仕様: notes/elis_research_12_sanshiki.md
# (E.L.I.S. 調査 #12 の回収済み裁定)
# ---------------------------------------------------------------------------
# 貴人 (天乙貴人) の起例プロファイル:
# - "common" (初期値): 通行俗例。昼貴は 甲・戊・庚=丑、乙・己=子、
#   丙・丁=亥、壬・癸=卯、辛=午。夜貴は 甲・戊・庚=未、乙・己=申、
#   丙・丁=酉、壬・癸=巳、辛=寅。
# - "kaoyuan": 『星歴考原』系の定法。俗例とは (戊日を除き) 昼夜の貴人が
#   入れ替わる。方式として存在するが本実装では未収録のため、プロファイル
#   名だけ登録し未実装として明示的に拒否する (混用しない)。
LIUREN_GUIREN_PROFILES = ("common",)
LIUREN_GUIREN_PROFILES_UNIMPLEMENTED = ("kaoyuan",)
# 昼夜の境界:
# - "mao_you" (初期値): 卯酉で切る。昼は卯・辰・巳・午・未・申の刻、
#   夜は酉・戌・亥・子・丑・寅の刻。
# - "sunrise_sunset": 実際の日出・日没で切る方式。出生地の緯度・経度と
#   日出没計算が必要であり本実装では未収録のため、プロファイル名だけ
#   登録し未実装として明示的に拒否する。
LIUREN_DAY_NIGHT_BOUNDARIES = ("mao_you",)
LIUREN_DAY_NIGHT_BOUNDARIES_UNIMPLEMENTED = ("sunrise_sunset",)

# ---------------------------------------------------------------------------
# 演禽命理 (Phase 36) の流派分岐。出典仕様: notes/elis_research_13_enkin.md
# (E.L.I.S. 調査 #13 の回収済み裁定)
# ---------------------------------------------------------------------------
# 三元の暦年割当て:
# - "explicit" (初期値): 三元 (上元・中元・下元) は、どの西暦年が
#   どの元に当たるかの基準年が未確定のため、暦年からは導出しない。
#   呼び出し側が入力で明示した場合にのみ三元を使う。
# - "san_yuan_jiu_yun": 一般の三元九運表で暦年から三元を割り当てる
#   方式。調査 #13 では流用が承認されていないため、プロファイル名
#   だけ登録し未実装として明示的に拒否する (推測で割り当てない)。
ENKIN_YUAN_ASSIGNMENTS = ("explicit",)
ENKIN_YUAN_ASSIGNMENTS_UNIMPLEMENTED = ("san_yuan_jiu_yun",)

# ---------------------------------------------------------------------------
# 六星占術 (Phase 37) の流派分岐。出典仕様: notes/elis_research_14_rokusei.md
# (E.L.I.S. 調査 #14 の回収済み裁定)
# ---------------------------------------------------------------------------
# 星数の計算方式:
# - "sexagenary_day" (初期値): 出生日の六十干支の番号 (甲子=1 〜 癸亥=60)
#   をそのまま星数とする導出方式。運命数表を保持せず、既存の暦計算
#   (日柱) から求める。出生日の民間暦日を基準とし、時刻による日柱の
#   繰り上げはしない (四柱推命の 23 時日界オプションは流用しない)。
# - "fate_number": 運命数表から引いた運命数を入力として受け取り、
#   星数 = 運命数 - 1 + 出生日 (61 以上は 60 を引く) で求める方式。
#   運命数表そのものは本実装では保持しない。
ROKUSEI_STAR_NUMBER_METHODS = ("sexagenary_day", "fate_number")
# 年の十二支の取り方 (出生年の十二支判定と対象年の年運判定に使う):
# - "jan_1" (初期値): 現行方式。グレゴリオ暦の 1 月 1 日を年界とする。
# - "lichun": 旧方式。立春を年界とする (旧暦への変換ではない)。
ROKUSEI_YEAR_BOUNDARIES = ("jan_1", "lichun")

# ---------------------------------------------------------------------------
# 0学占い (Phase 39) の流派分岐。出典仕様: notes/elis_research_16_zerogaku.md
# (E.L.I.S. 調査 #16 の回収済み裁定)
# ---------------------------------------------------------------------------
# 0学星座の出生年の切り替え日 (年界):
# - "gregorian" (初期値): 西暦の年区切り (1 月 1 日) で出生年の十二支
#   を決める暫定方式。公式出版物が 2025 年を巳・蛇座、2026 年を
#   午・小馬座として扱うことは確認できるが、切り替えの具体的な
#   日付 (1 月 1 日か立春か旧暦の年始か) は公開資料では未確定で
#   ある。初期値は西暦の年区切りとし、未確定である旨を結果と
#   レポートに明示する。
# - "lichun" / "lunar_new_year": 年界の候補として名前だけ登録し、
#   未確定であるため未実装として明示的に拒否する (推測で
#   切り替えない)。
ZEROGAKU_YEAR_BOUNDARIES = ("gregorian",)
ZEROGAKU_YEAR_BOUNDARIES_UNIMPLEMENTED = ("lichun", "lunar_new_year")


@dataclass
class MeijutsuConfig:
    # 子時方式: "A" (23時で日界切替) / "B1" (0時切替・時干は翌日日干) / "B2" (0時切替・時干は当日日干)
    zi_hour_mode: str = "A"
    # 真太陽時: "none" / "mean" (地方平均太陽時: 経度補正) / "apparent" (視太陽時: 均時差も加算)
    true_solar_time: str = "none"
    # 出生地の経度 (東経を正)。None の場合は真太陽時補正を行わない (補正したことにしない)
    longitude: float | None = None
    # 標準時の中央経度 (日本 = 135.0)
    standard_meridian: float = 135.0
    # 蔵干プロファイル名 (constants.ZANGGAN_PROFILES のキー)
    zanggan_profile: str = "standard"
    # 五行集計方式: "A" = 天干 + 地支本気のみを数える
    element_count_method: str = "A"
    # 節気計算バックエンド: "auto" (sxtwl があれば使い、無ければ近似へ
    # フォールバック) / "sxtwl" (要求するが無い環境では近似へフォールバックし
    # 結果に明示) / "approx" (常に低精度近似)
    solar_term_backend: str = "auto"
    # 大運の起運年齢の計算方式 (Phase 3・確度B):
    # "three_day" = 三日一歳法 (古典方式。典拠: 淵海子平・三命通会) /
    # "jie_interval_proportional_10y" = 期間比例法 (現代方式。参照実装は
    # FateTell 公開計算仕様、古典的典拠はなし・未確認。三日一歳法とは
    # 独立した計算プロファイル)。
    # 旧名 "proportional" は後方互換 alias として受け付け、正規名へ正規化する。
    luck_start_method: str = "three_day"
    # L3 干支関係検出で六破を有効化するか (Phase 5・拡張扱い)。
    # 六破は古典的統一性がないためデフォルトでは検出しない。
    # theory.detect_relations の引数 include_liupo で個別に上書きもできる。
    detect_liupo: bool = False
    # --- 紫微斗数 (Phase 7) ---
    # 年界: "lunar_new_year" (農暦正月初一・初期値) / "lichun" (立春)
    ziwei_year_boundary: str = "lunar_new_year"
    # 閏月の扱い: "WHOLE_NEXT_MONTH" (次月扱い・原典準拠の初期値) /
    # "WHOLE_SAME_MONTH" (本月扱い) / "SPLIT_15" (十五日分割)
    ziwei_leap_month_mode: str = "WHOLE_NEXT_MONTH"
    # 火星・鈴星: "COUNT_FROM_ZI_FORWARD" (起点から時辰まで順行) /
    # "FIXED_START" (起点固定)
    ziwei_fire_bell_mode: str = "COUNT_FROM_ZI_FORWARD"
    # 生年四化プロファイル: "basic" / "zhongzhou" (中州派) / "jielan" (捷覧系) /
    # "modern" (現代通行形)。基本表への上書きとして表現する。
    ziwei_sihua_profile: str = "basic"
    # 天魁・天鉞プロファイル: 初期実装は "modern" (現代通行形) のみ
    ziwei_kuai_yue_profile: str = "modern"
    # 流年四化の算出基準 (Phase 8): "year_stem" (流年干・初期値) /
    # "ming_palace_stem" (流年命宮の宮干・飛星系)
    ziwei_annual_sihua_basis: str = "year_stem"
    # --- 紫微斗数 (Phase 9・格局判定) ---
    # 殺破狼格の判定対象範囲: "ming" (命宮のみ・初期値) /
    # "ming_and_shen" (命宮+身宮)
    ziwei_sha_po_lang_scope: str = "ming"
    # 殺破狼格の成立条件に六煞星の有無を含めるか (初期値: 含めない)。
    # True の場合の定義は analysis.check_sha_po_lang の docstring に明記する
    # (対象の三方四正に六煞星が在れば不成立とする)。
    ziwei_sha_po_lang_sha_in_condition: bool = False
    # --- 算命学 (Phase 11) ---
    # 年・月の境界ポリシー: "whole_civil_date" (日付方式・初期値) /
    # "astronomical_instant" (四柱推命方式・節入りの瞬間で判定)
    sanmei_boundary_policy: str = "whole_civil_date"
    # 二十八元の蔵干選択プロファイル: 初期実装は "takao" (高尾学館方式) のみ。
    # "shugakuin" (朱学院方式) は表データ未確定のため未実装として拒否する。
    sanmei_hidden_stem_profile: str = "takao"
    # 伴星 (年干の干合相手と日干の関係から出す主星・右肩) を人体図に
    # 含めるか。伴星は任意モジュールのため初期値は無効 (False)。
    sanmei_companion_star: bool = False
    # --- 算命学 (Phase 12・時間軸) ---
    # 大運の起運年齢の丸め方式: "round_half_up" (高尾学館方式・初期値) /
    # "ceil" (朱学院方式)。丸め後の補正 (0歳→1歳運、11歳→10歳運) は
    # 両方式とも適用する。
    sanmei_luck_rounding: str = "round_half_up"
    # --- 西洋占星術 (Phase 14) ---
    # ハウスシステム: "placidus" (初期値) / "whole_sign" / "equal" /
    # "koch" / "regiomontanus" / "campanus" / "porphyry"
    western_house_system: str = "placidus"
    # 月ノード: "true" (真ノード・初期値) / "mean" (平均ノード)
    western_node_type: str = "true"
    # オーブプロファイル: 初期値は "standard" のみ実装
    western_orb_profile: str = "standard"
    # パート・オブ・フォーチュンの昼夜式: True (初期値) の場合、夜生まれは
    # 伝統方式で式を逆にする (ASC + 太陽 - 月)。False の場合は昼夜共通で
    # 昼の式 (ASC + 月 - 太陽) を使う (現代の一部の方式)。
    western_pof_night_reversal: bool = True
    # 高緯度等で指定ハウスシステムが計算できない場合に、ポルフィリーへ
    # フォールバックしてよいか。True でも黙って代替結果は返さず、結果に
    # requested / effective と理由を必ず明示する。False の場合は明示エラー。
    western_allow_house_fallback: bool = True
    # Swiss Ephemeris のエフェメリスファイル (.se1) のディレクトリ。
    # None の場合は環境変数 MEIJUTSU_EPHE_PATH → プロジェクト同梱の
    # ephe/ ディレクトリの順に解決する。いずれも無ければライブラリ内蔵の
    # Moshier 暦へフォールバックし、その事実を結果のメタデータに記録する。
    western_ephe_path: str | None = None
    # --- 西洋占星術 (Phase 15・時間軸とディグニティ拡張) ---
    # トリプリシティの方式: "dorotheus" (初期値)。
    # "ptolemaic" は表が未確定のため未実装として明示的に拒否する。
    western_triplicity_system: str = "dorotheus"
    # 太陽との関係の閾値プロファイル: "traditional_lilly" (初期値)。
    # 数値自体は western.constants.SOLAR_RELATION_PROFILES に持つ。
    western_solar_relation_profile: str = "traditional_lilly"
    # ソーラーアークの方式: "true" (真のアーク・初期値) / "naibod"
    western_solar_arc_method: str = "true"
    # トランジット判定のオーブ (度)。出生図用オーブとは分離した設定で、
    # 主要 5 アスペクトに一律に適用する (ルミナリー加算なし)。初期値 1 度。
    western_transit_orb: float = 1.0
    # --- インド占星術 (Phase 17) ---
    # アヤナムシャ: "lahiri" (初期値) / "raman" / "krishnamurti" /
    # "fagan_bradley"。値は固定せず、計算時点ごとにライブラリから取得する。
    vedic_ayanamsha: str = "lahiri"
    # ラーフ (月ノード): "mean" (平均ノード・初期値) / "true" (真ノード)
    vedic_node_type: str = "mean"
    # Swiss Ephemeris のエフェメリスファイルのディレクトリ。
    # None の場合は western_ephe_path の設定を引き継ぐ。
    vedic_ephe_path: str | None = None
    # --- インド占星術 (Phase 18・ダシャーとノードアスペクト) ---
    # ヴィムショッタリ・ダシャーの出生時残量の按分方式:
    # "angle" (角度比例法・初期値) / "time" (時間比例法)
    vedic_dasha_balance_method: str = "angle"
    # ダシャーの 1 年の長さ: "julian_365_25" (初期値) / "savana_360" /
    # "gregorian_365_2425" / "calendar_year" (暦年)
    vedic_dasha_year_model: str = "julian_365_25"
    # ラーフ・ケートゥのアスペクト: 初期仕様は "none" (アスペクトしない)
    # のみ。方式が未確定の値は未実装として拒否する。
    vedic_node_aspect: str = "none"
    # --- 宿曜占星術 (Phase 20) ---
    # 月初宿テーブルのプロファイル: "jp27_standard" (初期値) /
    # "jp27_variant_a" (別表)
    sukuyo_month_table_profile: str = "jp27_standard"
    # 三九の秘法の距離区分: "A" (環状の最短距離・初期値) / "B" (順方向)。
    # 距離区分は現代の鑑定方式であり原典の確定規則ではない。
    sukuyo_distance_method: str = "A"
    # Swiss Ephemeris のエフェメリスファイルのディレクトリ (日本式旧暦の
    # 朔・中気の計算と、月位置方式プロファイルで使う)。
    # None の場合は western_ephe_path の設定を引き継ぐ。
    sukuyo_ephe_path: str | None = None
    # --- 九星気学 (Phase 22) ---
    # 至に最も近い甲子日の選択境界: 29 (初期値) / 28
    kyusei_jiazi_cutoff: int = 29
    # 日盤の日界: "midnight" (0 時・園田 1930 方式、初期値) /
    # "hour_23" (23 時切替)。時盤の子刻開始とは独立の設定。
    kyusei_day_boundary: str = "midnight"
    # 置閏プロファイル: 初期実装は "sonoda_1930" (園田 1930 方式) のみ
    kyusei_leap_profile: str = "sonoda_1930"
    # 時盤 (時家九星) を計算するか。時盤を使うかどうかは流派差がある
    # ため、計算自体の有効・無効を設定で切り替える (調査 #07 K11)。
    kyusei_hour_chart_enabled: bool = True
    # 時盤の子刻 (23 時台) の日付帰属: "next_day" (初期値) / "same_day"
    kyusei_hour_day_attribution: str = "next_day"
    # --- 九星気学 (Phase 23: 傾斜宮・方位判定) ---
    # 傾斜宮の同星特例プロファイル: "centered" (初期値) /
    # "opposite_home_palace" / "gender_specific"
    kyusei_keisha_profile: str = "centered"
    # 破の対象範囲: "palace" (宮全体・初期値) / "branch_30deg" (支の 30 度)
    kyusei_break_scope: str = "palace"
    # 月命殺・月命的殺の採用: "reference" (参考表示・初期値) /
    # "active" (凶方位に含める) / "disabled" (判定しない)
    kyusei_getsumei_satsu_mode: str = "reference"
    # 定位対冲の扱い: "reference" (検出のみ・初期値) /
    # "bad" (凶方位に含める) / "disabled" (検出しない)
    kyusei_position_opposition_mode: str = "reference"
    # 最大吉方・小吉方の判定で「吉」に含める五行関係 (初期値: 生気・
    # 比和・退気。園田 1934 の評価)。流派で差があるため設定化する。
    kyusei_kippou_favorable_relations: tuple[str, ...] = ("生気", "比和", "退気")
    # 最大吉方に月命星の観点を使うか。False の場合は最大吉方を
    # 成立させず、本命星のみの吉はすべて小吉方として返す。
    kyusei_kippou_use_getsumei: bool = True
    # --- 数秘術 (Phase 25) ---
    # マスターナンバーとして還元を止める数の集合 (初期値: 11・22・33)。
    # 流派差が大きいため集合自体を設定にする ({11, 22} のみ、空集合で
    # 一切保持しない、も選べる)。検証は 2 桁の重複なしであることのみ。
    numerology_master_numbers: tuple[int, ...] = (11, 22, 33)
    # マスター保持の段階: "components" (初期値) / "final_only" /
    # "all_stages"。詳細は NUMEROLOGY_MASTER_RETENTION_SCOPES の説明。
    numerology_master_retention_scope: str = "components"
    # カルミックデットの検出範囲: "final_and_pinnacles" (初期値) /
    # "final" / "all"
    numerology_karmic_debt_scope: str = "final_and_pinnacles"
    # ライフパスの方式: "component" (個別還元・初期値) / "full_digits"
    numerology_life_path_method: str = "component"
    # 名前の文字変換表: "pythagorean" (初期値) / "chaldean"
    numerology_name_chart: str = "pythagorean"
    # 名前の合計方法: "per_part" (パーツ別・初期値) / "whole" (一括)
    numerology_name_reduction_method: str = "per_part"
    # Y の母音判定: "phonetic" (初期値) / "strict" / "always_vowel"
    numerology_y_vowel_policy: str = "phonetic"
    # パーソナルイヤーの切り替わり: "jan1" (初期値) / "birthday"
    numerology_personal_year_boundary: str = "jan1"
    # 周期数 (パーソナルイヤー等) でマスターナンバーを保持するか。
    # 初期値は False (周期数は 1〜9 に還元する)。
    numerology_cycle_master_retention: bool = False
    # 七政四余: 計算プロファイル (初期実装は清代後期の時憲書方式のみ)
    shichisei_profile: str = "qing_late_classical"
    # 七政四余: 羅睺・計都の交点計算方式 "true" (初期値) / "mean"
    shichisei_node_method: str = "true"
    # 七政四余: 羅睺が取る交点 "descending" (初期値・清代後期) / "ascending"。
    # 名称対応は時代で逆転する歴史があるため計算方式とは独立に持つ
    shichisei_rahu_node: str = "descending"
    # 七政四余: 月孛の遠地点方式 "mean" (初期値) / "osculating"
    shichisei_apogee_method: str = "mean"
    # 七政四余: 紫気モデル "datong_hongwu_1384" (初期値) / "disabled" /
    # "unresolved"。後二者では紫気の位置を返さない (判定保留)
    shichisei_ziqi_model: str = "datong_hongwu_1384"
    # 七政四余: 身宮方式 "moon_palace" (初期値) / "opposite_moon_palace"
    shichisei_body_palace_method: str = "moon_palace"
    # 七政四余: 出生時刻の基準 "civil_clock" (初期値) / "local_mean_time" /
    # "true_solar_time" / "shichen_direct"
    shichisei_time_basis: str = "civil_clock"
    # 七政四余: 二十八宿の距星カタログ (初期値は『儀象考成』1744)
    shichisei_mansion_catalog: str = "yixiang_kaocheng_1744"
    # 七政四余: エフェメリスファイルのディレクトリ。
    # None の場合は western_ephe_path の設定を引き継ぐ。
    shichisei_ephe_path: str | None = None
    # --- 七政四余 (Phase 28・判断規則) ---
    # 命主の決定方式: "degree_ruler" (命点の宿の度主・初期値) /
    # "palace_ruler" (命宮の宮主)
    shichisei_life_ruler_method: str = "degree_ruler"
    # 廟旺の規則セット: "sanchentongzai_general" (『三辰通載』総論系・
    # 初期値) のみ実装。"sanchentongzai_five_planets" (同書の五惑星
    # 別表) は未実装として明示的に拒否する
    shichisei_dignity_ruleset: str = "sanchentongzai_general"
    # 七強五弱の規則セット: "xingxue_dacheng" (『星学大成』系・初期値) /
    # "zhangguo_xingzong" (『張果星宗』系)
    shichisei_palace_strength_ruleset: str = "xingxue_dacheng"
    # --- 河洛命理 (Phase 30) ---
    # 計算プロファイル: "shiyingxuan_1632" (原典系・1632 年序刊、初期値)
    # のみ実装
    karaku_profile: str = "shiyingxuan_1632"
    # --- 奇門遁甲 (Phase 32) ---
    # 局数の決定方式: "chaibu" (拆補法・初期値) のみ実装。
    # "zhiyun" (置閏法) は境界規則が典籍で割れるため未実装として拒否する
    qimen_ju_method: str = "chaibu"
    # 命理レイヤーのプロファイル: "qimen_zhigui" (『奇門旨帰』系・
    # 年干=命主、初期値) のみ実装
    qimen_mingli_profile: str = "qimen_zhigui"
    # --- 大六壬 (Phase 33) ---
    # 貴人の起例プロファイル: "common" (通行俗例・初期値) のみ実装。
    # "kaoyuan" (『星歴考原』系定法) は未実装として拒否する
    liuren_guiren_profile: str = "common"
    # 昼夜の境界: "mao_you" (卯酉で切る・初期値) のみ実装。
    # "sunrise_sunset" (日出・日没方式) は未実装として拒否する
    liuren_day_night_boundary: str = "mao_you"
    # --- 演禽命理 (Phase 36) ---
    # 三元の暦年割当て: "explicit" (入力で明示した場合のみ三元を使う・
    # 初期値) のみ実装。"san_yuan_jiu_yun" (三元九運表の流用) は
    # 未実装として拒否する
    enkin_yuan_assignment: str = "explicit"
    # --- 六星占術 (Phase 37) ---
    # 星数の計算方式: "sexagenary_day" (出生日の六十干支番号・初期値) /
    # "fate_number" (運命数を入力として受ける方式)
    rokusei_star_number_method: str = "sexagenary_day"
    # 年の十二支の取り方: "jan_1" (現行方式・初期値) / "lichun" (旧方式)
    rokusei_year_boundary: str = "jan_1"
    # --- 0学占い (Phase 39) ---
    # 0学星座の出生年の切り替え日: "gregorian" (西暦の年区切り・
    # 初期値) のみ実装。"lichun" / "lunar_new_year" は年界が
    # 未確定のため未実装として拒否する
    zerogaku_year_boundary: str = "gregorian"

    def __post_init__(self) -> None:
        if self.zi_hour_mode not in ("A", "B1", "B2"):
            raise ValueError(f"unknown zi_hour_mode: {self.zi_hour_mode}")
        if self.true_solar_time not in ("none", "mean", "apparent"):
            raise ValueError(f"unknown true_solar_time: {self.true_solar_time}")
        if self.true_solar_time != "none" and self.longitude is None:
            raise ValueError("真太陽時補正には longitude が必要です (不明な場合は none を使うこと)")
        if self.solar_term_backend not in ("auto", "sxtwl", "approx"):
            raise ValueError(f"unknown solar_term_backend: {self.solar_term_backend}")
        # 後方互換 alias ("proportional") は正規名へ正規化してから検証する。
        self.luck_start_method = LUCK_START_METHOD_ALIASES.get(
            self.luck_start_method, self.luck_start_method
        )
        if self.luck_start_method not in LUCK_START_METHODS:
            raise ValueError(f"unknown luck_start_method: {self.luck_start_method}")
        if self.ziwei_year_boundary not in ZIWEI_YEAR_BOUNDARIES:
            raise ValueError(f"unknown ziwei_year_boundary: {self.ziwei_year_boundary}")
        if self.ziwei_leap_month_mode not in ZIWEI_LEAP_MONTH_MODES:
            raise ValueError(f"unknown ziwei_leap_month_mode: {self.ziwei_leap_month_mode}")
        if self.ziwei_fire_bell_mode not in ZIWEI_FIRE_BELL_MODES:
            raise ValueError(f"unknown ziwei_fire_bell_mode: {self.ziwei_fire_bell_mode}")
        if self.ziwei_sihua_profile not in ZIWEI_SIHUA_PROFILES:
            raise ValueError(f"unknown ziwei_sihua_profile: {self.ziwei_sihua_profile}")
        if self.ziwei_kuai_yue_profile not in ZIWEI_KUAI_YUE_PROFILES:
            raise ValueError(
                f"unknown/unimplemented ziwei_kuai_yue_profile: {self.ziwei_kuai_yue_profile} "
                "(初期実装は現代通行形 'modern' のみ)"
            )
        if self.ziwei_annual_sihua_basis not in ZIWEI_ANNUAL_SIHUA_BASES:
            raise ValueError(f"unknown ziwei_annual_sihua_basis: {self.ziwei_annual_sihua_basis}")
        if self.ziwei_sha_po_lang_scope not in ZIWEI_SHA_PO_LANG_SCOPES:
            raise ValueError(f"unknown ziwei_sha_po_lang_scope: {self.ziwei_sha_po_lang_scope}")
        if not isinstance(self.ziwei_sha_po_lang_sha_in_condition, bool):
            raise ValueError(
                f"ziwei_sha_po_lang_sha_in_condition must be bool: {self.ziwei_sha_po_lang_sha_in_condition!r}"
            )
        if self.sanmei_boundary_policy not in SANMEI_BOUNDARY_POLICIES:
            raise ValueError(f"unknown sanmei_boundary_policy: {self.sanmei_boundary_policy}")
        if self.sanmei_hidden_stem_profile in SANMEI_HIDDEN_STEM_PROFILES_UNIMPLEMENTED:
            raise ValueError(
                f"sanmei_hidden_stem_profile={self.sanmei_hidden_stem_profile!r} は未実装です "
                "(節入り日の数え方の境界表データが未確定のため。初期実装は 'takao' のみ)"
            )
        if self.sanmei_hidden_stem_profile not in SANMEI_HIDDEN_STEM_PROFILES:
            raise ValueError(
                f"unknown sanmei_hidden_stem_profile: {self.sanmei_hidden_stem_profile}"
            )
        if not isinstance(self.sanmei_companion_star, bool):
            raise ValueError(
                f"sanmei_companion_star must be bool: {self.sanmei_companion_star!r}"
            )
        if self.sanmei_luck_rounding not in SANMEI_LUCK_ROUNDINGS:
            raise ValueError(f"unknown sanmei_luck_rounding: {self.sanmei_luck_rounding}")
        if self.western_house_system not in WESTERN_HOUSE_SYSTEMS:
            raise ValueError(f"unknown western_house_system: {self.western_house_system}")
        if self.western_node_type not in WESTERN_NODE_TYPES:
            raise ValueError(f"unknown western_node_type: {self.western_node_type}")
        if self.western_orb_profile not in WESTERN_ORB_PROFILES:
            raise ValueError(f"unknown western_orb_profile: {self.western_orb_profile}")
        if not isinstance(self.western_pof_night_reversal, bool):
            raise ValueError(
                f"western_pof_night_reversal must be bool: {self.western_pof_night_reversal!r}"
            )
        if not isinstance(self.western_allow_house_fallback, bool):
            raise ValueError(
                f"western_allow_house_fallback must be bool: {self.western_allow_house_fallback!r}"
            )
        if self.western_triplicity_system in WESTERN_TRIPLICITY_SYSTEMS_UNIMPLEMENTED:
            raise ValueError(
                f"western_triplicity_system={self.western_triplicity_system!r} は未実装です "
                "(方式の表が未確定のため。初期実装は 'dorotheus' のみ)"
            )
        if self.western_triplicity_system not in WESTERN_TRIPLICITY_SYSTEMS:
            raise ValueError(
                f"unknown western_triplicity_system: {self.western_triplicity_system}"
            )
        if self.western_solar_relation_profile not in WESTERN_SOLAR_RELATION_PROFILES:
            raise ValueError(
                f"unknown western_solar_relation_profile: {self.western_solar_relation_profile}"
            )
        if self.western_solar_arc_method not in WESTERN_SOLAR_ARC_METHODS:
            raise ValueError(
                f"unknown western_solar_arc_method: {self.western_solar_arc_method}"
            )
        if not isinstance(self.western_transit_orb, (int, float)) or isinstance(
            self.western_transit_orb, bool
        ):
            raise ValueError(
                f"western_transit_orb must be a number: {self.western_transit_orb!r}"
            )
        if self.western_transit_orb < 0:
            raise ValueError(
                f"western_transit_orb must be >= 0: {self.western_transit_orb}"
            )
        if self.vedic_ayanamsha not in VEDIC_AYANAMSHA_MODES:
            raise ValueError(f"unknown vedic_ayanamsha: {self.vedic_ayanamsha}")
        if self.vedic_node_type not in VEDIC_NODE_TYPES:
            raise ValueError(f"unknown vedic_node_type: {self.vedic_node_type}")
        if self.vedic_dasha_balance_method not in VEDIC_DASHA_BALANCE_METHODS:
            raise ValueError(
                f"unknown vedic_dasha_balance_method: {self.vedic_dasha_balance_method}"
            )
        if self.vedic_dasha_year_model not in VEDIC_DASHA_YEAR_MODELS:
            raise ValueError(
                f"unknown vedic_dasha_year_model: {self.vedic_dasha_year_model}"
            )
        if self.vedic_node_aspect in VEDIC_NODE_ASPECT_MODES_UNIMPLEMENTED:
            raise ValueError(
                f"vedic_node_aspect={self.vedic_node_aspect!r} は未実装です "
                "(ラーフ・ケートゥのアスペクト方式は流派差が大きく未確定のため。"
                "初期仕様は 'none' のみ。E.L.I.S. 調査 #05 §6-12)"
            )
        if self.vedic_node_aspect not in VEDIC_NODE_ASPECT_MODES:
            raise ValueError(f"unknown vedic_node_aspect: {self.vedic_node_aspect}")
        if self.sukuyo_month_table_profile not in SUKUYO_MONTH_TABLE_PROFILES:
            raise ValueError(
                f"unknown sukuyo_month_table_profile: {self.sukuyo_month_table_profile}"
            )
        if self.sukuyo_distance_method not in SUKUYO_DISTANCE_METHODS:
            raise ValueError(
                f"unknown sukuyo_distance_method: {self.sukuyo_distance_method}"
            )
        if self.kyusei_jiazi_cutoff not in KYUSEI_JIAZI_CUTOFFS:
            raise ValueError(
                f"unknown kyusei_jiazi_cutoff: {self.kyusei_jiazi_cutoff}"
            )
        if self.kyusei_day_boundary not in KYUSEI_DAY_BOUNDARIES:
            raise ValueError(
                f"unknown kyusei_day_boundary: {self.kyusei_day_boundary}"
            )
        if self.kyusei_leap_profile not in KYUSEI_LEAP_PROFILES:
            raise ValueError(
                f"unknown kyusei_leap_profile: {self.kyusei_leap_profile} "
                "(初期実装は園田 1930 方式 'sonoda_1930' のみ)"
            )
        if not isinstance(self.kyusei_hour_chart_enabled, bool):
            raise ValueError(
                f"kyusei_hour_chart_enabled must be bool: {self.kyusei_hour_chart_enabled!r}"
            )
        if self.kyusei_hour_day_attribution not in KYUSEI_HOUR_DAY_ATTRIBUTIONS:
            raise ValueError(
                f"unknown kyusei_hour_day_attribution: {self.kyusei_hour_day_attribution}"
            )
        if self.kyusei_keisha_profile not in KYUSEI_KEISHA_PROFILES:
            raise ValueError(
                f"unknown kyusei_keisha_profile: {self.kyusei_keisha_profile}"
            )
        if self.kyusei_break_scope not in KYUSEI_BREAK_SCOPES:
            raise ValueError(
                f"unknown kyusei_break_scope: {self.kyusei_break_scope}"
            )
        if self.kyusei_getsumei_satsu_mode not in KYUSEI_GETSUMEI_SATSU_MODES:
            raise ValueError(
                f"unknown kyusei_getsumei_satsu_mode: {self.kyusei_getsumei_satsu_mode}"
            )
        if self.kyusei_position_opposition_mode not in KYUSEI_POSITION_OPPOSITION_MODES:
            raise ValueError(
                f"unknown kyusei_position_opposition_mode: "
                f"{self.kyusei_position_opposition_mode}"
            )
        if (
            not self.kyusei_kippou_favorable_relations
            or any(
                r not in KYUSEI_RELATION_NAMES
                for r in self.kyusei_kippou_favorable_relations
            )
        ):
            raise ValueError(
                f"unknown kyusei_kippou_favorable_relations: "
                f"{self.kyusei_kippou_favorable_relations}"
            )
        if not isinstance(self.kyusei_kippou_use_getsumei, bool):
            raise ValueError(
                f"kyusei_kippou_use_getsumei must be bool: "
                f"{self.kyusei_kippou_use_getsumei!r}"
            )
        masters = self.numerology_master_numbers
        if (
            not isinstance(masters, tuple)
            or any(
                not isinstance(m, int) or isinstance(m, bool) or not 10 <= m <= 99
                for m in masters
            )
            or len(set(masters)) != len(masters)
        ):
            raise ValueError(
                f"numerology_master_numbers must be a tuple of unique "
                f"two-digit ints: {masters!r}"
            )
        if (
            self.numerology_master_retention_scope
            not in NUMEROLOGY_MASTER_RETENTION_SCOPES
        ):
            raise ValueError(
                f"unknown numerology_master_retention_scope: "
                f"{self.numerology_master_retention_scope}"
            )
        if self.numerology_karmic_debt_scope not in NUMEROLOGY_KARMIC_DEBT_SCOPES:
            raise ValueError(
                f"unknown numerology_karmic_debt_scope: "
                f"{self.numerology_karmic_debt_scope}"
            )
        if self.numerology_life_path_method not in NUMEROLOGY_LIFE_PATH_METHODS:
            raise ValueError(
                f"unknown numerology_life_path_method: "
                f"{self.numerology_life_path_method}"
            )
        if self.numerology_name_chart not in NUMEROLOGY_NAME_CHARTS:
            raise ValueError(
                f"unknown numerology_name_chart: {self.numerology_name_chart}"
            )
        if (
            self.numerology_name_reduction_method
            not in NUMEROLOGY_NAME_REDUCTION_METHODS
        ):
            raise ValueError(
                f"unknown numerology_name_reduction_method: "
                f"{self.numerology_name_reduction_method}"
            )
        if self.numerology_y_vowel_policy not in NUMEROLOGY_Y_VOWEL_POLICIES:
            raise ValueError(
                f"unknown numerology_y_vowel_policy: "
                f"{self.numerology_y_vowel_policy}"
            )
        if (
            self.numerology_personal_year_boundary
            not in NUMEROLOGY_PERSONAL_YEAR_BOUNDARIES
        ):
            raise ValueError(
                f"unknown numerology_personal_year_boundary: "
                f"{self.numerology_personal_year_boundary}"
            )
        if not isinstance(self.numerology_cycle_master_retention, bool):
            raise ValueError(
                f"numerology_cycle_master_retention must be bool: "
                f"{self.numerology_cycle_master_retention!r}"
            )
        if self.shichisei_profile not in SHICHISEI_PROFILES:
            raise ValueError(
                f"unknown/unimplemented shichisei_profile: {self.shichisei_profile} "
                "(初期実装は清代後期の時憲書方式 'qing_late_classical' のみ)"
            )
        if self.shichisei_node_method not in SHICHISEI_NODE_METHODS:
            raise ValueError(
                f"unknown shichisei_node_method: {self.shichisei_node_method}"
            )
        if self.shichisei_rahu_node not in SHICHISEI_RAHU_NODES:
            raise ValueError(
                f"unknown shichisei_rahu_node: {self.shichisei_rahu_node}"
            )
        if self.shichisei_apogee_method not in SHICHISEI_APOGEE_METHODS:
            raise ValueError(
                f"unknown shichisei_apogee_method: {self.shichisei_apogee_method}"
            )
        if self.shichisei_ziqi_model not in SHICHISEI_ZIQI_MODELS:
            raise ValueError(
                f"unknown shichisei_ziqi_model: {self.shichisei_ziqi_model}"
            )
        if self.shichisei_body_palace_method not in SHICHISEI_BODY_PALACE_METHODS:
            raise ValueError(
                f"unknown shichisei_body_palace_method: "
                f"{self.shichisei_body_palace_method}"
            )
        if self.shichisei_time_basis not in SHICHISEI_TIME_BASES:
            raise ValueError(
                f"unknown shichisei_time_basis: {self.shichisei_time_basis}"
            )
        if self.shichisei_mansion_catalog not in SHICHISEI_MANSION_CATALOGS:
            raise ValueError(
                f"unknown shichisei_mansion_catalog: {self.shichisei_mansion_catalog}"
            )
        if self.shichisei_life_ruler_method not in SHICHISEI_LIFE_RULER_METHODS:
            raise ValueError(
                f"unknown shichisei_life_ruler_method: "
                f"{self.shichisei_life_ruler_method}"
            )
        if (
            self.shichisei_dignity_ruleset
            in SHICHISEI_DIGNITY_RULESETS_UNIMPLEMENTED
        ):
            raise ValueError(
                f"shichisei_dignity_ruleset={self.shichisei_dignity_ruleset!r} "
                "は未実装です (『三辰通載』の五惑星別表は総論系と配置が異なる"
                "併存表であり、ルールセットの枠のみ用意した。初期実装は "
                "'sanchentongzai_general' のみ)"
            )
        if self.shichisei_dignity_ruleset not in SHICHISEI_DIGNITY_RULESETS:
            raise ValueError(
                f"unknown shichisei_dignity_ruleset: "
                f"{self.shichisei_dignity_ruleset}"
            )
        if (
            self.shichisei_palace_strength_ruleset
            not in SHICHISEI_PALACE_STRENGTH_RULESETS
        ):
            raise ValueError(
                f"unknown shichisei_palace_strength_ruleset: "
                f"{self.shichisei_palace_strength_ruleset}"
            )
        if self.karaku_profile not in KARAKU_PROFILES:
            raise ValueError(
                f"unknown karaku_profile: {self.karaku_profile} "
                "(初期実装は原典系 'shiyingxuan_1632' のみ)"
            )
        if self.qimen_ju_method in QIMEN_JU_METHODS_UNIMPLEMENTED:
            raise ValueError(
                f"qimen_ju_method={self.qimen_ju_method!r} は未実装です "
                "(置閏法は境界規則が典籍で割れるため、プロファイル名のみ"
                "登録し推測で実装しない。初期実装は拆補法 'chaibu' のみ)"
            )
        if self.qimen_ju_method not in QIMEN_JU_METHODS:
            raise ValueError(
                f"unknown qimen_ju_method: {self.qimen_ju_method}"
            )
        if self.qimen_mingli_profile not in QIMEN_MINGLI_PROFILES:
            raise ValueError(
                f"unknown/unimplemented qimen_mingli_profile: "
                f"{self.qimen_mingli_profile} "
                "(初期実装は『奇門旨帰』系 'qimen_zhigui' のみ)"
            )
        if self.liuren_guiren_profile in LIUREN_GUIREN_PROFILES_UNIMPLEMENTED:
            raise ValueError(
                f"liuren_guiren_profile={self.liuren_guiren_profile!r} は未実装です "
                "(『星歴考原』系の定法は俗例と昼夜の貴人が入れ替わる別方式であり、"
                "プロファイル名のみ登録し混用しない。初期実装は通行俗例 "
                "'common' のみ)"
            )
        if self.liuren_guiren_profile not in LIUREN_GUIREN_PROFILES:
            raise ValueError(
                f"unknown liuren_guiren_profile: {self.liuren_guiren_profile}"
            )
        if (
            self.liuren_day_night_boundary
            in LIUREN_DAY_NIGHT_BOUNDARIES_UNIMPLEMENTED
        ):
            raise ValueError(
                f"liuren_day_night_boundary={self.liuren_day_night_boundary!r} "
                "は未実装です (日出・日没方式は出生地の緯度経度と日出没計算が"
                "必要なため、プロファイル名のみ登録する。初期実装は卯酉境界 "
                "'mao_you' のみ)"
            )
        if self.liuren_day_night_boundary not in LIUREN_DAY_NIGHT_BOUNDARIES:
            raise ValueError(
                f"unknown liuren_day_night_boundary: "
                f"{self.liuren_day_night_boundary}"
            )
        if (
            self.enkin_yuan_assignment
            in ENKIN_YUAN_ASSIGNMENTS_UNIMPLEMENTED
        ):
            raise ValueError(
                f"enkin_yuan_assignment={self.enkin_yuan_assignment!r} "
                "は未実装です (三元の暦年割当ては基準年が未確定であり、"
                "一般の三元九運表の流用は承認されていないため、プロファイル"
                "名のみ登録する。初期実装は入力で明示する 'explicit' のみ)"
            )
        if self.enkin_yuan_assignment not in ENKIN_YUAN_ASSIGNMENTS:
            raise ValueError(
                f"unknown enkin_yuan_assignment: "
                f"{self.enkin_yuan_assignment}"
            )
        if self.rokusei_star_number_method not in ROKUSEI_STAR_NUMBER_METHODS:
            raise ValueError(
                f"unknown rokusei_star_number_method: "
                f"{self.rokusei_star_number_method}"
            )
        if self.rokusei_year_boundary not in ROKUSEI_YEAR_BOUNDARIES:
            raise ValueError(
                f"unknown rokusei_year_boundary: "
                f"{self.rokusei_year_boundary}"
            )
        if self.zerogaku_year_boundary in ZEROGAKU_YEAR_BOUNDARIES_UNIMPLEMENTED:
            raise ValueError(
                f"zerogaku_year_boundary={self.zerogaku_year_boundary!r} "
                "は未実装です (0学星座の出生年の切り替え日は公開資料では"
                "未確定であり、立春・旧暦年始のいずれとも断定できない"
                "ため、プロファイル名のみ登録する。初期実装は西暦の"
                "年区切り 'gregorian' のみ)"
            )
        if self.zerogaku_year_boundary not in ZEROGAKU_YEAR_BOUNDARIES:
            raise ValueError(
                f"unknown zerogaku_year_boundary: "
                f"{self.zerogaku_year_boundary}"
            )
