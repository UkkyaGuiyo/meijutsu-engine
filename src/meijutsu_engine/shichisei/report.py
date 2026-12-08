"""七政四余の構造化レポート (コア + 判断規則)。

位置・宮・宿・命宮・身宮・命度に加え、Phase 28 の判断規則
(宮主・度主・命主・身主・入垣・升殿・廟旺・五行関係・星同士の
関係抽出) の結果と、採用した規則セットの出典を機械可読な形に
まとめる。吉凶の総合判断と占断 prose は生成しない。

七強五弱については、規則セットのデータと出典のみを転記し、
人事十二宮の並びが仕様未確定のため地支宮への適用は行わない
(未確定として明示する)。
"""
from __future__ import annotations

from dataclasses import asdict

from .analysis import analyze_shichisei_chart
from .chart import ShichiseiChart
from .constants import (
    DIGNITY_RULESET_UNIMPLEMENTED_SOURCES,
    DIGNITY_RULESETS,
)

SCHEMA_VERSION = "0.2"
SYSTEM = "shichisei_shiyo"


def build_shichisei_report(chart: ShichiseiChart) -> dict:
    """ShichiseiChart を構造化レポート (dict) に変換する。"""
    analysis = analyze_shichisei_chart(chart)
    bodies = []
    for b in chart.bodies:
        bodies.append(
            {
                "name": b.name,
                "kind": b.kind,
                "longitude_deg": b.longitude_deg,
                "latitude_deg": b.latitude_deg,
                "speed_deg_per_day": b.speed_deg_per_day,
                "retrograde": b.retrograde,
                "palace": b.palace,
                "degree_in_palace": b.degree_in_palace,
                "mansion": b.mansion,
                "degree_in_mansion": b.degree_in_mansion,
                "mansion_width_deg": b.mansion_width_deg,
                "ephemeris_mode": b.ephemeris_mode,
                "status": b.status,
                "note": b.note,
            }
        )
    body_ranges = []
    for r in chart.body_ranges:
        body_ranges.append(
            {
                "name": r.name,
                "kind": r.kind,
                "longitude_min_deg": r.longitude_min_deg,
                "longitude_max_deg": r.longitude_max_deg,
                "span_deg": r.span_deg,
                "palaces_visited": list(r.palaces_visited),
                "mansions_visited": list(r.mansions_visited),
                "status": r.status,
                "note": r.note,
            }
        )
    dignity_table = DIGNITY_RULESETS[chart.dignity_ruleset]
    return {
        "schema_version": SCHEMA_VERSION,
        "system": SYSTEM,
        "profile": chart.profile,
        "scope": (
            "七政四余: 七政・四余の黄経、十二宮 (中気分宮)、二十八宿の"
            "入宿度、命宮・身宮・命度、および判断規則 (宮主・度主・"
            "命主・身主・入垣・升殿・廟旺・五行関係・星同士の関係抽出)。"
            "吉凶の総合判断と占断 prose は生成しない。七強五弱は規則"
            "セットのデータと出典のみを保持し、人事十二宮の並び "
            "(順逆) が仕様未確定のため地支宮への適用は行わない "
            "(未確定として明示)"
        ),
        "input": {
            "year": chart.year,
            "month": chart.month,
            "day": chart.day,
            "hour": chart.hour,
            "minute": chart.minute,
            "second": chart.second,
            "tz_offset_hours": chart.tz_offset_hours,
            "longitude_deg": chart.longitude_deg,
            "time_basis": chart.time_basis,
            "time_known": chart.time_known,
        },
        "calculation": {
            "jd_ut": chart.jd_ut,
            "window_jd_ut": chart.window_jd_ut,
            "hour_branch": chart.hour_branch,
            "hour_branch_source": chart.hour_branch_source,
            "node_method": chart.node_method,
            "rahu_node": chart.rahu_node,
            "apogee_method": chart.apogee_method,
            "ziqi_model": chart.ziqi_model,
            "body_palace_method": chart.body_palace_method,
            "mansion_catalog": chart.mansion_catalog,
            "mansion_catalog_source": chart.mansion_catalog_source,
            "ephemeris_mode": chart.ephemeris_mode,
            "ephemeris_file": chart.ephemeris_file,
            "life_ruler_method": chart.life_ruler_method,
            "dignity_ruleset": chart.dignity_ruleset,
            "palace_strength_ruleset": chart.palace_strength_ruleset,
        },
        "bodies": bodies,
        "body_ranges": body_ranges,
        "determinant_longitudes": chart.determinant_longitudes,
        "life_palace": {
            "palace": chart.life_palace,
            "candidates": list(chart.life_palace_candidates),
            "status": chart.life_palace_status,
            "degree_in_palace_deg": chart.life_degree_in_palace_deg,
            "degree_note": (
                "命度 (量天尺) は太陽の宮内度数を命宮へ移した値 "
                "(中気分宮の初期方式。宮末から量る方式は未確定)"
            ),
        },
        "body_palace": {
            "palace": chart.body_palace,
            "candidates": list(chart.body_palace_candidates),
            "status": chart.body_palace_status,
        },
        "ziqi": asdict(chart.ziqi) if chart.ziqi is not None else None,
        "ziqi_status": chart.ziqi_status,
        # ---- 判断規則 (Phase 28) ----
        "rulers": {
            "palace_rulers": analysis.palace_rulers,
            "mansion_rulers": analysis.mansion_rulers,
            "source": "宮主・度主の対応表 (E.L.I.S. 調査 #09)",
        },
        "body_facts": [asdict(f) for f in analysis.body_facts],
        "body_range_facts": [asdict(f) for f in analysis.body_range_facts],
        "life_ruler": asdict(analysis.life_ruler),
        "body_ruler": asdict(analysis.body_ruler),
        "dignity": {
            "ruleset": analysis.dignity_ruleset,
            "source": analysis.dignity_ruleset_source,
            # 表の転記。記載が無いカテゴリは None のまま保持する
            # (例: 総論系で木星の「旺」は表に無い)。
            "table": {
                name: rule.as_dict() for name, rule in dignity_table.items()
            },
            "unimplemented_rulesets": dict(
                DIGNITY_RULESET_UNIMPLEMENTED_SOURCES
            ),
            "note": (
                "廟旺は機械判定までで、吉凶の総合判断やスコア化はしない"
            ),
        },
        "element_relations": asdict(analysis.element_relations),
        "palace_strength": asdict(analysis.palace_strength),
        "body_relations": [asdict(r) for r in analysis.relations],
        "body_relations_status": analysis.relations_status,
        "body_relations_note": (
            "関係は宮ベースの事実抽出のみ。黄経差は実数値を併記するが、"
            "オーブ (許容角) による成立判定は行わない (古典に共通基準が"
            "確認できないため)"
        ),
        "warnings": list(chart.warnings),
        "analysis_warnings": list(analysis.warnings),
    }
