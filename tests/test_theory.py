"""L3 子平理論エンジン v1 (theory.py) のテスト。

設計条件の検証が主眼:
- 旺衰は単一の数値スコアに統合されず、証拠リスト + 候補ラベルで返る
- 格局は「成立候補」までで、成格/破格の最終確定をしない
- 用神は扶抑/調候/格局が方式別に分離され、食い違いは conflicts に記録される
- 干支関係は消去されない (合があっても冲が残る)。六破はデフォルト無効

既知命式はすべてエンジン実測 + 手照合で確認済みのものを使う。

実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine import MeijutsuConfig, build_chart  # noqa: E402
from meijutsu_engine.theory import (  # noqa: E402
    analyze_strength,
    detect_relations,
    pattern_candidates,
    seasonal_state,
    theory_report,
    yojin_candidates,
)


def _chart(y, m, d, hh=12, mm=0, config=None):
    return build_chart(date(y, m, d), time(hh, mm), config)


class TestSeasonalState(unittest.TestCase):
    def test_spring_wood_month(self):
        """寅月 (木令): 木=旺、火=相、水=休、金=囚、土=死"""
        self.assertEqual(seasonal_state("寅", "木"), "旺")
        self.assertEqual(seasonal_state("寅", "火"), "相")
        self.assertEqual(seasonal_state("寅", "水"), "休")
        self.assertEqual(seasonal_state("寅", "金"), "囚")
        self.assertEqual(seasonal_state("寅", "土"), "死")

    def test_winter_water_month(self):
        """子月 (水令): 水=旺、木=相、金=休、土=囚、火=死"""
        self.assertEqual(seasonal_state("子", "水"), "旺")
        self.assertEqual(seasonal_state("子", "木"), "相")
        self.assertEqual(seasonal_state("子", "金"), "休")
        self.assertEqual(seasonal_state("子", "土"), "囚")
        self.assertEqual(seasonal_state("子", "火"), "死")

    def test_four_season_month_is_earth(self):
        """四季月 (丑) は土令: 土=旺、金=相、火=休、木=囚、水=死"""
        self.assertEqual(seasonal_state("丑", "土"), "旺")
        self.assertEqual(seasonal_state("丑", "金"), "相")
        self.assertEqual(seasonal_state("丑", "火"), "休")
        self.assertEqual(seasonal_state("丑", "木"), "囚")
        self.assertEqual(seasonal_state("丑", "水"), "死")


class TestStrength(unittest.TestCase):
    def test_weak_candidate_known_chart(self):
        """身弱候補: 1990-01-29 10:30 = 己巳/丁丑/甲午/己巳 (甲日主・手照合済み)

        月支丑の本気 己(土) は日主 甲(木) の財で助けない (失令)。
        木は土季で「囚」。蔵干に甲乙は無く通根なし。年/月/時干は
        正財・傷官・正財で得勢もない -> 身弱候補。
        """
        chart = _chart(1990, 1, 29, 10, 30)
        result = analyze_strength(chart)
        self.assertEqual(result.conclusion, "身弱候補")
        self.assertFalse(result.factors["tokurei"])
        self.assertFalse(result.factors["tokuchi"])
        self.assertFalse(result.factors["tokusei"])
        self.assertEqual(result.factors["seasonal_state"], "囚")
        self.assertEqual(result.factors["roots"], [])
        joined = " ".join(result.evidence)
        self.assertIn("失令", joined)
        self.assertIn("通根なし", joined)
        # 負荷 (財・食傷) が証拠側に記録される
        self.assertTrue(any("負荷" in e for e in result.evidence))
        self.assertIn("流派", result.confidence)

    def test_strong_candidate_known_chart(self):
        """身強候補: 1990-02-08 12:00 = 庚午/戊寅/甲辰/庚午 (甲日主・手照合済み)

        月支寅の本気 甲 は日主と同五行 (得令)。寅の本気・辰の中気乙に
        通根あり (得地)。木は木季で「旺」。一方で七殺・偏財の負荷も
        あるため、それらは counter_evidence に残る。
        """
        chart = _chart(1990, 2, 8)
        self.assertEqual(
            [chart.year_pillar.name, chart.month_pillar.name,
             chart.day_pillar.name, chart.hour_pillar.name],
            ["庚午", "戊寅", "甲辰", "庚午"],
        )
        result = analyze_strength(chart)
        self.assertEqual(result.conclusion, "身強候補")
        self.assertTrue(result.factors["tokurei"])
        self.assertTrue(result.factors["tokuchi"])
        self.assertEqual(result.factors["seasonal_state"], "旺")
        roots = {(r["pillar"], r["branch"], r["stem"]) for r in result.factors["roots"]}
        self.assertIn(("month", "寅", "甲"), roots)
        self.assertIn(("day", "辰", "乙"), roots)
        self.assertTrue(any("七殺" in e for e in result.counter_evidence))

    def test_neutral_candidate_known_chart(self):
        """中和候補: 1990-01-01 12:00 = 己巳/丙子/丙寅/甲午 (丙日主・手照合済み)

        月支子の本気 癸(水) は日主 丙(火) を剋し失令だが、寅の中気丙・
        午の本気丁に通根がある (得地)。得令と得地が割れる -> 中和候補。
        """
        chart = _chart(1990, 1, 1)
        result = analyze_strength(chart)
        self.assertEqual(result.conclusion, "中和候補")
        self.assertFalse(result.factors["tokurei"])
        self.assertTrue(result.factors["tokuchi"])
        self.assertEqual(result.factors["seasonal_state"], "死")

    def test_no_numeric_score(self):
        """旺衰の結果に数値スコアが含まれない (単一スコアへの統合の禁止)"""
        chart = _chart(1990, 2, 8)
        d = analyze_strength(chart).as_dict()
        self.assertEqual(
            set(d.keys()),
            {"conclusion", "evidence", "counter_evidence", "confidence", "factors"},
        )
        for key in d.keys():
            self.assertNotIn("score", key.lower())
        self.assertIn(d["conclusion"], ("身強候補", "身弱候補", "中和候補"))

    def test_three_pillar_strength_note(self):
        """時刻不明 (三柱) でも旺衰候補は返り、材料が3柱分に限られる旨が付く"""
        chart = build_chart(date(1990, 1, 29), None)
        result = analyze_strength(chart)
        self.assertIn(result.conclusion, ("身強候補", "身弱候補", "中和候補"))
        self.assertTrue(result.factors["three_pillar"])
        self.assertTrue(any("3柱分" in e for e in result.evidence))


class TestPatterns(unittest.TestCase):
    def test_zaicai_pattern_from_month_command(self):
        """正財格候補: 1990-01-29 の月支丑・本気己は甲日主の正財。
        己は年干・時干に透出している"""
        chart = _chart(1990, 1, 29, 10, 30)
        pats = pattern_candidates(chart)
        self.assertEqual(pats[0].name, "正財格")
        self.assertEqual(pats[0].ten_god, "正財")
        self.assertEqual(pats[0].basis_stem, "己")
        self.assertEqual(pats[0].basis_kind, "本気")
        self.assertTrue(pats[0].transparent)
        self.assertEqual(set(pats[0].transparent_pillars), {"year", "hour"})

    def test_kenroku_pattern(self):
        """建禄格候補: 1990-02-08 の月支寅・本気甲は甲日主の比肩。
        甲は天干に透出していない (透干なしが evidence に残る)"""
        chart = _chart(1990, 2, 8)
        pats = pattern_candidates(chart)
        self.assertEqual(pats[0].name, "建禄格")
        self.assertEqual(pats[0].ten_god, "比肩")
        self.assertFalse(pats[0].transparent)
        self.assertTrue(any("透干なし" in e for e in pats[0].evidence))
        # 余気 戊 (偏財) が月干に透出しているため偏財格も候補に挙がる
        names = [p.name for p in pats]
        self.assertIn("偏財格", names)
        hen = [p for p in pats if p.name == "偏財格"][0]
        self.assertEqual(hen.basis_kind, "余気")
        self.assertTrue(hen.transparent)

    def test_seikan_pattern(self):
        """正官格候補: 1990-01-01 の月支子・本気癸は丙日主の正官"""
        chart = _chart(1990, 1, 1)
        pats = pattern_candidates(chart)
        self.assertEqual(pats[0].name, "正官格")
        self.assertEqual(pats[0].ten_god, "正官")
        self.assertEqual(pats[0].basis_stem, "癸")

    def test_status_never_finalized(self):
        """全候補の status は「成立候補」まで。成格/破格の確定表現は出ない"""
        for args in [(1990, 1, 29, 10, 30), (1990, 2, 8, 12, 0), (1990, 1, 1, 12, 0)]:
            chart = _chart(*args)
            for p in pattern_candidates(chart):
                self.assertEqual(p.status, "成立候補")
                self.assertNotIn("破格", p.status)


class TestYojin(unittest.TestCase):
    def test_methods_separated_strong(self):
        """身強候補の命式: 扶抑は 洩(火)・剋(金)・耗(土)、調候は春のため
        未確定 (空)、格局は月令十神そのもの (比肩)。3方式は別フィールド"""
        chart = _chart(1990, 2, 8)
        y = yojin_candidates(chart)
        fuyoku_elems = {c["element"] for c in y.fuyoku["candidates"]}
        self.assertEqual(fuyoku_elems, {"火", "金", "土"})
        roles = {c["element"]: c["role"] for c in y.fuyoku["candidates"]}
        self.assertIn("洩", roles["火"])
        self.assertIn("剋", roles["金"])
        self.assertIn("耗", roles["土"])
        self.assertEqual(y.choko["candidates"], [])  # 寅月は基本候補の対象外
        self.assertEqual(y.kakkyoku["ten_god"], "比肩")
        self.assertEqual(y.kakkyoku["stem"], "甲")
        # 格局 (木) は扶抑候補に含まれないため conflicts に記録される
        self.assertTrue(any(set(c["methods"]) == {"扶抑", "格局"} for c in y.conflicts))

    def test_methods_separated_weak_and_choko(self):
        """身弱候補+冬の命式: 扶抑は 生(水)・扶(木)、調候は冬->火、
        格局は正財。扶抑と調候が食い違うことが conflicts に記録される"""
        chart = _chart(1990, 1, 29, 10, 30)
        y = yojin_candidates(chart)
        fuyoku_elems = {c["element"] for c in y.fuyoku["candidates"]}
        self.assertEqual(fuyoku_elems, {"水", "木"})
        self.assertEqual([c["element"] for c in y.choko["candidates"]], ["火"])
        self.assertEqual(y.kakkyoku["ten_god"], "正財")
        self.assertTrue(any(set(c["methods"]) == {"扶抑", "調候"} for c in y.conflicts))
        # 3方式が1つの候補リストに統合されていないこと
        d = y.as_dict()
        self.assertEqual(set(d.keys()), {"fuyoku", "choko", "kakkyoku", "conflicts", "notes"})

    def test_summer_choko_is_water(self):
        """夏 (午月) の調候基本候補は水"""
        # 1990-06-15 12:00 は午月 (芒種〜小暑の間)
        chart = _chart(1990, 6, 15)
        self.assertEqual(chart.month_pillar.branch, "午")
        y = yojin_candidates(chart)
        self.assertEqual(y.choko["season"], "夏")
        self.assertEqual([c["element"] for c in y.choko["candidates"]], ["水"])


class TestRelations(unittest.TestCase):
    def test_six_combine_and_clash_coexist(self):
        """六合と六冲の同居: 1990-01-11 12:00 = 己巳/丁丑/丙子/甲午。
        丑子六合 (月-日) と子午六冲 (日-時) が両方検出される
        (合があっても冲は消去されない)"""
        chart = _chart(1990, 1, 11)
        self.assertEqual(
            [chart.year_pillar.name, chart.month_pillar.name,
             chart.day_pillar.name, chart.hour_pillar.name],
            ["己巳", "丁丑", "丙子", "甲午"],
        )
        rels = detect_relations(chart)
        combine = [r for r in rels if r.type == "六合"]
        self.assertTrue(any(
            r.members in ("子丑", "丑子") and set(r.pillars) == {"month", "day"}
            for r in combine
        ))
        clash = [r for r in rels if r.type == "六冲"]
        self.assertTrue(any(
            r.members in ("子午", "午子") and set(r.pillars) == {"day", "hour"}
            for r in clash
        ))

    def test_triad_combine_complete(self):
        """三合 (完全): 1990-01-08 12:00 = 己巳/丁丑/癸酉/戊午。
        巳酉丑 が年・月・日にそろい金局の三合 (完全) となる。半合ではない"""
        chart = _chart(1990, 1, 8)
        rels = detect_relations(chart)
        triad = [r for r in rels if r.type == "三合"]
        self.assertEqual(len(triad), 1)
        self.assertEqual(triad[0].members, "巳酉丑")
        self.assertIn("完全", triad[0].detail)
        self.assertIn("金局", triad[0].detail)
        self.assertEqual([r for r in rels if r.type == "半合"], [])

    def test_triad_half_combine(self):
        """半合: 1990-02-08 は寅午 (中神 午を含む) があり戌が無いため
        三合 (完全) ではなく火局の半合。また午午の自刑も検出される"""
        chart = _chart(1990, 2, 8)
        rels = detect_relations(chart)
        self.assertEqual([r for r in rels if r.type == "三合"], [])
        half = [r for r in rels if r.type == "半合"]
        self.assertTrue(any("寅午" in r.members and "半合" in r.detail for r in half))
        self.assertTrue(any(r.type == "自刑" and r.members == "午午" for r in rels))

    def test_triad_meet(self):
        """三会: 1990-01-06 12:00 = 己巳/丁丑/辛未/甲午。
        巳午未 が年・時・日にそろい南方火の三会となる"""
        chart = _chart(1990, 1, 6)
        rels = detect_relations(chart)
        meet = [r for r in rels if r.type == "三会"]
        self.assertEqual(len(meet), 1)
        self.assertEqual(meet[0].members, "巳午未")
        self.assertIn("南方火", meet[0].detail)

    def test_triple_punish(self):
        """三刑 (三支): 1991-10-10 12:00 = 辛未/戊戌/癸丑/戊午。
        丑戌未 がそろい恃勢之刑となる"""
        chart = _chart(1991, 10, 10)
        rels = detect_relations(chart)
        punish = [r for r in rels if r.type == "三刑" and len(r.members) == 3]
        self.assertEqual(len(punish), 1)
        self.assertEqual(punish[0].members, "丑戌未")
        self.assertIn("恃勢之刑", punish[0].detail)

    def test_liupo_disabled_by_default(self):
        """六破はデフォルトでは検出されない: 1990-01-02 12:00 は
        卯午 (六破のペア) を含むが、デフォルトの結果には六破が出ない"""
        chart = _chart(1990, 1, 2)
        self.assertEqual(
            [chart.year_pillar.name, chart.month_pillar.name,
             chart.day_pillar.name, chart.hour_pillar.name],
            ["己巳", "丙子", "丁卯", "丙午"],
        )
        rels = detect_relations(chart)
        self.assertEqual([r for r in rels if r.type == "六破"], [])

    def test_liupo_enabled_by_argument_and_config(self):
        """六破は引数または設定 (MeijutsuConfig.detect_liupo) で有効化できる。
        有効化時は拡張扱い (extension=True) として検出される"""
        chart = _chart(1990, 1, 2)
        rels = detect_relations(chart, include_liupo=True)
        liupo = [r for r in rels if r.type == "六破"]
        self.assertTrue(any(r.members in ("卯午", "午卯") and r.extension for r in liupo))
        cfg_chart = _chart(1990, 1, 2, config=MeijutsuConfig(detect_liupo=True))
        rels_cfg = detect_relations(cfg_chart)
        self.assertTrue(any(r.type == "六破" for r in rels_cfg))

    def test_stem_combine(self):
        """天干五合: 1990-01-29 は甲己合 (日-時など) が検出される"""
        chart = _chart(1990, 1, 29, 10, 30)
        rels = detect_relations(chart)
        combines = [r for r in rels if r.category == "天干" and r.type == "五合"]
        self.assertTrue(any(set(r.members) == {"甲", "己"} for r in combines))
        self.assertTrue(any("化土" in r.detail for r in combines))


class TestTheoryReport(unittest.TestCase):
    def test_report_structure(self):
        """統合レポート: strength/patterns/yojin/relations/notes を持ち、
        六破がデフォルト無効である旨が notes に明示される"""
        chart = _chart(1990, 2, 8)
        report = theory_report(chart)
        self.assertEqual(
            set(report.keys()), {"strength", "patterns", "yojin", "relations", "notes"}
        )
        self.assertEqual(report["strength"]["conclusion"], "身強候補")
        self.assertTrue(any("六破" in n and "デフォルトでは検出していない" in n
                            for n in report["notes"]))
        # JSON 化できること (循環参照や非シリアライズ値がないこと)
        import json
        json.dumps(report, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
