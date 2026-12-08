"""七政四余コア (Phase 27) のテスト。

ゴールデンは E.L.I.S. 調査 #09 が提示した道光13年・1833-02-20 子正・
北京の時憲書照合 (現代再計算値)。元値は VSOP87 系の再計算のため、
許容幅は彼女の提示どおり (太陽・月・木星・金星 ±0.3 度、土星・火星・
水星 ±0.7 度、四余の入宿度 ±0.7 度) とし、勝手に広げない。
北京の地方平時は経度 116.4 度 → UTC+7.76 時間として civil_clock で与える。
"""
from __future__ import annotations

import unittest

from meijutsu_engine.config import MeijutsuConfig
from meijutsu_engine.shichisei import (
    ShichiseiChartInput,
    build_shichisei_report,
    compute_shichisei_chart,
)
from meijutsu_engine.shichisei.constants import (
    MANSION_CATALOGS,
    palace_of_longitude,
)
from meijutsu_engine.shichisei.ephemeris import determinant_star_longitudes

BEIJING_LMT_OFFSET = 116.4 / 15.0  # 7.76 時間


def golden_input(**kwargs) -> ShichiseiChartInput:
    params = dict(
        year=1833, month=2, day=20, hour=0, minute=0,
        tz_offset_hours=BEIJING_LMT_OFFSET,
    )
    params.update(kwargs)
    return ShichiseiChartInput(**params)


class TestGolden1833(unittest.TestCase):
    """道光13年 (1833-02-20 子正・北京) の時憲書照合。"""

    @classmethod
    def setUpClass(cls):
        cls.chart = compute_shichisei_chart(golden_input())
        cls.by_name = {b.name: b for b in cls.chart.bodies}

    def test_seven_governors_longitudes(self):
        expected = {
            "日": (330.842, 0.3),
            "月": (330.244, 0.3),
            "木": (2.007, 0.3),
            "金": (16.469, 0.3),
            "土": (176.496, 0.7),
            "火": (66.154, 0.7),
            "水": (321.647, 0.7),
        }
        for name, (want, tol) in expected.items():
            with self.subTest(name=name):
                got = self.by_name[name].longitude_deg
                self.assertAlmostEqual(got, want, delta=tol)

    def test_four_remainders_mansion_degrees(self):
        expected = {
            "月孛": ("女", 4.36),
            "羅睺": ("斗", 16.10),
            "計都": ("井", 20.97),
            "紫気": ("角", 2.61),
        }
        for name, (mansion, degree) in expected.items():
            with self.subTest(name=name):
                body = self.by_name[name]
                self.assertEqual(body.mansion, mansion)
                self.assertAlmostEqual(body.degree_in_mansion, degree, delta=0.7)

    def test_life_and_body_palace(self):
        # 太陽が亥宮・子時 → 命宮は寅宮、身宮は太陰所在宮 (亥宮)
        self.assertEqual(self.by_name["日"].palace, "亥")
        self.assertEqual(self.chart.life_palace, "寅")
        self.assertEqual(self.chart.life_palace_status, "確定")
        self.assertEqual(self.chart.body_palace, "亥")
        # 命度は太陽の宮内度数を命宮へ移した値
        self.assertAlmostEqual(
            self.chart.life_degree_in_palace_deg,
            self.by_name["日"].degree_in_palace,
            places=9,
        )
        self.assertAlmostEqual(
            self.chart.life_degree_in_palace_deg, 0.842, delta=0.3
        )

    def test_ziqi_datong_internals(self):
        ziqi = self.chart.ziqi
        self.assertIsNotNone(ziqi)
        self.assertEqual(ziqi.solstice_year, 1832)
        self.assertEqual(ziqi.delta_years, 448)  # 1832 - 1384
        self.assertEqual(self.chart.ziqi_status, "確定")

    def test_all_bodies_present(self):
        self.assertEqual(
            [b.name for b in self.chart.bodies],
            ["日", "月", "木", "火", "土", "金", "水",
             "羅睺", "計都", "月孛", "紫気"],
        )
        for b in self.chart.bodies:
            self.assertEqual(b.status, "確定")
            self.assertIsNotNone(b.palace)
            self.assertIsNotNone(b.mansion)


class TestConfigBranches(unittest.TestCase):
    def test_rahu_assignment_flip(self):
        base = compute_shichisei_chart(golden_input())
        flipped = compute_shichisei_chart(golden_input(
            config=MeijutsuConfig(shichisei_rahu_node="ascending"),
        ))
        base_by = {b.name: b for b in base.bodies}
        flip_by = {b.name: b for b in flipped.bodies}
        self.assertAlmostEqual(
            flip_by["羅睺"].longitude_deg,
            (base_by["羅睺"].longitude_deg + 180.0) % 360.0,
            places=6,
        )
        self.assertAlmostEqual(
            flip_by["計都"].longitude_deg,
            base_by["羅睺"].longitude_deg,
            places=6,
        )

    def test_node_method_mean_differs(self):
        base = compute_shichisei_chart(golden_input())
        mean = compute_shichisei_chart(golden_input(
            config=MeijutsuConfig(shichisei_node_method="mean"),
        ))
        base_by = {b.name: b for b in base.bodies}
        mean_by = {b.name: b for b in mean.bodies}
        self.assertNotAlmostEqual(
            mean_by["羅睺"].longitude_deg,
            base_by["羅睺"].longitude_deg,
            places=1,
        )

    def test_apogee_osculating_differs(self):
        base = compute_shichisei_chart(golden_input())
        osc = compute_shichisei_chart(golden_input(
            config=MeijutsuConfig(shichisei_apogee_method="osculating"),
        ))
        base_by = {b.name: b for b in base.bodies}
        osc_by = {b.name: b for b in osc.bodies}
        self.assertNotAlmostEqual(
            osc_by["月孛"].longitude_deg,
            base_by["月孛"].longitude_deg,
            places=1,
        )

    def test_ziqi_disabled_and_unresolved(self):
        for model in ("disabled", "unresolved"):
            with self.subTest(model=model):
                chart = compute_shichisei_chart(golden_input(
                    config=MeijutsuConfig(shichisei_ziqi_model=model),
                ))
                by_name = {b.name: b for b in chart.bodies}
                self.assertIsNone(by_name["紫気"].longitude_deg)
                self.assertEqual(by_name["紫気"].status, "判定保留")
                self.assertIsNone(chart.ziqi)
                self.assertEqual(chart.ziqi_status, "判定保留")

    def test_body_palace_opposite(self):
        chart = compute_shichisei_chart(golden_input(
            config=MeijutsuConfig(
                shichisei_body_palace_method="opposite_moon_palace"
            ),
        ))
        self.assertEqual(chart.body_palace, "巳")  # 亥の対宮 (巳亥相冲)

    def test_invalid_config_values(self):
        with self.assertRaises(ValueError):
            MeijutsuConfig(shichisei_ziqi_model="qianlong")
        with self.assertRaises(ValueError):
            MeijutsuConfig(shichisei_profile="modern")
        with self.assertRaises(ValueError):
            MeijutsuConfig(shichisei_node_method="osculating")


class TestTimeBasis(unittest.TestCase):
    def test_shichen_direct(self):
        chart = compute_shichisei_chart(golden_input(
            hour_branch=0,
            config=MeijutsuConfig(shichisei_time_basis="shichen_direct"),
        ))
        self.assertEqual(chart.hour_branch, 0)
        self.assertEqual(chart.hour_branch_source, "direct")
        self.assertEqual(chart.life_palace, "寅")

    def test_shichen_direct_requires_branch(self):
        with self.assertRaises(ValueError):
            compute_shichisei_chart(golden_input(
                config=MeijutsuConfig(shichisei_time_basis="shichen_direct"),
            ))

    def test_local_mean_time_requires_longitude(self):
        with self.assertRaises(ValueError):
            compute_shichisei_chart(golden_input(
                config=MeijutsuConfig(shichisei_time_basis="local_mean_time"),
            ))

    def test_local_mean_time_matches_lmt_offset(self):
        # 経度 116.4 度の地方平均太陽時は UTC+7.76 時間と一致する
        chart = compute_shichisei_chart(golden_input(
            longitude_deg=116.4,
            config=MeijutsuConfig(shichisei_time_basis="local_mean_time"),
        ))
        base = compute_shichisei_chart(golden_input())
        self.assertAlmostEqual(chart.jd_ut, base.jd_ut, places=9)
        self.assertEqual(chart.life_palace, "寅")


class TestUnknownTime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chart = compute_shichisei_chart(ShichiseiChartInput(
            year=1833, month=2, day=20,
            tz_offset_hours=BEIJING_LMT_OFFSET,
        ))
        cls.ranges = {r.name: r for r in cls.chart.body_ranges}

    def test_bodies_are_ranges(self):
        self.assertEqual(self.chart.bodies, ())
        self.assertEqual(len(self.chart.body_ranges), 11)
        self.assertFalse(self.chart.time_known)

    def test_moon_range_about_13_degrees(self):
        span = self.ranges["月"].span_deg
        self.assertGreater(span, 11.5)
        self.assertLess(span, 15.0)

    def test_life_palace_indeterminate(self):
        self.assertIsNone(self.chart.life_palace)
        self.assertEqual(self.chart.life_palace_status, "判定不能")
        self.assertIsNone(self.chart.life_degree_in_palace_deg)

    def test_known_branch_narrows_window(self):
        chart = compute_shichisei_chart(ShichiseiChartInput(
            year=1833, month=2, day=20, hour_branch=0,
            tz_offset_hours=BEIJING_LMT_OFFSET,
        ))
        # 子時の 2 時間では太陽宮は亥のまま → 命宮は寅で確定する
        self.assertEqual(chart.life_palace, "寅")
        self.assertEqual(chart.life_palace_status, "確定")
        start, end = chart.window_jd_ut
        self.assertAlmostEqual(end - start, 2.0 / 24.0, places=9)


class TestPalaceAndCatalog(unittest.TestCase):
    def test_palace_mapping(self):
        self.assertEqual(palace_of_longitude(0.0)[0], "戌")
        self.assertEqual(palace_of_longitude(30.0)[0], "酉")
        branch, _idx, deg = palace_of_longitude(330.842)
        self.assertEqual(branch, "亥")
        self.assertAlmostEqual(deg, 0.842, places=3)
        self.assertEqual(palace_of_longitude(359.99)[0], "亥")

    def test_catalog_integrity(self):
        catalog = MANSION_CATALOGS["yixiang_kaocheng_1744"]
        self.assertEqual(len(catalog), 28)
        from datetime import datetime, timezone

        from meijutsu_engine.western.ephemeris import SwissEphemerisAdapter

        adapter = SwissEphemerisAdapter(None)
        jd = adapter.julian_day_ut(
            datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)
        )
        longitudes = determinant_star_longitudes(adapter, jd, catalog)
        self.assertEqual(len(longitudes), 28)
        starts = [longitudes[s.mansion] for s in catalog]
        total = 0.0
        for i, start in enumerate(starts):
            width = (starts[(i + 1) % 28] - start) % 360.0
            self.assertGreater(width, 0.0)
            self.assertLess(width, 40.0)
            total += width
        self.assertAlmostEqual(total, 360.0, places=6)


class TestReport(unittest.TestCase):
    def test_report_shape(self):
        chart = compute_shichisei_chart(golden_input())
        report = build_shichisei_report(chart)
        self.assertEqual(report["system"], "shichisei_shiyo")
        self.assertEqual(len(report["bodies"]), 11)
        self.assertEqual(report["life_palace"]["palace"], "寅")
        self.assertEqual(report["body_palace"]["palace"], "亥")
        self.assertIsNotNone(report["ziqi"])
        self.assertEqual(report["calculation"]["node_method"], "true")
        self.assertEqual(report["calculation"]["rahu_node"], "descending")


if __name__ == "__main__":
    unittest.main()
