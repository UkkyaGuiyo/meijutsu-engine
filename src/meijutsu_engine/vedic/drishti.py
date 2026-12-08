"""グラハ・ドリシュティ (パラシャラ式アスペクト) と惑星間の関係判定 (Phase 18)。

E.L.I.S. 調査 #05 §6-12 に基づく。アスペクトはサイン単位で、全惑星が
自位置から 7 番目のサインを見て、火星 (4・7・8)・木星 (5・7・9)・
土星 (3・7・10) に特殊アスペクトがある。度数単位の部分アスペクト
(1/4・1/2・3/4 等の強度) は初期仕様では扱わない (成立の有無のみ)。

ラーフ・ケートゥはパラシャラの基本規則ではアスペクトしない。5・9 番目
を見る説等の流派差があるため、設定 vedic_node_aspect に枠だけ用意し、
方式は未確定として "none" 以外を未実装として拒否する (config 側)。

関係判定 (サンバンダ) はヨーガ判定の部品として、合 (同一サイン)・
相互アスペクト・星座交換 (相互受容) を分離して返す。同じサインに
存在する惑星同士はアスペクトではなく合 (Yuti) として扱う (同 §6-12)。
ジャイミニの Rashi Drishti は別体系のため本モジュールには混ぜない。
"""
from __future__ import annotations

from ..config import MeijutsuConfig
from .chart import VedicChart
from .constants import GRAHA_ASPECT_OFFSETS, GRAHAS, SIGN_LORDS


def aspect_offsets(planet: str, config: MeijutsuConfig | None = None) -> tuple[int, ...]:
    """惑星がアスペクトする相対位置 (自分のサインを 1 とする数え方) を返す。

    ラーフ・ケートゥは初期仕様ではアスペクトしないため空タプルを返す
    (設定 vedic_node_aspect の方式は未確定・未実装)。
    """
    config = config or MeijutsuConfig()
    if planet in ("rahu", "ketu"):
        if config.vedic_node_aspect != "none":  # pragma: no cover - 設定検証で拒否される
            raise ValueError(
                "ラーフ・ケートゥのアスペクト方式は未確定のため未実装です "
                "(E.L.I.S. 調査 #05 §6-12)"
            )
        return ()
    if planet not in GRAHA_ASPECT_OFFSETS:
        raise ValueError(f"unknown graha: {planet}")
    return GRAHA_ASPECT_OFFSETS[planet]


def aspected_signs(
    planet: str, sign_index: int, config: MeijutsuConfig | None = None
) -> tuple[int, ...]:
    """惑星が sign_index にいる場合にアスペクトするサインの一覧を返す純粋関数。"""
    return tuple(
        (sign_index + offset - 1) % 12
        for offset in aspect_offsets(planet, config)
    )


def does_aspect(
    planet: str,
    from_sign_index: int,
    target_sign_index: int,
    config: MeijutsuConfig | None = None,
) -> bool:
    """planet が from_sign_index から target_sign_index をアスペクトするか。"""
    return target_sign_index in aspected_signs(planet, from_sign_index, config)


def chart_aspects(
    chart: VedicChart, config: MeijutsuConfig | None = None
) -> dict[str, tuple[int, ...]]:
    """出生チャートの全グラハについて、アスペクト先のサイン一覧を返す。"""
    config = config or MeijutsuConfig()
    return {
        body: aspected_signs(body, pos.sign_index, config)
        for body, pos in chart.grahas.items()
    }


def aspecting_grahas(
    chart: VedicChart,
    target_sign_index: int,
    config: MeijutsuConfig | None = None,
) -> tuple[str, ...]:
    """対象サインをアスペクトしているグラハの一覧を返す。"""
    config = config or MeijutsuConfig()
    return tuple(
        body
        for body in GRAHAS
        if does_aspect(body, chart.grahas[body].sign_index, target_sign_index, config)
    )


def mutual_aspect(
    chart: VedicChart,
    planet_a: str,
    planet_b: str,
    config: MeijutsuConfig | None = None,
) -> bool:
    """2 惑星が互いのサインをアスペクトし合うか (相互アスペクト)。"""
    config = config or MeijutsuConfig()
    sign_a = chart.grahas[planet_a].sign_index
    sign_b = chart.grahas[planet_b].sign_index
    return does_aspect(planet_a, sign_a, sign_b, config) and does_aspect(
        planet_b, sign_b, sign_a, config
    )


def is_exchange(
    planet_a: str, sign_a: int, planet_b: str, sign_b: int
) -> bool:
    """星座交換 (相互受容) の判定: 各惑星が相手の自宮にいるか (純粋関数)。"""
    return SIGN_LORDS[sign_a] == planet_b and SIGN_LORDS[sign_b] == planet_a


def sambandha(
    chart: VedicChart,
    planet_a: str,
    planet_b: str,
    config: MeijutsuConfig | None = None,
) -> tuple[str, ...]:
    """2 惑星の関係 (サンバンダ) を、成立した種類のタプルで返す。

    種類は "conjunction" (同一サインの合) / "mutual_aspect" (相互
    アスペクト) / "exchange" (星座交換)。複数が同時に成立する場合は
    全て併記し、消去しない。関係が無ければ空タプル。
    """
    config = config or MeijutsuConfig()
    if planet_a == planet_b:
        raise ValueError("sambandha は異なる 2 惑星に対して判定します")
    sign_a = chart.grahas[planet_a].sign_index
    sign_b = chart.grahas[planet_b].sign_index
    relations: list[str] = []
    if sign_a == sign_b:
        relations.append("conjunction")
    if mutual_aspect(chart, planet_a, planet_b, config):
        relations.append("mutual_aspect")
    if is_exchange(planet_a, sign_a, planet_b, sign_b):
        relations.append("exchange")
    return tuple(relations)
