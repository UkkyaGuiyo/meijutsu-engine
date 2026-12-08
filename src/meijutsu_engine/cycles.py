"""Phase 3 ― 運勢周期エンジン: 大運・流年・流月・流日 (L2 展開の続き)。

仕様: notes/elis_spec_01_shichusuimei_summary.md §4
- 大運の順逆 (確度A): 陽年男・陰年女 = 順行、陰年男・陽年女 = 逆行。
  年干の陰陽は「年干」が陽か陰かで判定する (年柱の干)。
- 起運年齢 (確度B・設定化): 三日一歳法 ("three_day") / 期間比例法
  ("jie_interval_proportional_10y") を
  MeijutsuConfig.luck_start_method で切り替える。
- 大運1運の期間は10年 (子平法の標準定義)。
- 流年は立春切替、流月は12節切替、流日は日柱周期で、それぞれ本命式と
  同じ L1 規則で干支を出す。本命式との関係 (十神) は既存 derived の
  ten_god を再利用するに留め、解釈 (L4) はここでは作らない。

期間比例法について (E.L.I.S. 確認済み・訂正あり):
当実装の計算解釈は正しいことが確認された。計算式は維持する。
  J0 = 出生を挟む前節の瞬間、J1 = 次節の瞬間、B = 出生瞬間 とすると
  分母は J1 − J0 (その節月自体の長さ、29〜32日で変動) で、
  順行: Age = 10 × (J1 − B) / (J1 − J0)
  逆行: Age = 10 × (B − J0) / (J1 − J0)
訂正: この方式は古典の三日一歳法ではない。現代の FateTell 公開計算仕様に
明記された現代方式である。古典方式は三日一歳法 (典拠: 淵海子平・三命通会)。
したがって本方式の内部名は `jie_interval_proportional_10y` とし、
古典的典拠は「なし・未確認」と記録する。現代の参照実装は FateTell 公開
仕様。三日一歳法とは独立した計算プロファイルとして区別する
(旧名 `proportional` は後方互換 alias。config 側で正規名へ正規化される)。

内部計算と表示変換の分離: 起運年齢の内部計算は両方式とも秒単位の
実時間 (timedelta.total_seconds()) で行い、表示用の年齢→暦日変換は
_add_age に分離している (表示側の近似は内部計算の精度を主張しない)。

未確定事項: 節入り瞬間と出生瞬間が完全一致する場合の特別処理は
確定できない。数式どおり 0年／10年 を採用するかは独立したテスト項目
として残す (本モジュールでは勝手に境界規則を作らない)。
README と仕様要約にも「未確定・要テスト項目」として明記する。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from . import solar_terms
from .chart import Pillar, _make_pillar, build_chart, day_cycle_index, month_cycle_index, year_cycle_index
from .config import MeijutsuConfig
from .constants import STEMS, STEM_YANG
from .derived import ten_god

_SEX_ALIASES = {"male": "male", "男": "male", "female": "female", "女": "female"}


def normalize_sex(sex: str) -> str:
    """性別表記を "male" / "female" に正規化する (大運の順逆判定用)。"""
    try:
        return _SEX_ALIASES[sex]
    except KeyError:
        raise ValueError(f"unknown sex: {sex!r} (expected 'male'/'female'/'男'/'女')") from None


def luck_direction(year_stem: str, sex: str) -> str:
    """大運の順逆を返す: "forward" (順行) / "backward" (逆行)。確度A。

    陽年男・陰年女 = 順行、陰年男・陽年女 = 逆行 (仕様 §4)。
    """
    yang = STEM_YANG[STEMS.index(year_stem)]
    male = normalize_sex(sex) == "male"
    return "forward" if yang == male else "backward"


def _add_age(birth: datetime, age_years: float) -> datetime:
    """出生日時に年齢 (年・小数) を暦の上で加算した日時を返す。

    整数年は年単位、小数部は月 (1/12年) と日に分解する近似変換。
    起運「日」の提示用であり、時刻精度を主張するものではない。
    """
    years = int(age_years)
    frac = age_years - years
    months = int(frac * 12)
    days = round((frac * 12 - months) * 30.4375)  # 平均月長
    y = birth.year + years
    m = birth.month + months
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    base = birth.replace(year=y, month=m)
    return base + timedelta(days=days)


@dataclass
class LuckPillar:
    """大運1運分。"""

    index: int            # 0 = 最初の大運
    cycle_index: int
    name: str
    stem: str
    branch: str
    ten_god: str          # 本命式の日主に対する十神 (derived 再利用)
    start_age_years: float
    start_date: date
    end_date: date        # 次の大運の開始日 (この運の最終日はその前日)

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "name": self.name,
            "stem": self.stem,
            "branch": self.branch,
            "cycle_index": self.cycle_index,
            "ten_god": self.ten_god,
            "start_age_years": round(self.start_age_years, 4),
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
        }


@dataclass
class DaYun:
    direction: str                 # "forward" / "backward"
    start_method: str              # "three_day" / "jie_interval_proportional_10y"
                                   # (旧名 "proportional" は config で正規名へ正規化済み)
    start_age_years: float         # 起運年齢
    start_datetime: datetime       # 起運日時 (近似変換・提示用)
    pillars: list[LuckPillar]
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "direction": self.direction,
            "start_method": self.start_method,
            "start_age_years": round(self.start_age_years, 4),
            "start_datetime": self.start_datetime.isoformat(),
            "pillars": [p.as_dict() for p in self.pillars],
            "notes": self.notes,
        }


def build_da_yun(
    birth_date: date,
    birth_time: time | None,
    sex: str,
    config: MeijutsuConfig | None = None,
    count: int = 10,
) -> DaYun:
    """大運列を構築する。

    - 順逆: 年干の陰陽 × 性別 (luck_direction)。
    - 干支列: 月柱から順行は +1、逆行は -1 ずつ進め、1運10年とする。
    - 起運年齢: config.luck_start_method で切替。内部計算は両方式とも
      秒単位の実時間で行い、表示用の年齢変換 (_add_age) と分離する。
      - three_day (三日一歳法): 対象節までの実時間 ÷ 3日 を年齢とする。
        古典方式 (典拠: 淵海子平・三命通会)。
      - jie_interval_proportional_10y (期間比例法): 出生を挟む前節 J0 →
        次節 J1 の実期間を10年に対応させた比例換算。順行は
        10 × (J1 − B) / (J1 − J0)、逆行は 10 × (B − J0) / (J1 − J0)。
        現代方式 (参照実装: FateTell 公開計算仕様) で、古典的典拠は
        なし・未確認。三日一歳法とは独立した計算プロファイル
        (モジュール冒頭の注記を参照)。旧名 "proportional" は
        後方互換 alias として config 側で本名へ正規化される。
      対象節は順行なら次の節、逆行なら直前の節。
    - birth_time が None の場合は正午を代表値として計算し、その旨と
      「起運年齢は日単位の近似である」ことを notes に明示する
      (時刻を補完したことにしない、仕様 §6)。
    """
    config = config or MeijutsuConfig()
    notes: list[str] = []
    chart = build_chart(birth_date, birth_time, config)
    direction = luck_direction(chart.year_pillar.stem, sex)

    if birth_time is None:
        notes.append(
            "出生時刻不明: 起運計算は当日の正午を代表値としており、"
            "起運年齢は日単位の近似 (補完ではない)。"
        )
        birth_dt = datetime.combine(birth_date, time(12, 0))
    else:
        birth_dt = datetime.combine(birth_date, birth_time)

    backend = config.solar_term_backend
    (prev_instant, _), (next_instant, _) = solar_terms.previous_next_jie(birth_dt, backend)
    if direction == "forward":
        delta = next_instant - birth_dt
        span = next_instant - prev_instant
    else:
        delta = birth_dt - prev_instant
        span = next_instant - prev_instant

    if config.luck_start_method == "three_day":
        # 三日一歳法 (古典方式): 3日 = 1歳。内部計算は秒単位の実時間で
        # 行い、端数も年齢に含める (表示変換は _add_age 側に分離)。
        start_age = delta.total_seconds() / (3 * 86400.0)
    elif config.luck_start_method == "jie_interval_proportional_10y":
        # 期間比例法 (現代方式・参照実装は FateTell 公開仕様、古典的典拠は
        # なし・未確認): 節間 J0→J1 の実期間を10歳に対応させる比例換算。
        # 内部計算は秒単位の実時間 (delta / span とも total_seconds)。
        # 注: 節入り瞬間と出生瞬間が完全一致する場合の特別処理は未確定
        # (要テスト項目)。ここでは特別な境界規則を追加しない。
        start_age = (delta.total_seconds() / span.total_seconds()) * 10.0 if span.total_seconds() > 0 else 0.0
    else:  # config の検証で到達しない
        raise ValueError(f"unknown luck_start_method: {config.luck_start_method}")

    start_dt = _add_age(birth_dt, start_age)
    step = 1 if direction == "forward" else -1
    month_idx = chart.month_pillar.cycle_index
    day_stem = chart.day_pillar.stem

    pillars: list[LuckPillar] = []
    for i in range(count):
        cyc = (month_idx + step * (i + 1)) % 60
        p = _make_pillar(cyc, day_stem, config.zanggan_profile)
        age_i = start_age + 10.0 * i
        s_i = _add_age(birth_dt, age_i)
        e_i = _add_age(birth_dt, age_i + 10.0)
        pillars.append(
            LuckPillar(
                index=i,
                cycle_index=cyc,
                name=p.name,
                stem=p.stem,
                branch=p.branch,
                ten_god=ten_god(day_stem, p.stem),
                start_age_years=age_i,
                start_date=s_i.date(),
                end_date=e_i.date(),
            )
        )

    return DaYun(
        direction=direction,
        start_method=config.luck_start_method,
        start_age_years=start_age,
        start_datetime=start_dt,
        pillars=pillars,
        notes=notes,
    )


# ---------------------------------------------------------------------------
# 流年・流月・流日 (本命式と同じ L1 規則で干支を出す)
# ---------------------------------------------------------------------------


def _finish_pillar(cycle_index: int, day_stem: str | None, profile: str) -> Pillar:
    p = _make_pillar(cycle_index, day_stem, profile)
    if day_stem:
        p.ten_god = ten_god(day_stem, p.stem)
        from .constants import twelve_stage

        p.twelve_stage = twelve_stage(day_stem, p.branch)
    return p


def flow_year_pillar(dt: datetime, day_stem: str | None = None,
                     config: MeijutsuConfig | None = None) -> Pillar:
    """流年: dt を含む命術年 (立春切替) の年柱を返す。"""
    config = config or MeijutsuConfig()
    idx = year_cycle_index(dt, config.solar_term_backend)
    return _finish_pillar(idx, day_stem, config.zanggan_profile)


def flow_month_pillar(dt: datetime, day_stem: str | None = None,
                      config: MeijutsuConfig | None = None) -> Pillar:
    """流月: dt を含む節月の月柱を返す (12節切替、五虎遁は流年の年干で引く)。"""
    config = config or MeijutsuConfig()
    year_idx = year_cycle_index(dt, config.solar_term_backend)
    idx = month_cycle_index(dt, year_idx % 10, config.solar_term_backend)
    return _finish_pillar(idx, day_stem, config.zanggan_profile)


def flow_day_pillar(d: date, day_stem: str | None = None,
                    config: MeijutsuConfig | None = None) -> Pillar:
    """流日: 日付 d の日柱を返す (日柱周期そのまま)。"""
    config = config or MeijutsuConfig()
    idx = day_cycle_index(d)
    return _finish_pillar(idx, day_stem, config.zanggan_profile)


def flow_pillars(dt: datetime, day_stem: str | None = None,
                 config: MeijutsuConfig | None = None) -> dict[str, Pillar]:
    """日時 dt の流年・流月・流日をまとめて返す。"""
    return {
        "year": flow_year_pillar(dt, day_stem, config),
        "month": flow_month_pillar(dt, day_stem, config),
        "day": flow_day_pillar(dt.date(), day_stem, config),
    }
