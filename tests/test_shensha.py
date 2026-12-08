"""神煞モジュール (Phase 4 第1段階) のテスト。

対応表は E.L.I.S. 神煞仕様どおりであることを表自体で検証し、
検出は手照合済みの既知命式で検証する。吉凶の意味付けが
結果に含まれないことも確認する。

実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
"""
import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine import build_chart, detect_shensha, shensha_report  # noqa: E402
from meijutsu_engine.shensha import (  # noqa: E402
    tianyi_targets,
    triad_targets,
    wenchang_target,
    yangren_target,
)


def _hits(chart, name):
    return [h for h in detect_shensha(chart) if h.name == name]


class TestShenshaTables(unittest.TestCase):
    def test_tianyi_table_full(self):
        """天乙貴人表 (全干): 甲戊庚→丑未、乙己→子申、丙丁→亥酉、壬癸→卯巳、辛→寅午"""
        expected = {
            "甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
            "乙": ("子", "申"), "己": ("子", "申"),
            "丙": ("亥", "酉"), "丁": ("亥", "酉"),
            "壬": ("卯", "巳"), "癸": ("卯", "巳"),
            "辛": ("寅", "午"),
        }
        for stem, targets in expected.items():
            with self.subTest(stem=stem):
                self.assertEqual(tianyi_targets(stem), targets)

    def test_wenchang_table_full(self):
        """文昌表 (全干): 甲巳・乙午・丙申・丁酉・戊申・己酉・庚亥・辛子・壬寅・癸卯"""
        expected = {
            "甲": "巳", "乙": "午", "丙": "申", "丁": "酉", "戊": "申",
            "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯",
        }
        for stem, target in expected.items():
            with self.subTest(stem=stem):
                self.assertEqual(wenchang_target(stem), target)

    def test_triad_table_full(self):
        """三合グループ表 (全12支): グループごとに 桃花/驛馬/華蓋 が決まる"""
        groups = {
            "申子辰": {"桃花": "酉", "驛馬": "寅", "華蓋": "辰"},
            "寅午戌": {"桃花": "卯", "驛馬": "申", "華蓋": "戌"},
            "巳酉丑": {"桃花": "午", "驛馬": "亥", "華蓋": "丑"},
            "亥卯未": {"桃花": "子", "驛馬": "巳", "華蓋": "未"},
        }
        for members, targets in groups.items():
            for branch in members:
                with self.subTest(branch=branch):
                    self.assertEqual(triad_targets(branch), targets)

    def test_yangren_yang_stems_only(self):
        """羊刃表: 陽干 甲卯・丙午・戊午・庚酉・壬子。陰干は未設定 (None)"""
        expected = {"甲": "卯", "丙": "午", "戊": "午", "庚": "酉", "壬": "子"}
        for stem, target in expected.items():
            with self.subTest(stem=stem):
                self.assertEqual(yangren_target(stem), target)
        for stem in "乙丁己辛癸":
            with self.subTest(stem=stem):
                self.assertIsNone(yangren_target(stem))


class TestShenshaDetection(unittest.TestCase):
    def test_known_chart_1990_01_29(self):
        """既知命式: 1990-01-29 10:30 = 己巳/丁丑/甲午/己巳 (手照合済み)

        - 天乙貴人: 日干 甲 → 丑未。月支 丑 が該当
        - 文昌: 日干 甲 → 巳。年支・時支 巳 が該当
        - 桃花: 年支 巳 (巳酉丑グループ) → 午。日支 午 が該当
        - 華蓋: 年支 巳 → 丑。月支 丑 が該当
        - 驛馬: 年支基準は亥、日支 (寅午戌) 基準は申。いずれも命式に無し
        - 羊刃: 日干 甲 → 卯。命式に無し
        """
        chart = build_chart(date(1990, 1, 29), time(10, 30))
        self.assertEqual(
            [chart.year_pillar.name, chart.month_pillar.name,
             chart.day_pillar.name, chart.hour_pillar.name],
            ["己巳", "丁丑", "甲午", "己巳"],
        )
        tianyi = _hits(chart, "天乙貴人")
        self.assertTrue(any(
            h.basis_kind == "day_stem" and h.basis_value == "甲"
            and h.branch == "丑" and h.pillar == "month" for h in tianyi
        ))
        wenchang = _hits(chart, "文昌貴人")
        self.assertTrue(any(
            h.basis_kind == "day_stem" and h.branch == "巳" and h.pillar == "year"
            for h in wenchang
        ))
        taohua = _hits(chart, "桃花")
        self.assertTrue(any(
            h.basis_kind == "year_branch" and h.basis_value == "巳"
            and h.branch == "午" and h.pillar == "day" for h in taohua
        ))
        huagai = _hits(chart, "華蓋")
        self.assertTrue(any(
            h.basis_kind == "year_branch" and h.branch == "丑" and h.pillar == "month"
            for h in huagai
        ))
        self.assertEqual(_hits(chart, "驛馬"), [])
        self.assertEqual(_hits(chart, "羊刃"), [])
        # 各検出結果に算出基準と典拠が付いていること
        for h in detect_shensha(chart):
            self.assertTrue(h.basis_kind)
            self.assertTrue(h.basis_value)
            self.assertTrue(h.source)

    def test_yima_known_chart(self):
        """驛馬: 1990-01-02 10:30 = 己巳/丙子/丁卯/乙巳。
        日支 卯 (亥卯未グループ) → 驛馬 巳 が年柱・時柱に該当 (手照合済み)"""
        chart = build_chart(date(1990, 1, 2), time(10, 30))
        yima = _hits(chart, "驛馬")
        self.assertTrue(any(
            h.basis_kind == "day_branch" and h.basis_value == "卯"
            and h.branch == "巳" and h.pillar == "year" for h in yima
        ))

    def test_yangren_detected_for_yang_day_stem(self):
        """羊刃: 1990-04-23 10:30 = 庚午/庚辰/戊午/丁巳。
        日干 戊 (陽干) → 羊刃 午 が年柱・日柱に該当 (手照合済み)"""
        chart = build_chart(date(1990, 4, 23), time(10, 30))
        yangren = _hits(chart, "羊刃")
        pillars = {h.pillar for h in yangren}
        self.assertIn("year", pillars)
        self.assertIn("day", pillars)
        self.assertTrue(all(h.branch == "午" and h.basis_value == "戊" for h in yangren))

    def test_yangren_not_detected_for_yin_day_stem(self):
        """陰干の日主では羊刃は出ない (未設定)。1990-02-19 = 乙日主。
        注記にも未設定であることが明示される"""
        chart = build_chart(date(1990, 2, 19), time(10, 30))
        self.assertEqual(chart.day_pillar.stem, "乙")
        self.assertEqual(_hits(chart, "羊刃"), [])
        notes = shensha_report(chart)["notes"]
        self.assertTrue(any("羊刃" in n and "未設定" in n for n in notes))

    def test_no_shensha_chart(self):
        """存在しない場合は出ない: 1990-05-05 10:30 = 庚午/庚辰/庚午/辛巳。
        天乙 (庚→丑未)・文昌 (庚→亥)・三合 (午→卯/申/戌)・羊刃 (庚→酉)
        のいずれの対象地支も命式に無い (手照合済み)"""
        chart = build_chart(date(1990, 5, 5), time(10, 30))
        self.assertEqual(
            [chart.year_pillar.name, chart.month_pillar.name,
             chart.day_pillar.name, chart.hour_pillar.name],
            ["庚午", "庚辰", "庚午", "辛巳"],
        )
        self.assertEqual(detect_shensha(chart), [])

    def test_no_fortune_meaning_attached(self):
        """検出結果に吉凶の意味付けフィールドが含まれない (検出のみの分離)"""
        chart = build_chart(date(1990, 1, 29), time(10, 30))
        for hit in shensha_report(chart)["hits"]:
            self.assertEqual(
                set(hit.keys()),
                {"name", "branch", "pillar", "basis_kind", "basis_value", "source"},
            )

    def test_three_pillar_chart_detection(self):
        """時刻不明 (三柱) でも検出は3柱分で行われ、時柱の検出は出ない"""
        chart = build_chart(date(1990, 1, 29), None)
        hits = detect_shensha(chart)
        self.assertTrue(hits)  # 年・月・日柱での検出はある
        self.assertTrue(all(h.pillar != "hour" for h in hits))
        notes = shensha_report(chart)["notes"]
        self.assertTrue(any("3柱" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
