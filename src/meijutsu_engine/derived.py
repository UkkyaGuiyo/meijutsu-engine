"""L2 命式展開: 十神・五行集計など (対応表と集計規則)。"""
from __future__ import annotations

from .constants import (
    BRANCHES,
    CONTROLS,
    GENERATES,
    STEMS,
    STEM_ELEMENT,
    STEM_YANG,
    ZANGGAN_PROFILES,
)

_TEN_GOD_TABLE = {
    # (関係, 陰陽同じか) -> 十神
    ("same", True): "比肩",
    ("same", False): "劫財",
    ("generates_out", True): "食神",   # 日主が生じる
    ("generates_out", False): "傷官",
    ("generates_in", True): "偏印",    # 日主を生じる
    ("generates_in", False): "正印",
    ("controls_out", True): "偏財",    # 日主が剋する
    ("controls_out", False): "正財",
    ("controls_in", True): "七殺",     # 日主を剋する (偏官とも)
    ("controls_in", False): "正官",
}


def ten_god(day_stem: str, other_stem: str) -> str:
    """日主 day_stem に対する other_stem の十神を返す (確度A・対応表)。"""
    d_elem = STEM_ELEMENT[STEMS.index(day_stem)]
    o_elem = STEM_ELEMENT[STEMS.index(other_stem)]
    same_yin_yang = STEM_YANG[STEMS.index(day_stem)] == STEM_YANG[STEMS.index(other_stem)]
    if d_elem == o_elem:
        rel = "same"
    elif GENERATES[d_elem] == o_elem:
        rel = "generates_out"
    elif GENERATES[o_elem] == d_elem:
        rel = "generates_in"
    elif CONTROLS[d_elem] == o_elem:
        rel = "controls_out"
    elif CONTROLS[o_elem] == d_elem:
        rel = "controls_in"
    else:  # 五行関係は上の5種で尽きる
        raise RuntimeError("unreachable element relation")
    return _TEN_GOD_TABLE[(rel, same_yin_yang)]


def zanggan(branch: str, profile: str = "standard") -> list[tuple[str, str]]:
    """地支の蔵干 [(干, 区分)] をプロファイルから返す (確度B)。"""
    return list(ZANGGAN_PROFILES[profile][branch])


def element_count_a(pillars: list[tuple[str, str]]) -> dict[str, int]:
    """五行集計 A方式: 各柱の天干の五行 + 地支の本気 (蔵干の本気) の五行を数える。

    これは単なる集計であり、旺衰判定 (L3) ではない (仕様 §3.5)。
    pillars は (天干, 地支) のリスト。時刻不明時は3柱分だけ渡すこと。
    """
    counts = {e: 0 for e in ["木", "火", "土", "金", "水"]}
    for stem, branch in pillars:
        counts[STEM_ELEMENT[STEMS.index(stem)]] += 1
        main_qi = ZANGGAN_PROFILES["standard"][branch][0][0]
        counts[STEM_ELEMENT[STEMS.index(main_qi)]] += 1
    return counts
