"""六星占術の計算 (Phase 37)。

六星占術は細木数子氏が体系化した近現代の占術であり、本モジュールは
計算規則 (事実としての手順) のみを実装する。解釈文 (星人の性格・
運勢の解説・開運アドバイス) は収録しない (E.L.I.S. 調査 #14)。

確定済みとして実装する計算:
- 星数: 2 方式を独立に実装する
  - 方式A (六十干支方式・初期値): 出生日の六十干支の番号
    (甲子=1 〜 癸亥=60) をそのまま星数とする
  - 方式B (運命数方式): 星数 = 運命数 - 1 + 出生日 (61 以上は
    60 を引く)。運命数表そのものは保持せず、運命数を入力として
    受け取る
- 星人: 星数の範囲 (10 ずつ 6 グループ) で決まる。各星人の空亡は
  出生日の六十干支の旬の空亡と一致する
- 極性 (プラス/マイナス): 出生年の十二支の陰陽で決まる
- 霊合星人: 出生年の十二支が、その星人・極性に対応する「停止」の
  支に一致すれば成立し、対になる星人 (サブ) を併せて返す
- 年運: 12 周期 (種子〜減退) を、対象年の十二支と本人の空亡・
  極性から決める

入力について:
- 基本判定は生年月日のみで決まる。出生時刻・出生地・性別は不要
  であり、要求しない
- 星数の日柱は出生日の民間暦日を基準とし、時刻による日柱の
  繰り上げはしない。そのため四柱推命の build_chart (子時方式・
  23 時日界のオプションを含む) は使わず、日付だけから日干支を
  求める day_cycle_index を使う
- 年の十二支の取り方は設定で分離する: 現行方式 "jan_1"
  (グレゴリオ暦の 1 月 1 日が年界・初期値) と旧方式 "lichun"
  (立春が年界)。lichun 方式で時刻を持たない生年月日を評価する
  場合は、その日の正午で代表させる (日付内の立春前後までは
  時刻なしでは決められないため)

未確定として型で返す部分 (推測で埋めない):
- 月運 (切り替え境界と全規則が未確定)
- 日運 (計算式が未確定)
- 宿命大殺界 (公式の大運計算方法が未確定)

年運の生成規則についての注記:
調査 #14 が提示した火星人の早見表のうち、火星人マイナス・巳年の
1 セル (達成) は、提示された生成規則 (空亡と極性から陰影・停止・
減退を置き、12 周期の順序どおり循環させる) から導かれる値 (安定)
と整合しない。他のセルと公式発表の照合例 (2027 年) はすべて規則
と一致するため、本実装では生成規則側を正として実装し、早見表の
当該セルは採用しない。

出典仕様: notes/elis_research_14_rokusei.md (E.L.I.S. 調査 #14)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time

from ..chart import day_cycle_index, year_cycle_index
from ..config import MeijutsuConfig
from ..constants import BRANCHES, pillar_name
from .constants import (
    PHASES,
    POLARITY_LABELS,
    POLARITY_MARKS,
    POLARITY_MINUS,
    POLARITY_PLUS,
    REIGO_PAIRS,
    UNRESOLVED_ITEMS,
    star_person_of,
    stop_branch_of,
    void_branches_of,
)

STATUS_DETERMINED = "確定"
STATUS_UNRESOLVED = "未確定"
STATUS_OUT_OF_SCOPE = "対象外"

STAR_NUMBER_METHOD_SEXAGENARY_DAY = "sexagenary_day"
STAR_NUMBER_METHOD_FATE_NUMBER = "fate_number"
YEAR_BOUNDARY_JAN_1 = "jan_1"
YEAR_BOUNDARY_LICHUN = "lichun"


# ---------------------------------------------------------------------------
# 星数
# ---------------------------------------------------------------------------
def star_number_by_day(birth_date: date) -> int:
    """方式A (六十干支方式): 出生日の六十干支の番号を星数とする。

    甲子=1、乙丑=2、…、癸亥=60。出生日の民間暦日を基準とし、
    時刻による繰り上げはしない。
    """
    return day_cycle_index(birth_date) + 1


def star_number_by_fate_number(fate_number: int, birth_day: int) -> int:
    """方式B (運命数方式): 星数 = 運命数 - 1 + 出生日。

    61 以上なら 60 を引く (式: (((運命数 - 2 + 出生日) mod 60) + 1)
    で 1〜60 に正規化する)。運命数表そのものは保持せず、運命数は
    呼び出し側が表引きして入力する。
    """
    if not isinstance(fate_number, int) or fate_number < 1:
        raise ValueError(f"fate_number は 1 以上の整数です: {fate_number!r}")
    if not 1 <= birth_day <= 31:
        raise ValueError(f"birth_day は 1〜31 です: {birth_day!r}")
    return ((fate_number - 2 + birth_day) % 60) + 1


# ---------------------------------------------------------------------------
# 年の十二支・極性
# ---------------------------------------------------------------------------
def _year_branch_jan_1(year: int) -> str:
    """1 月 1 日年界での年の十二支 (1984 年 = 甲子年が基準)。"""
    return BRANCHES[(year - 4) % 12]


def birth_year_branch(birth_date: date, config: MeijutsuConfig) -> str:
    """出生年の十二支を、設定された年界で求める。

    "jan_1" (現行方式): グレゴリオ暦の年で決める。
    "lichun" (旧方式): 立春を年界とする。出生時刻は入力に無いため、
    その日の正午で代表させて立春前後を判定する。
    """
    if config.rokusei_year_boundary == YEAR_BOUNDARY_JAN_1:
        return _year_branch_jan_1(birth_date.year)
    dt = datetime.combine(birth_date, time(12, 0))
    return BRANCHES[year_cycle_index(dt, config.solar_term_backend) % 12]


def target_year_branch(target_year: int, config: MeijutsuConfig) -> str:
    """年運の対象年の十二支を、設定された年界で求める。

    "lichun" の場合は、その年の立春に始まる年の十二支 (年央の
    6 月 1 日正午で代表させて求める) を使う。
    """
    if config.rokusei_year_boundary == YEAR_BOUNDARY_JAN_1:
        return _year_branch_jan_1(target_year)
    dt = datetime(target_year, 6, 1, 12, 0)
    return BRANCHES[year_cycle_index(dt, config.solar_term_backend) % 12]


def polarity_of_branch(branch: str) -> str:
    """出生年の十二支の陰陽から極性を返す。

    子・寅・辰・午・申・戌 (陽) = プラス、丑・卯・巳・未・酉・亥
    (陰) = マイナス。十二支の index の偶奇と一致する。
    """
    if branch not in BRANCHES or len(branch) != 1:
        raise ValueError(f"unknown branch: {branch!r}")
    return POLARITY_PLUS if BRANCHES.index(branch) % 2 == 0 else POLARITY_MINUS


# ---------------------------------------------------------------------------
# 盤
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class UnresolvedEntry:
    """未確定・対象外の項目を理由付きで保持する型。"""

    item: str
    status: str                      # 未確定 / 対象外
    reason: str


def unresolved_items() -> tuple[UnresolvedEntry, ...]:
    """六星占術の未確定・対象外項目の一覧を返す。"""
    return tuple(
        UnresolvedEntry(item=e["item"], status=e["status"], reason=e["reason"])
        for e in UNRESOLVED_ITEMS
    )


@dataclass(frozen=True)
class RokuseiChart:
    """六星占術の基本判定 (星数・星人・極性・霊合星人)。

    基本判定は生年月日のみで決まる。出生時刻・出生地・性別は
    使っていない。
    """

    birth_date: date
    star_number: int
    star_number_method: str          # "sexagenary_day" / "fate_number"
    fate_number: int | None          # 方式B の入力 (方式A では None)
    day_pillar: str                  # 出生日の六十干支 (例: 辛未)
    day_cycle_index: int             # 0〜59 (甲子=0)
    star_person: str                 # 星人名 (例: 土星人)
    void_branches: tuple[str, str]   # その星人の空亡 (例: (戌, 亥))
    birth_year_branch: str           # 出生年の十二支
    polarity: str                    # "plus" / "minus"
    is_reigo: bool                   # 霊合星人かどうか
    reigo_sub_person: str | None     # 霊合の場合の対になる星人 (サブ)
    year_boundary: str               # "jan_1" / "lichun"
    solar_term_backend: str          # lichun 方式の節気バックエンド

    @property
    def polarity_label(self) -> str:
        return POLARITY_LABELS[self.polarity]

    @property
    def person_label(self) -> str:
        """「土星人－」のような星人と極性の表示。"""
        return f"{self.star_person}{POLARITY_MARKS[self.polarity]}"

    @property
    def stop_branch(self) -> str:
        """この星人・極性に対応する「停止」の出生年支。"""
        return stop_branch_of(self.star_person, self.polarity)


def build_rokusei_chart(
    birth_date: date,
    config: MeijutsuConfig | None = None,
    fate_number: int | None = None,
) -> RokuseiChart:
    """生年月日から六星占術の基本判定を作る。

    星数の方式は設定 (rokusei_star_number_method) に従う:
    - "sexagenary_day" (初期値): 出生日の六十干支番号から求める
    - "fate_number": 引数 fate_number (運命数表から引いた値) が
      必須。渡されなければ推測で埋めずエラーにする
    """
    if config is None:
        config = MeijutsuConfig()
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")

    method = config.rokusei_star_number_method
    day_index = day_cycle_index(birth_date)
    if method == STAR_NUMBER_METHOD_SEXAGENARY_DAY:
        star_number = day_index + 1
        used_fate_number = None
    elif method == STAR_NUMBER_METHOD_FATE_NUMBER:
        if fate_number is None:
            raise ValueError(
                "rokusei_star_number_method='fate_number' では運命数 "
                "(fate_number) の入力が必要です (運命数表は保持して"
                "いないため、推測で埋めません)"
            )
        star_number = star_number_by_fate_number(fate_number, birth_date.day)
        used_fate_number = fate_number
    else:  # config の検証で到達しないはず
        raise ValueError(f"unknown star number method: {method!r}")

    star_person, void = star_person_of(star_number)
    year_branch = birth_year_branch(birth_date, config)
    polarity = polarity_of_branch(year_branch)
    is_reigo = year_branch == stop_branch_of(star_person, polarity)
    return RokuseiChart(
        birth_date=birth_date,
        star_number=star_number,
        star_number_method=method,
        fate_number=used_fate_number,
        day_pillar=pillar_name(day_index),
        day_cycle_index=day_index,
        star_person=star_person,
        void_branches=void,
        birth_year_branch=year_branch,
        polarity=polarity,
        is_reigo=is_reigo,
        reigo_sub_person=REIGO_PAIRS[star_person] if is_reigo else None,
        year_boundary=config.rokusei_year_boundary,
        solar_term_backend=config.solar_term_backend,
    )


# ---------------------------------------------------------------------------
# 年運
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AnnualFortune:
    """対象年の年運 (12 周期の 1 つ)。"""

    target_year: int
    target_year_branch: str
    phase: str                       # 運気名 (例: 減退)
    phase_index: int                 # 0 (種子) 〜 11 (減退)
    category: str | None             # 殺界区分 (大殺界/中殺界/小殺界/None)

    @property
    def is_daisakkai(self) -> bool:
        return self.category == "大殺界"


@dataclass(frozen=True)
class BranchFortune:
    """十二支ごとの年運 (12 年分の早見)。"""

    branch: str
    phase: str
    category: str | None


def _phase_index(void_branches: tuple[str, str], polarity: str, branch: str) -> int:
    """空亡・極性と対象年の十二支から 12 周期の index を求める。

    マイナス: 空亡の第 1 支の年 = 陰影 (9)、第 2 支 = 停止 (10)、
    その次の支 = 減退 (11)、以後は 12 周期の順序どおり循環する。
    プラス: 空亡の第 1 支の前の支 = 陰影、第 1 支 = 停止、
    第 2 支 = 減退、以後は同様に循環する。
    """
    v1 = BRANCHES.index(void_branches[0])
    if polarity == POLARITY_MINUS:
        anchor = v1
    elif polarity == POLARITY_PLUS:
        anchor = (v1 - 1) % 12
    else:
        raise ValueError(f"unknown polarity: {polarity!r}")
    return (9 + (BRANCHES.index(branch) - anchor) % 12) % 12


def _config_for_chart(chart: RokuseiChart, config: MeijutsuConfig | None) -> MeijutsuConfig:
    if config is not None:
        return config
    return MeijutsuConfig(
        rokusei_year_boundary=chart.year_boundary,
        solar_term_backend=chart.solar_term_backend,
    )


def annual_fortune(
    chart: RokuseiChart,
    target_year: int,
    config: MeijutsuConfig | None = None,
) -> AnnualFortune:
    """対象年の年運を返す。

    対象年の十二支の取り方は、引数 config があればその年界設定、
    無ければ盤を作ったときの年界設定に従う。
    """
    cfg = _config_for_chart(chart, config)
    branch = target_year_branch(target_year, cfg)
    idx = _phase_index(chart.void_branches, chart.polarity, branch)
    phase, category = PHASES[idx]
    return AnnualFortune(
        target_year=target_year,
        target_year_branch=branch,
        phase=phase,
        phase_index=idx,
        category=category,
    )


def annual_fortune_table(
    chart: RokuseiChart,
) -> tuple[BranchFortune, ...]:
    """十二支 (子〜亥の順) ごとの年運の一覧を返す。"""
    result = []
    for branch in BRANCHES:
        idx = _phase_index(chart.void_branches, chart.polarity, branch)
        phase, category = PHASES[idx]
        result.append(BranchFortune(branch=branch, phase=phase, category=category))
    return tuple(result)


__all__ = [
    "STATUS_DETERMINED",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNRESOLVED",
    "AnnualFortune",
    "BranchFortune",
    "RokuseiChart",
    "UnresolvedEntry",
    "annual_fortune",
    "annual_fortune_table",
    "birth_year_branch",
    "build_rokusei_chart",
    "polarity_of_branch",
    "star_number_by_day",
    "star_number_by_fate_number",
    "target_year_branch",
    "unresolved_items",
    "void_branches_of",
]
