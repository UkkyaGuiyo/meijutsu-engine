"""節気 (12節) 時刻の計算。

バックエンド (2種・設定で切替):
- ``sxtwl`` (任意バックエンド): 暦ライブラリ sxtwl が import できる環境では
  こちらを使う。節入り時刻は分単位で公知の実績値と一致する (検証実績:
  2024年立春 = 2月4日 17:27 JST、2026年立春 = 2月4日 05:02 JST、
  いずれも国立天文台暦要項の値と分単位で一致。詳細は README)。
- ``approx`` (フォールバック): 天文ライブラリに依存しない太陽黄経の
  低精度近似式 (Meeus の略式、黄経誤差おおよそ 0.01〜0.02 度) から
  節入り時刻を二分探索で求める。太陽は 1 時間に約 0.04 度進むため、
  節入り時刻の誤差は概ね ±30 分以内と見込まれるが、**近似であり
  保証はない**。節入り前後 数十分以内の出生では月柱・年柱が誤る
  可能性がある。この限界を隠さず、結果 (Chart.notes / as_dict の
  ``solar_term_backend``) に使用バックエンドを明示する。

バックエンド指定 (MeijutsuConfig.solar_term_backend):
- ``auto`` (デフォルト): sxtwl が使えれば sxtwl、無ければ approx に
  フォールバックする。
- ``sxtwl``: sxtwl を要求するが、無い環境では approx にフォールバックし、
  その旨が結果に明示される (例外にはしない)。
- ``approx``: 常に近似式を使う。
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from functools import lru_cache

JST = timezone(timedelta(hours=9))

# 12節: (太陽黄経, 月支index, 概算日 (月, 日))  月支は 寅=2 から始まる
JIE_TERMS = [
    (315.0, 2, (2, 4)),    # 立春 -> 寅月
    (345.0, 3, (3, 6)),    # 驚蟄 -> 卯月
    (15.0, 4, (4, 5)),     # 清明 -> 辰月
    (45.0, 5, (5, 6)),     # 立夏 -> 巳月
    (75.0, 6, (6, 6)),     # 芒種 -> 午月
    (105.0, 7, (7, 7)),    # 小暑 -> 未月
    (135.0, 8, (8, 8)),    # 立秋 -> 申月
    (165.0, 9, (9, 8)),    # 白露 -> 酉月
    (195.0, 10, (10, 8)),  # 寒露 -> 戌月
    (225.0, 11, (11, 7)),  # 立冬 -> 亥月
    (255.0, 0, (12, 7)),   # 大雪 -> 子月
    (285.0, 1, (1, 6)),    # 小寒 -> 丑月
]

# ---------------------------------------------------------------------------
# バックエンド解決
# ---------------------------------------------------------------------------

_sxtwl_module = None
_sxtwl_checked = False


def _load_sxtwl():
    """sxtwl を一度だけ import 試行し、モジュール (または None) を返す。"""
    global _sxtwl_module, _sxtwl_checked
    if not _sxtwl_checked:
        _sxtwl_checked = True
        try:
            import sxtwl  # type: ignore

            _sxtwl_module = sxtwl
        except Exception:
            _sxtwl_module = None
    return _sxtwl_module


def sxtwl_available() -> bool:
    return _load_sxtwl() is not None


def active_backend(requested: str = "auto") -> str:
    """実際に使われるバックエンド名 ("sxtwl" / "approx") を返す。

    requested が "sxtwl"/"auto" でも sxtwl が無い環境では "approx" に
    フォールバックする (その事実は呼び出し側が結果へ明示すること)。
    """
    if requested == "approx":
        return "approx"
    if requested in ("auto", "sxtwl"):
        return "sxtwl" if sxtwl_available() else "approx"
    raise ValueError(f"unknown solar_term_backend: {requested}")


# ---------------------------------------------------------------------------
# approx バックエンド (太陽黄経の低精度近似 + 二分探索)
# ---------------------------------------------------------------------------


def _to_jd(dt: datetime) -> float:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=JST)
    return dt.timestamp() / 86400.0 + 2440587.5


def _from_jd(jd: float) -> datetime:
    return datetime.fromtimestamp((jd - 2440587.5) * 86400.0, tz=JST).replace(tzinfo=None)


def solar_longitude(jd: float) -> float:
    """太陽の視黄経 (度, 0-360)。Meeus の低精度式。"""
    n = jd - 2451545.0
    L0 = (280.46646 + 0.98564736 * n) % 360.0
    g = math.radians((357.52911 + 0.98560028 * n) % 360.0)
    lam = L0 + 1.9148 * math.sin(g) + 0.0200 * math.sin(2 * g) + 0.0003 * math.sin(3 * g)
    return lam % 360.0


def _lon_delta(jd: float, target: float) -> float:
    """target に対する黄経の符号付き差 (-180..180)。target 通過で 0 を横切る。"""
    return ((solar_longitude(jd) - target + 180.0) % 360.0) - 180.0


def _approx_term_instant(year: int, target_lon: float, approx_month: int, approx_day: int) -> datetime:
    """指定年に太陽黄経が target_lon になる瞬間 (JST, naive) を二分探索で返す。"""
    center = datetime(year, approx_month, approx_day, 12, 0)
    lo = _to_jd(center - timedelta(days=3))
    hi = _to_jd(center + timedelta(days=3))
    # 窓内で delta が負->正に横切る前提で二分探索
    for _ in range(50):
        mid = (lo + hi) / 2.0
        if _lon_delta(mid, target_lon) < 0:
            lo = mid
        else:
            hi = mid
    return _from_jd((lo + hi) / 2.0)


# ---------------------------------------------------------------------------
# sxtwl バックエンド
# ---------------------------------------------------------------------------

# sxtwl の節気インデックス (jqIndex): 0=冬至, 1=小寒, 2=大寒, 3=立春, 4=雨水,
# 5=驚蟄, 6=春分, 7=清明, 8=穀雨, 9=立夏, 10=小満, 11=芒種, 12=夏至,
# 13=小暑, 14=大暑, 15=立秋, 16=処暑, 17=白露, 18=秋分, 19=寒露, 20=霜降,
# 21=立冬, 22=小雪, 23=大雪。12節はこのうち奇数インデックス (小寒のみ 1)。
_JQINDEX_TO_BRANCH = {3: 2, 5: 3, 7: 4, 9: 5, 11: 6, 13: 7, 15: 8, 17: 9, 19: 10, 21: 11, 23: 0, 1: 1}
_LON_TO_JQINDEX = {lon: jq for (lon, _b, _md), jq in zip(
    JIE_TERMS, [3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 1])}


def _sxtwl_jd_to_jst(jd: float) -> datetime:
    """sxtwl の JD を JST の naive datetime に変換する。

    sxtwl の JD2DD は中国標準時 (UTC+8) の暦日時を返す (実測で確認:
    2024年立春の JD を JD2DD すると 2024-02-04 16:26:53 となり、
    JST では 17:26:53 = 国立天文台の 17:27 と分単位で一致)。
    ここでは JD2DD の返す日時 + 1時間 を JST とする。
    """
    sxtwl = _load_sxtwl()
    t = sxtwl.JD2DD(jd)
    cst = datetime(int(t.getYear()), int(t.getMonth()), int(t.getDay())) + timedelta(
        hours=float(t.getHour()), minutes=float(t.getMin()), seconds=float(t.getSec())
    )
    return cst + timedelta(hours=1)  # CST (UTC+8) -> JST (UTC+9)


@lru_cache(maxsize=None)
def _sxtwl_year_terms(year: int) -> tuple[tuple[datetime, int], ...]:
    """暦年 year の中に起こる12節の (瞬間 JST naive, 月支index) を時刻順で返す。"""
    sxtwl = _load_sxtwl()
    found: dict[int, datetime] = {}
    # getJieQiByYear(y) は立春(y) 〜 立春(y+1) の25件を返すため、
    # 小寒 (1月) を拾うには前年分も走査する。
    for y in (year - 1, year):
        for info in sxtwl.getJieQiByYear(y):
            jq = int(info.jqIndex)
            if jq not in _JQINDEX_TO_BRANCH:
                continue
            instant = _sxtwl_jd_to_jst(float(info.jd))
            if instant.year == year:
                found[jq] = instant
    out = [(found[jq], _JQINDEX_TO_BRANCH[jq]) for jq in sorted(found, key=lambda j: found[j])]
    out.sort(key=lambda x: x[0])
    return tuple(out)


def _sxtwl_term_instant(year: int, target_lon: float) -> datetime:
    jq = _LON_TO_JQINDEX[target_lon]
    for instant, branch_idx in _sxtwl_year_terms(year):
        if branch_idx == _JQINDEX_TO_BRANCH[jq]:
            return instant
    raise RuntimeError(f"sxtwl term not found: year={year} lon={target_lon}")


# ---------------------------------------------------------------------------
# 公開 API (バックエンド切替つき)
# ---------------------------------------------------------------------------


def term_instant(year: int, target_lon: float, approx_month: int, approx_day: int,
                 backend: str = "auto") -> datetime:
    """指定年に太陽黄経が target_lon になる瞬間 (JST, naive) を返す。"""
    if active_backend(backend) == "sxtwl":
        return _sxtwl_term_instant(year, target_lon)
    return _approx_term_instant(year, target_lon, approx_month, approx_day)


def term_instants_around(dt: datetime, backend: str = "auto") -> list[tuple[datetime, int]]:
    """dt の前後 (前年〜翌年) の12節の瞬間と月支indexのリスト (時刻順)。"""
    if active_backend(backend) == "sxtwl":
        out: list[tuple[datetime, int]] = []
        for year in (dt.year - 1, dt.year, dt.year + 1):
            out.extend(_sxtwl_year_terms(year))
        out.sort(key=lambda x: x[0])
        return out
    out = []
    for year in (dt.year - 1, dt.year, dt.year + 1):
        for lon, branch_idx, (m, d) in JIE_TERMS:
            # 小寒 (285度) は年始、大雪 (255度) は年末。概算日はその年のカレンダー日を使う
            out.append((_approx_term_instant(year, lon, m, d), branch_idx))
    out.sort(key=lambda x: x[0])
    return out


def current_jie(dt: datetime, backend: str = "auto") -> tuple[datetime, int]:
    """dt 以前で最も新しい節の (瞬間, 月支index) を返す。"""
    result = None
    for instant, branch_idx in term_instants_around(dt, backend):
        if instant <= dt:
            result = (instant, branch_idx)
        else:
            break
    if result is None:  # 理論上到達しない
        raise RuntimeError("no jie term found before datetime")
    return result


def previous_next_jie(dt: datetime, backend: str = "auto") -> tuple[tuple[datetime, int], tuple[datetime, int]]:
    """dt 直前の節と直後の節の ((瞬間, 月支index), (瞬間, 月支index)) を返す。

    大運の起運計算 (順行=次の節まで / 逆行=前の節から) で使う。
    dt が節の瞬間と一致する場合は、その節を「直前」側に含める。
    """
    prev = None
    for instant, branch_idx in term_instants_around(dt, backend):
        if instant <= dt:
            prev = (instant, branch_idx)
        else:
            if prev is None:  # 理論上到達しない
                raise RuntimeError("no jie term found before datetime")
            return prev, (instant, branch_idx)
    raise RuntimeError("no jie term found after datetime")


def lichun_instant(year: int, backend: str = "auto") -> datetime:
    """その年の立春 (黄経315度) の瞬間 (JST, naive)。"""
    return term_instant(year, 315.0, 2, 4, backend)
