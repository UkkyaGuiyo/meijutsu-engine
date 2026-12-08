"""算命学の時間軸 (Phase 12): 大運・後天運 (年運/月運/日運)・運天中殺。

仕様: notes/elis_research_03_sanmeigaku.md (E.L.I.S. 調査 #03 §5)。

設計原則:
- 大運の順逆は四柱推命と同じ規則 (陽年干×男・陰年干×女 = 順行、
  それ以外は逆行) で、既存実装 cycles.luck_direction を再利用する。
- 起運年齢は日付方式で数える: 順行は出生日から次の節入り日までの日数、
  逆行は直前の節入り日から出生日までの日数を 3 で割り、丸め方式
  (設定 sanmei_luck_rounding) で整数化する ― "round_half_up" (高尾学館
  方式・初期値: 四捨五入) / "ceil" (朱学院方式: 切り上げ)。
  丸め後の補正 (結果が 0 歳なら 1 歳運、11 歳なら 10 歳運) は両方式とも
  適用する (E.L.I.S. §5-1)。
- 大運の干支は月柱を基準に 60 干支を順逆へ 1 つずつ進め、一旬 10 年。
- 性別が不明な場合は順逆が決まらないため、大運は判定不能として明示する
  (推測で埋めない)。
- 後天運 (年運・月運・日運) はその年・月・日の干支そのもので、全員共通
  に巡る (四柱推命側の L1 規則で算出する)。時運は標準三柱方式には
  存在しないため作らない。
- 運天中殺の判定は「運の地支が、宿命の日干支から求めた天中殺 2 支に
  一致するか」だけで行う。伝統的に言われる期間 (大運 20 年間・年運
  2 年間・月運 2 か月・日運 2 日間) は伝統的扱いの目安として注記に
  保持するに留め、判定には使わない。
- 大運・後天運と宿命との位相は、運の干支と宿命の 3 柱を同じ判定関数
  (phases.detect_phases) へ渡して検出する (E.L.I.S. §5-2)。
  吉凶の評価はしない。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .. import solar_terms
from ..chart import day_cycle_index, month_cycle_index, year_cycle_index
from ..config import MeijutsuConfig
from ..constants import pillar_name
from ..cycles import luck_direction
from ..derived import ten_god
from .chart import FollowerStar, SanmeiChart, follower_star, main_star
from .phases import PhaseRelation, detect_phases

# 運天中殺について伝統的に言われる期間 (目安)。判定には使わない。
TENCHUSATSU_PERIOD_NOTES = {
    "luck": "大運天中殺は伝統的に20年間にわたるとされる (期間は伝統的扱いの目安であり、判定は地支の一致のみで行う)",
    "annual": "年運天中殺は伝統的に2年間とされる (期間は伝統的扱いの目安であり、判定は地支の一致のみで行う)",
    "monthly": "月運天中殺は伝統的に2か月とされる (期間は伝統的扱いの目安であり、判定は地支の一致のみで行う)",
    "daily": "日運天中殺は伝統的に2日間とされる (期間は伝統的扱いの目安であり、判定は地支の一致のみで行う)",
}


# ---------------------------------------------------------------------------
# 運の柱 (位相検出へ渡すための軽量な柱表現)
# ---------------------------------------------------------------------------


@dataclass
class SanmeiFlowPillar:
    """後天運・大運の干支 1 つ。SanmeiPillar と同じ最小インターフェースを持つ。"""

    position: str        # "luck" / "annual" / "monthly" / "daily"
    name: str
    stem: str
    branch: str
    cycle_index: int

    def as_dict(self) -> dict:
        return {
            "position": self.position,
            "name": self.name,
            "stem": self.stem,
            "branch": self.branch,
            "cycle_index": self.cycle_index,
        }


def _flow_pillar(position: str, cycle_index: int) -> SanmeiFlowPillar:
    name = pillar_name(cycle_index)
    return SanmeiFlowPillar(
        position=position,
        name=name,
        stem=name[0],
        branch=name[1],
        cycle_index=cycle_index % 60,
    )


def _phases_against_natal(chart: SanmeiChart, flow: SanmeiFlowPillar) -> list[PhaseRelation]:
    """運の干支と宿命 3 柱の間の位相だけを返す (宿命同士の位相は含めない)。"""
    natal = [chart.year_pillar, chart.month_pillar, chart.day_pillar]
    return [
        r for r in detect_phases([flow, *natal]) if flow.position in r.pillars
    ]


def luck_tenchusatsu_hit(chart: SanmeiChart, branch: str) -> bool:
    """運の地支 branch が宿命の日干支の天中殺 2 支に一致するか。"""
    return branch in chart.tenchusatsu.day_pair


# ---------------------------------------------------------------------------
# 大運
# ---------------------------------------------------------------------------


def luck_start_age(days: int, rounding: str = "round_half_up") -> int:
    """対象節までの日数 days から起運年齢を求める (E.L.I.S. §5-1)。

    - "round_half_up" (高尾学館方式): days / 3 を四捨五入する。
    - "ceil" (朱学院方式): days / 3 を切り上げる。
    丸めの後に補正する: 結果が 0 歳なら 1 歳運、11 歳なら 10 歳運
    (補正は両方式とも適用する)。
    """
    if days < 0:
        raise ValueError(f"days must be >= 0: {days}")
    if rounding == "round_half_up":
        age = (2 * days + 3) // 6  # floor(days/3 + 0.5) の整数演算
    elif rounding == "ceil":
        age = (days + 2) // 3
    else:
        raise ValueError(f"unknown luck rounding: {rounding}")
    if age == 0:
        age = 1
    elif age == 11:
        age = 10
    return age


@dataclass
class SanmeiLuckPillar:
    """算命学の大運 1 運分 (10 年)。"""

    index: int            # 0 = 初旬
    cycle_index: int
    name: str
    stem: str
    branch: str
    start_age: int        # この運が始まる年齢 (起運年齢 + 10*index)
    end_age: int          # start_age + 9
    main_star: str        # 十大主星 (日干 × 大運干)
    ten_god: str          # 変換前の十神
    follower: FollowerStar  # 十二大従星 (日干 × 大運支)
    tenchusatsu: bool     # 大運天中殺 (地支が宿命の日干支の天中殺に一致)
    phases: list[PhaseRelation] = field(default_factory=list)  # 宿命 3 柱との位相

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "name": self.name,
            "stem": self.stem,
            "branch": self.branch,
            "cycle_index": self.cycle_index,
            "start_age": self.start_age,
            "end_age": self.end_age,
            "main_star": self.main_star,
            "ten_god": self.ten_god,
            "follower_star": self.follower.star,
            "follower_energy_points": self.follower.energy_points,
            "follower_twelve_stage": self.follower.twelve_stage,
            "tenchusatsu": self.tenchusatsu,
            "phases": [r.as_dict() for r in self.phases],
        }


@dataclass
class SanmeiDaYun:
    """算命学の大運列。性別不明の場合は determined=False で返す。"""

    determined: bool
    direction: str | None        # "forward" / "backward" / None (判定不能)
    start_age_years: int | None  # 起運年齢
    rounding: str                # 適用した丸め方式
    days_counted: int | None     # 起運計算に使った対象節までの日数 (日付方式)
    pillars: list[SanmeiLuckPillar] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "determined": self.determined,
            "direction": self.direction,
            "start_age_years": self.start_age_years,
            "rounding": self.rounding,
            "days_counted": self.days_counted,
            "pillars": [p.as_dict() for p in self.pillars],
            "notes": self.notes,
        }


def build_sanmei_da_yun(
    chart: SanmeiChart,
    sex: str | None = None,
    config: MeijutsuConfig | None = None,
    count: int = 10,
) -> SanmeiDaYun:
    """算命学の大運列を構築する。

    - 順逆: 年干の陰陽 × 性別 (cycles.luck_direction を再利用)。
      sex が None の場合は順逆が決まらないため、判定不能
      (determined=False、pillars 空) として明示する。
    - 起運年齢: 日付方式。順行は出生日から次の節入り日までの日数、
      逆行は直前の節入り日 (chart.jie_date) から出生日までの日数を
      3 で割り、設定 sanmei_luck_rounding の丸め + 補正を適用する。
    - 干支列: 月柱から順行は +1、逆行は -1 ずつ進め、1 運 10 年。
    - 各運について、日干基準の十大主星・十二大従星、大運天中殺、
      宿命 3 柱との位相を付ける。
    """
    config = config or chart.config
    rounding = config.sanmei_luck_rounding
    notes: list[str] = []

    if sex is None:
        notes.append(
            "性別が不明なため大運の順逆は判定不能 (順逆は年干の陰陽と性別で"
            "決まる。推測で埋めない)"
        )
        return SanmeiDaYun(
            determined=False,
            direction=None,
            start_age_years=None,
            rounding=rounding,
            days_counted=None,
            pillars=[],
            notes=notes,
        )

    direction = luck_direction(chart.year_pillar.stem, sex)

    # 出生日は chart の節入り日 + 経過日数から復元できる (日付方式の命式のため)
    birth_date = chart.jie_date + timedelta(days=chart.days_since_jie)
    backend = config.solar_term_backend
    (prev_instant, _), (next_instant, _) = solar_terms.previous_next_jie(
        datetime.combine(birth_date, time(12, 0)), backend
    )
    if direction == "forward":
        days = (next_instant.date() - birth_date).days
        notes.append(f"起運日数: 出生日から次の節入り日 ({next_instant.date()}) まで {days} 日 (日付方式)")
    else:
        days = (birth_date - prev_instant.date()).days
        notes.append(f"起運日数: 直前の節入り日 ({prev_instant.date()}) から出生日まで {days} 日 (日付方式)")
    start_age = luck_start_age(days, rounding)
    notes.append(
        f"起運年齢: {days} 日 ÷ 3 を {rounding} で丸め補正を適用し {start_age} 歳運"
    )
    notes.append(TENCHUSATSU_PERIOD_NOTES["luck"])

    step = 1 if direction == "forward" else -1
    month_idx = chart.month_pillar.cycle_index
    day_stem = chart.day_pillar.stem

    pillars: list[SanmeiLuckPillar] = []
    for i in range(count):
        cyc = (month_idx + step * (i + 1)) % 60
        flow = _flow_pillar("luck", cyc)
        age_i = start_age + 10 * i
        pillars.append(
            SanmeiLuckPillar(
                index=i,
                cycle_index=cyc,
                name=flow.name,
                stem=flow.stem,
                branch=flow.branch,
                start_age=age_i,
                end_age=age_i + 9,
                main_star=main_star(day_stem, flow.stem),
                ten_god=ten_god(day_stem, flow.stem),
                follower=follower_star(day_stem, flow.branch),
                tenchusatsu=luck_tenchusatsu_hit(chart, flow.branch),
                phases=_phases_against_natal(chart, flow),
            )
        )

    return SanmeiDaYun(
        determined=True,
        direction=direction,
        start_age_years=start_age,
        rounding=rounding,
        days_counted=days,
        pillars=pillars,
        notes=notes,
    )


# ---------------------------------------------------------------------------
# 後天運 (年運・月運・日運) と運天中殺
# ---------------------------------------------------------------------------


@dataclass
class FlowLuck:
    """後天運 1 件 (年運/月運/日運) と、その運天中殺・宿命との位相。"""

    kind: str            # "annual" / "monthly" / "daily"
    pillar: SanmeiFlowPillar
    tenchusatsu: bool
    period_note: str     # 伝統的に言われる期間の目安 (判定には使わない)
    phases: list[PhaseRelation] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "kind": self.kind,
            "pillar": self.pillar.as_dict(),
            "tenchusatsu": self.tenchusatsu,
            "period_note": self.period_note,
            "phases": [r.as_dict() for r in self.phases],
        }


def annual_flow_pillar(year: int, config: MeijutsuConfig | None = None) -> SanmeiFlowPillar:
    """年運: その年 (立春切替) の年干支を返す。"""
    config = config or MeijutsuConfig()
    idx = year_cycle_index(datetime(year, 7, 1, 12, 0), config.solar_term_backend)
    return _flow_pillar("annual", idx)


def monthly_flow_pillar(on: date, config: MeijutsuConfig | None = None) -> SanmeiFlowPillar:
    """月運: 日付 on を含む節月の月干支を返す (12 節切替・五虎遁)。"""
    config = config or MeijutsuConfig()
    dt = datetime.combine(on, time(12, 0))
    year_idx = year_cycle_index(dt, config.solar_term_backend)
    idx = month_cycle_index(dt, year_idx % 10, config.solar_term_backend)
    return _flow_pillar("monthly", idx)


def daily_flow_pillar(on: date) -> SanmeiFlowPillar:
    """日運: 日付 on の日干支を返す (日柱周期そのまま)。"""
    return _flow_pillar("daily", day_cycle_index(on))


def _make_flow_luck(chart: SanmeiChart, kind: str, flow: SanmeiFlowPillar) -> FlowLuck:
    return FlowLuck(
        kind=kind,
        pillar=flow,
        tenchusatsu=luck_tenchusatsu_hit(chart, flow.branch),
        period_note=TENCHUSATSU_PERIOD_NOTES[kind],
        phases=_phases_against_natal(chart, flow),
    )


def build_flow_luck(
    chart: SanmeiChart,
    on: date,
    config: MeijutsuConfig | None = None,
) -> dict[str, FlowLuck]:
    """日付 on の後天運 (年運・月運・日運) をまとめて返す。

    各運について、運天中殺 (地支が宿命の日干支の天中殺 2 支に一致するか) と
    宿命 3 柱との位相を付ける。年運は on を含む命術年 (立春切替) の年干支。
    """
    config = config or chart.config
    annual = _flow_pillar(
        "annual",
        year_cycle_index(datetime.combine(on, time(12, 0)), config.solar_term_backend),
    )
    return {
        "annual": _make_flow_luck(chart, "annual", annual),
        "monthly": _make_flow_luck(chart, "monthly", monthly_flow_pillar(on, config)),
        "daily": _make_flow_luck(chart, "daily", daily_flow_pillar(on)),
    }
