"""惑星の基礎状態判定 (Phase 18)。

E.L.I.S. 調査 #05 §6-6 〜 §6-11 に基づく機械判定:
- ディグニティ: 高揚 (ウッチャ)・減衰 (ニーチャ)・自宮
  (スワクシェートラ)・ムーラトリコーナ (度数範囲)
- 友好関係: 自然的友好関係 (§6-7 の表) と一時的友好関係 (§6-8) の
  合成による、在宮の支配星 (ディスポジタ) との関係
- 燃焼 (アスタ): 太陽との離角と惑星別閾値 (§6-10)
- 惑星戦争 (グラハ・ユッダ): 黄経差 1 度未満の「成立」のみ (§6-11)。
  勝敗は黄緯等を含む規則の底本確認が必要なため判定しない。

いずれも状態の検出までであり、強さの定量評価 (シャドバラ等) や
吉凶の意味付けは返さない。ムーラトリコーナの範囲表と燃焼の閾値は
採用プロファイルの値であり、流派差があり得ることを定数側に明記する。
ラーフ・ケートゥにはディグニティ・友好関係の表が無いため対象外とし、
明示エラーにする (推測で埋めない)。
"""
from __future__ import annotations

from dataclasses import dataclass

from .chart import VedicChart
from .constants import (
    CLASSICAL_GRAHAS,
    COMBUSTION_ORBS,
    EXALTATION_SIGNS,
    MOOLATRIKONA_RANGES,
    NATURAL_RELATIONS,
    OWN_SIGNS,
    SIGN_LORDS,
    WAR_PLANETS,
)


def _require_classical(planet: str, feature: str) -> None:
    if planet not in CLASSICAL_GRAHAS:
        raise ValueError(
            f"{feature} は古典 7 惑星のみが対象です (ラーフ・ケートゥには"
            f"対応表がありません): {planet}"
        )


def angular_separation(longitude_a: float, longitude_b: float) -> float:
    """2 黄経の最短角距離 (0..180 度) を返す純粋関数。"""
    diff = abs(longitude_a - longitude_b) % 360.0
    return min(diff, 360.0 - diff)


# ---------------------------------------------------------------------------
# ディグニティ
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Dignity:
    planet: str
    sign_index: int
    degree_in_sign: float
    exalted: bool        # 高揚 (ウッチャ)
    debilitated: bool    # 減衰 (ニーチャ)
    own_sign: bool       # 自宮 (スワクシェートラ)
    moolatrikona: bool   # ムーラトリコーナ (度数範囲)
    sign_lord: str       # 在宮の支配星

    def as_dict(self) -> dict:
        return {
            "planet": self.planet,
            "sign_index": self.sign_index,
            "degree_in_sign": self.degree_in_sign,
            "exalted": self.exalted,
            "debilitated": self.debilitated,
            "own_sign": self.own_sign,
            "moolatrikona": self.moolatrikona,
            "sign_lord": self.sign_lord,
        }


def dignity_of(planet: str, sign_index: int, degree_in_sign: float) -> Dignity:
    """惑星・サイン・サイン内度数からディグニティを判定する純粋関数。

    減衰は高揚の反対サイン。ムーラトリコーナはサインと度数範囲
    [開始, 終了) の両方で判定する (constants.MOOLATRIKONA_RANGES)。
    """
    _require_classical(planet, "ディグニティ判定")
    if not 0 <= sign_index <= 11:
        raise ValueError(f"sign_index は 0..11 で指定してください: {sign_index}")
    exaltation_sign = EXALTATION_SIGNS[planet]
    mt_sign, mt_start, mt_end = MOOLATRIKONA_RANGES[planet]
    return Dignity(
        planet=planet,
        sign_index=sign_index,
        degree_in_sign=degree_in_sign,
        exalted=sign_index == exaltation_sign,
        debilitated=sign_index == (exaltation_sign + 6) % 12,
        own_sign=sign_index in OWN_SIGNS[planet],
        moolatrikona=sign_index == mt_sign and mt_start <= degree_in_sign < mt_end,
        sign_lord=SIGN_LORDS[sign_index],
    )


def chart_dignities(chart: VedicChart) -> dict[str, Dignity]:
    """出生チャートの古典 7 惑星についてディグニティを判定する。"""
    return {
        body: dignity_of(body, pos.sign_index, pos.degree_in_sign)
        for body, pos in chart.grahas.items()
        if body in CLASSICAL_GRAHAS
    }


# ---------------------------------------------------------------------------
# 友好関係 (自然的 + 一時的の合成)
# ---------------------------------------------------------------------------

# 一時的友好になる相対位置 (自分のサインを 1 として数える)。
# それ以外 (1・5・6・7・8・9 番目) は一時的敵対 (E.L.I.S. 調査 #05 §6-8)。
TEMPORARY_FRIEND_POSITIONS = frozenset({2, 3, 4, 10, 11, 12})

# 合成表 (同 §6-8)
_COMPOUND_TABLE = {
    ("friend", "friend"): "great_friend",    # 大友好
    ("enemy", "enemy"): "great_enemy",       # 大敵対
    ("friend", "enemy"): "neutral",
    ("enemy", "friend"): "neutral",
    ("neutral", "friend"): "friend",
    ("neutral", "enemy"): "enemy",
}


def natural_relation(planet: str, other: str) -> str:
    """自然的友好関係を返す純粋関数 ("friend" / "enemy" / "neutral")。"""
    _require_classical(planet, "自然的友好関係")
    _require_classical(other, "自然的友好関係")
    if planet == other:
        raise ValueError("自然的友好関係は自分自身には定義されません")
    return NATURAL_RELATIONS[planet][other]


def temporary_relation(from_sign_index: int, to_sign_index: int) -> str:
    """一時的友好関係を返す純粋関数。

    to のサインが from のサインから数えて 2・3・4・10・11・12 番目なら
    "friend"、それ以外は "enemy"。この関係は対称である (相手から
    数えても同じ側になる)。
    """
    position = (to_sign_index - from_sign_index) % 12 + 1
    return "friend" if position in TEMPORARY_FRIEND_POSITIONS else "enemy"


def compound_relation(natural: str, temporary: str) -> str:
    """自然的関係と一時的関係の合成結果を返す純粋関数。"""
    try:
        return _COMPOUND_TABLE[(natural, temporary)]
    except KeyError:
        raise ValueError(
            f"unknown relation pair: natural={natural!r}, temporary={temporary!r}"
        ) from None


@dataclass(frozen=True)
class PlacementRelation:
    """惑星と、その在宮の支配星 (ディスポジタ) との合成友好関係。"""

    planet: str
    sign_index: int
    dispositor: str
    natural: str | None      # 自宮の場合は None (自分自身との関係は無い)
    temporary: str | None    # 自宮の場合は None
    compound: str            # "great_friend" / "friend" / "neutral" /
    #                          "enemy" / "great_enemy" / "own_sign"

    def as_dict(self) -> dict:
        return {
            "planet": self.planet,
            "sign_index": self.sign_index,
            "dispositor": self.dispositor,
            "natural": self.natural,
            "temporary": self.temporary,
            "compound": self.compound,
        }


def placement_relation(
    planet_sign_index: int,
    planet: str,
    dispositor_sign_index: int,
) -> PlacementRelation:
    """惑星の在宮と支配星の位置から合成友好関係を判定する純粋関数。

    dispositor_sign_index は支配星がいるサイン。一時的関係は惑星と
    支配星のサイン位置の関係で判定する (対称な規則のため向きは
    結果に影響しない)。惑星が自宮にいる場合は支配星が自分自身に
    なるため、関係は合成せず compound="own_sign" として分離する。
    """
    _require_classical(planet, "在宮の友好関係")
    dispositor = SIGN_LORDS[planet_sign_index]
    if dispositor == planet:
        return PlacementRelation(
            planet=planet,
            sign_index=planet_sign_index,
            dispositor=dispositor,
            natural=None,
            temporary=None,
            compound="own_sign",
        )
    natural = NATURAL_RELATIONS[planet][dispositor]
    temporary = temporary_relation(planet_sign_index, dispositor_sign_index)
    return PlacementRelation(
        planet=planet,
        sign_index=planet_sign_index,
        dispositor=dispositor,
        natural=natural,
        temporary=temporary,
        compound=compound_relation(natural, temporary),
    )


def chart_placement_relations(chart: VedicChart) -> dict[str, PlacementRelation]:
    """出生チャートの古典 7 惑星について、在宮の合成友好関係を判定する。"""
    result: dict[str, PlacementRelation] = {}
    for body in CLASSICAL_GRAHAS:
        pos = chart.grahas[body]
        dispositor = SIGN_LORDS[pos.sign_index]
        dispositor_pos = chart.grahas[dispositor]
        result[body] = placement_relation(
            pos.sign_index, body, dispositor_pos.sign_index
        )
    return result


# ---------------------------------------------------------------------------
# 燃焼 (アスタ)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Combustion:
    planet: str
    separation_degrees: float  # 太陽との黄経離角
    threshold_degrees: float   # 採用プロファイルの閾値
    is_combust: bool           # 離角が閾値「未満」で燃焼

    def as_dict(self) -> dict:
        return {
            "planet": self.planet,
            "separation_degrees": self.separation_degrees,
            "threshold_degrees": self.threshold_degrees,
            "is_combust": self.is_combust,
        }


def combustion_of(planet: str, separation_degrees: float) -> Combustion:
    """太陽との離角から燃焼を判定する純粋関数 (閾値は COMBUSTION_ORBS)。"""
    if planet not in COMBUSTION_ORBS:
        raise ValueError(
            f"燃焼判定の対象外です (対象は月・火星・水星・木星・金星・土星): {planet}"
        )
    threshold = COMBUSTION_ORBS[planet]
    return Combustion(
        planet=planet,
        separation_degrees=separation_degrees,
        threshold_degrees=threshold,
        is_combust=separation_degrees < threshold,
    )


def chart_combustions(chart: VedicChart) -> dict[str, Combustion]:
    """出生チャートの対象 6 惑星について燃焼を判定する。"""
    sun_lon = chart.grahas["sun"].longitude
    return {
        body: combustion_of(
            body, angular_separation(chart.grahas[body].longitude, sun_lon)
        )
        for body in COMBUSTION_ORBS
    }


# ---------------------------------------------------------------------------
# 惑星戦争 (グラハ・ユッダ)
# ---------------------------------------------------------------------------

# 戦争成立の黄経差の上限 (度)。この値「未満」で成立とする (同 §6-11)
WAR_SEPARATION_LIMIT = 1.0


@dataclass(frozen=True)
class PlanetaryWar:
    planet_a: str
    planet_b: str
    separation_degrees: float

    def as_dict(self) -> dict:
        return {
            "planet_a": self.planet_a,
            "planet_b": self.planet_b,
            "separation_degrees": self.separation_degrees,
        }


def planetary_wars(chart: VedicChart) -> tuple[PlanetaryWar, ...]:
    """惑星戦争の成立ペアを検出する。

    対象は火星・水星・木星・金星・土星の 5 惑星で、黄経差が 1 度未満の
    ペアを「戦争の成立」として記録するだけにとどめる。勝敗の判定は
    黄緯等を含む規則の底本確認が必要なため行わない (同 §6-11)。
    """
    wars: list[PlanetaryWar] = []
    for i, body_a in enumerate(WAR_PLANETS):
        for body_b in WAR_PLANETS[i + 1:]:
            separation = angular_separation(
                chart.grahas[body_a].longitude, chart.grahas[body_b].longitude
            )
            if separation < WAR_SEPARATION_LIMIT:
                wars.append(
                    PlanetaryWar(
                        planet_a=body_a,
                        planet_b=body_b,
                        separation_degrees=separation,
                    )
                )
    return tuple(wars)
