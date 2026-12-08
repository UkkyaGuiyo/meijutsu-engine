"""西洋占星術の定数表 (Phase 14 / Phase 15)。

サイン・天体・ルーラーシップ・ディグニティ・アスペクト・オーブの対応表。
表の出典は E.L.I.S. 調査 #04 (notes/elis_research_04_western_astrology.md)。
ディグニティ表は古典 7 天体を対象とした一般的な伝統表 (同調査 §6-1)。
Phase 15 でトリプリシティ (ドロテウス方式・§6-2)、ターム (エジプト式・
§6-3)、フェイス (カイデアン順序・§6-4)、太陽との関係の閾値 (§6-6) を追加。
"""
from __future__ import annotations

# ---------------------------------------------------------------------------
# サイン (黄経 0 度から 30 度刻み。境界は半開区間 [開始, 終了) で割り当てる。
# 「次のサインとみなす」等の 5 度ルールは計算上のサイン所属には適用しない)
# ---------------------------------------------------------------------------
SIGNS = (
    "aries",
    "taurus",
    "gemini",
    "cancer",
    "leo",
    "virgo",
    "libra",
    "scorpio",
    "sagittarius",
    "capricorn",
    "aquarius",
    "pisces",
)
SIGN_NAMES_JA = {
    "aries": "牡羊座",
    "taurus": "牡牛座",
    "gemini": "双子座",
    "cancer": "蟹座",
    "leo": "獅子座",
    "virgo": "乙女座",
    "libra": "天秤座",
    "scorpio": "蠍座",
    "sagittarius": "射手座",
    "capricorn": "山羊座",
    "aquarius": "水瓶座",
    "pisces": "魚座",
}

# ---------------------------------------------------------------------------
# 計算対象の天体 (基本 10 天体)。並びは黄道上の伝統的な序列
# (太陽・月・水星・金星・火星・木星・土星・天王星・海王星・冥王星)。
# ---------------------------------------------------------------------------
BODIES = (
    "sun",
    "moon",
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "uranus",
    "neptune",
    "pluto",
)
BODY_NAMES_JA = {
    "sun": "太陽",
    "moon": "月",
    "mercury": "水星",
    "venus": "金星",
    "mars": "火星",
    "jupiter": "木星",
    "saturn": "土星",
    "uranus": "天王星",
    "neptune": "海王星",
    "pluto": "冥王星",
    "north_node": "月北ノード",
    "south_node": "月南ノード",
}
# 古典 7 天体 (伝統占星術の対象。ディグニティ判定はこちらを使う)
CLASSICAL_BODIES = ("sun", "moon", "mercury", "venus", "mars", "jupiter", "saturn")
# 太陽・月 (オーブのルミナリー加算の対象)
LUMINARIES = ("sun", "moon")

# ---------------------------------------------------------------------------
# ルーラーシップ
# ---------------------------------------------------------------------------
# 古典ルーラー (ディグニティ判定・相互受容の判定に使うのはこちら)
TRADITIONAL_RULERS = {
    "aries": "mars",
    "taurus": "venus",
    "gemini": "mercury",
    "cancer": "moon",
    "leo": "sun",
    "virgo": "mercury",
    "libra": "venus",
    "scorpio": "mars",
    "sagittarius": "jupiter",
    "capricorn": "saturn",
    "aquarius": "saturn",
    "pisces": "jupiter",
}
# 現代ルーラー。初期仕様では「保持だけして判定には使わない」
# (E.L.I.S. 調査 #04 §5-2 の推奨: 古典ルーラーを保持したうえで
# 現代ルーラーを追加する形に対応できるよう、データとして分離して持つ)。
MODERN_RULERS = {
    "scorpio": "pluto",
    "aquarius": "uranus",
    "pisces": "neptune",
}

# ---------------------------------------------------------------------------
# エッセンシャル・ディグニティ対応表 (E.L.I.S. 調査 #04 §6-1 の 12 サイン表)
# sign -> {"ruler": ドミサイル, "detriment": デトリメントの天体,
#          "exaltation": エグザルテーションの天体 or None,
#          "fall": フォールの天体 or None}
# ---------------------------------------------------------------------------
DIGNITY_TABLE = {
    "aries": {"ruler": "mars", "detriment": "venus", "exaltation": "sun", "fall": "saturn"},
    "taurus": {"ruler": "venus", "detriment": "mars", "exaltation": "moon", "fall": None},
    "gemini": {"ruler": "mercury", "detriment": "jupiter", "exaltation": None, "fall": None},
    "cancer": {"ruler": "moon", "detriment": "saturn", "exaltation": "jupiter", "fall": "mars"},
    "leo": {"ruler": "sun", "detriment": "saturn", "exaltation": None, "fall": None},
    "virgo": {"ruler": "mercury", "detriment": "jupiter", "exaltation": "mercury", "fall": "venus"},
    "libra": {"ruler": "venus", "detriment": "mars", "exaltation": "saturn", "fall": "sun"},
    "scorpio": {"ruler": "mars", "detriment": "venus", "exaltation": None, "fall": "moon"},
    "sagittarius": {"ruler": "jupiter", "detriment": "mercury", "exaltation": None, "fall": None},
    "capricorn": {"ruler": "saturn", "detriment": "moon", "exaltation": "mars", "fall": "jupiter"},
    "aquarius": {"ruler": "saturn", "detriment": "sun", "exaltation": None, "fall": None},
    "pisces": {"ruler": "jupiter", "detriment": "mercury", "exaltation": "venus", "fall": "mercury"},
}

# ---------------------------------------------------------------------------
# アスペクト定義。主要 5 種 (Ptolemaic) + クインカンクス (minor)。
# クインカンクスは主要アスペクトではないが、アスペクトパターン
# 「ヨッド」の幾何条件に必要なため、minor として分離して収録する
# (E.L.I.S. 調査 #04 §3-2 / §3-6)。
# ---------------------------------------------------------------------------
ASPECTS = {
    "conjunction": {"angle": 0.0, "kind": "major"},
    "sextile": {"angle": 60.0, "kind": "major"},
    "square": {"angle": 90.0, "kind": "major"},
    "trine": {"angle": 120.0, "kind": "major"},
    "opposition": {"angle": 180.0, "kind": "major"},
    "quincunx": {"angle": 150.0, "kind": "minor"},
}
ASPECT_NAMES_JA = {
    "conjunction": "コンジャンクション",
    "sextile": "セクスタイル",
    "square": "スクエア",
    "trine": "トライン",
    "opposition": "オポジション",
    "quincunx": "クインカンクス",
}

# ---------------------------------------------------------------------------
# オーブプロファイル (E.L.I.S. 調査 #04 §3-4 の初期推奨値)。
# 「唯一の正解」ではなく検証用の標準プロファイル。流派で割れるため
# 数値はプロファイルとして分離し、コードに埋め込まない。
# luminary_bonus: 太陽または月が関係するアスペクトへの加算 (度)。
# ---------------------------------------------------------------------------
ORB_PROFILES = {
    "standard": {
        "orbs": {
            "conjunction": 8.0,
            "opposition": 8.0,
            "square": 7.0,
            "trine": 7.0,
            "sextile": 5.0,
            "quincunx": 3.0,
        },
        "luminary_bonus": 2.0,
    },
}

# ---------------------------------------------------------------------------
# サインの元素 (トリプリシティ判定用)
# ---------------------------------------------------------------------------
SIGN_ELEMENTS = {
    "aries": "fire",
    "taurus": "earth",
    "gemini": "air",
    "cancer": "water",
    "leo": "fire",
    "virgo": "earth",
    "libra": "air",
    "scorpio": "water",
    "sagittarius": "fire",
    "capricorn": "earth",
    "aquarius": "air",
    "pisces": "water",
}

# ---------------------------------------------------------------------------
# トリプリシティ (ドロテウス方式。E.L.I.S. 調査 #04 §6-2)。
# 元素ごとに「昼の支配星 / 夜の支配星 / 参加支配星 (participating)」を持つ。
# 主支配はセクト (昼生まれ / 夜生まれ) で切り替わる。
# プトレマイオス方式など別の体系も存在するため、方式名で分離して持つ
# (プトレマイオス方式はプロファイル枠のみで未実装: config 側で明示拒否)。
# ---------------------------------------------------------------------------
TRIPLICITY_DOROTHEUS = {
    "fire": {"day": "sun", "night": "jupiter", "participating": "saturn"},
    "earth": {"day": "venus", "night": "moon", "participating": "mars"},
    "air": {"day": "saturn", "night": "mercury", "participating": "jupiter"},
    "water": {"day": "venus", "night": "mars", "participating": "moon"},
}

# ---------------------------------------------------------------------------
# ターム / バウンズ (エジプト式。E.L.I.S. 調査 #04 §6-3 の表を転記)。
# sign -> ((支配天体, 開始度数, 終了度数), ...) × 5 区間。
# 区間は開始度数を含み終了度数を含まない [開始, 終了)。
# 例: 牡羊座 0〜6 度は木星、6 度 00 分 00 秒からは金星。
# プトレマイオス式や後世の表とは混ぜない (別方式は未実装)。
# ---------------------------------------------------------------------------
TERMS_EGYPTIAN = {
    "aries": (
        ("jupiter", 0.0, 6.0),
        ("venus", 6.0, 12.0),
        ("mercury", 12.0, 20.0),
        ("mars", 20.0, 25.0),
        ("saturn", 25.0, 30.0),
    ),
    "taurus": (
        ("venus", 0.0, 8.0),
        ("mercury", 8.0, 14.0),
        ("jupiter", 14.0, 22.0),
        ("saturn", 22.0, 27.0),
        ("mars", 27.0, 30.0),
    ),
    "gemini": (
        ("mercury", 0.0, 6.0),
        ("jupiter", 6.0, 12.0),
        ("venus", 12.0, 17.0),
        ("mars", 17.0, 24.0),
        ("saturn", 24.0, 30.0),
    ),
    "cancer": (
        ("mars", 0.0, 7.0),
        ("venus", 7.0, 13.0),
        ("mercury", 13.0, 19.0),
        ("jupiter", 19.0, 26.0),
        ("saturn", 26.0, 30.0),
    ),
    "leo": (
        ("jupiter", 0.0, 6.0),
        ("venus", 6.0, 11.0),
        ("saturn", 11.0, 18.0),
        ("mercury", 18.0, 24.0),
        ("mars", 24.0, 30.0),
    ),
    "virgo": (
        ("mercury", 0.0, 7.0),
        ("venus", 7.0, 17.0),
        ("jupiter", 17.0, 21.0),
        ("mars", 21.0, 28.0),
        ("saturn", 28.0, 30.0),
    ),
    "libra": (
        ("saturn", 0.0, 6.0),
        ("mercury", 6.0, 14.0),
        ("jupiter", 14.0, 21.0),
        ("venus", 21.0, 28.0),
        ("mars", 28.0, 30.0),
    ),
    "scorpio": (
        ("mars", 0.0, 7.0),
        ("venus", 7.0, 11.0),
        ("mercury", 11.0, 19.0),
        ("jupiter", 19.0, 24.0),
        ("saturn", 24.0, 30.0),
    ),
    "sagittarius": (
        ("jupiter", 0.0, 12.0),
        ("venus", 12.0, 17.0),
        ("mercury", 17.0, 21.0),
        ("saturn", 21.0, 26.0),
        ("mars", 26.0, 30.0),
    ),
    "capricorn": (
        ("mercury", 0.0, 7.0),
        ("jupiter", 7.0, 14.0),
        ("venus", 14.0, 22.0),
        ("saturn", 22.0, 26.0),
        ("mars", 26.0, 30.0),
    ),
    "aquarius": (
        ("mercury", 0.0, 7.0),
        ("venus", 7.0, 13.0),
        ("jupiter", 13.0, 20.0),
        ("mars", 20.0, 25.0),
        ("saturn", 25.0, 30.0),
    ),
    "pisces": (
        ("venus", 0.0, 12.0),
        ("jupiter", 12.0, 16.0),
        ("mercury", 16.0, 19.0),
        ("mars", 19.0, 28.0),
        ("saturn", 28.0, 30.0),
    ),
}

# ---------------------------------------------------------------------------
# フェイス / デカン (カイデアン順序。E.L.I.S. 調査 #04 §6-4 の表を転記)。
# サインを 10 度ずつ 3 分割し、カイデアン順序
# (土星 → 木星 → 火星 → 太陽 → 金星 → 水星 → 月 の繰り返し) を
# 牡羊座の第 1 フェイス = 火星から割り当てる。
# sign -> (第1フェイス 0〜10度, 第2フェイス 10〜20度, 第3フェイス 20〜30度)
# ---------------------------------------------------------------------------
FACES_CHALDEAN = {
    "aries": ("mars", "sun", "venus"),
    "taurus": ("mercury", "moon", "saturn"),
    "gemini": ("jupiter", "mars", "sun"),
    "cancer": ("venus", "mercury", "moon"),
    "leo": ("saturn", "jupiter", "mars"),
    "virgo": ("sun", "venus", "mercury"),
    "libra": ("moon", "saturn", "jupiter"),
    "scorpio": ("mars", "sun", "venus"),
    "sagittarius": ("mercury", "moon", "saturn"),
    "capricorn": ("jupiter", "mars", "sun"),
    "aquarius": ("venus", "mercury", "moon"),
    "pisces": ("saturn", "jupiter", "mars"),
}

# ---------------------------------------------------------------------------
# 太陽との関係 (カジミ / コンバスト / アンダー・ザ・ビームス) の閾値。
# E.L.I.S. 調査 #04 §6-6 の「一例としての条件」を traditional_lilly
# プロファイルとして保持する。数値は唯一の伝統的基準ではない
# (カジミを 16 分とする資料、ビームスを 12 度・15 度とする資料もある)
# ため、プロファイルとして分離しコードに埋め込まない。
# - cazimi_max: 太陽からの角距離がこれ以下 (17 分) なら cazimi
# - combust_max: これ以下 (8 度 30 分) なら combust
# - beams_max: これ以下 (17 度) なら under_the_beams。それを超えれば該当なし
# ---------------------------------------------------------------------------
SOLAR_RELATION_PROFILES = {
    "traditional_lilly": {
        "cazimi_max": 17.0 / 60.0,
        "combust_max": 8.5,
        "beams_max": 17.0,
    },
}

# ハウスシステム -> Swiss Ephemeris のハウスコード
HOUSE_SYSTEM_CODES = {
    "placidus": b"P",
    "whole_sign": b"W",
    "equal": b"A",
    "koch": b"K",
    "regiomontanus": b"R",
    "campanus": b"C",
    "porphyry": b"O",
}
# 高緯度等で計算できない場合のフォールバック先
HOUSE_FALLBACK_SYSTEM = "porphyry"
