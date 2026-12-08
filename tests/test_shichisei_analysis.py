"""七政四余の判断規則 (Phase 28) のテスト。

ゴールデンは道光13年・1833-02-20 子正・北京の盤 (test_shichisei と
同じ入力)。星の位置は同テストで時憲書照合済みの値を使い、宮主・
度主・命主・身主・廟旺・五行関係は E.L.I.S. 調査 #09 の規則表から
手計算した結果と突き合わせる。
"""
from __future__ import annotations

import unittest

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.shichisei import (
    ShichiseiChartInput,
    analyze_shichisei_chart,
    build_shichisei_report,
    compute_shichisei_chart,
    element_relation,
)
from meijutsu_engine.shichisei.constants import (
    DIGNITY_RULESETS,
    MANSION_RULERS,
    PALACE_RULERS,
    PALACE_STRENGTH_RULESETS,
    PERSONAL_PALACE_NAMES,
)

BEIJING_LMT_OFFSET = 116.4 / 15.0  # 7.76 時間


def golden_input(**kwargs) -> ShichiseiChartInput:
    params = dict(
        year=1833, month=2, day=20, hour=0, minute=0,
        tz_offset_hours=BEIJING_LMT_OFFSET,
    )
    params.update(kwargs)
    return ShichiseiChartInput(**params)


def golden_analysis(**kwargs):
    return analyze_shichisei_chart(compute_shichisei_chart(golden_input(**kwargs)))


class TestRulerTables(unittest.TestCase):
    def test_palace_rulers_table(self):
        self.assertEqual(
            PALACE_RULERS,
            {
                "子": "土", "丑": "土", "寅": "木", "亥": "木",
                "卯": "火", "戌": "火", "辰": "金", "酉": "金",
                "巳": "水", "申": "水", "午": "日", "未": "月",
            },
        )

    def test_mansion_rulers_table(self):
        self.assertEqual(len(MANSION_RULERS), 28)
        for ruler, mansions in (
            ("木", "角斗奎井"), ("金", "亢牛婁鬼"), ("土", "氐女胃柳"),
            ("日", "房虚昴星"), ("月", "心危畢張"), ("火", "尾室觜翼"),
            ("水", "箕壁参軫"),
        ):
            for mansion in mansions:
                with self.subTest(ruler=ruler, mansion=mansion):
                    self.assertEqual(MANSION_RULERS[mansion], ruler)


class TestGoldenBodyFacts(unittest.TestCase):
    """1833 年の盤での各星の宮主・度主・入垣・升殿・廟旺 (手計算)。"""

    @classmethod
    def setUpClass(cls):
        cls.facts = {f.name: f for f in golden_analysis().body_facts}

    def test_palace_and_mansion_rulers(self):
        # (宮主, 度主) は位置 (宮・宿) に規則表を適用した手計算値
        expected = {
            "日": ("木", "日"),    # 亥宮・虚宿
            "月": ("木", "日"),    # 亥宮・虚宿
            "木": ("火", "火"),    # 戌宮・室宿
            "火": ("水", "月"),    # 申宮・畢宿
            "土": ("水", "火"),    # 巳宮・翼宿
            "金": ("火", "水"),    # 戌宮・壁宿
            "水": ("土", "日"),    # 子宮・虚宿
            "羅睺": ("土", "木"),  # 丑宮・斗宿
            "計都": ("月", "木"),  # 未宮・井宿
            "月孛": ("土", "土"),  # 子宮・女宿
            "紫気": ("金", "木"),  # 辰宮・角宿
        }
        for name, (palace_ruler, mansion_ruler) in expected.items():
            with self.subTest(name=name):
                fact = self.facts[name]
                self.assertEqual(fact.palace_ruler, palace_ruler)
                self.assertEqual(fact.mansion_ruler, mansion_ruler)

    def test_in_own_palace_and_mansion(self):
        # この盤で入垣になる星は無く、升殿は太陽 (虚宿の度主が日) のみ
        for name, fact in self.facts.items():
            with self.subTest(name=name):
                if fact.kind == "四余":
                    # 四余は宮主・度主表の主宰者として現れないため対象外
                    self.assertIsNone(fact.in_own_palace)
                    self.assertIsNone(fact.in_own_mansion)
                else:
                    self.assertFalse(fact.in_own_palace)
                    self.assertEqual(fact.in_own_mansion, name == "日")

    def test_dignity_states(self):
        expected = {
            "日": (),          # 太陽は亥宮: 廟戌・旺午・楽巳・喜寅・好辰・怒酉
            "月": ("順",),     # 太陰は亥宮: 順=亥・丑
            "木": (),          # 木星は戌宮: 廟亥・楽寅・喜未・好申 (旺は表に無し)
            "火": ("喜",),     # 火星は申宮: 喜=申
            "土": (),          # 土星は巳宮: 廟丑・旺辰・楽子・喜午・好戌
            "金": (),          # 金星は戌宮: 廟辰・旺亥・楽酉・喜午・好巳
            "水": ("好",),     # 水星は子宮: 好=亥・子
            "羅睺": (),        # 羅睺は丑宮: 廟午・旺辰・楽卯・喜戌・好酉・怒申
            "計都": ("好",),   # 計都は未宮: 好=未
            "月孛": (),        # 月孛は子宮: 廟未・旺寅・楽酉・喜申・好巳・怒戌
            "紫気": (),        # 紫気は辰宮: 廟丑・旺亥・楽申・喜午戌・好寅・怒未
        }
        for name, states in expected.items():
            with self.subTest(name=name):
                self.assertEqual(self.facts[name].dignity_states, states)


class TestGoldenLifeAndBodyRulers(unittest.TestCase):
    def test_life_ruler_degree_method(self):
        # 命宮は寅宮、命度 0.842 度 → 命点の黄経は 240.842 度。
        # 房宿の距星は 240.607 度で命点は房宿に入り、房の度主は日
        result = golden_analysis().life_ruler
        self.assertEqual(result.method, "degree_ruler")
        self.assertEqual(result.status, "確定")
        self.assertEqual(result.body, "日")
        self.assertIn("房", result.basis)

    def test_life_ruler_palace_method(self):
        result = golden_analysis(
            config=MeijutsuConfig(shichisei_life_ruler_method="palace_ruler")
        ).life_ruler
        self.assertEqual(result.method, "palace_ruler")
        self.assertEqual(result.status, "確定")
        self.assertEqual(result.body, "木")  # 寅宮の宮主は木

    def test_body_ruler(self):
        # 太陰は虚宿にあり、虚の度主は日
        result = golden_analysis().body_ruler
        self.assertEqual(result.method, "moon_degree_ruler")
        self.assertEqual(result.status, "確定")
        self.assertEqual(result.body, "日")


class TestDignityTableGaps(unittest.TestCase):
    """表に無いカテゴリは欠けたまま保持されること (推測で埋めない)。"""

    def test_jupiter_exaltation_missing(self):
        rule = DIGNITY_RULESETS["sanchentongzai_general"]["木"]
        self.assertIsNone(rule.exalted)  # 木星の「旺」は総論系の表に無い
        self.assertEqual(rule.as_dict()["旺"], None)
        self.assertEqual(rule.temple, ("亥",))
        self.assertEqual(rule.joy, ("寅",))

    def test_other_gaps(self):
        table = DIGNITY_RULESETS["sanchentongzai_general"]
        self.assertIsNone(table["水"].joy)    # 水星の「楽」は表に無い
        self.assertIsNone(table["水"].anger)  # 水星の「怒」は表に無い
        self.assertIsNone(table["金"].anger)
        self.assertIsNone(table["土"].anger)
        # 太陰だけが「順」を持つ
        for name, rule in table.items():
            with self.subTest(name=name):
                if name == "月":
                    self.assertEqual(rule.following, ("亥", "丑"))
                else:
                    self.assertIsNone(rule.following)

    def test_report_table_keeps_gap(self):
        report = build_shichisei_report(
            compute_shichisei_chart(golden_input())
        )
        self.assertIsNone(report["dignity"]["table"]["木"]["旺"])
        self.assertEqual(report["dignity"]["table"]["木"]["廟"], ["亥"])
        self.assertEqual(
            report["dignity"]["ruleset"], "sanchentongzai_general"
        )
        self.assertIn(
            "sanchentongzai_five_planets",
            report["dignity"]["unimplemented_rulesets"],
        )


class TestElementRelations(unittest.TestCase):
    def test_relation_function_task_example(self):
        # 調査 #09 の例: 命主が木なら水は恩・金は難・木は比・火は子・土は制
        self.assertEqual(element_relation("木", "水"), "恩")
        self.assertEqual(element_relation("木", "金"), "難")
        self.assertEqual(element_relation("木", "木"), "比")
        self.assertEqual(element_relation("木", "火"), "子")
        self.assertEqual(element_relation("木", "土"), "制")

    def test_golden_relations(self):
        # 命主は日 (五行は火) が基準
        relations = golden_analysis().element_relations
        self.assertEqual(relations.status, "確定")
        self.assertEqual(relations.base_body, "日")
        self.assertEqual(relations.base_element, "火")
        by_body = {e.body: e for e in relations.entries}
        self.assertEqual(by_body["木"].relation, "恩")  # 木は火を生む
        self.assertEqual(by_body["月"].relation, "難")  # 水は火を剋す
        self.assertEqual(by_body["水"].relation, "難")
        self.assertEqual(by_body["火"].relation, "比")
        self.assertEqual(by_body["土"].relation, "子")  # 火は土を生む
        self.assertEqual(by_body["金"].relation, "制")  # 火は金を剋す
        self.assertIsNone(by_body["日"].relation)  # 基準自身
        # 四余は五行が仕様に無いため対象外
        for name in ("羅睺", "計都", "月孛", "紫気"):
            with self.subTest(name=name):
                self.assertIsNone(by_body[name].element)
                self.assertIsNone(by_body[name].relation)
                self.assertEqual(by_body[name].status, "対象外")


class TestBodyRelations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        analysis = golden_analysis()
        cls.relations = {
            frozenset((r.body_a, r.body_b)): r for r in analysis.relations
        }
        cls.status = analysis.relations_status

    def test_status(self):
        self.assertEqual(self.status, "確定")

    def test_same_palace(self):
        rel = self.relations[frozenset(("日", "月"))]  # ともに亥宮
        self.assertEqual(rel.relation, "同宮")
        self.assertAlmostEqual(rel.longitude_difference_deg, 0.597, delta=0.01)
        self.assertEqual(
            self.relations[frozenset(("木", "金"))].relation, "同宮"
        )  # ともに戌宮
        self.assertEqual(
            self.relations[frozenset(("水", "月孛"))].relation, "同宮"
        )  # ともに子宮

    def test_opposite_palace(self):
        self.assertEqual(
            self.relations[frozenset(("日", "土"))].relation, "対宮"
        )  # 亥と巳
        rel = self.relations[frozenset(("羅睺", "計都"))]
        self.assertEqual(rel.relation, "対宮")  # 丑と未 (交点同士)
        self.assertAlmostEqual(rel.longitude_difference_deg, 180.0, places=6)

    def test_triplicity(self):
        self.assertEqual(
            self.relations[frozenset(("日", "計都"))].relation, "三合"
        )  # 亥と未 (亥卯未)
        self.assertEqual(
            self.relations[frozenset(("土", "羅睺"))].relation, "三合"
        )  # 巳と丑 (巳酉丑)

    def test_no_relation_pairs_absent(self):
        # 辰 (紫気) と巳 (土) は同宮・対宮・三合のいずれでもない
        self.assertNotIn(frozenset(("紫気", "土")), self.relations)


class TestPalaceStrength(unittest.TestCase):
    def test_rulesets_content_and_swap(self):
        dacheng = PALACE_STRENGTH_RULESETS["xingxue_dacheng"]
        zhangguo = PALACE_STRENGTH_RULESETS["zhangguo_xingzong"]
        self.assertEqual(
            dacheng.strong, ("命", "官禄", "福徳", "妻妾", "男女", "田宅", "遷移")
        )
        self.assertEqual(
            dacheng.weak, ("疾厄", "相貌", "兄弟", "奴僕", "財帛")
        )
        self.assertEqual(
            zhangguo.strong, ("命", "官禄", "田宅", "妻妾", "男女", "福徳", "財帛")
        )
        self.assertEqual(
            zhangguo.weak, ("兄弟", "奴僕", "疾厄", "相貌", "遷移")
        )
        # 財帛と遷移が両系で入れ替わる
        self.assertIn("遷移", dacheng.strong)
        self.assertIn("財帛", dacheng.weak)
        self.assertIn("財帛", zhangguo.strong)
        self.assertIn("遷移", zhangguo.weak)

    def test_not_ziwei_palace_names(self):
        # 紫微斗数の宮名 (夫妻・子女・父母) と混同していないこと。
        # 七政四余側の名称は妻妾・男女・相貌を使う
        for name in PERSONAL_PALACE_NAMES:
            self.assertNotIn(name, ("夫妻", "子女", "父母"))
        for name in ("妻妾", "男女", "相貌"):
            self.assertIn(name, PERSONAL_PALACE_NAMES)
        self.assertEqual(len(PERSONAL_PALACE_NAMES), 12)

    def test_application_undetermined(self):
        # 人事宮の並びが仕様未確定のため、地支宮への適用は行わない
        result = golden_analysis().palace_strength
        self.assertEqual(result.ruleset, "xingxue_dacheng")
        self.assertEqual(result.application_status, "未確定")
        self.assertEqual(
            result.strong_personal_palaces,
            PALACE_STRENGTH_RULESETS["xingxue_dacheng"].strong,
        )
        report = build_shichisei_report(
            compute_shichisei_chart(golden_input())
        )
        strength = report["palace_strength"]
        self.assertEqual(strength["application_status"], "未確定")
        # レポートにも地支宮への割り当ては含まれない
        self.assertNotIn("by_branch", strength)
        self.assertNotIn("palace_by_branch", strength)

    def test_ruleset_switch(self):
        result = golden_analysis(
            config=MeijutsuConfig(
                shichisei_palace_strength_ruleset="zhangguo_xingzong"
            )
        ).palace_strength
        self.assertEqual(result.ruleset, "zhangguo_xingzong")
        self.assertIn("財帛", result.strong_personal_palaces)


class TestConfigBranches(unittest.TestCase):
    def test_unimplemented_dignity_ruleset_rejected(self):
        with self.assertRaises(ValueError) as ctx:
            MeijutsuConfig(
                shichisei_dignity_ruleset="sanchentongzai_five_planets"
            )
        self.assertIn("未実装", str(ctx.exception))

    def test_invalid_values_rejected(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(shichisei_dignity_ruleset="unknown_table")
        with self.assertRaises(ValueError):
            MeijutsuConfig(shichisei_life_ruler_method="moon")
        with self.assertRaises(ValueError):
            MeijutsuConfig(shichisei_palace_strength_ruleset="ziwei")

    def test_chart_echoes(self):
        chart = compute_shichisei_chart(golden_input())
        self.assertEqual(chart.life_ruler_method, "degree_ruler")
        self.assertEqual(chart.dignity_ruleset, "sanchentongzai_general")
        self.assertEqual(chart.palace_strength_ruleset, "xingxue_dacheng")


class TestUnknownTimeAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = compute_shichisei_chart(ShichiseiChartInput(
            year=1833, month=2, day=20, tz_offset_hours=BEIJING_LMT_OFFSET,
        ))
        cls.analysis = analyze_shichisei_chart(cls.chart)

    def test_life_ruler_indeterminate(self):
        # 命宮が判定不能のため、命主・五行関係も判定不能
        self.assertEqual(self.analysis.life_ruler.status, "判定不能")
        self.assertIsNone(self.analysis.life_ruler.body)
        self.assertEqual(self.analysis.element_relations.status, "判定不能")
        self.assertEqual(self.analysis.element_relations.entries, ())

    def test_body_ruler_candidates(self):
        # 太陰は 1 日の範囲で虚宿から危宿へ移る。虚の度主は日、危の度主は月
        result = self.analysis.body_ruler
        self.assertEqual(result.status, "候補併記")
        self.assertEqual(result.candidates, ("日", "月"))

    def test_relations_indeterminate(self):
        self.assertEqual(self.analysis.relations_status, "判定不能")
        self.assertEqual(self.analysis.relations, ())

    def test_range_facts(self):
        facts = {f.name: f for f in self.analysis.body_range_facts}
        self.assertEqual(self.analysis.body_facts, ())
        moon = facts["月"]
        self.assertEqual(moon.palaces_visited, ("亥",))
        self.assertEqual(moon.palace_rulers, ("木",))
        self.assertEqual(moon.mansions_visited, ("虚", "危"))
        self.assertEqual(moon.mansion_rulers, ("日", "月"))
        # 太陰は亥宮に留まるため、亥での廟旺 (順) が候補として返る
        self.assertEqual(moon.dignity_candidates, (("亥", ("順",)),))
        sun = facts["日"]
        # 太陽は虚・危を通る。虚の度主は日 (升殿の候補)、危の度主は月
        self.assertEqual(sun.in_own_mansion, "候補")
        self.assertEqual(sun.in_own_palace, "なし")  # 太陽の宮は午のみ

    def test_known_branch_with_palace_method(self):
        # 時支が分かれば命宮は確定する。宮主方式なら命主も確定するが、
        # 度主方式は命度が無いため判定不能のまま
        chart = compute_shichisei_chart(ShichiseiChartInput(
            year=1833, month=2, day=20, hour_branch=0,
            tz_offset_hours=BEIJING_LMT_OFFSET,
            config=MeijutsuConfig(shichisei_life_ruler_method="palace_ruler"),
        ))
        analysis = analyze_shichisei_chart(chart)
        self.assertEqual(chart.life_palace, "寅")
        self.assertEqual(analysis.life_ruler.status, "確定")
        self.assertEqual(analysis.life_ruler.body, "木")
        self.assertEqual(analysis.element_relations.base_element, "木")

        chart_degree = compute_shichisei_chart(ShichiseiChartInput(
            year=1833, month=2, day=20, hour_branch=0,
            tz_offset_hours=BEIJING_LMT_OFFSET,
        ))
        analysis_degree = analyze_shichisei_chart(chart_degree)
        self.assertEqual(analysis_degree.life_ruler.status, "判定不能")


class TestZiqiHeldAnalysis(unittest.TestCase):
    def test_ziqi_held_facts(self):
        chart = compute_shichisei_chart(golden_input(
            config=MeijutsuConfig(shichisei_ziqi_model="disabled"),
        ))
        analysis = analyze_shichisei_chart(chart)
        facts = {f.name: f for f in analysis.body_facts}
        ziqi = facts["紫気"]
        self.assertEqual(ziqi.status, "判定保留")
        self.assertIsNone(ziqi.palace_ruler)
        self.assertIsNone(ziqi.mansion_ruler)
        self.assertEqual(ziqi.dignity_states, ())
        # 紫気を含む関係は抽出されない
        for rel in analysis.relations:
            self.assertNotIn("紫気", (rel.body_a, rel.body_b))


class TestReportAnalysisSections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_shichisei_report(
            compute_shichisei_chart(golden_input())
        )

    def test_schema_and_scope(self):
        self.assertEqual(self.report["schema_version"], "0.2")
        self.assertIn("判断規則", self.report["scope"])
        self.assertIn("占断 prose は生成しない", self.report["scope"])

    def test_sections_present(self):
        report = self.report
        self.assertEqual(report["rulers"]["palace_rulers"]["寅"], "木")
        self.assertEqual(report["rulers"]["mansion_rulers"]["房"], "日")
        self.assertEqual(report["life_ruler"]["body"], "日")
        self.assertEqual(report["body_ruler"]["body"], "日")
        self.assertEqual(report["calculation"]["life_ruler_method"],
                         "degree_ruler")
        self.assertEqual(len(report["body_facts"]), 11)
        facts = {f["name"]: f for f in report["body_facts"]}
        self.assertTrue(facts["日"]["in_own_mansion"])
        self.assertEqual(facts["月"]["dignity_states"], ("順",))
        relations = {
            frozenset((r["body_a"], r["body_b"])): r
            for r in report["body_relations"]
        }
        self.assertEqual(
            relations[frozenset(("日", "月"))]["relation"], "同宮"
        )
        self.assertEqual(report["body_relations_status"], "確定")
        self.assertEqual(
            report["element_relations"]["base_element"], "火"
        )


if __name__ == "__main__":
    unittest.main()
