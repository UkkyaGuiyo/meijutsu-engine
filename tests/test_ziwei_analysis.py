"""紫微斗数 (Phase 9) の事実抽出・格局判定・飛化。

ゴールデンケースは実盤 (sxtwl で農暦変換した命盤) を使い、期待値は
配置表と手計算で照合したものだけを固定する。各ケースの検証根拠は
テスト内のコメントに記す。農暦変換を伴うため sxtwl が無い環境では skip。
"""
import unittest
from datetime import date, time

from meijutsu_engine import MeijutsuConfig, build_ziwei_chart
from meijutsu_engine.ziwei import lunar as ziwei_lunar
from meijutsu_engine.ziwei.analysis import (
    build_feihua,
    check_jun_chen_qing_hui,
    check_sha_po_lang,
    check_zi_fu_tong_gong,
    detect_patterns,
    pattern_exclusions,
    san_fang_si_zheng,
    san_fang_si_zheng_by_palace,
)

requires_sxtwl = unittest.skipUnless(
    ziwei_lunar.sxtwl_available(), "sxtwl が無い環境では農暦変換を伴うケースを skip"
)


@requires_sxtwl
class TestSanFangSiZheng(unittest.TestCase):
    """三方四正の抽出: 1988-01-01 00:00 = 農暦1987年11月12日・子時。

    手計算: 命宮 = (2 + (11-1) - 0) mod 12 = 子。生年は丁卯、
    生年四化 (丁) = 禄太陰・権天同・科天機・忌巨門。
    命宮 (子) の主星は天同・太陰、官禄宮 (辰) は天機・天梁。
    """

    def setUp(self):
        self.chart = build_ziwei_chart(date(1988, 1, 1), time(0, 0))
        self.assertEqual(self.chart.ming_gong_branch, 0)  # 命宮 = 子

    def test_target_branches_and_relations(self):
        s = san_fang_si_zheng(self.chart, 0)
        # 命宮が子なら対象は 子 (本宮)・辰 (三合)・午 (対宮)・申 (三合)
        self.assertEqual([p.branch for p in s.palaces], ["子", "辰", "午", "申"])
        self.assertEqual(
            [p.relation for p in s.palaces],
            ["self", "triad", "opposite", "triad"],
        )
        self.assertEqual(
            [p.palace_name for p in s.palaces],
            ["命宮", "官禄宮", "遷移宮", "財帛宮"],
        )
        self.assertEqual(s.target_palace_name, "命宮")

    def test_extracted_contents(self):
        s = san_fang_si_zheng(self.chart, 0)
        self_palace, triad1, opposite, _triad2 = s.palaces
        self.assertEqual(self_palace.main_stars, ["天同", "太陰"])
        self.assertEqual(self_palace.aux_stars, ["右弼"])
        self.assertEqual(self_palace.sihua, {"太陰": "化禄", "天同": "化権"})
        self.assertEqual(triad1.main_stars, ["天機", "天梁"])
        self.assertEqual(triad1.aux_stars, ["文曲"])
        self.assertEqual(triad1.sihua, {"天機": "化科"})
        self.assertEqual(opposite.aux_stars, ["禄存"])
        # 集約: 4宮全体の四化 (巨門=化忌 は福徳宮 (寅) に在り三方四正には入らない)
        self.assertEqual(s.sihua, {"太陰": "化禄", "天同": "化権", "天機": "化科"})
        self.assertTrue(s.has_main_star("天機"))
        self.assertFalse(s.has_main_star("巨門"))
        self.assertTrue(s.has_aux_star("禄存"))

    def test_extraction_matches_chart_palaces(self):
        # 抽出結果が命盤の各宮の配置と一致すること (抽出漏れ・重複の検証)
        s = san_fang_si_zheng(self.chart, self.chart.ming_gong_branch)
        for rp in s.palaces:
            palace = self.chart.palace_at(rp.branch_index)
            self.assertEqual(rp.main_stars, palace.main_stars)
            self.assertEqual(rp.aux_stars, palace.aux_stars)
            self.assertEqual(rp.sihua, palace.star_sihua)

    def test_by_palace_name(self):
        by_branch = san_fang_si_zheng(self.chart, 0)
        by_name = san_fang_si_zheng_by_palace(self.chart, "命宮")
        self.assertEqual(by_name.branch_indices, by_branch.branch_indices)
        self.assertEqual(by_name.as_dict(), by_branch.as_dict())

    def test_invalid_arguments(self):
        with self.assertRaises(ValueError):
            san_fang_si_zheng(self.chart, 12)
        with self.assertRaises(ValueError):
            san_fang_si_zheng_by_palace(self.chart, "無い宮")


@requires_sxtwl
class TestZiFuTongGong(unittest.TestCase):
    """紫府同宮格: 厳格条件 (命宮が寅/申 かつ 紫微・天府が命宮に同宮)。"""

    def test_established(self):
        # 1988-01-02 20:00 (農暦1987年11月13日・戌時): 命宮 = 壬寅、主星は紫微・天府
        chart = build_ziwei_chart(date(1988, 1, 2), time(20, 0))
        self.assertEqual(chart.palace_at(chart.ming_gong_branch).pillar_name, "壬寅")
        r = check_zi_fu_tong_gong(chart)
        self.assertTrue(r.is_established)
        self.assertIsNone(r.broken)  # 破格条件は仕様化されていないため未判定
        self.assertEqual(r.participating_stars, ["紫微", "天府"])

    def test_only_one_star_in_ming(self):
        # 1988-01-02 14:00: 命宮 = 乙巳、主星は天府のみ (紫微は遷移宮 (亥))
        chart = build_ziwei_chart(date(1988, 1, 2), time(14, 0))
        ming = chart.palace_at(chart.ming_gong_branch)
        self.assertEqual(ming.main_stars, ["天府"])
        r = check_zi_fu_tong_gong(chart)
        self.assertFalse(r.is_established)
        self.assertEqual(r.participating_stars, ["天府"])

    def test_both_stars_together_but_not_in_ming(self):
        # 1988-01-02 00:00: 紫微・天府は申 (財帛宮) で同宮するが命宮は子
        chart = build_ziwei_chart(date(1988, 1, 2), time(0, 0))
        self.assertEqual(chart.star_branch("紫微"), chart.star_branch("天府"))
        self.assertEqual(chart.palace_at(chart.star_branch("紫微")).branch, "申")
        r = check_zi_fu_tong_gong(chart)
        self.assertFalse(r.is_established)
        self.assertEqual(r.participating_stars, [])


@requires_sxtwl
class TestShaPoLang(unittest.TestCase):
    """殺破狼格: 命宮の三方四正に七殺・破軍・貪狼が揃うこと。

    三星は常に三合関係で配置されるため、命宮が三星のいずれかの宮か
    その三合宮であれば三星は命宮の三方四正に揃う。
    """

    def test_established_without_sha(self):
        # 1988-01-01 04:00: 命宮 = 戌。破軍 (命宮)・貪狼 (官禄宮=寅)・
        # 七殺 (財帛宮=午) が三方四正に揃い、六煞星と化忌星 (巨門) は入らない
        chart = build_ziwei_chart(date(1988, 1, 1), time(4, 0))
        r = check_sha_po_lang(chart)
        self.assertTrue(r.is_established)
        self.assertFalse(r.broken)
        self.assertEqual(r.participating_stars, ["七殺", "破軍", "貪狼"])

    def test_established_with_sha_records_broken_separately(self):
        # 1988-01-01 06:00: 命宮 = 酉。七殺 (命宮)・破軍 (官禄宮=丑)・
        # 貪狼 (財帛宮=巳) が揃うが、三方四正に陀羅 (巳)・鈴星 (丑) が在る。
        # 破格は別記録とし、成立は取り消さない
        chart = build_ziwei_chart(date(1988, 1, 1), time(6, 0))
        r = check_sha_po_lang(chart)
        self.assertTrue(r.is_established)
        self.assertTrue(r.broken)

    def test_sha_in_condition_blocks_establishment(self):
        # 同じ命盤で、煞を成立条件に含めると不成立になる
        chart = build_ziwei_chart(date(1988, 1, 1), time(6, 0))
        r = check_sha_po_lang(chart, sha_in_condition=True)
        self.assertFalse(r.is_established)
        self.assertIsNone(r.broken)

    def test_scope_change_ming_vs_ming_and_shen(self):
        # 1988-01-01 14:00: 命宮 = 巳 (三方四正には破軍のみ) では不成立。
        # 身宮 = 未 の三方四正には七殺 (未)・破軍 (亥)・貪狼 (卯) が揃う
        chart = build_ziwei_chart(date(1988, 1, 1), time(14, 0))
        self.assertFalse(check_sha_po_lang(chart).is_established)
        self.assertTrue(check_sha_po_lang(chart, scope="ming_and_shen").is_established)
        # 設定経由でも同じ結果になる
        cfg_chart = build_ziwei_chart(
            date(1988, 1, 1), time(14, 0),
            MeijutsuConfig(ziwei_sha_po_lang_scope="ming_and_shen"),
        )
        self.assertTrue(check_sha_po_lang(cfg_chart).is_established)

    def test_invalid_scope_and_config(self):
        chart = build_ziwei_chart(date(1988, 1, 1), time(4, 0))
        with self.assertRaises(ValueError):
            check_sha_po_lang(chart, scope="all")
        with self.assertRaises(ValueError):
            MeijutsuConfig(ziwei_sha_po_lang_scope="all")


@requires_sxtwl
class TestJunChenQingHui(unittest.TestCase):
    """君臣慶會格: 形式A・B・D を別 variant として判定する。

    形式C は E.L.I.S. フォローアップ裁定により採用撤回・判定対象外で、
    判定結果には現れない (不成立としてすら返らない)。
    """

    def _variant(self, chart, variant):
        results = check_jun_chen_qing_hui(chart)
        self.assertEqual([r.variant for r in results], ["A", "B", "D"])
        self.assertTrue(all(r.broken is None for r in results))
        return {r.variant: r for r in results}[variant]

    def test_variant_a_flanked_by_zuo_you(self):
        # 1988-01-17 22:00: 命宮 = 癸丑、主星は紫微・破軍。
        # 左輔は寅 (父母宮)、右弼は子 (兄弟宮) で、命宮 (丑) の前後隣宮に分かれる
        chart = build_ziwei_chart(date(1988, 1, 17), time(22, 0))
        ming = chart.palace_at(chart.ming_gong_branch)
        self.assertEqual(ming.branch, "丑")
        self.assertEqual(ming.main_stars, ["紫微", "破軍"])
        r = self._variant(chart, "A")
        self.assertTrue(r.is_established)
        self.assertEqual(r.provenance, "modern")  # 現代資料由来の形式
        self.assertEqual(r.participating_stars, ["紫微", "破軍", "左輔", "右弼"])
        # 他形式はこの命盤では成立しない
        self.assertFalse(self._variant(chart, "B").is_established)
        self.assertFalse(self._variant(chart, "D").is_established)

    def test_variant_b_chang_qu_split(self):
        # 1988-04-18 00:00: 命宮 = 丙辰、主星は紫微・天相。
        # 文曲は命宮 (辰)、文昌は遷移宮 (戌) に分かれて入る
        chart = build_ziwei_chart(date(1988, 4, 18), time(0, 0))
        ming = chart.palace_at(chart.ming_gong_branch)
        self.assertEqual(ming.branch, "辰")
        self.assertEqual(ming.main_stars, ["紫微", "天相"])
        self.assertEqual(chart.palace_at(chart.star_branch("文曲")).name, "命宮")
        self.assertEqual(chart.palace_at(chart.star_branch("文昌")).name, "遷移宮")
        r = self._variant(chart, "B")
        self.assertTrue(r.is_established)
        self.assertEqual(r.provenance, "modern")  # 現代資料由来の形式
        self.assertEqual(r.participating_stars, ["紫微", "天相", "文昌", "文曲"])

    def test_variant_d_same_palace(self):
        # 1988-05-23 20:00: 命宮 = 己未、紫微 (主星) と左輔・右弼 (輔星) が同宮
        chart = build_ziwei_chart(date(1988, 5, 23), time(20, 0))
        ming = chart.palace_at(chart.ming_gong_branch)
        self.assertIn("紫微", ming.main_stars)
        self.assertIn("左輔", ming.aux_stars)
        self.assertIn("右弼", ming.aux_stars)
        r = self._variant(chart, "D")
        self.assertTrue(r.is_established)
        # D は古典準拠の正規形式 (『紫微斗数全書』巻一「定貴局」)
        self.assertEqual(r.provenance, "classical")
        self.assertTrue(any("古典準拠" in n for n in r.notes))
        self.assertEqual(r.participating_stars, ["紫微", "左輔", "右弼"])

    def test_variant_c_is_excluded_from_judgment(self):
        # 形式C は E.L.I.S. フォローアップ裁定により採用撤回・判定対象外:
        # 判定結果には現れず (不成立としてすら返らない)、対象外の記録
        # として pattern_exclusions() に保持されることを検証する。
        # 1988-01-02 14:00: 命宮 = 乙巳、主星は天府 (当初案の対象盤)
        chart = build_ziwei_chart(date(1988, 1, 2), time(14, 0))
        ming = chart.palace_at(chart.ming_gong_branch)
        self.assertEqual(ming.main_stars, ["天府"])
        results = check_jun_chen_qing_hui(chart)
        self.assertEqual([r.variant for r in results], ["A", "B", "D"])
        self.assertNotIn("C", [r.variant for r in detect_patterns(chart)])
        # 参考: 当初定義 (周囲 = 三方四正) では幾何的にも成立し得なかった
        # ことの根拠は引き続き確認できる (太陰は隣宮 +1、天梁は +5 に在り、
        # 三方四正のオフセット {0, +4, +6, +8} に含まれない)
        taiyin_offset = (chart.star_branch("太陰") - chart.ming_gong_branch) % 12
        tianliang_offset = (chart.star_branch("天梁") - chart.ming_gong_branch) % 12
        self.assertEqual(taiyin_offset, 1)
        self.assertEqual(tianliang_offset, 5)
        # 対象外の記録
        exclusions = pattern_exclusions()
        self.assertEqual(len(exclusions), 1)
        ex = exclusions[0]
        self.assertEqual(ex.pattern_id, "jun_chen_qing_hui")
        self.assertEqual(ex.name, "君臣慶會格")
        self.assertEqual(ex.variant, "C")
        d = ex.as_dict()
        self.assertEqual(d["status"], "excluded")
        self.assertIn("判定を行わない", d["reason"])


@requires_sxtwl
class TestDetectPatterns(unittest.TestCase):
    def test_returns_all_five_results(self):
        # 君臣慶會格の形式C は判定対象外のため含まれない (全5件)
        chart = build_ziwei_chart(date(1988, 5, 23), time(20, 0))
        results = detect_patterns(chart)
        self.assertEqual(
            [(r.pattern_id, r.variant) for r in results],
            [
                ("zi_fu_tong_gong", None),
                ("sha_po_lang", None),
                ("jun_chen_qing_hui", "A"),
                ("jun_chen_qing_hui", "B"),
                ("jun_chen_qing_hui", "D"),
            ],
        )
        by_key = {(r.pattern_id, r.variant): r for r in results}
        self.assertTrue(by_key[("jun_chen_qing_hui", "D")].is_established)
        self.assertFalse(by_key[("zi_fu_tong_gong", None)].is_established)
        for r in results:
            d = r.as_dict()
            self.assertEqual(d["pattern_id"], r.pattern_id)
            self.assertEqual(d["is_established"], r.is_established)


@requires_sxtwl
class TestFeiHua(unittest.TestCase):
    """宮干飛化: 既知命盤 1990-03-24 10:30 (庚午年、命宮 = 丙戌・土五局)。

    手照合: 命宮の宮干は丙。丙の四化 (基本表) = 禄天同・権天機・科文昌・忌廉貞。
    この命盤では 天同は遷移宮 (辰)、天機は夫妻宮 (申)、文昌は疾厄宮 (巳)、
    廉貞は田宅宮 (丑) に在る。辰は戌の対宮である。
    """

    def setUp(self):
        self.chart = build_ziwei_chart(date(1990, 3, 24), time(10, 30))
        self.records = build_feihua(self.chart)

    def _record(self, source, kind):
        for r in self.records:
            if r.source_palace_name == source and r.kind == kind:
                return r
        raise AssertionError(f"record not found: {source} {kind}")

    def test_record_count_and_coverage(self):
        self.assertEqual(len(self.records), 48)  # 12宮 × 4化
        keys = {(r.source_palace_name, r.kind) for r in self.records}
        self.assertEqual(len(keys), 48)
        self.assertEqual(
            {r.source_palace_name for r in self.records},
            {p.name for p in self.chart.palaces},
        )

    def test_ming_palace_records(self):
        ming = self.chart.palace_at(self.chart.ming_gong_branch)
        self.assertEqual(ming.pillar_name, "丙戌")
        lu = self._record("命宮", "化禄")
        self.assertEqual((lu.source_stem, lu.star, lu.target_palace_name), ("丙", "天同", "遷移宮"))
        self.assertTrue(lu.is_opposite_palace)  # 辰は戌の対宮
        self.assertFalse(lu.is_same_palace)
        quan = self._record("命宮", "化権")
        self.assertEqual((quan.star, quan.target_palace_name), ("天機", "夫妻宮"))
        ke = self._record("命宮", "化科")
        self.assertEqual((ke.star, ke.target_palace_name), ("文昌", "疾厄宮"))
        ji = self._record("命宮", "化忌")
        self.assertEqual((ji.star, ji.target_palace_name), ("廉貞", "田宅宮"))

    def test_same_palace_flag(self):
        # 兄弟宮の宮干は乙。乙の化科は紫微で、紫微は兄弟宮 (酉) 自身に在る
        r = self._record("兄弟宮", "化科")
        self.assertEqual((r.source_stem, r.star, r.target_palace_name), ("乙", "紫微", "兄弟宮"))
        self.assertTrue(r.is_same_palace)
        self.assertFalse(r.is_opposite_palace)

    def test_opposite_palace_flag(self):
        # 官禄宮の宮干は戊。戊の化権は太陰で、太陰は夫妻宮 (申) に在る。
        # 申は官禄宮 (寅) の対宮
        r = self._record("官禄宮", "化権")
        self.assertEqual((r.source_stem, r.star, r.target_palace_name), ("戊", "太陰", "夫妻宮"))
        self.assertTrue(r.is_opposite_palace)
        self.assertFalse(r.is_same_palace)

    def test_targets_match_chart_placements(self):
        # 全レコードの到達先が、命盤上の星の配置と一致すること
        for r in self.records:
            self.assertEqual(r.target_branch_index, self.chart.star_branch(r.star))
            self.assertEqual(
                r.target_palace_name,
                self.chart.palace_at(r.target_branch_index).name,
            )
            self.assertEqual(
                r.is_same_palace, r.target_branch_index == r.source_branch_index
            )
            self.assertEqual(
                r.is_opposite_palace,
                r.target_branch_index == (r.source_branch_index + 6) % 12,
            )

    def test_separate_layer_from_natal_sihua(self):
        # 飛化は宮干基準であり、生年四化 (年干庚基準) とは別レイヤー。
        # 命宮 (丙) の化禄は天同だが、生年四化の化禄は太陽であり混同しない
        self.assertEqual(self.chart.sihua["化禄"], "太陽")
        self.assertEqual(self._record("命宮", "化禄").star, "天同")
        # build_feihua は命盤を変更しない
        before = self.chart.as_dict()
        build_feihua(self.chart)
        self.assertEqual(self.chart.as_dict(), before)


if __name__ == "__main__":
    unittest.main()
