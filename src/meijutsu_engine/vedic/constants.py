"""インド占星術 (ジョーティシャ) の定数表 (Phase 17)。

サイン・グラハ・ナクシャトラ・アヤナムシャ・分割図 (ヴァルガ) の対応表。
表の出典は E.L.I.S. 調査 #05 (notes/elis_research_05_vedic_astrology.md)。
基本プロファイルはパラシャラ / サイデリアル / Lahiri / 平均ノード
(同調査 §0-1 の初期採用)。
"""
from __future__ import annotations

# サイン (ラーシ) は西洋占星術と同じ黄道 12 サインの並び・英語名を使う。
# サイン番号 (インデックス) は牡羊座 = 0 〜 魚座 = 11 で保持する。
from ..western.constants import SIGN_NAMES_JA, SIGNS

__all__ = [
    "SIGNS",
    "SIGN_NAMES_JA",
    "GRAHAS",
    "CLASSICAL_GRAHAS",
    "GRAHA_NAMES_JA",
    "GRAHA_NAMES_SANSKRIT",
    "AYANAMSHA_SWE_IDS",
    "NAKSHATRAS",
    "NAKSHATRA_NAMES_JA",
    "SIGN_MODALITIES",
    "SIGN_ELEMENTS",
    "TRIMSAMSA_ODD",
    "TRIMSAMSA_EVEN",
    "SIGN_LORDS",
    "DASHA_ORDER",
    "DASHA_YEARS",
    "DASHA_TOTAL_YEARS",
    "EXALTATION_SIGNS",
    "OWN_SIGNS",
    "MOOLATRIKONA_RANGES",
    "NATURAL_RELATIONS",
    "COMBUSTION_ORBS",
    "GRAHA_ASPECT_OFFSETS",
    "WAR_PLANETS",
]

# ---------------------------------------------------------------------------
# グラハ (天体)。古典 7 惑星 + ラーフ / ケートゥ (月ノード) の 9 グラハが
# パラシャラの基本対象。外惑星 (天王星・海王星・冥王星) は伝統的な
# 判定体系に含まれないため、初期仕様では保持もしない (E.L.I.S. 調査 #05
# §2-1)。ケートゥはラーフ + 180 度で求める (同 §2-2)。
# ---------------------------------------------------------------------------
GRAHAS = (
    "sun",
    "moon",
    "mars",
    "mercury",
    "jupiter",
    "venus",
    "saturn",
    "rahu",
    "ketu",
)
# エフェメリスから直接位置を取る 7 惑星 (ラーフはノード、ケートゥは対点)
CLASSICAL_GRAHAS = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")
GRAHA_NAMES_JA = {
    "sun": "太陽",
    "moon": "月",
    "mars": "火星",
    "mercury": "水星",
    "jupiter": "木星",
    "venus": "金星",
    "saturn": "土星",
    "rahu": "ラーフ",
    "ketu": "ケートゥ",
}
GRAHA_NAMES_SANSKRIT = {
    "sun": "surya",
    "moon": "chandra",
    "mars": "mangala",
    "mercury": "budha",
    "jupiter": "guru",
    "venus": "shukra",
    "saturn": "shani",
    "rahu": "rahu",
    "ketu": "ketu",
}

# ---------------------------------------------------------------------------
# アヤナムシャ -> Swiss Ephemeris のサイデリアルモード ID。
# - "lahiri" (ID 1): チトラー (Spica) 基準。インド暦改革委員会に由来し、
#   現代ジョーティシャの初期採用 (E.L.I.S. 調査 #05 §1-2)。
# - "raman" (ID 3): B. V. Raman 系。
# - "krishnamurti" (ID 5): KP 占星術。
# - "fagan_bradley" (ID 0): 西洋サイデリアル。
# アヤナムシャは日時に依存して変化する値であり、固定値で差し引くことは
# しない。値は計算時点ごとにライブラリから取得する (同 §1-3)。
# ---------------------------------------------------------------------------
AYANAMSHA_SWE_IDS = {
    "fagan_bradley": 0,
    "lahiri": 1,
    "raman": 3,
    "krishnamurti": 5,
}

# ---------------------------------------------------------------------------
# 27 ナクシャトラ (E.L.I.S. 調査 #05 §4-2 の表)。
# サイデリアル黄道を 27 等分 (各 13 度 20 分 = 48000 秒角) し、
# 牡羊座 0 度から始まる。各ナクシャトラは 4 パダ (各 3 度 20 分)。
# 境界は左閉右開: 13 度 20 分ちょうどは Ashwini ではなく Bharani。
# 支配惑星はヴィムショッタリ・ダシャーの順序と一致する
# (Ketu → Venus → Sun → Moon → Mars → Rahu → Jupiter → Saturn →
# Mercury の 9 周期 × 3)。
# (名前, 支配惑星) の並びで、インデックス × 13 度 20 分が開始黄経。
# ---------------------------------------------------------------------------
NAKSHATRAS = (
    ("ashwini", "ketu"),
    ("bharani", "venus"),
    ("krittika", "sun"),
    ("rohini", "moon"),
    ("mrigashira", "mars"),
    ("ardra", "rahu"),
    ("punarvasu", "jupiter"),
    ("pushya", "saturn"),
    ("ashlesha", "mercury"),
    ("magha", "ketu"),
    ("purva_phalguni", "venus"),
    ("uttara_phalguni", "sun"),
    ("hasta", "moon"),
    ("chitra", "mars"),
    ("swati", "rahu"),
    ("vishakha", "jupiter"),
    ("anuradha", "saturn"),
    ("jyeshtha", "mercury"),
    ("mula", "ketu"),
    ("purva_ashadha", "venus"),
    ("uttara_ashadha", "sun"),
    ("shravana", "moon"),
    ("dhanishta", "mars"),
    ("shatabhisha", "rahu"),
    ("purva_bhadrapada", "jupiter"),
    ("uttara_bhadrapada", "saturn"),
    ("revati", "mercury"),
)
NAKSHATRA_NAMES_JA = {
    "ashwini": "アシュヴィニー",
    "bharani": "バラニー",
    "krittika": "クリッティカー",
    "rohini": "ローヒニー",
    "mrigashira": "ムリガシラー",
    "ardra": "アールドラー",
    "punarvasu": "プナルヴァス",
    "pushya": "プシュヤ",
    "ashlesha": "アーシュレーシャー",
    "magha": "マガー",
    "purva_phalguni": "プールヴァ・パールグニー",
    "uttara_phalguni": "ウッタラ・パールグニー",
    "hasta": "ハスタ",
    "chitra": "チトラー",
    "swati": "スヴァーティー",
    "vishakha": "ヴィシャーカー",
    "anuradha": "アヌラーダー",
    "jyeshtha": "ジェーシュター",
    "mula": "ムーラ",
    "purva_ashadha": "プールヴァ・アーシャーダー",
    "uttara_ashadha": "ウッタラ・アーシャーダー",
    "shravana": "シュラヴァナ",
    "dhanishta": "ダニシュター",
    "shatabhisha": "シャタビシャー",
    "purva_bhadrapada": "プールヴァ・バードラパダー",
    "uttara_bhadrapada": "ウッタラ・バードラパダー",
    "revati": "レーヴァティー",
}

# ---------------------------------------------------------------------------
# サインの性質。インデックス mod 3 / mod 4 で機械的に決まる。
# - modality: 0 = 可動 (牡羊・蟹・天秤・山羊) / 1 = 固定 (牡牛・獅子・
#   蠍・水瓶) / 2 = 柔軟 (双子・乙女・射手・魚)
# - element: 0 = 火 / 1 = 地 / 2 = 風 / 3 = 水
# 「奇数サイン / 偶数サイン」は牡羊座を第 1 サインとする数え方で、
# インデックスが偶数 (0, 2, 4...) のサインが奇数サインになる。
# ---------------------------------------------------------------------------
SIGN_MODALITIES = ("movable", "fixed", "dual")
SIGN_ELEMENTS = ("fire", "earth", "air", "water")

# ---------------------------------------------------------------------------
# D30 (トリムシャムシャ) の不均等分割 (E.L.I.S. 調査 #05 §3-3)。
# 均等 30 分割ではなく、サイン内の区間ごとに支配惑星のサインへ対応させる。
# (開始秒角, 終了秒角, 対応サインのインデックス) の表。区間は左閉右開。
# - 奇数サイン: 0〜5 度=火星 (牡羊) / 5〜10 度=土星 (水瓶) /
#   10〜18 度=木星 (射手) / 18〜25 度=水星 (双子) / 25〜30 度=金星 (牡牛)
# - 偶数サイン: 幅と順序を逆転させる。0〜5 度=金星 (天秤) /
#   5〜12 度=水星 (乙女) / 12〜20 度=木星 (魚) / 20〜25 度=土星 (山羊) /
#   25〜30 度=火星 (蠍)
# ---------------------------------------------------------------------------
TRIMSAMSA_ODD = (
    (0, 5 * 3600, 0),          # 火星 -> 牡羊座
    (5 * 3600, 10 * 3600, 10),   # 土星 -> 水瓶座
    (10 * 3600, 18 * 3600, 8),   # 木星 -> 射手座
    (18 * 3600, 25 * 3600, 2),   # 水星 -> 双子座
    (25 * 3600, 30 * 3600, 1),   # 金星 -> 牡牛座
)
TRIMSAMSA_EVEN = (
    (0, 5 * 3600, 6),            # 金星 -> 天秤座
    (5 * 3600, 12 * 3600, 5),    # 水星 -> 乙女座
    (12 * 3600, 20 * 3600, 11),  # 木星 -> 魚座
    (20 * 3600, 25 * 3600, 9),   # 土星 -> 山羊座
    (25 * 3600, 30 * 3600, 7),   # 火星 -> 蠍座
)

# ---------------------------------------------------------------------------
# サインの支配星 (古典ルーラー)。インデックスはサイン番号 (牡羊座 = 0)。
# ハウス支配星 (バーヴェーシャ) の導出と星座交換の判定に使う
# (E.L.I.S. 調査 #05 §6)。
# ---------------------------------------------------------------------------
SIGN_LORDS = (
    "mars",     # 0 牡羊座
    "venus",    # 1 牡牛座
    "mercury",  # 2 双子座
    "moon",     # 3 蟹座
    "sun",      # 4 獅子座
    "mercury",  # 5 乙女座
    "venus",    # 6 天秤座
    "mars",     # 7 蠍座
    "jupiter",  # 8 射手座
    "saturn",   # 9 山羊座
    "saturn",   # 10 水瓶座
    "jupiter",  # 11 魚座
)

# ---------------------------------------------------------------------------
# ヴィムショッタリ・ダシャー (Phase 18)。配分表と順序は
# E.L.I.S. 調査 #05 §5-1 の確定表 (合計 120 年)。
# ナクシャトラの支配惑星はこの順序 (Ketu から始まる 9 周期) と一致する。
# ---------------------------------------------------------------------------
DASHA_ORDER = (
    "ketu",
    "venus",
    "sun",
    "moon",
    "mars",
    "rahu",
    "jupiter",
    "saturn",
    "mercury",
)
DASHA_YEARS = {
    "ketu": 7,
    "venus": 20,
    "sun": 6,
    "moon": 10,
    "mars": 7,
    "rahu": 18,
    "jupiter": 16,
    "saturn": 19,
    "mercury": 17,
}
DASHA_TOTAL_YEARS = 120  # = sum(DASHA_YEARS.values())

# ---------------------------------------------------------------------------
# 惑星の基礎状態 (Phase 18・E.L.I.S. 調査 #05 §6-6)。
# 高揚 (ウッチャ) のサイン。減衰 (ニーチャ) はその反対サイン (+6)。
# ラーフ・ケートゥにはディグニティの表は無いため対象外。
# ---------------------------------------------------------------------------
EXALTATION_SIGNS = {
    "sun": 0,      # 牡羊座
    "moon": 1,     # 牡牛座
    "mars": 9,     # 山羊座
    "mercury": 5,  # 乙女座
    "jupiter": 3,  # 蟹座
    "venus": 11,   # 魚座
    "saturn": 6,   # 天秤座
}
# 自宮 (スワクシェートラ) のサイン (複数ある惑星はタプルで全て持つ)
OWN_SIGNS = {
    "sun": (4,),        # 獅子座
    "moon": (3,),       # 蟹座
    "mars": (0, 7),     # 牡羊座・蠍座
    "mercury": (2, 5),  # 双子座・乙女座
    "jupiter": (8, 11), # 射手座・魚座
    "venus": (1, 6),    # 牡牛座・天秤座
    "saturn": (9, 10),  # 山羊座・水瓶座
}
# ムーラトリコーナ: (サイン, 開始度数, 終了度数)。範囲は [開始, 終了)。
# 彼女提示の範囲表 (同 §6-6)。月・水星などは伝承・表によって範囲が
# 異なることがあるため、採用候補の表として保持し、底本の固定は残件
# (同 §6-6 の注意)。サイン単位ではなく度数範囲で判定する。
MOOLATRIKONA_RANGES = {
    "sun": (4, 0.0, 20.0),      # 獅子座 0〜20 度
    "moon": (1, 4.0, 30.0),     # 牡牛座 4〜30 度
    "mars": (0, 0.0, 12.0),     # 牡羊座 0〜12 度
    "mercury": (5, 16.0, 20.0), # 乙女座 16〜20 度
    "jupiter": (8, 0.0, 10.0),  # 射手座 0〜10 度
    "venus": (6, 0.0, 15.0),    # 天秤座 0〜15 度
    "saturn": (10, 0.0, 20.0),  # 水瓶座 0〜20 度
}

# ---------------------------------------------------------------------------
# 自然的友好関係 (Phase 18・E.L.I.S. 調査 #05 §6-7 の表)。
# NATURAL_RELATIONS[planet][other] = "friend" / "enemy" / "neutral"。
# 自分自身への関係は持たない (判定対象外)。
# ---------------------------------------------------------------------------
NATURAL_RELATIONS = {
    "sun": {
        "moon": "friend", "mars": "friend", "mercury": "neutral",
        "jupiter": "friend", "venus": "enemy", "saturn": "enemy",
    },
    "moon": {
        "sun": "friend", "mars": "neutral", "mercury": "friend",
        "jupiter": "neutral", "venus": "neutral", "saturn": "neutral",
    },
    "mars": {
        "sun": "friend", "moon": "friend", "mercury": "enemy",
        "jupiter": "friend", "venus": "neutral", "saturn": "neutral",
    },
    "mercury": {
        "sun": "friend", "moon": "enemy", "mars": "neutral",
        "jupiter": "neutral", "venus": "friend", "saturn": "neutral",
    },
    "jupiter": {
        "sun": "friend", "moon": "friend", "mars": "friend",
        "mercury": "enemy", "venus": "enemy", "saturn": "neutral",
    },
    "venus": {
        "sun": "enemy", "moon": "enemy", "mars": "neutral",
        "mercury": "friend", "jupiter": "neutral", "saturn": "friend",
    },
    "saturn": {
        "sun": "enemy", "moon": "enemy", "mars": "enemy",
        "mercury": "friend", "jupiter": "neutral", "venus": "friend",
    },
}

# ---------------------------------------------------------------------------
# 燃焼 (アスタ) の惑星別閾値 (度・Phase 18・E.L.I.S. 調査 #05 §6-10)。
# 太陽との黄経離角がこの値「未満」で燃焼とする。代表的な閾値の一例であり、
# 惑星ごとに異なり、順行・逆行で別閾値を設ける方式もある (同 §6-10)。
# 採用プロファイルの閾値として保持し、唯一の基準とは扱わない。
# ---------------------------------------------------------------------------
COMBUSTION_ORBS = {
    "moon": 12.0,
    "mars": 17.0,
    "mercury": 14.0,
    "jupiter": 11.0,
    "venus": 10.0,
    "saturn": 15.0,
}

# ---------------------------------------------------------------------------
# グラハ・ドリシュティ (パラシャラ式アスペクト・Phase 18・
# E.L.I.S. 調査 #05 §6-12)。サイン単位で、自分のサインを 1 として
# 数えたアスペクト先の番号。全惑星が 7 番目を見て、火星・木星・土星に
# 特殊アスペクトがある。ラーフ・ケートゥはパラシャラの基本規則では
# 対象外 (同 §6-12 の分岐点。設定 vedic_node_aspect は枠のみで、
# 方式が未確定のため有効値は "none" のみ)。
# ---------------------------------------------------------------------------
GRAHA_ASPECT_OFFSETS = {
    "sun": (7,),
    "moon": (7,),
    "mars": (4, 7, 8),
    "mercury": (7,),
    "jupiter": (5, 7, 9),
    "venus": (7,),
    "saturn": (3, 7, 10),
}

# 惑星戦争 (グラハ・ユッダ) の対象惑星 (Phase 18・同 §6-11)。
# 太陽・月・ラーフ・ケートゥは対象から除外する。
WAR_PLANETS = ("mars", "mercury", "jupiter", "venus", "saturn")
