"""奇門遁甲用の 24 節気暦。

奇門の局数は 24 節気で切り替わるため、四柱推命の 12 節だけでは足りない。
ここでは solar_terms と同じバックエンド解決 (sxtwl があれば sxtwl、
無ければ Meeus 近似) で 24 節気すべての瞬間を返す。

- sxtwl: 節気表 (jqIndex: 0=冬至, 1=小寒, ..., 23=大雪) を直接引く。
- approx: 太陽黄経 (各節気は 15 度間隔) を solar_terms の近似式で解く。
  近似の限界 (節入り時刻に ±30 分程度の誤差があり得る) は solar_terms
  の docstring のとおりであり、結果には使用バックエンドを明示する。

拆補法では節気の交代の実瞬間が境界になるため、この暦は「その瞬間に
どの節気の期間に入っているか」を返す。
"""
from __future__ import annotations

from datetime import datetime
from functools import lru_cache

from .. import solar_terms

# jqIndex -> (節気名, 太陽黄経, 概算月, 概算日)
# jqIndex は solar_terms の docstring の対応 (0=冬至, 1=小寒, 2=大寒,
# 3=立春, 4=雨水, 5=驚蟄, 6=春分, 7=清明, 8=穀雨, 9=立夏, 10=小満,
# 11=芒種, 12=夏至, 13=小暑, 14=大暑, 15=立秋, 16=処暑, 17=白露,
# 18=秋分, 19=寒露, 20=霜降, 21=立冬, 22=小雪, 23=大雪)
_JQ_TABLE = {
    0: ("冬至", 270.0, 12, 22),
    1: ("小寒", 285.0, 1, 5),
    2: ("大寒", 300.0, 1, 20),
    3: ("立春", 315.0, 2, 4),
    4: ("雨水", 330.0, 2, 19),
    5: ("驚蟄", 345.0, 3, 5),
    6: ("春分", 0.0, 3, 20),
    7: ("清明", 15.0, 4, 5),
    8: ("穀雨", 30.0, 4, 20),
    9: ("立夏", 45.0, 5, 5),
    10: ("小満", 60.0, 5, 21),
    11: ("芒種", 75.0, 6, 5),
    12: ("夏至", 90.0, 6, 21),
    13: ("小暑", 105.0, 7, 7),
    14: ("大暑", 120.0, 7, 22),
    15: ("立秋", 135.0, 8, 7),
    16: ("処暑", 150.0, 8, 23),
    17: ("白露", 165.0, 9, 7),
    18: ("秋分", 180.0, 9, 23),
    19: ("寒露", 195.0, 10, 8),
    20: ("霜降", 210.0, 10, 23),
    21: ("立冬", 225.0, 11, 7),
    22: ("小雪", 240.0, 11, 22),
    23: ("大雪", 255.0, 12, 7),
}

TERM_NAMES_BY_JQ = {jq: name for jq, (name, _lon, _m, _d) in _JQ_TABLE.items()}


@lru_cache(maxsize=None)
def _sxtwl_terms_for_year(year: int) -> tuple[tuple[datetime, str], ...]:
    """暦年 year の中に起こる 24 節気の (瞬間 JST naive, 節気名) を時刻順で返す。"""
    sxtwl = solar_terms._load_sxtwl()
    found: dict[int, datetime] = {}
    # getJieQiByYear(y) は立春(y) 〜 立春(y+1) の節気列を返すため、
    # 暦年の端の節気を拾うには前年分も走査する (kyusei.calendar と同じ方式)。
    for y in (year - 1, year):
        for info in sxtwl.getJieQiByYear(y):
            jq = int(info.jqIndex)
            instant = solar_terms._sxtwl_jd_to_jst(float(info.jd))
            if instant.year == year:
                found[jq] = instant
    out = [(found[jq], TERM_NAMES_BY_JQ[jq]) for jq in found]
    out.sort(key=lambda x: x[0])
    return tuple(out)


def term_instants_around(dt: datetime, backend: str = "auto") -> list[tuple[datetime, str]]:
    """dt の前後 (前年〜翌年) の 24 節気の瞬間と節気名のリスト (時刻順)。"""
    if solar_terms.active_backend(backend) == "sxtwl":
        out: list[tuple[datetime, str]] = []
        for year in (dt.year - 1, dt.year, dt.year + 1):
            out.extend(_sxtwl_terms_for_year(year))
        out.sort(key=lambda x: x[0])
        return out
    out = []
    for year in (dt.year - 1, dt.year, dt.year + 1):
        for jq in range(24):
            name, lon, m, d = _JQ_TABLE[jq]
            out.append((solar_terms._approx_term_instant(year, lon, m, d), name))
    out.sort(key=lambda x: x[0])
    return out


def current_term(dt: datetime, backend: str = "auto") -> tuple[datetime, str]:
    """dt の時点で期間に入っている節気の (開始瞬間, 節気名) を返す。

    拆補法の境界は節気の交代の実瞬間であるため、dt が節気の瞬間と
    一致する場合はその節気側に入る (instant <= dt を採用)。
    """
    result = None
    for instant, name in term_instants_around(dt, backend):
        if instant <= dt:
            result = (instant, name)
        else:
            break
    if result is None:  # 理論上到達しない
        raise RuntimeError("no solar term found before datetime")
    return result
