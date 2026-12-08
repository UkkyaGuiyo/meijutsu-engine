"""奇門遁甲 (時家転盤) の盤の組み立てと命理レイヤー (Phase 32)。

手順 (E.L.I.S. 調査 #12 の仕様):

1. 局数の決定: 出生瞬間が入っている節気で陽遁・陰遁と上元の局数が
   決まり、出生日の直前の符頭 (甲・己の日) が属する 5 日ブロックの
   元 (上元・中元・下元) で最終の局数が決まる。元の境界は実際の
   節気交代の瞬間を使う (拆補法・初期値)。置閏法は境界規則が典籍で
   割れるため未実装とし、設定で選ばれた場合は明示的に拒否する。
2. 地盤: 洛書九宮に九干 (戊・己・庚・辛・壬・癸・丁・丙・乙) を
   局数の宮から、陽遁は宮番号の昇順・陰遁は降順に配置する。
3. 値符・値使: 出生時柱の旬首の六儀が地盤のどの宮にあるかで値符
   (その宮の本位の九星) と値使 (その宮の本位の八門) を決める。
   値符は出生時干が地盤にある宮へ移し、他の九星は洛書の外周順序を
   保って回転させる。天盤干は回転した星が元の宮の地盤干を伴うもの
   として導く。中 5 の天禽は坤 2 の天芮に寄せて同行させる (寄宮)。
   値使は旬首の地支から出生時支までの歩数だけ宮を進める (中 5 に
   当たる場合は坤 2 に寄せる)。
4. 八神: 値符の宮から八神を、陽遁は外周の昇順・陰遁は降順に配置する。
5. 命理レイヤー (清末『奇門旨帰』の推命総法に基づく派生体系):
   年干を命主とし、本命の位置は年干が地盤にある宮とする。命主の
   五行と各宮の地盤干の五行関係から六親 (父母・子孫・兄弟・
   官禄疾病・妻妾財禄) を割り当てる。旺相休囚や格局の総合判断は
   行わず、関係の事実抽出までとする。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、時家盤は成立しない。正午などで代用せず
  QimenTimeUnknownError を送出する。12 時支の候補盤は
  enumerate_qimen_candidates で「候補分析」として分離する。
- 年干が甲の場合、甲は地盤の九干に現れない (六儀に隠れる) ため、
  本命の位置は判定不能として保持する (他の干で代用しない)。
- 『奇門旨帰』の本命識別と現代諸流派の命宮定義が同一とは限らない。
  命理レイヤーはプロファイル (qimen_mingli_profile) として分離し、
  本実装は『奇門旨帰』系 (年干=命主、地盤の宮) のみを収録する。

時柱・日柱は四柱推命モジュール (shichu) の設定 (子時方式・真太陽時)
に従う。節気の判定は絶対時刻 (補正前) で行う。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time

from .. import solar_terms
from ..chart import build_chart
from ..config import MeijutsuConfig
from ..constants import (
    BRANCHES,
    CONTROLS,
    GENERATES,
    STEMS,
    STEM_ELEMENT,
    pillar_name,
)
from . import calendar as qimen_calendar
from .constants import (
    DOOR_HOME,
    DOOR_HOME_PALACE,
    DUN_YANG,
    DUN_YIN,
    EARTH_STEMS,
    EIGHT_GODS,
    FUTOU_YUAN,
    PALACE_NAMES,
    PALACES_NUMERIC,
    RELATION_CONTROLLED_BY,
    RELATION_CONTROLS,
    RELATION_GENERATED_BY,
    RELATION_GENERATES,
    RELATION_SAME,
    RING_ORDER,
    STAR_HOME,
    UPPER_YUAN_JU,
    XUN_RIGI,
    YANG_DUN_TERMS,
    YUAN_NAMES,
)

STATUS_DETERMINED = "確定"
STATUS_UNDETERMINED = "判定不能"


class QimenTimeUnknownError(ValueError):
    """出生時刻不明のため時家盤が成立しないことを示す明示エラー。"""


# ---------------------------------------------------------------------------
# 局数の決定
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class YuanInfo:
    """出生日が属する元 (5 日ブロック) の情報。"""

    yuan: str                    # 上元 / 中元 / 下元
    futou_pillar: str            # 符頭 (ブロック初日) の干支名
    futou_cycle_index: int       # 符頭の干支インデックス
    days_since_futou: int        # 符頭からの経過日数 (0〜4)
    day_cycle_index: int         # 対象日の干支インデックス


def yuan_for_day(day_cycle_index: int) -> YuanInfo:
    """日柱の干支インデックスから、その日が属する元を返す。

    甲・己の日 (符頭) は 5 日ごとに現れるため、直前の符頭から始まる
    5 日ブロックの元を採用する。
    """
    idx = day_cycle_index % 60
    for back in range(5):
        cand = (idx - back) % 60
        if cand in FUTOU_YUAN:
            return YuanInfo(
                yuan=FUTOU_YUAN[cand],
                futou_pillar=pillar_name(cand),
                futou_cycle_index=cand,
                days_since_futou=back,
                day_cycle_index=idx,
            )
    raise RuntimeError("unreachable: futou not found within 5 days")


def dun_for_term(term: str) -> str:
    """節気名から陽遁・陰遁を返す (冬至以後は陽遁、夏至以後は陰遁)。"""
    if term in YANG_DUN_TERMS:
        return DUN_YANG
    return DUN_YIN


def ju_number(term: str, yuan: str) -> int:
    """節気と元から局数を返す。

    上元局は UPPER_YUAN_JU の表、中元・下元は陽遁なら +6 ずつ、
    陰遁なら -6 ずつ、9 で循環させて導く。
    """
    if term not in UPPER_YUAN_JU:
        raise ValueError(f"unknown solar term: {term}")
    if yuan not in YUAN_NAMES:
        raise ValueError(f"unknown yuan: {yuan}")
    upper = UPPER_YUAN_JU[term]
    step = 6 if dun_for_term(term) == DUN_YANG else -6
    offset = YUAN_NAMES.index(yuan)
    return ((upper - 1 + step * offset) % 9) + 1


@dataclass(frozen=True)
class JuInfo:
    """局数の決定結果 (節気・元・遁・局数と、その根拠)。"""

    term: str                    # 出生瞬間が入っている節気
    term_instant: datetime       # その節気の開始瞬間 (JST naive)
    dun: str                     # 陽遁 / 陰遁
    yuan: str                    # 上元 / 中元 / 下元
    ju: int                      # 局数 (1〜9)
    futou_pillar: str            # 符頭の干支名
    days_since_futou: int        # 符頭からの経過日数 (0〜4)
    ju_method: str               # 局数決定方式 ("chaibu" = 拆補法)
    solar_term_backend: str      # 実際に使った節気バックエンド

    def as_dict(self) -> dict:
        return {
            "term": self.term,
            "term_instant": self.term_instant.isoformat(),
            "dun": self.dun,
            "yuan": self.yuan,
            "ju": self.ju,
            "futou_pillar": self.futou_pillar,
            "days_since_futou": self.days_since_futou,
            "ju_method": self.ju_method,
            "solar_term_backend": self.solar_term_backend,
        }


def determine_ju(
    dt: datetime,
    day_cycle_index: int,
    config: MeijutsuConfig | None = None,
) -> JuInfo:
    """出生瞬間と日柱から局数を決定する (拆補法)。

    節気の境界は実際の節気交代の瞬間 (dt は絶対時刻・補正前)。
    元は日柱の干支が属する 5 日ブロックで決める。
    """
    config = config or MeijutsuConfig()
    backend = solar_terms.active_backend(config.solar_term_backend)
    term_instant, term = qimen_calendar.current_term(dt, config.solar_term_backend)
    yuan_info = yuan_for_day(day_cycle_index)
    return JuInfo(
        term=term,
        term_instant=term_instant,
        dun=dun_for_term(term),
        yuan=yuan_info.yuan,
        ju=ju_number(term, yuan_info.yuan),
        futou_pillar=yuan_info.futou_pillar,
        days_since_futou=yuan_info.days_since_futou,
        ju_method=config.qimen_ju_method,
        solar_term_backend=backend,
    )


# ---------------------------------------------------------------------------
# 地盤
# ---------------------------------------------------------------------------
def earth_plate(ju: int, dun: str) -> dict[int, str]:
    """地盤 (宮番号 -> 干) を返す。

    九干 (戊・己・庚・辛・壬・癸・丁・丙・乙) を局数の宮から、
    陽遁は宮番号の昇順、陰遁は降順に配置する。
    """
    if not 1 <= ju <= 9:
        raise ValueError(f"ju must be 1..9: {ju}")
    if dun not in (DUN_YANG, DUN_YIN):
        raise ValueError(f"unknown dun: {dun}")
    step = 1 if dun == DUN_YANG else -1
    plate: dict[int, str] = {}
    for i, stem in enumerate(EARTH_STEMS):
        palace = ((ju - 1 + step * i) % 9) + 1
        plate[palace] = stem
    return plate


def _palace_of_stem(plate: dict[int, str], stem: str) -> int:
    for palace, s in plate.items():
        if s == stem:
            return palace
    raise ValueError(f"stem not on plate: {stem}")


# ---------------------------------------------------------------------------
# 命理レイヤー (『奇門旨帰』系)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class PalaceRelation:
    """各宮の地盤干と命主 (年干) の五行関係 = 六親。"""

    palace: int
    palace_name: str             # 例 "坎一宮"
    earth_stem: str
    element: str                 # 地盤干の五行
    relation: str                # 六親名

    def as_dict(self) -> dict:
        return {
            "palace": self.palace,
            "palace_name": self.palace_name,
            "earth_stem": self.earth_stem,
            "element": self.element,
            "relation": self.relation,
        }


@dataclass(frozen=True)
class MingliResult:
    """命理レイヤーの結果 (関係の事実抽出まで。総合判断はしない)。"""

    profile: str                 # 命理プロファイル名
    life_stem: str               # 命主 = 年干
    life_element: str            # 命主の五行
    life_palace: int | None      # 本命の位置 (年干が地盤にある宮)
    life_palace_status: str      # 確定 / 判定不能
    life_palace_note: str | None
    relations: tuple[PalaceRelation, ...]

    def as_dict(self) -> dict:
        return {
            "profile": self.profile,
            "life_stem": self.life_stem,
            "life_element": self.life_element,
            "life_palace": self.life_palace,
            "life_palace_status": self.life_palace_status,
            "life_palace_note": self.life_palace_note,
            "relations": [r.as_dict() for r in self.relations],
        }


def _six_relation(life_element: str, other_element: str) -> str:
    """命主の五行から見た相手の五行との関係 (六親名) を返す。"""
    if GENERATES[other_element] == life_element:
        return RELATION_GENERATED_BY   # 生我 = 父母
    if GENERATES[life_element] == other_element:
        return RELATION_GENERATES      # 我生 = 子孫
    if other_element == life_element:
        return RELATION_SAME           # 比肩 = 兄弟
    if CONTROLS[other_element] == life_element:
        return RELATION_CONTROLLED_BY  # 克我 = 官禄・疾病
    if CONTROLS[life_element] == other_element:
        return RELATION_CONTROLS       # 我克 = 妻妾・財禄
    raise RuntimeError("unreachable: no five-element relation")


def analyze_mingli(
    year_stem: str,
    plate: dict[int, str],
    config: MeijutsuConfig | None = None,
) -> MingliResult:
    """年干を命主として、本命の位置と各宮の六親を抽出する。

    本命の位置は年干が地盤にある宮とする (『奇門旨帰』系の識別)。
    年干が甲の場合は甲が地盤の九干に現れないため判定不能とする。
    現代諸流派の命宮定義とは同一とは限らないため、プロファイルとして
    分離している (config.qimen_mingli_profile)。
    """
    config = config or MeijutsuConfig()
    if year_stem not in STEMS:
        raise ValueError(f"unknown year stem: {year_stem}")
    life_element = STEM_ELEMENT[STEMS.index(year_stem)]
    if year_stem in plate.values():
        life_palace: int | None = _palace_of_stem(plate, year_stem)
        life_status = STATUS_DETERMINED
        life_note = None
    else:
        life_palace = None
        life_status = STATUS_UNDETERMINED
        life_note = (
            "年干「甲」は地盤の九干に現れない (甲は六儀に隠れる) ため、"
            "本命の位置は判定不能とする (他の干で代用しない)"
            if year_stem == "甲"
            else "年干が地盤に現れないため本命の位置は判定不能とする"
        )
    relations = tuple(
        PalaceRelation(
            palace=palace,
            palace_name=f"{PALACE_NAMES[palace]}{palace}宮",
            earth_stem=plate[palace],
            element=STEM_ELEMENT[STEMS.index(plate[palace])],
            relation=_six_relation(
                life_element, STEM_ELEMENT[STEMS.index(plate[palace])]
            ),
        )
        for palace in PALACES_NUMERIC
    )
    return MingliResult(
        profile=config.qimen_mingli_profile,
        life_stem=year_stem,
        life_element=life_element,
        life_palace=life_palace,
        life_palace_status=life_status,
        life_palace_note=life_note,
        relations=relations,
    )


# ---------------------------------------------------------------------------
# 転盤 (値符・値使・九星・八神)
# ---------------------------------------------------------------------------
@dataclass
class QimenChart:
    """奇門遁甲 (時家転盤) の盤。"""

    ju_info: JuInfo
    year_stem: str
    hour_pillar: str             # 時柱の干支名
    hour_stem: str
    hour_branch: str
    hour_cycle_index: int
    xun_name: str                # 時柱が属する旬 (例 "甲子旬")
    xun_rigi: str                # 旬首の六儀 (甲が隠れる干)
    earth_plate: dict[int, str]  # 地盤: 宮 -> 干
    heaven_plate: dict[int, str]  # 天盤: 宮 -> 干 (回転した星が伴う干)
    star_positions: dict[str, int]  # 九星: 星 -> 宮 (天禽は天芮と同宮)
    door_positions: dict[str, int]  # 八門: 門 -> 宮
    god_positions: dict[str, int]   # 八神: 神 -> 宮
    zhifu_star: str              # 値符の星
    zhifu_origin_palace: int     # 値符の起点宮 (旬首六儀の地盤の宮)
    zhifu_palace: int            # 値符の移動先の宮
    zhifu_parasitic: bool        # 天禽の寄宮 (坤 2) を使ったか
    zhishi_door: str             # 値使の門
    zhishi_origin_palace: int    # 値使の起点宮 (中 5 の場合は坤 2)
    zhishi_palace: int           # 値使の移動先の宮
    zhishi_steps: int            # 値使の歩数 (旬首の地支から時支まで)
    zhishi_center_diverted: bool  # 値使が中 5 に当たって坤 2 に寄せたか
    mingli: MingliResult
    is_candidate: bool = False   # 候補分析 (時刻不明時の列挙) の盤か
    candidate_hour_branch: str | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "ju": self.ju_info.as_dict(),
            "year_stem": self.year_stem,
            "hour_pillar": self.hour_pillar,
            "hour_stem": self.hour_stem,
            "hour_branch": self.hour_branch,
            "xun_name": self.xun_name,
            "xun_rigi": self.xun_rigi,
            "earth_plate": {p: self.earth_plate[p] for p in PALACES_NUMERIC},
            "heaven_plate": {p: self.heaven_plate[p] for p in PALACES_NUMERIC},
            "star_positions": dict(self.star_positions),
            "door_positions": dict(self.door_positions),
            "god_positions": dict(self.god_positions),
            "zhifu": {
                "star": self.zhifu_star,
                "origin_palace": self.zhifu_origin_palace,
                "palace": self.zhifu_palace,
                "parasitic": self.zhifu_parasitic,
            },
            "zhishi": {
                "door": self.zhishi_door,
                "origin_palace": self.zhishi_origin_palace,
                "palace": self.zhishi_palace,
                "steps": self.zhishi_steps,
                "center_diverted": self.zhishi_center_diverted,
            },
            "mingli": self.mingli.as_dict(),
            "is_candidate": self.is_candidate,
            "candidate_hour_branch": self.candidate_hour_branch,
            "notes": self.notes,
        }


def build_qimen_plate(
    ju_info: JuInfo,
    hour_cycle_index: int,
    year_stem: str,
    config: MeijutsuConfig | None = None,
) -> QimenChart:
    """局数と時柱の干支インデックスから転盤を組み立てる。

    値符・値使・九星の回転・八神の配置と、命理レイヤー (年干基準)
    までを含む中核関数。build_qimen_chart は四柱の算出を担い、
    こちらは盤の組み立てだけを行う。
    """
    config = config or MeijutsuConfig()
    dun = ju_info.dun
    plate = earth_plate(ju_info.ju, dun)

    hour_idx = hour_cycle_index % 60
    hour_stem = STEMS[hour_idx % 10]
    hour_branch = BRANCHES[hour_idx % 12]
    xun_start = hour_idx - (hour_idx % 10)
    xun_rigi = XUN_RIGI[xun_start]
    xun_name = f"{pillar_name(xun_start)}旬"

    # 旬首六儀の地盤の宮が値符・値使の起点
    origin = _palace_of_stem(plate, xun_rigi)
    zhifu_star = STAR_HOME[origin]

    # --- 九星の回転 ---
    # 中 5 の天禽は坤 2 の天芮に寄せて扱う (寄宮)。値符が天禽の場合は
    # 起点を坤 2 とし、天禽は回転後も天芮と同宮に置く。
    zhifu_parasitic = origin == 5
    effective_origin = 2 if zhifu_parasitic else origin
    # 値符の移動先: 出生時干が地盤にある宮。時干が甲の場合は甲が
    # 六儀に隠れるため、旬首六儀の宮 (= 起点) がそのまま移動先になる。
    # 移動先が中 5 宮になる場合は、値符は坤 2 宮に寄せる (寄宮)。
    target_stem = xun_rigi if hour_stem == "甲" else hour_stem
    target_raw = _palace_of_stem(plate, target_stem)
    target_center_diverted = target_raw == 5
    target = 2 if target_center_diverted else target_raw
    ring_pos = {palace: i for i, palace in enumerate(RING_ORDER)}
    shift = ring_pos[target] - ring_pos[effective_origin]
    star_positions: dict[str, int] = {}
    for palace in RING_ORDER:
        star = STAR_HOME[palace]
        star_positions[star] = RING_ORDER[(ring_pos[palace] + shift) % len(RING_ORDER)]
    # 天禽は天芮と同行する (寄宮)
    star_positions["天禽"] = star_positions["天芮"]

    # --- 天盤干: 回転した星が元の宮の地盤干を伴う ---
    heaven_plate: dict[int, str] = {}
    for palace in RING_ORDER:
        star = STAR_HOME[palace]
        heaven_plate[star_positions[star]] = plate[palace]
    heaven_plate[5] = plate[5]  # 中 5 の干は回転に加わらず地盤のまま

    # --- 値使の歩行 ---
    # 起点は旬首六儀の宮の本位の門。中 5 に門は無いため坤 2 に寄せる。
    zhishi_origin = 2 if origin == 5 else origin
    zhishi_door = DOOR_HOME[zhishi_origin]
    xun_branch_idx = xun_start % 12
    steps = (hour_idx % 12 - xun_branch_idx) % 12
    step_dir = 1 if dun == DUN_YANG else -1
    numeric_pos = {palace: i for i, palace in enumerate(PALACES_NUMERIC)}
    landed = PALACES_NUMERIC[
        (numeric_pos[zhishi_origin] + step_dir * steps) % len(PALACES_NUMERIC)
    ]
    zhishi_center_diverted = landed == 5
    zhishi_palace = 2 if zhishi_center_diverted else landed
    door_positions = {door: palace for palace, door in DOOR_HOME.items()}
    door_positions[zhishi_door] = zhishi_palace

    # --- 八神: 値符の宮から外周を、陽遁は昇順・陰遁は降順 ---
    god_positions: dict[str, int] = {}
    start_pos = ring_pos[target]
    for i, god in enumerate(EIGHT_GODS):
        god_positions[god] = RING_ORDER[(start_pos + step_dir * i) % len(RING_ORDER)]

    mingli = analyze_mingli(year_stem, plate, config)

    notes: list[str] = []
    notes.append(
        f"局数決定方式: 拆補法 (節気の交代の実瞬間を境界とする) / "
        f"節気バックエンド: {ju_info.solar_term_backend}"
    )
    if zhifu_parasitic:
        notes.append(
            "旬首六儀が中 5 宮にあるため、値符の天禽は坤 2 宮の天芮に"
            "寄せて同行させた (寄宮)"
        )
    if origin == 5:
        notes.append("値使は中 5 宮に門が無いため、起点を坤 2 宮 (死門) に寄せた")
    if zhishi_center_diverted:
        notes.append("値使の歩行が中 5 宮に当たったため、坤 2 宮に寄せた")
    if target_center_diverted:
        notes.append("値符の移動先が中 5 宮のため、坤 2 宮に寄せた (寄宮)")
    if hour_stem == "甲":
        notes.append("時干が甲のため、値符は旬首六儀の宮に留まる (甲は六儀に隠れる)")
    notes.append(
        "命理レイヤーは『奇門旨帰』系プロファイル (年干=命主、本命は"
        "年干が地盤にある宮) であり、現代諸流派の命宮定義と同一とは限らない"
    )

    return QimenChart(
        ju_info=ju_info,
        year_stem=year_stem,
        hour_pillar=pillar_name(hour_idx),
        hour_stem=hour_stem,
        hour_branch=hour_branch,
        hour_cycle_index=hour_idx,
        xun_name=xun_name,
        xun_rigi=xun_rigi,
        earth_plate=plate,
        heaven_plate=heaven_plate,
        star_positions=star_positions,
        door_positions=door_positions,
        god_positions=god_positions,
        zhifu_star=zhifu_star,
        zhifu_origin_palace=origin,
        zhifu_palace=target,
        zhifu_parasitic=zhifu_parasitic,
        zhishi_door=zhishi_door,
        zhishi_origin_palace=zhishi_origin,
        zhishi_palace=zhishi_palace,
        zhishi_steps=steps,
        zhishi_center_diverted=zhishi_center_diverted,
        mingli=mingli,
        notes=notes,
    )


def build_qimen_chart(
    birth_date: date,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
) -> QimenChart:
    """出生日時から時家転盤の奇門盤を組み立てる。

    birth_time が None の場合は時家盤が成立しないため、正午などで
    代用せず QimenTimeUnknownError を送出する。候補盤が必要な場合は
    enumerate_qimen_candidates を使うこと。
    """
    config = config or MeijutsuConfig()
    if birth_time is None:
        raise QimenTimeUnknownError(
            "出生時刻が不明なため時家盤は成立しません (時刻を代用しません)。"
            "12 時支の候補盤は enumerate_qimen_candidates で列挙できます"
        )
    bazi = build_chart(birth_date, birth_time, config)
    if bazi.hour_pillar is None:  # build_chart の契約上到達しない
        raise QimenTimeUnknownError("時柱が得られませんでした")
    raw_dt = datetime.combine(birth_date, birth_time)
    ju_info = determine_ju(raw_dt, bazi.day_pillar.cycle_index, config)
    chart = build_qimen_plate(
        ju_info,
        bazi.hour_pillar.cycle_index,
        bazi.year_pillar.stem,
        config,
    )
    chart.notes = [
        "時柱・日柱は四柱推命モジュールの設定 (子時方式・真太陽時) に従う",
        *chart.notes,
    ]
    return chart


def enumerate_qimen_candidates(
    birth_date: date,
    config: MeijutsuConfig | None = None,
) -> list[QimenChart]:
    """出生時刻不明時に、12 時支それぞれの候補盤を列挙する (候補分析)。

    これは標準方式ではなく、欠けた時刻を補完しないための候補列挙
    機能である。各候補は時辰の中央時刻で計算し、is_candidate と
    candidate_hour_branch で通常の盤と区別する。
    """
    config = config or MeijutsuConfig()
    charts: list[QimenChart] = []
    for branch_i in range(12):
        center_hour = (branch_i * 2) % 24  # 子(0)=0時, 丑(1)=2時, ...
        chart = build_qimen_chart(birth_date, time(center_hour, 0), config)
        chart.is_candidate = True
        chart.candidate_hour_branch = BRANCHES[branch_i]
        chart.notes = [
            "候補分析: 出生時刻不明のため 12 時支の候補盤の一つ。"
            "標準方式の盤ではない",
            *chart.notes,
        ]
        charts.append(chart)
    return charts
