"""算命学エンジン (Phase 11: 陰占・陽占・天中殺・異常干支 /
Phase 12: 位相法・時間軸 /
Phase 13: 構造化レポート生成 ― report は遅延 import)。

出生時刻を使わない三柱方式で、陰占 (年・月・日柱 + 二十八元で選択した
蔵干)、陽占 (人体図: 十大主星 5 + 十二大従星 3 の固定配置)、宿命天中殺
(core / extended)、異常干支 (高尾系 13 種) の判定までを行う。
Phase 12 では位相法 (宿命内の干支関係の検出) と時間軸 (大運・後天運・
運天中殺) を追加した。
Phase 13 では構造化レポート生成 (report.py) を追加した。
解釈 (星の意味付け・吉凶) は返さない。
流派分岐は MeijutsuConfig の sanmei_* 設定を経由する。
出典仕様: notes/elis_research_03_sanmeigaku.md (E.L.I.S. 調査 #03)
"""
from .chart import (
    BodyChart,
    FollowerStar,
    FollowerStarPlacement,
    MainStarPlacement,
    SanmeiChart,
    SanmeiPillar,
    TenchusatsuResult,
    abnormal_category,
    build_sanmei_chart,
    detect_tenchusatsu,
    follower_star,
    main_star,
    select_hidden_stem,
    tenchusatsu_branches,
)
from .phases import PhaseRelation, detect_phases, detect_sanmei_phases
from .timeline import (
    FlowLuck,
    SanmeiDaYun,
    SanmeiFlowPillar,
    SanmeiLuckPillar,
    annual_flow_pillar,
    build_flow_luck,
    build_sanmei_da_yun,
    daily_flow_pillar,
    luck_start_age,
    luck_tenchusatsu_hit,
    monthly_flow_pillar,
)

__all__ = [
    "SanmeiChart",
    "SanmeiPillar",
    "BodyChart",
    "MainStarPlacement",
    "FollowerStarPlacement",
    "FollowerStar",
    "TenchusatsuResult",
    "build_sanmei_chart",
    "select_hidden_stem",
    "main_star",
    "follower_star",
    "tenchusatsu_branches",
    "abnormal_category",
    "detect_tenchusatsu",
    # Phase 12: 位相法
    "PhaseRelation",
    "detect_phases",
    "detect_sanmei_phases",
    # Phase 12: 時間軸
    "SanmeiFlowPillar",
    "SanmeiLuckPillar",
    "SanmeiDaYun",
    "FlowLuck",
    "luck_start_age",
    "build_sanmei_da_yun",
    "luck_tenchusatsu_hit",
    "annual_flow_pillar",
    "monthly_flow_pillar",
    "daily_flow_pillar",
    "build_flow_luck",
    # Phase 13: 構造化レポート生成 (遅延 import)
    "build_sanmei_report",
    "generate_sanmei_report",
    "build_sanmei_markdown_report",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.sanmei.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、四柱推命側・紫微斗数側と同じ作法で
    # eager に import しない)
    if name in (
        "build_sanmei_report",
        "generate_sanmei_report",
        "build_sanmei_markdown_report",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
