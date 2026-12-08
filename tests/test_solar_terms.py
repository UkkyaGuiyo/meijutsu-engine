"""節気バックエンドのテスト (sxtwl 高精度化 / approx フォールバック)。

実行: PYTHONPATH=src python3 -m unittest discover -s tests -v
sxtwl が無い環境では sxtwl 前提のテストは skip され、フォールバックの
明示 (結果への backend 表示) が代わりに検証される。
"""
import sys
import unittest
from datetime import date, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from meijutsu_engine import MeijutsuConfig, build_chart, solar_terms  # noqa: E402

HAS_SXTWL = solar_terms.sxtwl_available()


class TestBackendResolution(unittest.TestCase):
    def test_active_backend_values(self):
        self.assertIn(solar_terms.active_backend("auto"), ("sxtwl", "approx"))
        self.assertEqual(solar_terms.active_backend("approx"), "approx")
        if HAS_SXTWL:
            self.assertEqual(solar_terms.active_backend("sxtwl"), "sxtwl")
        else:
            # 無い環境では要求しても approx にフォールバックする (例外にしない)
            self.assertEqual(solar_terms.active_backend("sxtwl"), "approx")

    def test_backend_is_reported_in_chart(self):
        """使用バックエンドが結果 (as_dict / notes) に明示される"""
        chart = build_chart(date(2000, 1, 1), time(12, 0))
        expected = "sxtwl" if HAS_SXTWL else "approx"
        self.assertEqual(chart.as_dict()["solar_term_backend"], expected)
        self.assertTrue(any("バックエンド" in n for n in chart.notes))

    def test_approx_lichun_roughly_correct(self):
        """approx でも立春は同日・時刻は数十分以内 (精度限界の範囲内)"""
        approx = solar_terms.lichun_instant(2024, "approx")
        self.assertEqual((approx.year, approx.month, approx.day), (2024, 2, 4))
        self.assertEqual(approx.hour, 17)


def _rounded_minute_of_day(t) -> int:
    """時刻を「分へ四捨五入」した 0:00 からの分数にする。

    国立天文台暦要項の節気時刻は分単位の四捨五入表記のため、
    秒を持つ計算値とは四捨五入で比較する (実測: sxtwl の 2024年立春は
    17:26:53 → 四捨五入で 17:27、暦要項の表記と一致する)。
    """
    return t.hour * 60 + t.minute + (1 if t.second >= 30 else 0)


@unittest.skipUnless(HAS_SXTWL, "sxtwl not installed in this environment")
class TestSxtwlAccuracy(unittest.TestCase):
    def test_lichun_2024_matches_nao(self):
        """2024年立春 = 2月4日 17:27 JST (国立天文台暦要項) と分単位で一致"""
        t = solar_terms.lichun_instant(2024, "sxtwl")
        self.assertEqual((t.year, t.month, t.day), (2024, 2, 4))
        self.assertEqual(_rounded_minute_of_day(t), 17 * 60 + 27)

    def test_lichun_2026_matches_nao(self):
        """2026年立春 = 2月4日 05:02 JST (国立天文台暦要項) と分単位で一致"""
        t = solar_terms.lichun_instant(2026, "sxtwl")
        self.assertEqual((t.year, t.month, t.day), (2026, 2, 4))
        self.assertEqual(_rounded_minute_of_day(t), 5 * 60 + 2)

    def test_sxtwl_more_accurate_than_approx_for_lichun(self):
        """sxtwl は approx より実績値 (17:27) に近い"""
        s = solar_terms.lichun_instant(2024, "sxtwl")
        a = solar_terms.lichun_instant(2024, "approx")
        target_min = 17 * 60 + 27
        self.assertLessEqual(abs(_rounded_minute_of_day(s) - target_min), 0)
        self.assertGreater(abs(_rounded_minute_of_day(a) - target_min),
                           abs(_rounded_minute_of_day(s) - target_min))


if __name__ == "__main__":
    unittest.main()
