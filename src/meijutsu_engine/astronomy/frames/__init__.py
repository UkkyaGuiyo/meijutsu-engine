"""astronomy.frames: 歳差・章動・黄道傾斜角・恒星時 (Phase 0)
+ アヤナムシャ (Phase 4 先行)。"""
from __future__ import annotations

from .ayanamsa import (
    AyanamsaDefinition,
    AyanamsaResult,
    ayanamsa,
    defined_ayanamshas,
    definition_of,
    unresolved_ayanamshas,
)
from .nutation import (
    FundamentalArguments,
    NutationResult,
    fundamental_arguments,
    nutation_2000a,
    nutation_iau2006,
    nutation_matrix,
)
from .obliquity import (
    EPS0_ARCSEC,
    mean_obliquity_arcsec,
    mean_obliquity_deg,
    mean_obliquity_rad,
    true_obliquity_rad,
)
from .precession import (
    FukushimaWilliamsAngles,
    PrecessionAngles,
    fukushima_williams_angles,
    precession_angles,
    precession_matrix,
)
from .sidereal_time import (
    earth_rotation_angle,
    equation_of_equinoxes,
    gast,
    gmst,
    gmst_deg,
    local_sidereal_time,
)

__all__ = [
    "EPS0_ARCSEC",
    "AyanamsaDefinition",
    "AyanamsaResult",
    "FundamentalArguments",
    "ayanamsa",
    "defined_ayanamshas",
    "definition_of",
    "unresolved_ayanamshas",
    "FukushimaWilliamsAngles",
    "NutationResult",
    "PrecessionAngles",
    "earth_rotation_angle",
    "equation_of_equinoxes",
    "fundamental_arguments",
    "fukushima_williams_angles",
    "gast",
    "gmst",
    "gmst_deg",
    "local_sidereal_time",
    "mean_obliquity_arcsec",
    "mean_obliquity_deg",
    "mean_obliquity_rad",
    "nutation_2000a",
    "nutation_iau2006",
    "nutation_matrix",
    "precession_angles",
    "precession_matrix",
    "true_obliquity_rad",
]
