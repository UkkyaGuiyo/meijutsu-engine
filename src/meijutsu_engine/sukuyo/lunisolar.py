"""日本式旧暦 (太陰太陽暦) の天文学的再構成 (Phase 20・sukuyo/lunisolar.py)。

宿曜占星術の本命宿・日宿は旧暦の月日に基づくため、旧暦変換が必要になる。
本モジュールは日本の旧暦を次の規則で天文学的に再構成する
(E.L.I.S. 調査 #06):

- 朔 (月と太陽の合) の瞬間を含む日本時間 (JST) の暦日を旧暦 1 日とする。
- 月番号は二十四節気の中気で決める: 冬至 (太陽黄経 270 度) を含む月を
  11 月、雨水 (330 度) を含む月を正月 (1 月) とする (constants の
  ZHONGQI_MONTH_NUMBERS)。
- 11 月から次の 11 月までの期間に 13 か月ある場合、中気を含まない
  最初の月を閏月とし、直前の月と同じ月番号を与える。
- 朔と中気の瞬間は Swiss Ephemeris で求める (天文計算はライブラリ委任)。

中国暦 (sxtwl の農暦) は流用しない。中国暦は中国標準時を基準にし、
置閏の規則も日本式とずれる場合があるため、日本式の再構成には使えない
(調査 #06 の明示)。

対象範囲と正直な開示:
- 1873 年 (明治 6 年の太陽暦採用) 以降を基本対象とする。
- それ以前の日付も同じ規則で計算できるが、歴史上の旧暦 (天保暦等) の
  機械的な再現ではなく「再構成方式」である旨を、結果の notes と
  is_reconstructed フラグで必ず明示する。
- 1873 年以降でも、本モジュールの再構成が当時の暦と細部で一致する
  ことまでは保証しない (検証は既知の旧暦日付との照合テストの範囲)。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from ..config import MeijutsuConfig
from ..western.ephemeris import EphemerisUnavailableError, SwissEphemerisAdapter
from .constants import ZHONGQI_MONTH_NUMBERS

JST = ZoneInfo("Asia/Tokyo")
# 再構成方式である旨の明示が要る境界 (太陽暦採用年)
RECONSTRUCTION_BEFORE_YEAR = 1873

# 中気の黄経は 30 度の倍数
_ZHONGQI_STEP = 30.0


@dataclass(frozen=True)
class LunarDate:
    """日本式旧暦の日付。"""

    year: int                 # 旧暦年 (正月の属するグレゴリオ暦年で数える)
    month: int                # 1..12
    day: int                  # 1..29/30
    is_leap: bool             # 閏月か
    month_start: date         # その月の 1 日 (朔日) のグレゴリオ暦日 (JST)
    month_length: int         # その月の日数 (29 または 30)
    gregorian: date           # 対応するグレゴリオ暦日
    is_reconstructed: bool    # 1873 年より前 = 再構成方式である旨
    notes: tuple[str, ...] = ()


@dataclass
class _Month:
    """再構成途中の旧暦月。"""

    start_jd: float           # 朔のユリウス日 (UT)
    start_date: date          # 朔日 (JST の暦日)
    zhongqi_number: int | None  # 含む中気から決まる月番号 (無ければ None)
    number: int = 0
    is_leap: bool = False
    year: int = 0
    length: int = 0


def _advance(number: int) -> int:
    """月番号の列 (11 -> 12 -> 1 -> 2 -> ... -> 10 -> 11) で次を返す。"""
    if number == 12:
        return 1
    return number + 1


def _retreat(number: int) -> int:
    """_advance の逆。"""
    if number == 1:
        return 12
    return number - 1


class LunisolarCalendar:
    """Swiss Ephemeris で朔・中気を求める日本式旧暦の再構成器。

    計算済みの月の並びはインスタンス内にキャッシュする。同じ
    LunisolarCalendar を使い回すと再計算を避けられる。
    """

    def __init__(self, ephe_path: str | None = None) -> None:
        self._adapter = SwissEphemerisAdapter(ephe_path)
        self._swe_version = self._adapter.version
        # (span_start_date, span_end_date, months) のキャッシュ
        self._spans: list[tuple[date, date, list[_Month]]] = []
        self._result_cache: dict[date, LunarDate] = {}

    # -- 天文計算の薄いラッパ ---------------------------------------------
    def _sun_longitude(self, jd_ut: float) -> float:
        return self._adapter.body_position(jd_ut, "sun").longitude

    def _moon_longitude(self, jd_ut: float) -> float:
        return self._adapter.body_position(jd_ut, "moon").longitude

    def _conjunction_phase(self, jd_ut: float) -> float:
        """月の離角を -180..180 度に畳んだ値。朔で 0 を負から正へ横切る。"""
        elong = (self._moon_longitude(jd_ut) - self._sun_longitude(jd_ut)) % 360.0
        return ((elong + 180.0) % 360.0) - 180.0

    def _next_new_moon(self, jd_start: float) -> float:
        """jd_start 以降で最初の朔 (月と太陽の合) のユリウス日 (UT) を返す。"""
        step = 0.5
        t0 = jd_start
        f0 = self._conjunction_phase(t0)
        if f0 == 0.0:
            return t0
        for _ in range(200):  # 最大 100 日分走査する
            t1 = t0 + step
            f1 = self._conjunction_phase(t1)
            # 朔は phase が負 -> 正へ横切る点。対点 (満月) では正 -> 負へ
            # 跳ぶため、差が 180 度未満の横切りだけを朔として拾う。
            if f0 < 0.0 <= f1 and (f1 - f0) < 180.0:
                a, b = t0, t1
                for _ in range(60):
                    mid = (a + b) / 2.0
                    if self._conjunction_phase(mid) < 0.0:
                        a = mid
                    else:
                        b = mid
                return (a + b) / 2.0
            t0, f0 = t1, f1
        raise EphemerisUnavailableError("朔を探索できませんでした")

    def _zhongqi_instant(self, jd_start: float, target: float) -> float:
        """jd_start 以降で太陽黄経が target (30 度の倍数) に一致する瞬間。

        黄経差を -180..180 に畳んだ関数は、対象黄経の前後で単調に
        負 -> 正へ横切るため二分法で求める。
        """

        def g(t: float) -> float:
            return ((self._sun_longitude(t) - target + 540.0) % 360.0) - 180.0

        a = jd_start
        if g(a) == 0.0:
            return a
        b = jd_start + 35.0
        # 太陽は 35 日で約 35 度進むため、この区間内に必ず横切る
        for _ in range(80):
            mid = (a + b) / 2.0
            if g(mid) < 0.0:
                a = mid
            else:
                b = mid
        return (a + b) / 2.0

    # -- 月の並びの構築 -----------------------------------------------------
    def _build_months(self, center: date) -> list[_Month]:
        """center を中心に前後約 400 日の旧暦月を構築し番号付けする。"""
        anchor = datetime.combine(center - timedelta(days=420), time(0, 0), JST)
        jd_anchor = self._adapter.julian_day_ut(anchor.astimezone(timezone.utc))
        end_date = center + timedelta(days=420)
        end_jd_limit = self._adapter.julian_day_ut(
            datetime.combine(end_date, time(0, 0), JST).astimezone(timezone.utc)
        )

        starts: list[float] = []
        jd = self._next_new_moon(jd_anchor)
        while jd <= end_jd_limit:
            starts.append(jd)
            jd = self._next_new_moon(jd + 1.0)

        months: list[_Month] = []
        for i, start_jd in enumerate(starts):
            start_dt_jst = datetime.fromtimestamp(
                (start_jd - 2440587.5) * 86400.0, tz=timezone.utc
            ).astimezone(JST)
            start_date = start_dt_jst.date()
            # この月に含まれる中気: 月初の次の 30 度倍数が、月内に来るか。
            # 帰属は「瞬間」ではなく JST の「暦日」で判定する (朔日そのものが
            # 朔の瞬間を含む暦日で定義されるのと同型)。例えば 2017 年の
            # 大暑は JST 7月23日 00:15 で、同じ 23 日の 18:45 が次の朔。
            # 瞬間で比べると大暑は 6 月 24 日始まりの月に属してしまうが、
            # 暦日で比べると大暑の日付は次の朔日 (7月23日) に属するため、
            # 6 月 24 日始まりの月は中気を含まない閏五月になる
            # (日本式 2017 年の実例。中国暦の閏六月との差異はここから生じる)。
            # 候補の中気は「朔日の JST 0 時」時点の太陽黄経から決める。
            # 朔の瞬間 (その日の途中) の黄経から決めると、朔日の未明に
            # 起きた中気 (2017 年の大暑は朔日 7月23日 00:15、朔は同日
            # 18:45) を取りこぼし、その中気を含むはずの月まで中気なし
            # と誤判定する。
            jd_day_start = self._adapter.julian_day_ut(
                datetime.combine(start_date, time(0, 0), JST).astimezone(
                    timezone.utc
                )
            )
            sun0 = self._sun_longitude(jd_day_start)
            target = (int(sun0 // _ZHONGQI_STEP) + 1) * 30 % 360
            zhongqi_number: int | None = None
            if i + 1 < len(starts):
                tc = self._zhongqi_instant(jd_day_start, float(target))
                tc_date = datetime.fromtimestamp(
                    (tc - 2440587.5) * 86400.0, tz=timezone.utc
                ).astimezone(JST).date()
                next_start_date = datetime.fromtimestamp(
                    (starts[i + 1] - 2440587.5) * 86400.0, tz=timezone.utc
                ).astimezone(JST).date()
                if start_date <= tc_date < next_start_date:
                    zhongqi_number = ZHONGQI_MONTH_NUMBERS[int(target)]
            months.append(
                _Month(
                    start_jd=start_jd,
                    start_date=start_date,
                    zhongqi_number=zhongqi_number,
                )
            )
        for i, month in enumerate(months):
            if i + 1 < len(months):
                month.length = (months[i + 1].start_date - month.start_date).days
        self._assign_numbers(months)
        return months

    @staticmethod
    def _assign_numbers(months: list[_Month]) -> None:
        """中気の対応で月番号を付け、中気の無い月を閏月にする。"""
        first = next(
            (i for i, m in enumerate(months) if m.zhongqi_number is not None),
            None,
        )
        if first is None:  # pragma: no cover - 天文学的に起こらない
            raise EphemerisUnavailableError("中気を含む月が見つかりませんでした")
        # 後方: 中気のある月はその番号、無い月は直前の番号を継ぐ (閏月)
        last: int | None = None
        for month in months[first:]:
            if month.zhongqi_number is not None:
                month.number = month.zhongqi_number
                month.is_leap = False
            else:
                month.number = last if last is not None else 0
                month.is_leap = True
            last = month.number
        # 前方 (最初の基準月より前): 逆向きにたどる。閏月は直前の月の
        # 番号を継ぐため、後ろから見ると「次の月の番号の一歩前」が自分の
        # 番号になる。
        for i in range(first - 1, -1, -1):
            month = months[i]
            if month.zhongqi_number is not None:
                month.number = month.zhongqi_number
                month.is_leap = False
            else:
                month.number = _retreat(months[i + 1].number)
                month.is_leap = True
        # 旧暦年: 正月 (閏でない 1 月) の属するグレゴリオ暦年をその年の
        # 年番号とし、以降の月 (11 月・12 月を含む) に引き継ぐ。
        # 最初の正月より前の月は、その正月の年の前年になる。
        first_shogatsu = next(
            (
                i
                for i, m in enumerate(months)
                if m.number == 1 and not m.is_leap
            ),
            None,
        )
        if first_shogatsu is None:  # pragma: no cover - 範囲的に起こらない
            raise EphemerisUnavailableError("正月が見つかりませんでした")
        current_year = months[first_shogatsu].start_date.year
        for i, month in enumerate(months):
            if i < first_shogatsu:
                month.year = current_year - 1
                continue
            if month.number == 1 and not month.is_leap and i != first_shogatsu:
                current_year = month.start_date.year
            month.year = current_year

    def _months_covering(self, d: date) -> list[_Month]:
        for start, end, months in self._spans:
            if start <= d <= end:
                return months
        months = self._build_months(d)
        span_start = months[0].start_date
        span_end = months[-1].start_date
        self._spans.append((span_start, span_end, months))
        return months

    # -- 公開 API -----------------------------------------------------------
    def gregorian_to_lunar(self, d: date) -> LunarDate:
        """グレゴリオ暦日 (JST の暦日) を日本式旧暦へ変換する。"""
        if d in self._result_cache:
            return self._result_cache[d]
        months = self._months_covering(d)
        found: _Month | None = None
        for month in months:
            if month.start_date <= d:
                if month.length and d < month.start_date + timedelta(
                    days=month.length
                ):
                    found = month
                    break
                if not month.length:
                    found = month
            else:
                break
        if found is None:  # pragma: no cover - 範囲外の防御
            raise EphemerisUnavailableError(f"旧暦変換の範囲外です: {d}")
        lunar_day = (d - found.start_date).days + 1
        is_reconstructed = found.year < RECONSTRUCTION_BEFORE_YEAR or (
            d.year < RECONSTRUCTION_BEFORE_YEAR
        )
        notes: list[str] = []
        if is_reconstructed:
            notes.append(
                "1873 年より前の日付のため、歴史上の旧暦そのものではなく"
                "天文学的な再構成方式による旧暦です"
            )
        result = LunarDate(
            year=found.year,
            month=found.number,
            day=lunar_day,
            is_leap=found.is_leap,
            month_start=found.start_date,
            month_length=found.length,
            gregorian=d,
            is_reconstructed=is_reconstructed,
            notes=tuple(notes),
        )
        self._result_cache[d] = result
        return result


def make_calendar(config: MeijutsuConfig | None = None) -> LunisolarCalendar:
    """設定から LunisolarCalendar を作る (エフェメリスパスの解決を含む)。"""
    cfg = config or MeijutsuConfig()
    ephe_path = cfg.sukuyo_ephe_path
    if ephe_path is None:
        ephe_path = cfg.western_ephe_path
    return LunisolarCalendar(ephe_path)


# プロセス内で使い回す既定カレンダー (構築コストの回避用)
_default_calendars: dict[str | None, LunisolarCalendar] = {}


def default_calendar(config: MeijutsuConfig | None = None) -> LunisolarCalendar:
    cfg = config or MeijutsuConfig()
    key = cfg.sukuyo_ephe_path or cfg.western_ephe_path
    if key not in _default_calendars:
        _default_calendars[key] = make_calendar(cfg)
    return _default_calendars[key]
