"""L1 暦計算 + 命式の組み立て (Phase 1 / Phase 2)。

入力欠落の原則 (仕様 §6): 欠落を推測で補完しない。
- 出生時刻が None の場合、時柱は生成されず三柱として返す。
- 推定時刻は hypothesis として別フィールドに保持し、計算には使わない。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from . import solar_terms
from .config import MeijutsuConfig
from .constants import (
    BRANCHES,
    STEMS,
    kongwang,
    nayin,
    pillar_name,
    twelve_stage,
)
from .derived import element_count_a, ten_god, zanggan


def jdn(year: int, month: int, day: int) -> int:
    """グレゴリオ暦の日付 -> ユリウス日数 (整数)。"""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def day_cycle_index(d: date) -> int:
    """日柱の60干支インデックス。I_day = (JDN + 49) mod 60 (仕様 §2.1)。"""
    return (jdn(d.year, d.month, d.day) + 49) % 60


def year_cycle_index(dt: datetime, backend: str = "auto") -> int:
    """年柱インデックス。立春を年界とし I_year = (Y_effective - 4) mod 60。

    節入り判定は絶対時刻で行うため、真太陽時補正前の dt を渡すこと。
    """
    lichun = solar_terms.lichun_instant(dt.year, backend)
    y_eff = dt.year if dt >= lichun else dt.year - 1
    return (y_eff - 4) % 60


# 五虎遁: 年干index -> 寅月の月干index
_MONTH_STEM_START = {0: 2, 5: 2, 1: 4, 6: 4, 2: 6, 7: 6, 3: 8, 8: 8, 4: 0, 9: 0}
# 五鼠遁: 日干index -> 子時の時干index
_HOUR_STEM_START = {0: 0, 5: 0, 1: 2, 6: 2, 2: 4, 7: 4, 3: 6, 8: 6, 4: 8, 9: 8}


def month_cycle_index(dt: datetime, year_stem_idx: int, backend: str = "auto") -> int:
    """月柱インデックス。節で月を切り、五虎遁で月干を決める。

    節入り判定は絶対時刻で行うため、真太陽時補正前の dt を渡すこと。
    """
    _, branch_idx = solar_terms.current_jie(dt, backend)
    # 寅月を起点 (月支index 2) に何ヶ月進んだか
    months_from_yin = (branch_idx - 2) % 12
    stem_idx = (_MONTH_STEM_START[year_stem_idx] + months_from_yin) % 10
    # 干支インデックス: stem %10 と branch %12 が一致する 0..59
    for i in range(60):
        if i % 10 == stem_idx and i % 12 == branch_idx:
            return i
    raise RuntimeError("unreachable")


def _equation_of_time_minutes(dt: datetime) -> float:
    """均時差 (分) の近似式。視太陽時 = 平均太陽時 + 均時差。"""
    n = dt.timetuple().tm_yday
    b = 2 * math.pi * (n - 81) / 364.0
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def apply_true_solar_time(dt: datetime, config: MeijutsuConfig) -> datetime:
    """真太陽時補正を適用した日時を返す (方式 none の場合はそのまま)。

    補正は時柱・日界の判定用。節入り判定 (年柱・月柱) には使わない (仕様 §2.6)。
    """
    if config.true_solar_time == "none":
        return dt
    offset = 4.0 * (config.longitude - config.standard_meridian)  # 経度1度 = 4分
    if config.true_solar_time == "apparent":
        offset += _equation_of_time_minutes(dt)
    return dt + timedelta(minutes=offset)


@dataclass
class Pillar:
    name: str            # 例 "戊午"
    stem: str
    branch: str
    cycle_index: int
    ten_god: str | None  # 日柱は "日主"
    zanggan: list[tuple[str, str, str]] = field(default_factory=list)  # (干, 区分, 十神)
    twelve_stage: str = ""
    nayin: str = ""

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "stem": self.stem,
            "branch": self.branch,
            "cycle_index": self.cycle_index,
            "ten_god": self.ten_god,
            "zanggan": [
                {"stem": s, "kind": k, "ten_god": g} for s, k, g in self.zanggan
            ],
            "twelve_stage": self.twelve_stage,
            "nayin": self.nayin,
        }


@dataclass
class Chart:
    year_pillar: Pillar
    month_pillar: Pillar
    day_pillar: Pillar
    hour_pillar: Pillar | None  # 時刻不明時は None (三柱)
    kongwang: tuple[str, str]   # 日柱の旬による空亡
    element_counts: dict[str, int]
    config: MeijutsuConfig
    birth_time_hypothesis: str | None = None  # 推定時刻。計算には使わない別フィールド
    notes: list[str] = field(default_factory=list)

    @property
    def is_three_pillar(self) -> bool:
        return self.hour_pillar is None

    def as_dict(self) -> dict:
        return {
            "year": self.year_pillar.as_dict(),
            "month": self.month_pillar.as_dict(),
            "day": self.day_pillar.as_dict(),
            "hour": self.hour_pillar.as_dict() if self.hour_pillar else None,
            "kongwang": list(self.kongwang),
            "element_counts": self.element_counts,
            "zi_hour_mode": self.config.zi_hour_mode,
            "true_solar_time": self.config.true_solar_time,
            "solar_term_backend": solar_terms.active_backend(self.config.solar_term_backend),
            "birth_time_hypothesis": self.birth_time_hypothesis,
            "notes": self.notes,
        }


def _make_pillar(cycle_index: int, day_stem: str | None, profile: str) -> Pillar:
    name = pillar_name(cycle_index)
    stem, branch = name[0], name[1]
    zg = [
        (s, kind, ten_god(day_stem, s) if day_stem else None)
        for s, kind in zanggan(branch, profile)
    ]
    return Pillar(
        name=name,
        stem=stem,
        branch=branch,
        cycle_index=cycle_index % 60,
        ten_god=None,
        zanggan=zg,
        twelve_stage="",
        nayin=nayin(cycle_index),
    )


def build_chart(
    birth_date: date,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
    birth_time_hypothesis: str | None = None,
) -> Chart:
    """命式を構築する。

    birth_time が None の場合は時刻不明として三柱を返す (補完しない)。
    birth_time_hypothesis は推定時刻のメモであり、計算には一切使わない。
    """
    config = config or MeijutsuConfig()
    notes: list[str] = []

    # 使用した節気バックエンドを結果に明示する (フォールバックを隠さない)
    backend_used = solar_terms.active_backend(config.solar_term_backend)
    if backend_used == "sxtwl":
        notes.append("節気計算バックエンド: sxtwl (高精度)")
    else:
        notes.append(
            "節気計算バックエンド: approx (低精度近似。節入り時刻に±30分程度の"
            "誤差があり得るため、節入り前後の出生では年柱・月柱が誤る可能性がある)"
        )

    if birth_time is None:
        notes.append("出生時刻不明: 三柱として計算 (時柱なし)。時刻は補完していない。")
        raw_dt = datetime.combine(birth_date, time(12, 0))  # 年月判定用の正午 (節判定は日中代表値)
        # 年柱・月柱は日付のみで決める。節入り当日の場合は時刻不明のため境界が曖昧になる点に注意。
        year_idx = year_cycle_index(raw_dt, config.solar_term_backend)
        month_idx = month_cycle_index(raw_dt, year_idx % 10, config.solar_term_backend)
        day_idx = day_cycle_index(birth_date)
        hour_idx = None
    else:
        raw_dt = datetime.combine(birth_date, birth_time)
        # 年柱・月柱: 節入り判定は絶対時刻 (補正前) で行う
        year_idx = year_cycle_index(raw_dt, config.solar_term_backend)
        month_idx = month_cycle_index(raw_dt, year_idx % 10, config.solar_term_backend)
        # 日柱・時柱: 真太陽時補正後の時刻で判定する
        eff_dt = apply_true_solar_time(raw_dt, config)
        eff_date = eff_dt.date()
        hour = eff_dt.hour
        day_idx = day_cycle_index(eff_date)
        stem_base_date = eff_date
        if hour >= 23:
            if config.zi_hour_mode == "A":
                # 23時で日柱を翌日に切り替え、時干も翌日日干から取る
                next_date = eff_date + timedelta(days=1)
                day_idx = day_cycle_index(next_date)
                stem_base_date = next_date
            elif config.zi_hour_mode == "B1":
                # 日柱は当日のまま、時干は翌日日干から取る (夜子時)
                stem_base_date = eff_date + timedelta(days=1)
            elif config.zi_hour_mode == "B2":
                # 日柱・時干とも当日のまま
                stem_base_date = eff_date
        branch_idx = ((hour + 1) // 2) % 12
        base_day_idx = day_cycle_index(stem_base_date)
        hour_stem_idx = (_HOUR_STEM_START[base_day_idx % 10] + branch_idx) % 10
        hour_idx = next(
            i for i in range(60) if i % 10 == hour_stem_idx and i % 12 == branch_idx
        )

    day_stem = STEMS[day_idx % 10]
    year_p = _make_pillar(year_idx, day_stem, config.zanggan_profile)
    month_p = _make_pillar(month_idx, day_stem, config.zanggan_profile)
    day_p = _make_pillar(day_idx, day_stem, config.zanggan_profile)
    hour_p = _make_pillar(hour_idx, day_stem, config.zanggan_profile) if hour_idx is not None else None

    for p, is_day in ((year_p, False), (month_p, False), (day_p, True), (hour_p, False)):
        if p is None:
            continue
        p.ten_god = "日主" if is_day else ten_god(day_stem, p.stem)
        p.twelve_stage = twelve_stage(day_stem, p.branch)

    pillars_for_count = [(year_p.stem, year_p.branch), (month_p.stem, month_p.branch), (day_p.stem, day_p.branch)]
    if hour_p is not None:
        pillars_for_count.append((hour_p.stem, hour_p.branch))

    return Chart(
        year_pillar=year_p,
        month_pillar=month_p,
        day_pillar=day_p,
        hour_pillar=hour_p,
        kongwang=kongwang(day_idx),
        element_counts=element_count_a(pillars_for_count),
        config=config,
        birth_time_hypothesis=birth_time_hypothesis,
        notes=notes,
    )


def enumerate_time_candidates(birth_date: date, config: MeijutsuConfig | None = None) -> list[Chart]:
    """出生時刻が不明/区間指定の場合に、12時辰それぞれの候補命式を列挙する。

    単一の命式に決め打ちせず、候補を複数保持するための API (仕様 §6)。
    各候補は時辰の中央時刻 (子の中央=0時、丑の中央=2時, ...) で計算する。
    """
    charts = []
    for branch_i in range(12):
        center_hour = (branch_i * 2) % 24  # 子(0)=0時, 丑(1)=2時, ...
        charts.append(build_chart(birth_date, time(center_hour, 0), config))
    return charts
