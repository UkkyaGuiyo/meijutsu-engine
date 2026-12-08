"""astronomy.time: 時刻系の分離・ΔT・EOP インターフェース (Phase 0)。"""
from __future__ import annotations

from .delta_t import DeltaTResult, delta_t_for_year
from .eop import EOPProvider, UnavailableEOPProvider
from .timescales import (
    J2000,
    TimeScaleContext,
    context_from_utc,
    context_from_ut1,
    delta_t_for_jd,
    gregorian_from_jd,
    jd_from_gregorian,
    julian_centuries_tt,
    tai_minus_utc,
    tdb_from_tt,
    tdb_minus_tt_seconds,
    tt_from_tdb,
    tt_from_ut1,
    ut1_from_tt,
    year_fraction_from_jd,
)

__all__ = [
    "J2000",
    "DeltaTResult",
    "delta_t_for_year",
    "delta_t_for_jd",
    "EOPProvider",
    "UnavailableEOPProvider",
    "TimeScaleContext",
    "context_from_utc",
    "context_from_ut1",
    "gregorian_from_jd",
    "jd_from_gregorian",
    "julian_centuries_tt",
    "tai_minus_utc",
    "tdb_from_tt",
    "tdb_minus_tt_seconds",
    "tt_from_tdb",
    "tt_from_ut1",
    "ut1_from_tt",
    "year_fraction_from_jd",
]
