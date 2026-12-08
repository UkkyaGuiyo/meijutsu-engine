"""数秘術の出生チャートの組み立て (ライフパス・バースデー・名前の数)。

出典仕様: notes/elis_research_08_numerology.md (E.L.I.S. 調査 #08 §2・§5)。

入力欠落の原則 (既存モジュールと共通): 欠落を推測で埋めない。
- 名前が無い場合は名前由来の数 (Expression / Soul Urge /
  Personality) を判定不能とし、生年月日由来の数だけを返す。
- 旧暦の生年月日はそのまま計算しない。sukuyo モジュールの日本式
  旧暦再構成でグレゴリオ暦へ変換してから計算し、元の旧暦日付と
  変換後の日付の両方を記録する。変換できない場合は判定不能とする。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from ..config import MeijutsuConfig
from .constants import KARMIC_DEBT_NUMBERS, STATUS_CONFIRMED, STATUS_UNDETERMINED
from .core import ReducedNumber, reduce_number
from .cycles import ChallengeResult, PinnacleResult, build_challenges, build_pinnacles
from .names import NameInput, NameNumbers, compute_name_numbers


# ---------------------------------------------------------------------------
# ライフパス・バースデー
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LifePathResult:
    """ライフパスの計算結果と構成要素 (個別還元方式の場合)。"""

    method: str                              # "component" / "full_digits"
    month: ReducedNumber | None              # 個別方式のみ (全桁方式は None)
    day: ReducedNumber | None
    year: ReducedNumber | None
    result: ReducedNumber


def _component_retain(cfg: MeijutsuConfig) -> bool:
    return cfg.numerology_master_retention_scope in ("components", "all_stages")


def _component_karmic(cfg: MeijutsuConfig) -> tuple[tuple[int, ...], bool]:
    """構成要素へのカルミックデット検出 (範囲設定 "all" のときだけ)。"""
    if cfg.numerology_karmic_debt_scope == "all":
        return KARMIC_DEBT_NUMBERS, True
    return (), False


def _final_karmic(cfg: MeijutsuConfig) -> tuple[tuple[int, ...], bool]:
    if cfg.numerology_karmic_debt_scope == "all":
        return KARMIC_DEBT_NUMBERS, True
    return KARMIC_DEBT_NUMBERS, False


def life_path(birth: date, config: MeijutsuConfig | None = None) -> LifePathResult:
    """ライフパスナンバーを計算する。

    - "component" (初期値): 月・日・年を個別に還元してから合計する。
      構成要素のマスター保持は設定 numerology_master_retention_scope
      に従う (初期値 "components" では保持する)。
    - "full_digits": 生年月日の全桁の合計から還元を始める。
    両方式で結果が変わりうるのは計算ミスではなく流派差である
    (例: 1990-09-05 は個別方式で 6、全桁方式で 33)。
    """
    cfg = config or MeijutsuConfig()
    method = cfg.numerology_life_path_method
    if method == "full_digits":
        digits = f"{birth.year:04d}{birth.month:02d}{birth.day:02d}"
        raw = sum(int(ch) for ch in digits)
        numbers, in_trace = _final_karmic(cfg)
        result = reduce_number(
            raw,
            master_numbers=cfg.numerology_master_numbers,
            retain_master=True,
            karmic_numbers=numbers,
            detect_karmic_in_trace=in_trace,
        )
        return LifePathResult(
            method=method, month=None, day=None, year=None, result=result
        )
    retain = _component_retain(cfg)
    numbers, in_trace = _component_karmic(cfg)
    masters = cfg.numerology_master_numbers if retain else ()

    def _component(raw: int) -> ReducedNumber:
        return reduce_number(
            raw,
            master_numbers=masters,
            retain_master=retain,
            karmic_numbers=numbers,
            detect_karmic_in_trace=in_trace,
        )

    month_r = _component(birth.month)
    day_r = _component(birth.day)
    # 年は 4 桁の数そのものを還元する (例: 1975 -> 22 -> 4)
    year_r = _component(birth.year)
    total = month_r.value + day_r.value + year_r.value
    numbers, in_trace = _final_karmic(cfg)
    result = reduce_number(
        total,
        master_numbers=cfg.numerology_master_numbers,
        retain_master=True,
        karmic_numbers=numbers,
        detect_karmic_in_trace=in_trace,
    )
    return LifePathResult(
        method=method, month=month_r, day=day_r, year=year_r, result=result
    )


def birthday_number(
    birth: date, config: MeijutsuConfig | None = None
) -> ReducedNumber:
    """バースデーナンバー (生まれた日のみ)。13・14・16・19 日は
    カルミックデットとして複合数を保持する。"""
    cfg = config or MeijutsuConfig()
    return reduce_number(
        birth.day,
        master_numbers=cfg.numerology_master_numbers,
        retain_master=True,
        karmic_numbers=KARMIC_DEBT_NUMBERS,
    )


# ---------------------------------------------------------------------------
# 旧暦入力の変換
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LunarBirthDate:
    """旧暦 (日本式太陰太陽暦) の生年月日入力。"""

    year: int
    month: int                 # 1..12
    day: int                   # 1..30
    is_leap: bool = False      # 閏月か


@dataclass(frozen=True)
class LunarBirthConversion:
    """旧暦 → グレゴリオ暦の変換結果。"""

    source: LunarBirthDate
    status: str                          # confirmed / undetermined
    gregorian: date | None               # 変換できた場合の日付
    candidates: tuple[date, ...]         # 複数一致した場合の候補
    reason: str | None                   # 判定不能の理由
    notes: tuple[str, ...] = ()


class LunarBirthConversionError(Exception):
    """旧暦の生年月日をグレゴリオ暦へ変換できなかった場合の例外。
    変換結果 (LunarBirthConversion) を保持する。"""

    def __init__(self, conversion: LunarBirthConversion) -> None:
        self.conversion = conversion
        super().__init__(
            f"旧暦の生年月日を変換できません: {conversion.reason}"
        )


def convert_lunar_birth_date(
    lunar: LunarBirthDate,
    config: MeijutsuConfig | None = None,
) -> LunarBirthConversion:
    """日本式旧暦の生年月日をグレゴリオ暦へ変換する。

    sukuyo モジュールの再構成旧暦 (グレゴリオ暦 → 旧暦) を走査して
    一致する日を探す逆変換。旧暦の日付をそのまま西暦の年月日として
    計算することはしない (調査 #08 §5-2)。
    - 一致する日が 1 つだけなら confirmed。
    - 複数一致すれば候補として併記し、単一の日付として確定させない。
    - 一致が無ければ (その月に存在しない日など) 判定不能。
    - 天文計算バックエンドが使えない環境では判定不能。
    """
    cfg = config or MeijutsuConfig()
    notes = (
        "旧暦の日付は sukuyo モジュールの日本式旧暦再構成でグレゴリオ暦へ"
        "変換してから計算します。元の旧暦日付と変換後の日付の両方を記録します",
    )
    try:
        from ..sukuyo.lunisolar import default_calendar
        from ..western.ephemeris import EphemerisUnavailableError

        calendar = default_calendar(cfg)
    except Exception as exc:  # バックエンド自体が読み込めない場合
        return LunarBirthConversion(
            source=lunar,
            status=STATUS_UNDETERMINED,
            gregorian=None,
            candidates=(),
            reason=f"旧暦変換バックエンドを利用できません: {exc}",
            notes=notes,
        )
    matches: list[date] = []
    try:
        current = date(lunar.year - 1, 12, 1)
        end = date(lunar.year + 1, 4, 30)
        while current <= end:
            converted = calendar.gregorian_to_lunar(current)
            if (
                converted.year == lunar.year
                and converted.month == lunar.month
                and converted.day == lunar.day
                and converted.is_leap == lunar.is_leap
            ):
                matches.append(current)
            current += timedelta(days=1)
    except EphemerisUnavailableError as exc:
        return LunarBirthConversion(
            source=lunar,
            status=STATUS_UNDETERMINED,
            gregorian=None,
            candidates=(),
            reason=f"旧暦変換に必要な天文計算を利用できません: {exc}",
            notes=notes,
        )
    if len(matches) == 1:
        return LunarBirthConversion(
            source=lunar,
            status=STATUS_CONFIRMED,
            gregorian=matches[0],
            candidates=tuple(matches),
            reason=None,
            notes=notes,
        )
    if len(matches) > 1:
        return LunarBirthConversion(
            source=lunar,
            status=STATUS_UNDETERMINED,
            gregorian=None,
            candidates=tuple(matches),
            reason="変換候補が複数あります。単一の日付として確定させません",
            notes=notes,
        )
    return LunarBirthConversion(
        source=lunar,
        status=STATUS_UNDETERMINED,
        gregorian=None,
        candidates=(),
        reason=(
            "指定された旧暦日付に対応するグレゴリオ暦日が見つかりません"
            " (その月に存在しない日、または閏月の指定違いの可能性があります)"
        ),
        notes=notes,
    )


# ---------------------------------------------------------------------------
# チャートの組み立て
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class NumerologyChart:
    """数秘術の出生チャート。"""

    birth_date: date                       # 計算に使ったグレゴリオ暦日
    source_calendar: str                   # "gregorian" / "japanese_lunisolar"
    source_lunar_date: LunarBirthDate | None
    life_path: LifePathResult
    birthday: ReducedNumber
    pinnacles: PinnacleResult
    challenges: ChallengeResult
    names: tuple[NameNumbers, ...]
    canonical_name: NameNumbers | None     # role="birth" の名前の数
    undetermined: tuple[str, ...]          # 判定不能項目と理由
    notes: tuple[str, ...]


def build_numerology_chart(
    birth_date: date,
    names: Iterable[NameInput] | None = None,
    config: MeijutsuConfig | None = None,
    *,
    source_calendar: str = "gregorian",
    source_lunar_date: LunarBirthDate | None = None,
) -> NumerologyChart:
    """グレゴリオ暦の生年月日からチャートを組み立てる。

    名前が無い場合は名前由来の数を判定不能とし、生年月日由来の数
    (ライフパス・バースデー・ピナクル・チャレンジ) だけを返す。
    """
    cfg = config or MeijutsuConfig()
    lp = life_path(birth_date, cfg)
    bday = birthday_number(birth_date, cfg)
    pinnacles = build_pinnacles(birth_date, lp.result.root, cfg)
    challenges = build_challenges(birth_date)

    name_list = list(names) if names is not None else []
    name_results = tuple(compute_name_numbers(n, cfg) for n in name_list)
    canonical = next((r for r in name_results if r.name.role == "birth"), None)

    undetermined: list[str] = []
    notes: list[str] = []
    if not name_results:
        undetermined.append(
            "expression / soul_urge / personality: 名前が無いため判定不能"
            " (名前由来の数を推測で埋めない)"
        )
    else:
        if canonical is None:
            undetermined.append(
                "出生名 (birth) の数: 出生名が入力されていないため判定不能。"
                "他の役割の名前の数は出生名の数とは区別して保持します"
            )
        for result in name_results:
            for reason in result.undetermined_reasons:
                undetermined.append(f"{result.name.role}: {reason}")
    if source_calendar == "japanese_lunisolar":
        notes.append(
            "生年月日は旧暦で入力され、グレゴリオ暦へ変換してから計算しました"
            " (元の旧暦日付は source_lunar_date に保持します)"
        )
    return NumerologyChart(
        birth_date=birth_date,
        source_calendar=source_calendar,
        source_lunar_date=source_lunar_date,
        life_path=lp,
        birthday=bday,
        pinnacles=pinnacles,
        challenges=challenges,
        names=name_results,
        canonical_name=canonical,
        undetermined=tuple(undetermined),
        notes=tuple(notes),
    )


def build_numerology_chart_from_lunar(
    lunar: LunarBirthDate,
    names: Iterable[NameInput] | None = None,
    config: MeijutsuConfig | None = None,
) -> NumerologyChart:
    """旧暦の生年月日からチャートを組み立てる。

    変換できない場合は LunarBirthConversionError を送出する
    (変換結果は例外の conversion 属性に保持する)。
    """
    cfg = config or MeijutsuConfig()
    conversion = convert_lunar_birth_date(lunar, cfg)
    if conversion.status != STATUS_CONFIRMED or conversion.gregorian is None:
        raise LunarBirthConversionError(conversion)
    return build_numerology_chart(
        conversion.gregorian,
        names,
        cfg,
        source_calendar="japanese_lunisolar",
        source_lunar_date=lunar,
    )
