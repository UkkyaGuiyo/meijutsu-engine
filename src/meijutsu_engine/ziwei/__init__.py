"""紫微斗数エンジン (Phase 7: 農暦・基本命盤・輔星 Core・生年四化 /
Phase 8: 時間軸 ― 大限・流年・流月・層別四化 /
Phase 9: 事実抽出・格局判定・飛化 /
Phase 10: 構造化レポート生成 ― report は遅延 import)。

命盤の生成 (計算) と、配置事実の抽出・条件が仕様化された格局の
成立判定・飛化の発生記録だけを行い、解釈 (廟旺・吉凶・意味付け) は返さない。
流派分岐は MeijutsuConfig の ziwei_* 設定を経由する。
出生時刻不明時は命盤を返さず、部分結果 (build_ziwei_partial) と
候補盤の列挙 (enumerate_ziwei_candidates) で不確実性を保持する。
出典仕様: notes/elis_research_02_ziwei.md (E.L.I.S. 調査 #02)
"""
from .analysis import (
    SHA_PO_LANG_STARS,
    SHA_STARS,
    FeiHuaRecord,
    PatternExclusion,
    PatternResult,
    RelatedPalace,
    SanFangSiZheng,
    build_feihua,
    check_jun_chen_qing_hui,
    check_sha_po_lang,
    check_zi_fu_tong_gong,
    detect_patterns,
    pattern_exclusions,
    san_fang_si_zheng,
    san_fang_si_zheng_by_palace,
)
from .chart import (
    Palace,
    ZiweiChart,
    ZiweiPartial,
    ZiweiTimeUnknownError,
    build_ziwei_chart,
    build_ziwei_partial,
    bureau_of_pillar,
    enumerate_ziwei_candidates,
    hour_branch_index,
    main_star_placements,
    ming_shen_gong,
    palace_stem_index,
    sihua_for_year_stem,
    ziwei_branch_index,
)
from .lunar import LunarConversionUnavailable, LunarDate, to_lunar
from .timeline import (
    AnnualLayer,
    DaXianPeriod,
    DaXianResult,
    MonthlyLayer,
    SihuaEvent,
    annual_sihua_events,
    build_annual_layer,
    build_da_xian,
    build_monthly_layer,
    da_xian_direction,
    da_xian_periods,
    da_xian_sihua_events,
    dou_jun_branch,
    natal_sihua_events,
)

__all__ = [
    "Palace",
    "ZiweiChart",
    "ZiweiPartial",
    "ZiweiTimeUnknownError",
    "LunarConversionUnavailable",
    "LunarDate",
    "to_lunar",
    "build_ziwei_chart",
    "build_ziwei_partial",
    "enumerate_ziwei_candidates",
    "hour_branch_index",
    "ming_shen_gong",
    "palace_stem_index",
    "bureau_of_pillar",
    "ziwei_branch_index",
    "main_star_placements",
    "sihua_for_year_stem",
    "DaXianPeriod",
    "DaXianResult",
    "AnnualLayer",
    "MonthlyLayer",
    "SihuaEvent",
    "da_xian_direction",
    "da_xian_periods",
    "build_da_xian",
    "build_annual_layer",
    "build_monthly_layer",
    "dou_jun_branch",
    "natal_sihua_events",
    "da_xian_sihua_events",
    "annual_sihua_events",
    "RelatedPalace",
    "SanFangSiZheng",
    "PatternResult",
    "PatternExclusion",
    "FeiHuaRecord",
    "SHA_STARS",
    "SHA_PO_LANG_STARS",
    "san_fang_si_zheng",
    "san_fang_si_zheng_by_palace",
    "check_zi_fu_tong_gong",
    "check_sha_po_lang",
    "check_jun_chen_qing_hui",
    "detect_patterns",
    "pattern_exclusions",
    "build_feihua",
    "build_ziwei_report",
    "generate_ziwei_report",
    "build_ziwei_markdown_report",
]


def __getattr__(name: str):
    # report は遅延 import する (python -m meijutsu_engine.ziwei.report
    # 実行時にパッケージ初期化で report が sys.modules に入ると
    # RuntimeWarning が出るため、四柱推命側と同じ作法で eager に
    # import しない)
    if name in (
        "build_ziwei_report",
        "generate_ziwei_report",
        "build_ziwei_markdown_report",
    ):
        from . import report as _report

        return getattr(_report, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
