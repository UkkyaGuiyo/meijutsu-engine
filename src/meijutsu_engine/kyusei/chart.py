"""九星気学の盤と本命星の組み立て (Phase 22)。

計算対象:
- 本命星 (年家九星): 年界は立春の瞬間。節年 y の本命星は
  N = 1 + ((10 - (y mod 9)) mod 9) (年ごとに 1 つ逆行・9 年周期)。
- 月命星 (月家九星): 月界は 12 節の節入り瞬間。寅月の中宮星は本命星の
  3 グループで決まり、月が進むごとに 1 つずつ逆行する。
- 日命星 (日家九星): kyusei.calendar の日盤解決 (陽遁・陰遁・置閏)。
- 時命星 (時家九星): 2 時間単位の十二支の刻。子刻は 23 時開始で、
  日盤の日界とは独立した設定として扱う。
- 年盤・月盤・日盤・時盤: 中宮星から飛泊で生成する。

入力欠落の原則 (既存モジュールと共通): 欠落を推測で埋めない。
- 出生時刻が不明で立春・節入りの当日に当たる場合、本命星・月命星は
  前後の候補を併記する (status = "candidates")。
- 時命星は出生時刻が無ければ "undetermined" (判定不能)。
- 日界を 23 時方式に設定し出生時刻が不明な場合、日命星は当日・翌日の
  候補を併記する。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .. import solar_terms
from ..chart import day_cycle_index
from ..config import MeijutsuConfig
from ..constants import BRANCHES, pillar_name
from . import calendar as kyusei_calendar
from .constants import (
    DUN_DIRECTION,
    FLYING_ORDER,
    HOUR_ZI_CENTER,
    MONTH_BASE_STAR,
    MONTH_NAMES,
    STATUS_CANDIDATES,
    STATUS_CONFIRMED,
    STATUS_NOT_APPLICABLE,
    STATUS_UNDETERMINED,
)

# ---------------------------------------------------------------------------
# 飛泊盤
# ---------------------------------------------------------------------------


def flying_chart(center_star: int) -> dict[str, int]:
    """中宮星から飛泊で九宮盤を生成する (宮キー -> 星番号)。

    飛泊順序は 中宮 -> 乾 -> 兌 -> 艮 -> 離 -> 坎 -> 坤 -> 震 -> 巽 で、
    星番号を 1 つずつ増やす (9 の次は 1)。陰遁でも盤内の飛泊順序は
    逆転させない (調査 #07 §2-2)。
    """
    if not 1 <= center_star <= 9:
        raise ValueError(f"center_star must be 1..9: {center_star}")
    return {
        palace: ((center_star - 1 + i) % 9) + 1
        for i, palace in enumerate(FLYING_ORDER)
    }


def star_palace(chart: dict[str, int], star: int) -> str:
    """盤の中で星 star が入っている宮キーを返す。"""
    for palace, s in chart.items():
        if s == star:
            return palace
    raise RuntimeError(f"star {star} not in chart")


# ---------------------------------------------------------------------------
# 本命星 (年星) ・月命星 (月星)
# ---------------------------------------------------------------------------


def year_star(solar_year: int) -> int:
    """節年 solar_year の本命星。N = 1 + ((10 - (y mod 9)) mod 9)。

    年ごとに九星番号が 1 つずつ逆行し、9 年で一巡する
    (例: 2025=二黒 / 2026=一白 / 2027=九紫 / 2035=一白)。
    必ず立春で節年を決めてから適用すること (調査 #07 §1-1)。
    """
    return 1 + ((10 - (solar_year % 9)) % 9)


def solar_year_of(dt: datetime, config: MeijutsuConfig | None = None) -> int:
    """日時 dt の節年 (立春を年界とする年)。"""
    config = config or MeijutsuConfig()
    lichun = solar_terms.lichun_instant(dt.year, config.solar_term_backend)
    return dt.year if dt >= lichun else dt.year - 1


def month_index_of(dt: datetime, config: MeijutsuConfig | None = None) -> int:
    """日時 dt の節月 index (0 = 寅月 .. 11 = 丑月)。"""
    config = config or MeijutsuConfig()
    _, branch_idx = solar_terms.current_jie(dt, config.solar_term_backend)
    return (branch_idx - 2) % 12


def month_star(honmei_star: int, month_index: int) -> int:
    """本命星と節月 index から月命星を求める。

    寅月の中宮星は本命星のグループ (1・4・7 -> 8 / 2・5・8 -> 2 /
    3・6・9 -> 5) で決まり、月ごとに 1 つずつ逆行する。
    """
    base = MONTH_BASE_STAR[honmei_star]
    return ((base - 1 - month_index) % 9) + 1


# ---------------------------------------------------------------------------
# 結果型
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class StarResult:
    """星 1 項目の計算結果。状態 (確定/候補/判定不能) を必ず伴う。"""

    status: str                       # confirmed / candidates / undetermined / not_applicable
    value: int | None = None          # 確定した場合の星番号
    candidates: tuple[int, ...] = ()  # 候補併記の場合の星番号 (重複なし)
    reason: str | None = None         # 候補・判定不能の理由コード
    notes: tuple[str, ...] = ()

    @staticmethod
    def confirmed(value: int, notes: tuple[str, ...] = ()) -> "StarResult":
        return StarResult(STATUS_CONFIRMED, value=value, notes=notes)

    @staticmethod
    def as_candidates(values, reason: str, notes: tuple[str, ...] = ()) -> "StarResult":
        uniq = tuple(dict.fromkeys(values))
        if len(uniq) == 1:
            return StarResult(STATUS_CONFIRMED, value=uniq[0], notes=notes)
        return StarResult(
            STATUS_CANDIDATES, candidates=uniq, reason=reason, notes=notes
        )

    @staticmethod
    def undetermined(reason: str, notes: tuple[str, ...] = ()) -> "StarResult":
        return StarResult(STATUS_UNDETERMINED, reason=reason, notes=notes)


@dataclass(frozen=True)
class DayChart:
    """日盤 (日家九星の盤) と解決根拠。"""

    date: date                    # 日盤の日付 (日界適用後)
    day_pillar: str               # 日干支 (例: 壬子)
    center_star: int              # 中宮星
    chart: dict[str, int]         # 宮キー -> 星番号
    resolution: kyusei_calendar.DayResolution


@dataclass(frozen=True)
class HourChart:
    """時盤 (時家九星の盤)。"""

    clock_date: date              # 実際の暦日
    chart_date: date              # 時盤の帰属日 (子刻の帰属設定を適用した日)
    hour_branch: str              # 刻の地支 (例: 子)
    hour_branch_index: int        # 刻の地支 index (子=0)
    day_pillar: str               # 帰属日の日干支
    center_star: int              # 中宮星
    chart: dict[str, int]         # 宮キー -> 星番号
    dun: str                      # 帰属日の遁 ("yang" / "yin" / "leap")


def build_day_chart(d: date, config: MeijutsuConfig | None = None) -> DayChart:
    """日付 d の日盤を生成する (日界は暦日そのもの。出生用の日界適用は
    build_kyusei_chart 側で行う)。"""
    config = config or MeijutsuConfig()
    resolution = kyusei_calendar.resolve_day(d, config)
    return DayChart(
        date=d,
        day_pillar=pillar_name(day_cycle_index(d)),
        center_star=resolution.center_star,
        chart=flying_chart(resolution.center_star),
        resolution=resolution,
    )


def build_hour_chart(dt: datetime, config: MeijutsuConfig | None = None) -> HourChart:
    """日時 dt の時盤を生成する。

    刻は 2 時間単位 (子刻 = 23:00〜01:00)。子刻の帰属は設定
    kyusei_hour_day_attribution で切り替える (初期値 "next_day":
    23 時台は翌日の子刻)。子刻の中宮星は帰属日の日支グループと遁で
    決まり、以後の刻は陽遁で +1 / 陰遁で -1 ずつ進む。
    時盤の子刻開始 (23 時) は日盤の日界とは独立の設定である。
    """
    config = config or MeijutsuConfig()
    branch_idx = ((dt.hour + 1) // 2) % 12
    clock_date = dt.date()
    if branch_idx == 0 and dt.hour == 23 and config.kyusei_hour_day_attribution == "next_day":
        chart_date = clock_date + timedelta(days=1)
    else:
        chart_date = clock_date
    day_idx = day_cycle_index(chart_date)
    day_branch_idx = day_idx % 12
    resolution = kyusei_calendar.resolve_day(chart_date, config)
    # 置閏期間中の時盤の遁方向: 閏の前半は旧遁、後半は新遁の方向を使う
    if resolution.dun == "leap":
        points = kyusei_calendar.switch_points_around(chart_date, config)
        current = max(
            (p for p in points if p.date <= chart_date),
            key=lambda p: p.date,
        )
        if resolution.leap_phase in ("duplicate", "second"):
            dun = "yin" if current.dun == "yang" else "yang"
        else:
            dun = current.dun
    else:
        dun = resolution.dun
    group = day_branch_idx % 3  # 子卯午酉=0 / 丑辰未戌=1 / 寅巳申亥=2
    zi_center = HOUR_ZI_CENTER[dun][group]
    direction = DUN_DIRECTION[dun]
    center = ((zi_center - 1 + direction * branch_idx) % 9) + 1
    return HourChart(
        clock_date=clock_date,
        chart_date=chart_date,
        hour_branch=BRANCHES[branch_idx],
        hour_branch_index=branch_idx,
        day_pillar=pillar_name(day_idx),
        center_star=center,
        chart=flying_chart(center),
        dun=dun,
    )


# ---------------------------------------------------------------------------
# 出生盤 (本命星・月命星・日命星・時命星)
# ---------------------------------------------------------------------------


@dataclass
class KyuseiChart:
    """九星気学の出生盤 (Phase 22 コア)。

    傾斜宮と方位の吉凶判定は次フェーズ (本クラスには含めない)。
    """

    birth: datetime | date        # 入力 (datetime = 時刻あり / date = 時刻なし)
    time_known: bool
    solar_year: int | None        # 節年 (候補に分かれる場合は None)
    month_index: int | None       # 節月 index (候補に分かれる場合は None)
    honmei: StarResult            # 本命星
    getsumei: StarResult          # 月命星
    nichimei: StarResult          # 日命星
    jimei: StarResult             # 時命星
    year_chart: dict[str, int] | None   # 年盤 (本命星が確定した場合のみ)
    month_chart: dict[str, int] | None  # 月盤 (月命星が確定した場合のみ)
    day_chart: DayChart | None          # 日盤 (日命星が確定した場合のみ)
    hour_chart: HourChart | None        # 時盤 (時刻あり・有効設定の場合のみ)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        def star_dict(r: StarResult) -> dict:
            return {
                "status": r.status,
                "value": r.value,
                "candidates": list(r.candidates),
                "reason": r.reason,
                "notes": list(r.notes),
            }

        return {
            "birth": self.birth.isoformat()
            if isinstance(self.birth, datetime)
            else self.birth.isoformat(),
            "time_known": self.time_known,
            "solar_year": self.solar_year,
            "month_index": self.month_index,
            "month_name": MONTH_NAMES[self.month_index]
            if self.month_index is not None
            else None,
            "honmei": star_dict(self.honmei),
            "getsumei": star_dict(self.getsumei),
            "nichimei": star_dict(self.nichimei),
            "jimei": star_dict(self.jimei),
            "year_chart": self.year_chart,
            "month_chart": self.month_chart,
            "day_chart": {
                "date": self.day_chart.date.isoformat(),
                "day_pillar": self.day_chart.day_pillar,
                "center_star": self.day_chart.center_star,
                "chart": self.day_chart.chart,
                "dun": self.day_chart.resolution.dun,
                "gen": self.day_chart.resolution.gen,
            }
            if self.day_chart
            else None,
            "hour_chart": {
                "chart_date": self.hour_chart.chart_date.isoformat(),
                "hour_branch": self.hour_chart.hour_branch,
                "day_pillar": self.hour_chart.day_pillar,
                "center_star": self.hour_chart.center_star,
                "chart": self.hour_chart.chart,
                "dun": self.hour_chart.dun,
            }
            if self.hour_chart
            else None,
            "notes": list(self.notes),
        }


def build_kyusei_chart(
    birth: datetime | date,
    config: MeijutsuConfig | None = None,
) -> KyuseiChart:
    """出生日時 (datetime) または出生日 (date) から九星気学の出生盤を作る。

    datetime (naive = JST として扱う、既存モジュールと同じ作法) の
    場合は全項目が確定する。date のみの場合は出生時刻不明として扱い、
    立春・節入りの当日に当たれば本命星・月命星は候補併記、時命星は
    判定不能になる。
    """
    config = config or MeijutsuConfig()
    backend = config.solar_term_backend
    notes: list[str] = []
    notes.append(f"solar_term_backend={solar_terms.active_backend(backend)}")
    time_known = isinstance(birth, datetime)

    if time_known:
        dt: datetime = birth  # type: ignore[assignment]
        s_year = solar_year_of(dt, config)
        m_index = month_index_of(dt, config)
        honmei = StarResult.confirmed(year_star(s_year))
        getsumei = StarResult.confirmed(month_star(honmei.value, m_index))  # type: ignore[arg-type]
        # 日命星: 日界設定を適用する
        day_date = dt.date()
        if config.kyusei_day_boundary == "hour_23" and dt.hour >= 23:
            day_date = day_date + timedelta(days=1)
            notes.append("日界=hour_23 のため 23 時台の出生は翌日の日盤で判定")
        day_chart = build_day_chart(day_date, config)
        nichimei = StarResult.confirmed(day_chart.center_star)
        if config.kyusei_hour_chart_enabled:
            hour_chart = build_hour_chart(dt, config)
            jimei = StarResult.confirmed(hour_chart.center_star)
        else:
            hour_chart = None
            jimei = StarResult(
                STATUS_NOT_APPLICABLE,
                reason="hour_chart_disabled",
                notes=("時盤は設定 kyusei_hour_chart_enabled=False のため計算しない",),
            )
        return KyuseiChart(
            birth=birth,
            time_known=True,
            solar_year=s_year,
            month_index=m_index,
            honmei=honmei,
            getsumei=getsumei,
            nichimei=nichimei,
            jimei=jimei,
            year_chart=flying_chart(honmei.value),  # type: ignore[arg-type]
            month_chart=flying_chart(getsumei.value),  # type: ignore[arg-type]
            day_chart=day_chart,
            hour_chart=hour_chart,
            notes=notes,
        )

    # --- 時刻不明 (date のみ) ---
    d: date = birth  # type: ignore[assignment]
    noon = datetime.combine(d, time(12, 0))
    # 本命星: 立春の暦日と同日なら前年・当年の候補。
    # それ以外は暦日の前後で節年が決まる (立春の暦日より後なら当年、
    # 前なら前年)。
    lichun = solar_terms.lichun_instant(d.year, backend)
    if d == lichun.date():
        s_year = None
        honmei = StarResult.as_candidates(
            (year_star(d.year - 1), year_star(d.year)),
            reason="birth_time_unknown_on_risshun",
            notes=("立春当日で出生時刻が不明なため、本命星は前年・当年の候補を併記する",),
        )
    else:
        s_year = d.year if d > lichun.date() else d.year - 1
        honmei = StarResult.confirmed(year_star(s_year))
    # 月命星: 節入りの暦日と同日なら前月・当月の候補。
    # 候補は「その節を境にした前後の (節年, 節月) の組」から求める
    # (立春と重なる場合は本命星側の候補とも連動する)。
    terms = solar_terms.term_instants_around(noon, backend)
    boundary_term = None
    for instant, _branch_idx in terms:
        if instant.date() == d:
            boundary_term = instant
            break
    if boundary_term is not None:
        cand_pairs: list[tuple[int, int]] = []
        for probe in (
            datetime.combine(d, time(0, 0)),
            datetime.combine(d, time(23, 59)),
        ):
            pair = (solar_year_of(probe, config), month_index_of(probe, config))
            if pair not in cand_pairs:
                cand_pairs.append(pair)
        getsumei_values = [
            month_star(year_star(sy), mi) for sy, mi in cand_pairs
        ]
        getsumei = StarResult.as_candidates(
            getsumei_values,
            reason="birth_time_unknown_on_setsuiri",
            notes=("節入り当日で出生時刻が不明なため、月命星は前月・当月の候補を併記する",),
        )
        if honmei.status == STATUS_CONFIRMED and len(cand_pairs) > 1:
            # 立春以外の節では節年は変わらない
            m_index = None
        elif len(cand_pairs) == 1:
            m_index = cand_pairs[0][1]
        else:
            m_index = None
    else:
        m_index = month_index_of(noon, config)
        if honmei.status == STATUS_CONFIRMED:
            getsumei = StarResult.confirmed(month_star(honmei.value, m_index))  # type: ignore[arg-type]
        else:
            # 本命星が候補 (立春当日) の場合は月命星も連動して候補になる
            getsumei = StarResult.as_candidates(
                (
                    month_star(year_star(d.year - 1), 11),
                    month_star(year_star(d.year), 0),
                ),
                reason="birth_time_unknown_on_risshun",
                notes=("立春当日で出生時刻が不明なため、月命星も候補を併記する",),
            )
            m_index = None
    # 日命星: 日界 0 時方式なら日付だけで確定する。
    # 23 時方式では 23 時台の出生があり得るため当日・翌日を候補併記する。
    if config.kyusei_day_boundary == "hour_23":
        day_chart = None
        nichimei = StarResult.as_candidates(
            (
                build_day_chart(d, config).center_star,
                build_day_chart(d + timedelta(days=1), config).center_star,
            ),
            reason="birth_time_unknown_with_hour23_day_boundary",
            notes=(
                "日界=hour_23 で出生時刻が不明なため、日命星は当日・翌日の候補を併記する",
            ),
        )
    else:
        day_chart = build_day_chart(d, config)
        nichimei = StarResult.confirmed(day_chart.center_star)
    # 時命星: 出生時刻が無ければ判定不能
    jimei = StarResult.undetermined(
        "birth_time_missing",
        notes=("時命星は出生時刻が必要なため、時刻不明では判定不能",),
    )
    return KyuseiChart(
        birth=birth,
        time_known=False,
        solar_year=s_year,
        month_index=m_index,
        honmei=honmei,
        getsumei=getsumei,
        nichimei=nichimei,
        jimei=jimei,
        year_chart=flying_chart(honmei.value) if honmei.value else None,
        month_chart=flying_chart(getsumei.value) if getsumei.value else None,
        day_chart=day_chart,
        hour_chart=None,
        notes=notes,
    )
