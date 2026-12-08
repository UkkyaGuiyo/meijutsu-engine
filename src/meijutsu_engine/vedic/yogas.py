"""代表的ヨーガの条件判定 (Phase 18)。

E.L.I.S. 調査 #05 §6-1 〜 §6-5 に基づき、ヨーガを「名称の一覧」では
なく条件式を持つルールとして実装する。返すのは条件に一致した
組み合わせ (YogaMatch) であり、ヨーガの強度評価や解釈・吉凶は
分離して扱わない (成立条件と有効性の評価は別の処理。同 §6-1)。

実装するヨーガ:
- ガジャケーサリ: 木星が月からケンドラ (1・4・7・10 番目) にある
  (基本条件のみ。木星の弱体化等の追加条件は qualified として分離する
  方針で、初期仕様では判定しない。同 §6-1)
- パンチャ・マハープルシャ 5 種: 対象惑星が自宮または高揚宮にあり、
  かつラグナからケンドラ (1・4・7・10 ハウス) にある (同 §6-2)
- チャンドラ・マンガラ: 月と火星が同一サインにある (基本条件の合のみ。
  相互アスペクトは追加条件として分離し、初期仕様では含めない。同 §6-5)
- ラージャ・ヨーガ: ケンドラ支配星とトリコーナ支配星のペアが合・
  相互アスペクト・星座交換のいずれかの関係 (サンバンダ) にある
  (同 §6-4)。成立したペアと関係の種類を記録する
- ダナ・ヨーガ: 第 2・5・9・11 ハウスの支配星同士について同じ関係
  判定を行い、成立したペアを記録する (同 §6-3。ダナ・ヨーガは総称
  であり単一条件ではないため、個別のペアとして返す)

ラージャ・ダナとも、支配星の重複 (同じ惑星が複数のハウスを支配する
場合) はペアの重複登録を防ぐ。強度・阻害条件 (燃焼・逆行等) は
初期仕様では条件に含めない。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import MeijutsuConfig
from .chart import VedicChart
from .constants import EXALTATION_SIGNS, OWN_SIGNS, SIGN_LORDS
from .drishti import sambandha

KENDRA_HOUSES = (1, 4, 7, 10)
TRIKONA_HOUSES = (1, 5, 9)
KENDRA_OFFSETS = frozenset({0, 3, 6, 9})  # 基準サインからの距離 (0 始まり)

# パンチャ・マハープルシャの対応 (惑星 -> ヨーガ名)
MAHAPURUSHA_YOGAS = {
    "mars": "ruchaka",
    "mercury": "bhadra",
    "jupiter": "hamsa",
    "venus": "malavya",
    "saturn": "shasha",
}

# ダナ・ヨーガの対象ハウス (同 §6-3 の代表的な形成条件)
DHANA_HOUSES = (2, 5, 9, 11)


@dataclass(frozen=True)
class YogaMatch:
    """条件に一致したヨーガの組み合わせ (強度評価は含まない)。"""

    yoga: str                       # "gaja_kesari" 等
    planets: tuple[str, ...]        # 関与する惑星
    variant: str | None = None      # マハープルシャ名等
    relations: tuple[str, ...] = ()  # サンバンダの種類 (raja / dhana の場合)
    detail: str = ""                # 成立条件の事実記述

    def as_dict(self) -> dict:
        return {
            "yoga": self.yoga,
            "planets": list(self.planets),
            "variant": self.variant,
            "relations": list(self.relations),
            "detail": self.detail,
        }


def _require_lagna(chart: VedicChart, feature: str) -> int:
    if chart.lagna is None:
        raise ValueError(
            f"{feature} には出生ラグナが必要です "
            "(時刻不明 / チャンドラ・ラグナ図では判定できません)"
        )
    return chart.lagna.sign_index


def house_of_sign(lagna_sign_index: int, sign_index: int) -> int:
    """ラグナのサインから数えたハウス番号 (1..12) を返す純粋関数。"""
    return (sign_index - lagna_sign_index) % 12 + 1


def house_lord(chart: VedicChart, house: int) -> str:
    """出生ラグナから数えたハウスの支配星を返す。"""
    if not 1 <= house <= 12:
        raise ValueError(f"house は 1..12 で指定してください: {house}")
    lagna_sign = _require_lagna(chart, "ハウス支配星の導出")
    return SIGN_LORDS[(lagna_sign + house - 1) % 12]


def house_lords(chart: VedicChart, houses: tuple[int, ...]) -> tuple[str, ...]:
    """複数ハウスの支配星を、重複を除いて (ハウス順に) 返す。"""
    lords: list[str] = []
    for house in houses:
        lord = house_lord(chart, house)
        if lord not in lords:
            lords.append(lord)
    return tuple(lords)


# ---------------------------------------------------------------------------
# 個別ヨーガ
# ---------------------------------------------------------------------------


def check_gaja_kesari(chart: VedicChart) -> YogaMatch | None:
    """ガジャケーサリ: 木星が月からケンドラ (1・4・7・10 番目) にある。"""
    moon_sign = chart.grahas["moon"].sign_index
    jupiter_sign = chart.grahas["jupiter"].sign_index
    distance = (jupiter_sign - moon_sign) % 12
    if distance in KENDRA_OFFSETS:
        return YogaMatch(
            yoga="gaja_kesari",
            planets=("moon", "jupiter"),
            detail=(
                f"木星が月から {distance + 1} 番目のサイン (ケンドラ) にある"
                " (基本条件のみ。追加の強度・阻害条件は判定しない)"
            ),
        )
    return None


def check_pancha_mahapurush(chart: VedicChart) -> tuple[YogaMatch, ...]:
    """パンチャ・マハープルシャ: 自宮/高揚宮 + ラグナからケンドラ。"""
    lagna_sign = _require_lagna(chart, "パンチャ・マハープルシャ判定")
    matches: list[YogaMatch] = []
    for planet, variant in MAHAPURUSHA_YOGAS.items():
        pos = chart.grahas[planet]
        dignified = (
            pos.sign_index in OWN_SIGNS[planet]
            or pos.sign_index == EXALTATION_SIGNS[planet]
        )
        house = house_of_sign(lagna_sign, pos.sign_index)
        if dignified and house in KENDRA_HOUSES:
            basis = "自宮" if pos.sign_index in OWN_SIGNS[planet] else "高揚宮"
            matches.append(
                YogaMatch(
                    yoga="pancha_mahapurush",
                    planets=(planet,),
                    variant=variant,
                    detail=(
                        f"{planet} が{basis}にあり、ラグナから第 {house} ハウス "
                        "(ケンドラ) にある (基本条件のみ)"
                    ),
                )
            )
    return tuple(matches)


def check_chandra_mangala(chart: VedicChart) -> YogaMatch | None:
    """チャンドラ・マンガラ: 月と火星が同一サインにある (基本条件の合のみ)。"""
    if chart.grahas["moon"].sign_index == chart.grahas["mars"].sign_index:
        return YogaMatch(
            yoga="chandra_mangala",
            planets=("moon", "mars"),
            relations=("conjunction",),
            detail=(
                "月と火星が同一サインにある (基本条件のみ。"
                "相互アスペクトは追加条件として初期仕様では含めない)"
            ),
        )
    return None


def _lord_pair_matches(
    chart: VedicChart,
    yoga: str,
    lords_a: tuple[str, ...],
    lords_b: tuple[str, ...],
    config: MeijutsuConfig,
) -> tuple[YogaMatch, ...]:
    """2 つの支配星グループ間のサンバンダが成立するペアを列挙する。"""
    matches: list[YogaMatch] = []
    seen: set[frozenset] = set()
    for lord_a in lords_a:
        for lord_b in lords_b:
            if lord_a == lord_b:
                continue
            pair = frozenset((lord_a, lord_b))
            if pair in seen:
                continue
            seen.add(pair)
            relations = sambandha(chart, lord_a, lord_b, config)
            if relations:
                matches.append(
                    YogaMatch(
                        yoga=yoga,
                        planets=(lord_a, lord_b),
                        relations=relations,
                        detail=(
                            f"支配星 {lord_a} と {lord_b} の関係: "
                            + "・".join(relations)
                        ),
                    )
                )
    return tuple(matches)


def check_raja_yoga(
    chart: VedicChart, config: MeijutsuConfig | None = None
) -> tuple[YogaMatch, ...]:
    """ラージャ・ヨーガ: ケンドラ支配星 × トリコーナ支配星のサンバンダ。"""
    config = config or MeijutsuConfig()
    kendra_lords = house_lords(chart, KENDRA_HOUSES)
    trikona_lords = house_lords(chart, TRIKONA_HOUSES)
    return _lord_pair_matches(chart, "raja_yoga", kendra_lords, trikona_lords, config)


def check_dhana_yoga(
    chart: VedicChart, config: MeijutsuConfig | None = None
) -> tuple[YogaMatch, ...]:
    """ダナ・ヨーガ: 第 2・5・9・11 ハウス支配星同士のサンバンダ。"""
    config = config or MeijutsuConfig()
    lords = house_lords(chart, DHANA_HOUSES)
    return _lord_pair_matches(chart, "dhana_yoga", lords, lords, config)


# ---------------------------------------------------------------------------
# 統合
# ---------------------------------------------------------------------------


def detect_yogas(
    chart: VedicChart, config: MeijutsuConfig | None = None
) -> tuple[YogaMatch, ...]:
    """代表的ヨーガの条件判定をまとめて行い、一致した組み合わせを返す。

    ラグナ基準のヨーガを含むため、出生ラグナの無いチャート
    (時刻不明 / チャンドラ・ラグナ図) では明示エラーにする。
    """
    config = config or MeijutsuConfig()
    _require_lagna(chart, "ヨーガ判定")
    matches: list[YogaMatch] = []
    gaja = check_gaja_kesari(chart)
    if gaja is not None:
        matches.append(gaja)
    matches.extend(check_pancha_mahapurush(chart))
    mangala = check_chandra_mangala(chart)
    if mangala is not None:
        matches.append(mangala)
    matches.extend(check_raja_yoga(chart, config))
    matches.extend(check_dhana_yoga(chart, config))
    return tuple(matches)
