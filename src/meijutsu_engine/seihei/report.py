"""星平会海の構造化レポート (Phase 29)。

星盤側 (七政四余の結果 + 安命法の命宮 + 宮主・度主 + 天盤通加・
地盤通関の抽出)、子平側 (四柱 + 暗蔵の該当分)、両盤の照合
(一致・不一致の機械検出)、未確定の一覧を機械可読な形にまとめる。

星盤と子平盤の結果は合算せず、合算スコアや占断 prose は生成しない。
照合の対応表は古典の掲載表ではなく当機の設計案であり、その旨を
レポート内に明記する。
"""
from __future__ import annotations

from dataclasses import asdict

from ..shichisei.report import build_shichisei_report
from .chart import SeiheiChart
from .constants import (
    ANZOU_UNTRANSCRIBED_BRANCHES,
    BOOK_ROUNDED_RATES,
    TENKAN_HENYO_KINDS,
    TENKAN_HENYO_MAPPING_STATUS,
    UNRESOLVED_ITEMS,
)

SCHEMA_VERSION = "0.1"
SYSTEM = "xingping_huihai"


def build_seihei_report(chart: SeiheiChart) -> dict:
    """SeiheiChart を構造化レポート (dict) に変換する。"""
    star = chart.star_chart
    bazi = chart.bazi_chart
    return {
        "schema_version": SCHEMA_VERSION,
        "system": SYSTEM,
        "profile": chart.profile,
        "scope": (
            "星平会海: 七政四余 (星盤) と四柱推命 (子平盤) を並列に保持し、"
            "星平会海独自の規則 (安命法・天盤通加・地盤通関・人盤虚実・"
            "暗蔵) を適用する統合レイヤー。両盤の判断を統合する単一の"
            "優先順位は古典に存在しないため、合算・スコア化・占断 prose "
            "は生成せず、一致・不一致の機械検出までを行う。『星平会海』は"
            "全 10 巻・著者不詳 (明代の編纂物) であり、現代の標準流派では"
            "なく古典体系として扱う"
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
            "lunar_month": chart.lunar_month,
            "lunar_month_note": (
                "旧暦の月番号は安命法のための独立入力であり、四柱の月支と"
                "自動的に同一視しない"
            ),
            "time_known": chart.time_known,
            "hour_branch": chart.hour_branch,
        },
        "profile_settings": {
            "node_method": chart.node_method,
            "rahu_node": chart.rahu_node,
            "rahu_ketu_assignment": (
                "羅睺=降交点・計都=昇交点 (明代大統暦の対応)。"
                "shichisei_rahu_node='ascending' の割り当てとは逆になる。"
                "なお Phase 27 の清代後期プロファイルの初期値も同じ対応で"
                "あり (1833 年時憲書ゴールデンで検証済み)、調査 #09 / #10 "
                "間で対応関係の記述に揺れがあるため、ここでは大統暦の対応を"
                "採用した事実のみを記録する"
            ),
            "ziqi_model": chart.ziqi_model,
            "ziqi_note": (
                "紫気は大統暦法モデル (精密定数) で計算する。本文の概算"
                "行度は別物として記録のみ (下記 book_rounded_rates)"
            ),
        },
        # ---- 星盤側 ----
        "star_side": {
            "shichisei_report": build_shichisei_report(star),
            "life_palace": {
                "method": "安命法 (星平会海巻五・月順方式)",
                "palace": chart.life_palace,
                "status": chart.life_palace_status,
                "lunar_month": chart.lunar_month,
                "hour_branch": chart.hour_branch,
                "palace_ruler": chart.life_palace_palace_ruler,
                "mansion_ruler_status": chart.life_palace_mansion_ruler_status,
                "note": (
                    "七政四余モジュールの卯上起命 (太陽宮方式) とは別方式。"
                    "宮主は命宮の地支から決まるが、度主は命点の宿に依存し、"
                    "星平会海の命度 (量天尺) が未確定のため決まらない。"
                    "宮主と度主は独立に評価し、片方で代替しない"
                ),
            },
            "body_palace": {
                "palace": chart.body_palace,
                "status": chart.body_palace_status,
                "note": (
                    "古典から一貫した計算式が確定できないため未確定として"
                    "保持する。太陰を自動的に身星に割り当てず、七政四余"
                    "モジュールの身宮 (太陰所在宮) も採用しない"
                ),
            },
            "tenpan_tsuuka": {
                "status": chart.tenpan.status,
                "placements": [asdict(p) for p in chart.tenpan.placements],
                "overlaps": [asdict(o) for o in chart.tenpan.overlaps],
                "note": chart.tenpan.note,
                "rule_note": (
                    "天盤通加は巻首「新增通加天盤法」の固定した回転写像"
                    " (地盤支 index に対して +3) で、地盤・天盤それぞれの"
                    "宮にいる星曜の重なりを事実として抽出する"
                ),
            },
            "tsukan": asdict(chart.tsukan) | {
                "rule_note": (
                    "地盤通関は固定表により命宮から通関先を求め、その位置に"
                    "ある星曜を抽出する (吉凶の断定はしない)"
                ),
            },
        },
        # ---- 子平側 ----
        "bazi_side": {
            "chart": bazi.as_dict(),
            "anzou": asdict(chart.anzou) | {
                "rule_note": (
                    "暗蔵は『星平会海』巻六の 30 日分割による蔵干で、月支に"
                    "対して節気からの日数 (節入りの日を第 1 日とする) で選ぶ。"
                    "静的な蔵干表とは別の規則であり、混ぜない"
                ),
                "untranscribed_branches": list(ANZOU_UNTRANSCRIBED_BRANCHES),
            },
            "jinban_kyojitsu": asdict(chart.jinban) | {
                "rule_note": (
                    "人盤虚実は四柱の旬空 (空亡) を虚の位置、四柱の地支を"
                    "実の位置として抽出する。陽干・陰干による虚実の振り"
                    "分けは現存テキストに矛盾があるため解釈分岐として"
                    "適用しない"
                ),
            },
        },
        # ---- 照合 ----
        "cross_checks": [asdict(c) for c in chart.cross_checks],
        "cross_check_note": (
            "照合の対応表は古典の掲載表ではなく当機の設計案である。"
            "一致・不一致は事実の機械検出であり、どちらを採用するかの"
            "判断や吉凶の統合は行わない"
        ),
        # ---- 十干変曜 (対応表は未転記) ----
        "tenkan_henyo": {
            "kinds": [asdict(k) for k in TENKAN_HENYO_KINDS],
            "mapping_status": TENKAN_HENYO_MAPPING_STATUS,
            "mapping": None,
            "note": (
                "変曜 10 種の名称と吉凶属性のみ確認済み。年干ごとの星辰の"
                "対応表は今回の仕様に含まれていないため実装しない "
                "(推測で表を作らない)"
            ),
        },
        # ---- 四余の概算行度 (記録のみ) ----
        "book_rounded_rates": {
            "rates": dict(BOOK_ROUNDED_RATES),
            "note": (
                "『星平会海』本文の概算行度。大統暦の精密定数とは別物であり、"
                "起点が仕様に無いため計算には使わない (記録のみ)"
            ),
        },
        # ---- 未確定の一覧 ----
        "unresolved_items": [dict(item) for item in UNRESOLVED_ITEMS],
        "warnings": list(chart.warnings),
        "star_warnings": list(star.warnings),
        "bazi_notes": list(bazi.notes),
    }
