"""四柱推命の基礎定数（天干・地支・五行・対応表）。

出典仕様: notes/elis_spec_01_shichusuimei_summary.md (E.L.I.S. 調査 #01)
"""

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"

# 天干の五行・陰陽 (index は STEMS と同じ)
STEM_ELEMENT = ["木", "木", "火", "火", "土", "土", "金", "金", "水", "水"]
STEM_YANG = [True, False, True, False, True, False, True, False, True, False]

# 地支の五行 (index は BRANCHES と同じ)
BRANCH_ELEMENT = ["水", "土", "木", "木", "土", "火", "火", "土", "金", "金", "土", "水"]

ELEMENTS = ["木", "火", "土", "金", "水"]
# 生成関係: 木→火→土→金→水→木 / 剋関係: 木→土, 土→水, 水→火, 火→金, 金→木
GENERATES = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
CONTROLS = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}

# 蔵干プロファイル "standard": 地支 -> [(蔵干, 区分)] 本気/中気/余気 を含む標準的配表。
# 流派差があるため (確度B)、プロファイルとして差し替え可能にしている。
ZANGGAN_PROFILES = {
    "standard": {
        "子": [("癸", "本気")],
        "丑": [("己", "本気"), ("癸", "中気"), ("辛", "余気")],
        "寅": [("甲", "本気"), ("丙", "中気"), ("戊", "余気")],
        "卯": [("乙", "本気")],
        "辰": [("戊", "本気"), ("乙", "中気"), ("癸", "余気")],
        "巳": [("丙", "本気"), ("庚", "中気"), ("戊", "余気")],
        "午": [("丁", "本気"), ("己", "中気")],
        "未": [("己", "本気"), ("丁", "中気"), ("乙", "余気")],
        "申": [("庚", "本気"), ("壬", "中気"), ("戊", "余気")],
        "酉": [("辛", "本気")],
        "戌": [("戊", "本気"), ("辛", "中気"), ("丁", "余気")],
        "亥": [("壬", "本気"), ("甲", "中気")],
    }
}

# 十二運 (長生十二運): 日干 -> 地支順 (子から) の運名リスト。対応表 (確度A)。
TWELVE_STAGES = ["長生", "沐浴", "冠帯", "臨官", "帝旺", "衰", "病", "死", "墓", "絶", "胎", "養"]
# 各天干の「長生」となる地支 index (子=0)。陽干順行・陰干逆行。
_CHOSEI_START = {
    "甲": 11,  # 亥
    "乙": 6,   # 午
    "丙": 2,   # 寅
    "丁": 9,   # 酉
    "戊": 2,   # 寅
    "己": 9,   # 酉
    "庚": 5,   # 巳
    "辛": 0,   # 子
    "壬": 8,   # 申
    "癸": 3,   # 卯
}


def twelve_stage(day_stem: str, branch: str) -> str:
    """日干 day_stem が地支 branch に対して取る十二運を返す。"""
    start = _CHOSEI_START[day_stem]
    b = BRANCHES.index(branch)
    if STEM_YANG[STEMS.index(day_stem)]:
        offset = (b - start) % 12
    else:
        offset = (start - b) % 12
    return TWELVE_STAGES[offset]


# 納音: 60干支を 2 つずつ組にした 30 種 (index = cycle_index // 2)
NAYIN = [
    "海中金", "炉中火", "大林木", "路傍土", "剣鋒金",   # 甲子乙丑 〜 壬申癸酉
    "山頭火", "澗下水", "城頭土", "白鑞金", "楊柳木",   # 甲戌乙亥 〜 壬午癸未
    "泉中水", "屋上土", "霹靂火", "松柏木", "長流水",   # 甲申乙酉 〜 壬辰癸巳
    "砂中金", "山下火", "平地木", "壁上土", "金箔金",   # 甲午乙未 〜 壬寅癸卯
    "覆灯火", "天河水", "大駅土", "釵釧金", "桑柘木",   # 甲辰乙巳 〜 壬子癸丑
    "大渓水", "砂中土", "天上火", "石榴木", "大海水",   # 甲寅乙卯 〜 壬戌癸亥
]


def nayin(cycle_index: int) -> str:
    return NAYIN[(cycle_index % 60) // 2]


def kongwang(cycle_index: int) -> tuple[str, str]:
    """干支インデックスが属する旬の空亡 (2支) を返す。

    旬は甲子旬・甲戌旬…の 10 日単位。旬を構成する 10 の地支に
    含まれない残り 2 支が空亡。
    """
    decade_start = cycle_index - (cycle_index % 10)
    start_branch = decade_start % 12
    covered = {(start_branch + i) % 12 for i in range(10)}
    missing = [BRANCHES[i] for i in range(12) if i not in covered]
    return (missing[0], missing[1])


def pillar_name(cycle_index: int) -> str:
    i = cycle_index % 60
    return STEMS[i % 10] + BRANCHES[i % 12]
