"""太乙神数 (太乙人道命法) の枠組み (Phase 34)。

太乙人道命法は『古今図書集成』術数部汇考 697・698 巻に収録された
専用の出生命理体系であり、現代の創作ではない古典的根拠を持つ
(E.L.I.S. 調査 #12)。ただし、数値計算に必要な正本データは
未確定であることが同調査で判明している:

- 祖数・歳実数・節数の正本テーブルが未入手 (回収した数値例には
  剰余計算と一致しないものがあり、原本照合が必要)
- 七十二局表は版の確定と原本照合が必要
- 命宮・身宮の確定位置は、手順要約だけでは一意のアルゴリズムに
  落とせない

したがって本モジュールは「確定できる部分だけ」を実装する:

- 十六神の配置表・太乙九宮・十二宮名 (constants)
- 命宮の進行方向 (年干の陰陽と性別で決まる部分)
- 人道命法の剰余計算の算術 (入力値を外部から与えた場合のみ)

盤の生成 API (compute_taiyi_chart) は、不足している正本データを
理由として列挙した未確定 (UNRESOLVED) の結果を返す。数値を
でっち上げない。通常の太乙四計 (360 周期) は人道命法 (720 周期)
とは別体系として型を分け (compute_four_counts_chart)、混用しない。

出典仕様: notes/elis_research_12_sanshiki.md (E.L.I.S. 調査 #12)
"""
from __future__ import annotations

from dataclasses import dataclass

from ..constants import STEMS, STEM_YANG
from .constants import (
    DIRECTION_BACKWARD,
    DIRECTION_FORWARD,
    RENDAO_DI_MODULUS,
    RENDAO_REN_MODULUS,
    RENDAO_TIAN_MODULUS,
    SYSTEM_FOUR_COUNTS,
    SYSTEM_RENDAO,
    TWELVE_PALACE_NAMES,
    UNRESOLVED_ITEMS,
)

STATUS_DETERMINED = "確定"
STATUS_UNRESOLVED = "未確定"

GENDERS = ("male", "female")


# ---------------------------------------------------------------------------
# 命宮の進行方向 (確定済み)
# ---------------------------------------------------------------------------
def life_palace_direction(year_stem: str, gender: str) -> str:
    """命宮の進行方向を返す (年干の陰陽と性別で決まる)。

    陽男=順行 / 陰男=逆行 / 陰女=順行 / 陽女=逆行 (調査 #12)。
    これは「方向」だけの確定であり、命宮の確定位置そのものは
    未確定である (constants.UNRESOLVED_ITEMS 参照)。
    """
    if year_stem not in STEMS or len(year_stem) != 1:
        raise ValueError(f"unknown year_stem: {year_stem!r}")
    if gender not in GENDERS:
        raise ValueError(f"unknown gender: {gender!r} (male / female)")
    yang = STEM_YANG[STEMS.index(year_stem)]
    if yang == (gender == "male"):
        return DIRECTION_FORWARD
    return DIRECTION_BACKWARD


# ---------------------------------------------------------------------------
# 人道命法の剰余計算 (算術のみ確定済み)
# ---------------------------------------------------------------------------
def _validate_count(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} は整数で与えること: {value!r}")
    if value < 0:
        raise ValueError(f"{name} は 0 以上で与えること: {value!r}")
    return value


@dataclass(frozen=True)
class RenDaoInput:
    """人道命法の剰余計算への入力 (外部から与える値)。

    祖数・歳実数・節数・節後日数。正本テーブルは未入手のため、
    出生情報からこれらの値を導出する機能は持たない。値の出所は
    呼び出し側の責任であり、本型は算術の入力としてだけ使う。
    """

    zushu: int          # 祖数
    suijitsu: int       # 歳実数
    setsu: int          # 節数
    days_after_term: int  # 節後日数

    def __post_init__(self) -> None:
        _validate_count("zushu (祖数)", self.zushu)
        _validate_count("suijitsu (歳実数)", self.suijitsu)
        _validate_count("setsu (節数)", self.setsu)
        _validate_count("days_after_term (節後日数)", self.days_after_term)

    @property
    def total(self) -> int:
        return self.zushu + self.suijitsu + self.setsu + self.days_after_term


@dataclass(frozen=True)
class RenDaoNumbers:
    """人道命法の三数 (天数・地数・人数) の剰余計算結果。

    算術: 合計 -> 天数 = 合計 mod 720 -> 地数 = 天数 mod 72 ->
    人数 = 地数 mod 12。
    剰余が 0 の場合の置換規則は未確定のため、0 は 0 のまま保持し、
    0 が出た位置を zero_positions に記録する (勝手に置換しない)。
    """

    source: RenDaoInput
    total: int
    tianshu: int        # 天数 (合計 mod 720)
    dishu: int          # 地数 (天数 mod 72)
    renshu: int         # 人数 (地数 mod 12)
    zero_positions: tuple[str, ...]  # 剰余が 0 になった位置 ("天数" 等)

    @property
    def has_zero_remainder(self) -> bool:
        return bool(self.zero_positions)


def compute_rendao_numbers(source: RenDaoInput) -> RenDaoNumbers:
    """入力値から三数を剰余計算する (算術のみ。表の参照はしない)。"""
    if not isinstance(source, RenDaoInput):
        raise ValueError(f"source は RenDaoInput で与えること: {source!r}")
    total = source.total
    tianshu = total % RENDAO_TIAN_MODULUS
    dishu = tianshu % RENDAO_DI_MODULUS
    renshu = dishu % RENDAO_REN_MODULUS
    zero_positions = tuple(
        name
        for name, value in (("天数", tianshu), ("地数", dishu), ("人数", renshu))
        if value == 0
    )
    return RenDaoNumbers(
        source=source,
        total=total,
        tianshu=tianshu,
        dishu=dishu,
        renshu=renshu,
        zero_positions=zero_positions,
    )


# ---------------------------------------------------------------------------
# 盤の生成 (未確定を型として返す)
# ---------------------------------------------------------------------------
# 盤が確定できない理由 (constants.UNRESOLVED_ITEMS と対応する)。
_REASON_MISSING_TABLES = (
    "祖数・歳実数・節数の正本テーブルが未入手のため、出生情報から"
    "三数 (天数・地数・人数) を導出できない"
)
_REASON_MISSING_TABLES_WITH_INPUT = (
    "三数は外部から与えられた入力値への剰余計算であり、その値の"
    "正本 (祖数・歳実数・節数のテーブル) は未照合である"
)
_REASON_72_BUREAUS = (
    "七十二局表の版が未確定 (原本照合が必要) のため、局に基づく"
    "神将配置・主客算ができない"
)
_REASON_LIFE_BODY_PALACE = (
    "命宮・身宮の確定位置は、手順要約だけでは一意のアルゴリズムに"
    "落とせないため未確定 (進行方向のみ確定済み)"
)
_REASON_ZERO_SUBSTITUTION = (
    "剰余が 0 の場合の置換規則が未確定のため、0 が関係する盤の"
    "解釈は確定できない"
)


@dataclass(frozen=True)
class TaiyiChart:
    """太乙人道命法の盤 (現時点では未確定の結果を型として保持する)。

    status は常に STATUS_UNRESOLVED。正本テーブルが揃うまでは
    命宮・身宮の位置を返さない。確定できる部分 (進行方向、外部
    入力への剰余計算) だけを分離して保持する。
    """

    system: str                          # SYSTEM_RENDAO (720 周期)
    status: str                          # STATUS_UNRESOLVED
    numbers: RenDaoNumbers | None        # 外部入力を与えた場合のみ
    life_palace_direction: str | None    # 年干と性別を与えた場合のみ
    life_palace_position: None           # 未確定 (常に None)
    body_palace_position: None           # 未確定 (常に None)
    palace_names: tuple[str, ...]        # 十二宮名 (確定済みの静的データ)
    unresolved_reasons: tuple[str, ...]
    notes: tuple[str, ...]


def compute_taiyi_chart(
    year_stem: str | None = None,
    gender: str | None = None,
    rendao_input: RenDaoInput | None = None,
) -> TaiyiChart:
    """太乙人道命法の盤を生成する (現時点では未確定を返す)。

    出生の日時からは盤を生成しない。人道命法の入力 (祖数・歳実数・
    節数) は暦の正本テーブルから導くものであり、そのテーブルが
    未入手の現時点では日時からの導出自体ができないためである
    (推測で導出しない)。

    引数:
    - year_stem / gender: 与えられた場合、確定済みの部分である
      命宮の進行方向だけを結果に含める。
    - rendao_input: 与えられた場合、三数の剰余計算 (算術) だけを
      行い結果に含める。盤全体はそれでも未確定のままである。
    """
    direction: str | None = None
    if year_stem is not None and gender is not None:
        direction = life_palace_direction(year_stem, gender)

    numbers: RenDaoNumbers | None = None
    if rendao_input is not None:
        numbers = compute_rendao_numbers(rendao_input)

    reasons = [
        _REASON_MISSING_TABLES if numbers is None else _REASON_MISSING_TABLES_WITH_INPUT,
        _REASON_72_BUREAUS,
        _REASON_LIFE_BODY_PALACE,
        _REASON_ZERO_SUBSTITUTION,
    ]
    notes = [
        "太乙人道命法は『古今図書集成』697・698 巻に収録された専用の"
        "出生命理体系 (古典的根拠あり)",
        "未確定事項の正本は constants.UNRESOLVED_ITEMS",
    ]
    if direction is None:
        notes.append(
            "命宮の進行方向は年干と性別の両方が必要であり、未指定の"
            "ため含まれていない"
        )
    return TaiyiChart(
        system=SYSTEM_RENDAO,
        status=STATUS_UNRESOLVED,
        numbers=numbers,
        life_palace_direction=direction,
        life_palace_position=None,
        body_palace_position=None,
        palace_names=TWELVE_PALACE_NAMES,
        unresolved_reasons=tuple(reasons),
        notes=tuple(notes),
    )


# ---------------------------------------------------------------------------
# 通常の太乙四計 (360 周期): 人道命法とは別体系
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FourCountsChart:
    """通常の太乙四計 (歳計・月計・日計・時計) の盤。

    人道命法 (720 周期) とは別体系であり、型を分けて混用しない。
    積年・入局の正本テーブルが未収録のため、現時点では未確定を返す。
    """

    system: str                          # SYSTEM_FOUR_COUNTS (360 周期)
    status: str                          # STATUS_UNRESOLVED
    cycle: int                           # 360
    unresolved_reasons: tuple[str, ...]
    notes: tuple[str, ...]


def compute_four_counts_chart() -> FourCountsChart:
    """太乙四計の盤を生成する (現時点では未確定を返す)。"""
    return FourCountsChart(
        system=SYSTEM_FOUR_COUNTS,
        status=STATUS_UNRESOLVED,
        cycle=360,
        unresolved_reasons=(
            "四計の積年・入局の正本テーブルが未収録のため、歳計・月計・"
            "日計・時計のいずれも計算できない",
            "四計は人道命法 (720 周期) とは別体系であり、人道命法の"
            "剰余計算を流用しない",
        ),
        notes=(
            "四計の未確定事項は constants.UNRESOLVED_ITEMS の"
            "「通常の太乙四計 (360 周期) の積年・入局表」を参照",
        ),
    )


def unresolved_items() -> tuple[dict[str, str], ...]:
    """太乙神数の未確定事項の一覧を返す (constants の正本)。"""
    return UNRESOLVED_ITEMS
