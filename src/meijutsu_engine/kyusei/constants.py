"""九星気学の基礎定数 (九星・九宮・飛泊順路・三元)。

出典仕様: notes/elis_research_07_kyusei.md (E.L.I.S. 調査 #07)。
基準プロファイルは園田真次郎『干支九星閏解説』(1930)・
『改正方位明鑑』(1934)。九星気学は大正期に日本の九星術・方鑑学が
「気学」として体系化された実務規則であり、古代中国から一つの完成した
占術として伝わったものではない (調査 #07 §8)。その前提で、洛書・九宮・
八卦・五行といった古い数理思想は基礎データとして持ち、年星・月星・
陽遁陰遁・置閏などの実務規則はプロファイル側の規則として分離する。

象意は古典的な基本象意 (調査 #07 §3-2。吉野裕子 1980 の九星象意と
1913・1915 年の九星文献に基づく) をデータとして保持するに留め、
現代の性格診断用の解釈は混ぜない (classical_symbols と解釈文の分離)。
"""
from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# 九星の基本データ
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StarInfo:
    """九星 1 顆の基本属性 (基礎データ。解釈文は含まない)。"""

    number: int                 # 1..9
    name: str                   # 例: 一白水星
    element: str                # 五行 (水/土/木/土/金/金/土/火)
    color: str                  # 名称に含まれる色彩表現
    home_palace: str            # 定位宮のキー (PALACES のキー)
    trigram: str                # 八卦 (五黄は対応する卦を持たないため "")
    direction: str              # 定位の方位 (日本語)
    classical_symbols: tuple[str, ...]  # 古典的象意 (調査 #07 §3-2)


# 定位 (後天定位盤): 坎=一白 (北) / 坤=二黒 (南西) / 震=三碧 (東) /
# 巽=四緑 (南東) / 中宮=五黄 (中央) / 乾=六白 (北西) / 兌=七赤 (西) /
# 艮=八白 (北東) / 離=九紫 (南)
STARS: dict[int, StarInfo] = {
    1: StarInfo(1, "一白水星", "水", "白", "north", "坎", "北",
                ("水", "胎", "孤独", "悩み", "知恵", "中男")),
    2: StarInfo(2, "二黒土星", "土", "黒", "southwest", "坤", "南西",
                ("地", "母", "妻", "柔順", "受容")),
    3: StarInfo(3, "三碧木星", "木", "碧", "east", "震", "東",
                ("雷", "顕現", "発展", "長男")),
    4: StarInfo(4, "四緑木星", "木", "緑", "southeast", "巽", "南東",
                ("風", "往来", "信用", "世間", "長女")),
    5: StarInfo(5, "五黄土星", "土", "黄", "center", "", "中央",
                ("中央", "腐敗", "消滅", "万物を土に帰す")),
    6: StarInfo(6, "六白金星", "金", "白", "northwest", "乾", "北西",
                ("天", "剛健", "権威", "主人", "父")),
    7: StarInfo(7, "七赤金星", "金", "赤", "west", "兌", "西",
                ("沢", "悦び", "食", "財宝", "少女")),
    8: StarInfo(8, "八白土星", "土", "白", "northeast", "艮", "北東",
                ("山", "停止", "変化", "継ぎ目", "貯蓄")),
    9: StarInfo(9, "九紫火星", "火", "紫", "south", "離", "南",
                ("火", "高貴", "頭脳", "名誉", "表面化", "中女")),
}

STAR_NAMES: dict[int, str] = {n: info.name for n, info in STARS.items()}

# ---------------------------------------------------------------------------
# 九宮
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PalaceInfo:
    key: str          # 英語キー (盤 dict のキー)
    name: str         # 宮名 (例: 坎宮)
    trigram: str      # 八卦 (中宮は "")
    direction: str    # 方位 (日本語)


PALACES: dict[str, PalaceInfo] = {
    "center": PalaceInfo("center", "中宮", "", "中央"),
    "northwest": PalaceInfo("northwest", "乾宮", "乾", "北西"),
    "west": PalaceInfo("west", "兌宮", "兌", "西"),
    "northeast": PalaceInfo("northeast", "艮宮", "艮", "北東"),
    "south": PalaceInfo("south", "離宮", "離", "南"),
    "north": PalaceInfo("north", "坎宮", "坎", "北"),
    "southwest": PalaceInfo("southwest", "坤宮", "坤", "南西"),
    "east": PalaceInfo("east", "震宮", "震", "東"),
    "southeast": PalaceInfo("southeast", "巽宮", "巽", "南東"),
}

# 飛泊順序: 中宮 -> 乾 -> 兌 -> 艮 -> 離 -> 坎 -> 坤 -> 震 -> 巽。
# 中宮の星を基準に星番号を 1 つずつ増やして配置する (9 の次は 1)。
# 陰遁でも盤内の飛泊順序は逆転させない (調査 #07 §2-2)。
FLYING_ORDER: tuple[str, ...] = (
    "center",
    "northwest",
    "west",
    "northeast",
    "south",
    "north",
    "southwest",
    "east",
    "southeast",
)

# 定位盤 (各宮の定位星): 星 -> 宮 の対応は STARS[n].home_palace。
HOME_STAR_BY_PALACE: dict[str, int] = {
    info.home_palace: n for n, info in STARS.items()
}

# 方位の正反対 (宮キー -> 宮キー)。中宮には正反対が無いため含めない
# (五黄殺が成立しない場合の暗剣殺、本命殺に対する本命的殺、定位対冲の
# 判定に使う)。
OPPOSITE_PALACE: dict[str, str] = {
    "north": "south",
    "south": "north",
    "east": "west",
    "west": "east",
    "northeast": "southwest",
    "southwest": "northeast",
    "southeast": "northwest",
    "northwest": "southeast",
}

# 十二支の方位 (宮キー)。北を子として東回りに配置する (調査 #07 §3-3):
# 子=北 / 丑・寅=北東 / 卯=東 / 辰・巳=南東 / 午=南 / 未・申=南西 /
# 酉=西 / 戌・亥=北西。地支 index (子=0) の順。
BRANCH_PALACES: tuple[str, ...] = (
    "north",      # 子
    "northeast",  # 丑
    "northeast",  # 寅
    "east",       # 卯
    "southeast",  # 辰
    "southeast",  # 巳
    "south",      # 午
    "southwest",  # 未
    "southwest",  # 申
    "west",       # 酉
    "northwest",  # 戌
    "northwest",  # 亥
)

# ---------------------------------------------------------------------------
# 年星・月星
# ---------------------------------------------------------------------------

# 節月の並び (index 0 = 寅月)。月支 index (子=0) との対応は
# month_index = (branch_index - 2) mod 12 (寅支 index 2 が起点)。
MONTH_NAMES: tuple[str, ...] = (
    "寅月", "卯月", "辰月", "巳月", "午月", "未月",
    "申月", "酉月", "戌月", "亥月", "子月", "丑月",
)
# 各節月の開始節 (太陽黄経): 立春 315 / 啓蟄 345 / 清明 15 / 立夏 45 /
# 芒種 75 / 小暑 105 / 立秋 135 / 白露 165 / 寒露 195 / 立冬 225 /
# 大雪 255 / 小寒 285
MONTH_TERM_LONGITUDES: tuple[float, ...] = (
    315.0, 345.0, 15.0, 45.0, 75.0, 105.0,
    135.0, 165.0, 195.0, 225.0, 255.0, 285.0,
)

# 寅月の中宮星は本命星の 3 グループで決まる (調査 #07 §1-2):
# 本命星 1・4・7 -> 8 / 2・5・8 -> 2 / 3・6・9 -> 5
MONTH_BASE_STAR: dict[int, int] = {
    1: 8, 4: 8, 7: 8,
    2: 2, 5: 2, 8: 2,
    3: 5, 6: 5, 9: 5,
}

# ---------------------------------------------------------------------------
# 日盤 (陽遁・陰遁・三元・置閏)
# ---------------------------------------------------------------------------

DUN_YANG = "yang"   # 陽遁 (冬至側の甲子日から開始、星は順行)
DUN_YIN = "yin"     # 陰遁 (夏至側の甲子日から開始、星は逆行)

# 各遁の開始星 (上元の初日の中宮星)
DUN_START_STAR: dict[str, int] = {DUN_YANG: 1, DUN_YIN: 9}
# 進行方向: 陽遁 +1 / 陰遁 -1
DUN_DIRECTION: dict[str, int] = {DUN_YANG: 1, DUN_YIN: -1}
# 三元 (上元・中元・下元、各 60 日) の開始星。
# 陽遁: 一白 -> 七赤 -> 四緑 / 陰遁: 九紫 -> 三碧 -> 六白。
# 60 mod 9 = 6 のため、各元の開始星は連続した ±1 進行と一致する
# (元は進行の区切りであり、星の進行自体は遁を通して連続する)。
GEN_START_STARS: dict[str, tuple[int, int, int]] = {
    DUN_YANG: (1, 7, 4),
    DUN_YIN: (9, 3, 6),
}
GEN_NAMES: tuple[str, str, str] = ("上元", "中元", "下元")
GEN_DAYS = 60
DUN_DAYS = 180        # 通常の 1 遁 (三元 x 60 日)
LEAP_DAYS = 60        # 置閏で挿入される日数
LEAP_GAP_DAYS = 240   # 置閏が入る切り替え間隔 (180 + 60)

# ---------------------------------------------------------------------------
# 時盤
# ---------------------------------------------------------------------------

# 日支の 3 グループ (日支 index mod 3): 子卯午酉 (0) / 丑辰未戌 (1) /
# 寅巳申亥 (2)。子刻の中宮星は遁とグループで決まる (調査 #07 §2-6)。
HOUR_ZI_CENTER: dict[str, tuple[int, int, int]] = {
    DUN_YANG: (1, 4, 7),
    DUN_YIN: (9, 6, 3),
}

# ---------------------------------------------------------------------------
# 計算状態 (入力欠落の原則: 欠落を推測で埋めない)
# ---------------------------------------------------------------------------

STATUS_CONFIRMED = "confirmed"
STATUS_CANDIDATES = "candidates"
STATUS_UNDETERMINED = "undetermined"
STATUS_NOT_APPLICABLE = "not_applicable"
