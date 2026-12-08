"""インド占星術 (ジョーティシャ) モジュール (Phase 17・18・19)。

天体位置は Swiss Ephemeris のサイデリアル計算に委ねるアダプタ層
(ephemeris) と、占星術規則を担うコア層 (chart)、分割図の純粋関数
(varga) を分離する。基本プロファイルはパラシャラ / サイデリアル /
Lahiri / 平均ノード / ホールサイン (E.L.I.S. 調査 #05 §0-1)。
Phase 18 でヴィムショッタリ・ダシャー (dasha)、惑星の基礎状態
(states)、グラハ・ドリシュティと関係判定 (drishti)、代表的ヨーガ
(yogas)、ジャイミニのチャラカラカ (karaka) を追加した。
Phase 19 では構造化レポート生成 (report.py) を追加した
(report は遅延 import)。
pyswisseph が無い環境では EphemerisUnavailableError で明示エラーになる。
"""
from ..western.ephemeris import EphemerisUnavailableError
from .chart import (
    GrahaDayRange,
    GrahaPosition,
    LagnaPosition,
    NakshatraPlacement,
    VargaChart,
    VargaPlacement,
    VedicChart,
    VedicDayRange,
    build_chandra_lagna_chart,
    build_varga_chart,
    build_vedic_chart,
    build_vedic_day_range,
    nakshatra_of,
    sign_of_sidereal,
)
from .dasha import (
    DASHA_LEVEL_NAMES,
    MAX_DASHA_LEVEL,
    DashaBalance,
    DashaPeriod,
    VimshottariDasha,
    add_years,
    build_vimshottari,
    dasha_at,
    dasha_balance,
    mahadasha_periods,
    subdivide_period,
)
from .drishti import (
    aspect_offsets,
    aspected_signs,
    aspecting_grahas,
    chart_aspects,
    does_aspect,
    is_exchange,
    mutual_aspect,
    sambandha,
)
from .ephemeris import SiderealEphemerisAdapter
from .karaka import (
    CharaKarakaResult,
    KarakaGroup,
    chara_karakas,
    chara_karakas_from_degrees,
)
from .states import (
    Combustion,
    Dignity,
    PlacementRelation,
    PlanetaryWar,
    angular_separation,
    chart_combustions,
    chart_dignities,
    chart_placement_relations,
    combustion_of,
    compound_relation,
    dignity_of,
    natural_relation,
    placement_relation,
    planetary_wars,
    temporary_relation,
)
from .varga import (
    UnsupportedVargaError,
    is_vargottama,
    normalize_division,
    varga_sign,
)
from .yogas import (
    YogaMatch,
    check_chandra_mangala,
    check_dhana_yoga,
    check_gaja_kesari,
    check_pancha_mahapurush,
    check_raja_yoga,
    detect_yogas,
    house_lord,
    house_lords,
    house_of_sign,
)

__all__ = [
    "DASHA_LEVEL_NAMES",
    "MAX_DASHA_LEVEL",
    "CharaKarakaResult",
    "Combustion",
    "DashaBalance",
    "DashaPeriod",
    "Dignity",
    "EphemerisUnavailableError",
    "GrahaDayRange",
    "GrahaPosition",
    "KarakaGroup",
    "LagnaPosition",
    "NakshatraPlacement",
    "PlacementRelation",
    "PlanetaryWar",
    "SiderealEphemerisAdapter",
    "UnsupportedVargaError",
    "VargaChart",
    "VargaPlacement",
    "VedicChart",
    "VedicDayRange",
    "VimshottariDasha",
    "YogaMatch",
    "add_years",
    "angular_separation",
    "aspect_offsets",
    "aspected_signs",
    "aspecting_grahas",
    "build_chandra_lagna_chart",
    "build_varga_chart",
    "build_vedic_chart",
    "build_vedic_day_range",
    "build_vedic_markdown_report",
    "build_vedic_report",
    "build_vedic_time_unknown_report",
    "generate_vedic_report",
    "generate_vedic_time_unknown_report",
    "build_vimshottari",
    "chara_karakas",
    "chara_karakas_from_degrees",
    "chart_aspects",
    "chart_combustions",
    "chart_dignities",
    "chart_placement_relations",
    "check_chandra_mangala",
    "check_dhana_yoga",
    "check_gaja_kesari",
    "check_pancha_mahapurush",
    "check_raja_yoga",
    "combustion_of",
    "compound_relation",
    "dasha_at",
    "dasha_balance",
    "detect_yogas",
    "dignity_of",
    "does_aspect",
    "house_lord",
    "house_lords",
    "house_of_sign",
    "is_exchange",
    "is_vargottama",
    "mahadasha_periods",
    "mutual_aspect",
    "nakshatra_of",
    "natural_relation",
    "normalize_division",
    "placement_relation",
    "planetary_wars",
    "sambandha",
    "sign_of_sidereal",
    "subdivide_period",
    "temporary_relation",
    "varga_sign",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.vedic.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、他命術の report と同じ作法で
    # eager に import しない)
    if name in (
        "build_vedic_report",
        "generate_vedic_report",
        "build_vedic_markdown_report",
        "build_vedic_time_unknown_report",
        "generate_vedic_time_unknown_report",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
