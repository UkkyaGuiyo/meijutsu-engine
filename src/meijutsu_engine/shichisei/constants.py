"""七政四余の定数表。

出典仕様: notes/elis_research_09_shichisei.md (E.L.I.S. 調査 #09)。
初期プロファイルは清代後期の時憲書方式 (qing_late_classical)。
"""
from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# 七政 (実在天体) と四余 (計算点)
# ---------------------------------------------------------------------------
# 七政: 日・月・木・火・土・金・水。並びは伝統的な列挙順 (日月 + 五星)。
SEVEN_GOVERNORS: tuple[str, ...] = ("日", "月", "木", "火", "土", "金", "水")
# Swiss Ephemeris の天体名 (western.ephemeris の対応表に合わせる)
SEVEN_GOVERNOR_BODIES: dict[str, str] = {
    "日": "sun",
    "月": "moon",
    "木": "jupiter",
    "火": "mars",
    "土": "saturn",
    "金": "venus",
    "水": "mercury",
}
# 四余: 羅睺・計都 (月の交点) / 月孛 (月の遠地点) / 紫気 (歴史的計算点)
FOUR_REMAINDERS: tuple[str, ...] = ("羅睺", "計都", "月孛", "紫気")

# ---------------------------------------------------------------------------
# 十二宮 (天宮) — 中気分宮 (初期値)
# ---------------------------------------------------------------------------
# 黄経を 30 度ずつ 12 分割する。ブロック番号 (黄経 // 30) と地支の対応:
# 0〜30 度=戌、30〜60=酉、…、330〜360=亥 (黄経の増加方向に地支は逆行する)。
PALACE_BRANCH_BY_BLOCK: tuple[str, ...] = (
    "戌", "酉", "申", "未", "午", "巳", "辰", "卯", "寅", "丑", "子", "亥",
)
# 十二支の index (子=0 〜 亥=11)。命宮の計算式で使う。
BRANCHES: tuple[str, ...] = (
    "子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥",
)
BRANCH_INDEX: dict[str, int] = {b: i for i, b in enumerate(BRANCHES)}


def palace_of_longitude(longitude_deg: float) -> tuple[str, int, float]:
    """黄経から (宮の地支, 地支 index, 宮内度数) を返す (中気分宮)。"""
    lon = longitude_deg % 360.0
    block = int(lon // 30.0)
    branch = PALACE_BRANCH_BY_BLOCK[block]
    return branch, BRANCH_INDEX[branch], lon - 30.0 * block


# ---------------------------------------------------------------------------
# 二十八宿と距星カタログ (『儀象考成』1744 の距星対応)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DeterminantStar:
    """二十八宿の距星 1 件分のデータ。

    star_record は Swiss Ephemeris の sefstars.txt 形式の 1 行であり、
    swe.fixstar2_ut がそのまま読める。search_key は fixstar2 の検索キー
    ( nomenclature の前にカンマを付けると名称ではなく記号で検索する)。
    provenance はレコードの由来 ("sefstars" = 公式カタログから転記 /
    "simbad" = 公式カタログに収録が無いため SIMBAD (Gaia DR3 等) の
    ICRS 値から同形式で構成)。
    """

    mansion: str  # 宿名 (一字)
    star_designation: str  # 距星の西洋名 (バイエル名 / フラムスティード名)
    search_key: str  # fixstar2 検索キー (例: ",alVir")
    star_record: str  # sefstars.txt 形式のレコード行
    provenance: str  # "sefstars" | "simbad"


# 距星対応は E.L.I.S. 調査 #09 が提示した『儀象考成』(1744) の一覧:
# 角=α Vir、亢=κ Vir、氐=α² Lib、房=π Sco、心=σ Sco、尾=μ¹ Sco、箕=γ Sgr、
# 斗=φ Sgr、牛=β Cap、女=ε Aqr、虚=β Aqr、危=α Aqr、室=α Peg、壁=γ Peg、
# 奎=η And、婁=β Ari、胃=35 Ari、昴=17 Tau、畢=ε Tau、觜=λ Ori、参=ζ Ori、
# 井=μ Gem、鬼=θ Cnc、柳=δ Hya、星=α Hya、張=υ¹ Hya、翼=α Crt、軫=γ Crv。
# 並びは伝統順 (角から軫)。
#
# レコードの典拠:
# - 25 星は Swiss Ephemeris 公式の恒星カタログ sefstars.txt
#   (Astrodienst、2018-10-26 版) の該当行をそのまま転記した。
# - 奎 (η And)・胃 (35 Ari)・鬼 (θ Cnc) の 3 星は sefstars.txt に収録が
#   無いため、SIMBAD (CDS) が掲げる ICRS (J2000) 座標・固有運動・視線
#   速度・視差 (いずれも Gaia DR3 / Hipparcos 系の公表値) から同じ形式で
#   構成した。この 3 星だけ典拠が異なることをここに明記する。
YIXIANG_KAOCHENG_1744_CATALOG: tuple[DeterminantStar, ...] = (
    DeterminantStar("角", "α Vir (Spica)", ",alVir",
                    "Spica      ,alVir,ICRS,13,25,11.57937,-11,09,40.7501,"
                    "-42.35,-30.67,1,13.06,0.97", "sefstars"),
    DeterminantStar("亢", "κ Vir", ",kaVir",
                    "Kang         ,kaVir,ICRS,14,12,53.74538,-10,16,25.3340,"
                    "7.25,139.88,-4.38,12.8,4.21", "sefstars"),
    DeterminantStar("氐", "α² Lib (Zubenelgenubi)", ",al-2Lib",
                    "Zubenelgenubi,al-2Lib,ICRS,14,50,52.71309,-16,02,30.3955,"
                    "-105.68,-68.4,-10,43.03,2.75", "sefstars"),
    DeterminantStar("房", "π Sco (Fang)", ",piSco",
                    "Fang         ,piSco,ICRS,15,58,51.11324,-26,06,50.7886,"
                    "-11.42,-26.83,-7.4,5.57,2.91", "sefstars"),
    DeterminantStar("心", "σ Sco (Alniyat)", ",siSco",
                    "Alniyat      ,siSco,ICRS,16,21,11.31571,-25,35,34.0515,"
                    "-10.6,-16.28,-0.4,4.68,2.89", "sefstars"),
    DeterminantStar("尾", "μ¹ Sco (Xamidimura)", ",mu-1Sco",
                    "Xamidimura   ,mu-1Sco,ICRS,16,51,52.23111,-38,02,50.5694,"
                    "-10.58,-22.06,-7.6,6.51,2.98", "sefstars"),
    DeterminantStar("箕", "γ Sgr (Alnasl)", ",gaSgr",
                    "Alnasl     ,gaSgr,ICRS,18,05,48.48810,-30,25,26.7235,"
                    "-53.92,-180.9,22,33.67,2.99", "sefstars"),
    DeterminantStar("斗", "φ Sgr (Nanto)", ",phSgr",
                    "Nanto        ,phSgr,ICRS,18,45,39.38610,-26,59,26.7944,"
                    "50.61,1.22,21.5,13.63,3.14", "sefstars"),
    DeterminantStar("牛", "β Cap (Dabih)", ",beCap",
                    "Dabih        ,beCap,ICRS,20,21,00.67326,-14,46,52.9791,"
                    "44.92,7.38,-19,9.98,3.08", "sefstars"),
    DeterminantStar("女", "ε Aqr (Albali)", ",epAqr",
                    "Albali       ,epAqr,ICRS,20,47,40.55260,-09,29,44.7877,"
                    "33.98,-34.77,-15.3,15.7,3.77", "sefstars"),
    DeterminantStar("虚", "β Aqr (Sadalsuud)", ",beAqr",
                    "Sadalsuud    ,beAqr,ICRS,21,31,33.53171,-05,34,16.2320,"
                    "18.77,-8.21,6.28,6.07,2.89", "sefstars"),
    DeterminantStar("危", "α Aqr (Sadalmelik)", ",alAqr",
                    "Sadalmelik   ,alAqr,ICRS,22,05,47.036,-00,19,11.46,"
                    "18.25,-9.39,6.85,6.23,2.94", "sefstars"),
    DeterminantStar("室", "α Peg (Markab)", ",alPeg",
                    "Markab       ,alPeg,ICRS,23,04,45.65345,+15,12,18.9617,"
                    "60.4,-41.3,-2.7,24.46,2.48", "sefstars"),
    DeterminantStar("壁", "γ Peg (Algenib)", ",gaPeg",
                    "Algenib      ,gaPeg,ICRS,00,13,14.15123,+15,11,00.9368,"
                    "1.98,-9.28,3.2,8.33,2.84", "sefstars"),
    DeterminantStar("奎", "η And (Kui)", ",etAnd",
                    "Kui          ,etAnd,ICRS,00,57,12.400,+23,25,03.54,"
                    "-43.008,-45.254,-10.3,12.56,4.40", "simbad"),
    DeterminantStar("婁", "β Ari (Sheratan)", ",beAri",
                    "Sheratan     ,beAri,ICRS,01,54,38.41099,+20,48,28.9133,"
                    "98.74,-110.41,-3.1,55.6,2.65", "sefstars"),
    DeterminantStar("胃", "35 Ari (Weixiu)", ",35Ari",
                    "Weixiu       ,35Ari,ICRS,02,43,27.11185,+27,42,25.7233,"
                    "2.06,-10.37,13,9.51,4.64", "simbad"),
    DeterminantStar("昴", "17 Tau (Electra)", ",17Tau",
                    "Electra      ,17Tau,ICRS,03,44,52.53688,+24,06,48.0112,"
                    "20.84,-46.06,6.7,8.06,3.7", "sefstars"),
    DeterminantStar("畢", "ε Tau (Ain)", ",epTau",
                    "Ain          ,epTau,ICRS,04,28,36.99882,+19,10,49.5446,"
                    "106.19,-37.84,38.5,22.24,3.53", "sefstars"),
    DeterminantStar("觜", "λ Ori (Meissa)", ",laOri",
                    "Meissa       ,laOri,ICRS,05,35,08.27761,+09,56,02.9611,"
                    "-0.34,-2.94,30.1,2.97,3.66", "sefstars"),
    DeterminantStar("参", "ζ Ori (Alnitak)", ",zeOri",
                    "Alnitak      ,zeOri,ICRS,05,40,45.52666,-01,56,33.2649,"
                    "3.19,2.03,18.5,4.43,1.79", "sefstars"),
    DeterminantStar("井", "μ Gem (Tejat)", ",muGem",
                    "Tejat        ,muGem,ICRS,06,22,57.62686,+22,30,48.8979,"
                    "56.39,-110.03,54.38,14.08,2.87", "sefstars"),
    DeterminantStar("鬼", "θ Cnc", ",thCnc",
                    "ThetaCnc     ,thCnc,ICRS,08,31,35.730,+18,05,39.91,"
                    "-59.639,-56.615,44.47,7.56,5.32", "simbad"),
    DeterminantStar("柳", "δ Hya (Mautinah)", ",deHya",
                    "Mautinah     ,deHya,ICRS,08,37,39.36627,+05,42,13.6057,"
                    "-70.19,-7.9,11.3,20.34,4.131", "sefstars"),
    DeterminantStar("星", "α Hya (Alphard)", ",alHya",
                    "Alphard      ,alHya,ICRS,09,27,35.24270,-08,39,30.9583,"
                    "-15.23,34.37,-4.27,18.09,1.97", "sefstars"),
    DeterminantStar("張", "υ¹ Hya (Zhang)", ",up-1Hya",
                    "Zhang      ,up-1Hya,ICRS,09,51,28.69384,-14,50,47.7710,"
                    "18.88,-21.85,-14.34,12.36,4.11", "sefstars"),
    DeterminantStar("翼", "α Crt (Alkes)", ",alCrt",
                    "Alkes        ,alCrt,ICRS,10,59,46.46486,-18,17,55.6172,"
                    "-462.26,129.49,47.54,20.49,4.07", "sefstars"),
    DeterminantStar("軫", "γ Crv (Gienah)", ",gaCrv",
                    "Gienah       ,gaCrv,ICRS,12,15,48.37081,-17,32,30.9496,"
                    "-158.61,21.86,-4.2,21.23,2.58", "sefstars"),
)

MANSION_NAMES: tuple[str, ...] = tuple(s.mansion for s in YIXIANG_KAOCHENG_1744_CATALOG)
MANSION_CATALOGS: dict[str, tuple[DeterminantStar, ...]] = {
    "yixiang_kaocheng_1744": YIXIANG_KAOCHENG_1744_CATALOG,
}
MANSION_CATALOG_SOURCES: dict[str, str] = {
    "yixiang_kaocheng_1744": (
        "清代『儀象考成』(1744) の距星対応 (E.L.I.S. 調査 #09)。"
        "距星位置の計算データは Swiss Ephemeris 公式恒星カタログ "
        "sefstars.txt (Astrodienst) の転記 25 星 + 同カタログ未収録の "
        "3 星 (η And・35 Ari・θ Cnc) を SIMBAD の ICRS 値で補完"
    ),
}

# ---------------------------------------------------------------------------
# 紫気 — 大統暦法モデル (datong_hongwu_1384)
# ---------------------------------------------------------------------------
# 紫気は実在天体ではなく、暦法上の歴史的計算点である。大統暦法では
# 洪武十七年甲子 (1384) を基準に、紫気の位置を箕宿初度からの進行角で
# 求める (E.L.I.S. 調査 #09):
#   D = (ΔY × 365.2425 + 至後策 + Δt) mod 周積
#   θ = D / 度率        (箕宿初度からの進行角、度)
#   ΔY = 出生直前の冬至の年 − 1384
#   Δt = その冬至の瞬間から出生瞬間までの日数
# 絶対黄経 = 採用カタログにおける箕宿距星 (γ Sgr) の黄経 + θ。
# 注意: 定数は E.L.I.S. が史料から現代式に整理したもので、原典の
# 分秒単位との照合は未了である (調査 #09 の明記事項)。
ZIQI_DATONG_EPOCH_YEAR = 1384  # 洪武十七年甲子
ZIQI_DATONG_CYCLE_DAYS = 10227.179  # 周積 (日)
ZIQI_DATONG_DAYS_PER_DEGREE = 28.0  # 度率 (日/度)
ZIQI_DATONG_ZHIHOU_CE = 8194.9623  # 至後策 (日)
ZIQI_DATONG_YEAR_DAYS = 365.2425  # ΔY に掛ける年日数 (式の定数)
ZIQI_BASE_MANSION = "箕"  # 進行角の起点となる宿

# ---------------------------------------------------------------------------
# 宮主・度主 (Phase 28・判断規則)
# ---------------------------------------------------------------------------
# 宮主: 十二宮 (地支) を主宰する星 (E.L.I.S. 調査 #09)。
# 子・丑=土、寅・亥=木、卯・戌=火、辰・酉=金、巳・申=水、午=日、未=月。
PALACE_RULERS: dict[str, str] = {
    "子": "土", "丑": "土",
    "寅": "木", "亥": "木",
    "卯": "火", "戌": "火",
    "辰": "金", "酉": "金",
    "巳": "水", "申": "水",
    "午": "日",
    "未": "月",
}
# 度主: 二十八宿を主宰する星 (同上)。28 宿すべてを七曜に割り振る。
# グループ表を正本とし、宿→星の逆引き辞書をそこから導く。
MANSION_RULER_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("木", ("角", "斗", "奎", "井")),
    ("金", ("亢", "牛", "婁", "鬼")),
    ("土", ("氐", "女", "胃", "柳")),
    ("日", ("房", "虚", "昴", "星")),
    ("月", ("心", "危", "畢", "張")),
    ("火", ("尾", "室", "觜", "翼")),
    ("水", ("箕", "壁", "参", "軫")),
)
MANSION_RULERS: dict[str, str] = {
    mansion: ruler for ruler, mansions in MANSION_RULER_GROUPS for mansion in mansions
}
# 七政の五行 (同上)。日=火、月=水、木星=木、火星=火、土星=土、金星=金、
# 水星=水。四余の五行は仕様 #09 に無いため含めない (五行関係の分類では
# 四余を対象外として明示する。推測で割り当てない)。
BODY_ELEMENTS: dict[str, str] = {
    "日": "火",
    "月": "水",
    "木": "木",
    "火": "火",
    "土": "土",
    "金": "金",
    "水": "水",
}

# ---------------------------------------------------------------------------
# 廟旺 (Phase 28) — 『三辰通載』総論系
# ---------------------------------------------------------------------------
# カテゴリの並び (表の列順)。
DIGNITY_CATEGORIES: tuple[str, ...] = ("廟", "旺", "楽", "喜", "好", "順", "怒")


@dataclass(frozen=True)
class DignityRule:
    """一つの星の廟旺表の 1 行分。

    各カテゴリは該当する地支のタプルであり、表に記載が無いカテゴリは
    None のまま保持する (推測で埋めない)。例えば木星の「旺」は総論系の
    表に無く、水星・金星・火星・木星・土星には「楽」「怒」の欠けがある。
    太陰の「順」はこの表でのみ現れるカテゴリである。
    """

    temple: tuple[str, ...] | None = None  # 廟
    exalted: tuple[str, ...] | None = None  # 旺
    joy: tuple[str, ...] | None = None  # 楽
    delight: tuple[str, ...] | None = None  # 喜
    liking: tuple[str, ...] | None = None  # 好
    following: tuple[str, ...] | None = None  # 順
    anger: tuple[str, ...] | None = None  # 怒

    def _by_category(self) -> tuple[tuple[str, tuple[str, ...] | None], ...]:
        return (
            ("廟", self.temple),
            ("旺", self.exalted),
            ("楽", self.joy),
            ("喜", self.delight),
            ("好", self.liking),
            ("順", self.following),
            ("怒", self.anger),
        )

    def states_at(self, branch: str) -> tuple[str, ...]:
        """地支 branch にこの星が入ったとき該当するカテゴリ名を返す。"""
        return tuple(
            name
            for name, branches in self._by_category()
            if branches is not None and branch in branches
        )

    def as_dict(self) -> dict[str, list[str] | None]:
        """表の転記用。記載が無いカテゴリは None (欠けたまま保持する)。"""
        return {
            name: (list(branches) if branches is not None else None)
            for name, branches in self._by_category()
        }


# 『三辰通載』総論系の廟旺表 (E.L.I.S. 調査 #09 が同書の総論から整理した
# 一つの体系)。同じ『三辰通載』の「廟樂旺順留伏逆」の節には五惑星に
# ついて別の配置を示す別表が併存するため、この表を唯一の正解とは
# しない。別表はルールセット "sanchentongzai_five_planets" として
# 追加できる構造にし、今回は未実装として明示する (config 側で拒否)。
SANCHENTONGZAI_GENERAL_DIGNITIES: dict[str, DignityRule] = {
    "日": DignityRule(
        temple=("戌",), exalted=("午",), joy=("巳",),
        delight=("寅",), liking=("辰",), anger=("酉",),
    ),
    "月": DignityRule(
        temple=("戌",), exalted=("酉",), joy=("申",),
        delight=("巳",), following=("亥", "丑"), anger=("寅",),
    ),
    "水": DignityRule(
        temple=("午",), exalted=("巳",),
        delight=("辰",), liking=("亥", "子"),
    ),
    "金": DignityRule(
        temple=("辰",), exalted=("亥",), joy=("酉",),
        delight=("午",), liking=("巳",),
    ),
    "火": DignityRule(
        temple=("卯",), exalted=("丑",), joy=("未",),
        delight=("申",), liking=("戌", "寅"),
    ),
    # 木星の「旺」は総論系の表に無い。欠けたまま保持する。
    "木": DignityRule(
        temple=("亥",), joy=("寅",), delight=("未",), liking=("申",),
    ),
    "土": DignityRule(
        temple=("丑",), exalted=("辰",), joy=("子",),
        delight=("午",), liking=("戌",),
    ),
    "羅睺": DignityRule(
        temple=("午",), exalted=("辰",), joy=("卯",),
        delight=("戌",), liking=("酉",), anger=("申",),
    ),
    "計都": DignityRule(
        temple=("亥",), exalted=("戌",), joy=("寅",),
        delight=("卯", "巳"), liking=("未",), anger=("辰",),
    ),
    "月孛": DignityRule(
        temple=("未",), exalted=("寅",), joy=("酉",),
        delight=("申",), liking=("巳",), anger=("戌",),
    ),
    "紫気": DignityRule(
        temple=("丑",), exalted=("亥",), joy=("申",),
        delight=("午", "戌"), liking=("寅",), anger=("未",),
    ),
}
DIGNITY_RULESETS: dict[str, dict[str, DignityRule]] = {
    "sanchentongzai_general": SANCHENTONGZAI_GENERAL_DIGNITIES,
}
DIGNITY_RULESET_SOURCES: dict[str, str] = {
    "sanchentongzai_general": (
        "『三辰通載』総論系の廟旺表 (E.L.I.S. 調査 #09)。"
        "同書には五惑星の別表が併存するため唯一の正解とはしない"
    ),
}
# 未実装ルールセットの出典記録。表データは持たず、存在と位置づけだけを
# 記録する (config 側では未実装として明示的に拒否する)。
DIGNITY_RULESET_UNIMPLEMENTED_SOURCES: dict[str, str] = {
    "sanchentongzai_five_planets": (
        "『三辰通載』「廟樂旺順留伏逆」の節にある五惑星の別表。"
        "総論系とは配置が異なる併存表だが、今回は未実装"
    ),
}

# ---------------------------------------------------------------------------
# 宮の強弱 (七強五弱) (Phase 28)
# ---------------------------------------------------------------------------
# 人事十二宮の名前。紫微斗数の宮名 (夫妻・子女・父母など) とは別物であり、
# ここで使うのは七政四余側の名称 (妻妾・男女・相貌を含む)。
# 注意: このタプルの並びは名前の列挙であり、命宮からの宮の配列
# (順行・逆行) を意味しない。配列は仕様 #09 では確定していない。
PERSONAL_PALACE_NAMES: tuple[str, ...] = (
    "命", "官禄", "福徳", "妻妾", "男女", "田宅", "遷移",
    "財帛", "疾厄", "相貌", "兄弟", "奴僕",
)


@dataclass(frozen=True)
class PalaceStrengthRuleset:
    """七強五弱の規則セット (人事宮名に対する強・弱の分類)。"""

    strong: tuple[str, ...]  # 強宮 (七強)
    weak: tuple[str, ...]  # 弱宮 (五弱)
    source: str


# 『星学大成』系と『張果星宗』系で財帛と遷移が入れ替わる (調査 #09)。
PALACE_STRENGTH_RULESETS: dict[str, PalaceStrengthRuleset] = {
    "xingxue_dacheng": PalaceStrengthRuleset(
        strong=("命", "官禄", "福徳", "妻妾", "男女", "田宅", "遷移"),
        weak=("疾厄", "相貌", "兄弟", "奴僕", "財帛"),
        source="『星学大成』系の七強五弱 (E.L.I.S. 調査 #09)",
    ),
    "zhangguo_xingzong": PalaceStrengthRuleset(
        strong=("命", "官禄", "田宅", "妻妾", "男女", "福徳", "財帛"),
        weak=("兄弟", "奴僕", "疾厄", "相貌", "遷移"),
        source="『張果星宗』系の七強五弱 (E.L.I.S. 調査 #09)",
    ),
}
