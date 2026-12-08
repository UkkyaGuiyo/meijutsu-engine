"""算命学の命式生成 (Phase 11): 陰占 (三柱 + 二十八元) / 陽占 (人体図) /
天中殺 / 異常干支。

設計原則 (E.L.I.S. 調査 #03 の裁定と本プロジェクトの作法):
- 算命学は出生時刻を使わない三柱方式 (年・月・日のみ)。境界は設定
  ``sanmei_boundary_policy`` で切り替える ― ``whole_civil_date`` (日付方式:
  年柱は立春の日付、月柱は節入り日で切替。算命学の基本) /
  ``astronomical_instant`` (四柱推命方式: 節入りの瞬間で判定)。
- 日柱は民用暦日で算出する。子初換日 (23時で日を進める処理) は出生時刻を
  入力しない算命学の標準処理へ持ち込まない。
- 欠落を推測で埋めない。``astronomical_instant`` で出生時刻が無く境界日に
  当たる場合は、年柱・月柱が一意に決まらないため明示エラーにする
  (正午などの代表値で代用しない)。
- 計算と解釈を分離する。本モジュールは三柱・選択蔵干・星の配置・
  特殊条件の成立判定までで、意味付け・吉凶は返さない。
- 四柱推命側の暦計算 (節気・日柱・五虎遁)・十神・十二運・空亡を再利用する。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time

from .. import solar_terms
from ..chart import _MONTH_STEM_START, day_cycle_index, month_cycle_index, year_cycle_index
from ..config import MeijutsuConfig
from ..constants import BRANCHES, STEMS, kongwang, pillar_name, twelve_stage
from ..derived import ten_god
from .constants import (
    ABNORMAL_ANGO,
    ABNORMAL_CATEGORY_ANGO,
    ABNORMAL_CATEGORY_NORMAL,
    ABNORMAL_NORMAL,
    DAY_RESIDENCE_PILLARS,
    DAY_SEAT_PILLARS,
    FOLLOWER_STAR_BY_STAGE,
    MAIN_STAR_BY_TEN_GOD,
    NIJUHACHIGEN_PROFILES,
    STEM_COMBINATION_PARTNER,
)


# ---------------------------------------------------------------------------
# 基礎関数 (対応表の適用)
# ---------------------------------------------------------------------------


def select_hidden_stem(branch: str, days_since_jie: int, profile: str = "takao") -> str:
    """二十八元で、地支 branch と節入りからの経過日数から蔵干を 1 つ選択する。

    days_since_jie は直前の節入り日を 0 日目とする 0 始まりの経過日数。
    表は算命学Stock 掲載の高尾学館方式 (二次資料。原典照合は未了)。
    朱学院方式 ("shugakuin") は数え方の境界表データが未確定のため
    未実装として明示的に拒否する。
    """
    if profile == "shugakuin":
        raise ValueError(
            "二十八元の朱学院方式 ('shugakuin') は未実装です "
            "(節入り日の数え方の境界表データが未確定のため)"
        )
    if profile not in NIJUHACHIGEN_PROFILES:
        raise ValueError(f"unknown nijuhachigen profile: {profile}")
    if days_since_jie < 0:
        raise ValueError(f"days_since_jie must be >= 0: {days_since_jie}")
    for start, end, stem in NIJUHACHIGEN_PROFILES[profile][branch]:
        if start <= days_since_jie and (end is None or days_since_jie <= end):
            return stem
    raise RuntimeError("unreachable")  # 表は全日数を覆う


def main_star(day_stem: str, target_stem: str) -> str:
    """十大主星: 日干 day_stem と対象干 target_stem の関係から主星名を返す。

    四柱推命の十神 (derived.ten_god) を算命学の名称へ変換する。
    """
    return MAIN_STAR_BY_TEN_GOD[ten_god(day_stem, target_stem)]


@dataclass(frozen=True)
class FollowerStar:
    star: str            # 十二大従星名
    energy_points: int   # エネルギー点
    twelve_stage: str    # 変換前の十二運名


def follower_star(day_stem: str, branch: str) -> FollowerStar:
    """十二大従星: 日干 day_stem と対象支 branch の関係から従星を返す。

    四柱推命の十二運 (constants.twelve_stage) を算命学の名称・点数へ変換する。
    """
    stage = twelve_stage(day_stem, branch)
    name, points = FOLLOWER_STAR_BY_STAGE[stage]
    return FollowerStar(star=name, energy_points=points, twelve_stage=stage)


def tenchusatsu_branches(cycle_index: int) -> tuple[str, str]:
    """干支インデックスが属する旬の天中殺 (空亡) の 2 支を返す。

    算命学の天中殺は四柱推命の空亡と同じ 2 支であり、既存実装
    (constants.kongwang) をそのまま使う (一致はテストで検証する)。
    """
    return kongwang(cycle_index)


def abnormal_category(pillar: str) -> str | None:
    """干支名 pillar が異常干支 (高尾系 13 種) に該当すれば分類名を返す。

    該当は記録するだけで、陰占・陽占の基本配置は変更しない。
    朱学院の 7 種は一覧が未確定 (甲午のみ確認) のため判定しない。
    """
    if pillar in ABNORMAL_NORMAL:
        return ABNORMAL_CATEGORY_NORMAL
    if pillar in ABNORMAL_ANGO:
        return ABNORMAL_CATEGORY_ANGO
    return None


# ---------------------------------------------------------------------------
# 陰占 (三柱)
# ---------------------------------------------------------------------------


@dataclass
class SanmeiPillar:
    position: str        # "year" / "month" / "day"
    name: str            # 例 "庚午"
    stem: str
    branch: str
    cycle_index: int
    hidden_stem: str     # 二十八元で選択した蔵干
    abnormal: str | None  # 異常干支の分類 (通常異常干支 / 暗合異常干支) または None

    def as_dict(self) -> dict:
        return {
            "position": self.position,
            "name": self.name,
            "stem": self.stem,
            "branch": self.branch,
            "cycle_index": self.cycle_index,
            "hidden_stem": self.hidden_stem,
            "abnormal": self.abnormal,
        }


def _make_pillar(position: str, cycle_index: int, days_since_jie: int, profile: str) -> SanmeiPillar:
    name = pillar_name(cycle_index)
    return SanmeiPillar(
        position=position,
        name=name,
        stem=name[0],
        branch=name[1],
        cycle_index=cycle_index % 60,
        hidden_stem=select_hidden_stem(name[1], days_since_jie, profile),
        abnormal=abnormal_category(name),
    )


# ---------------------------------------------------------------------------
# 陽占 (人体図)
# ---------------------------------------------------------------------------


@dataclass
class MainStarPlacement:
    position: str        # "head" / "chest" / "belly" / "left_hand" / "right_hand" / "right_shoulder"
    position_name: str   # 頭 / 胸 / 腹 / 左手 / 右手 / 右肩
    star: str            # 十大主星名
    ten_god: str         # 変換前の十神名
    target_stem: str     # 導出に使った対象干
    basis: str           # 導出根拠 (例 "日干×年干")

    def as_dict(self) -> dict:
        return {
            "position": self.position,
            "position_name": self.position_name,
            "star": self.star,
            "ten_god": self.ten_god,
            "target_stem": self.target_stem,
            "basis": self.basis,
        }


@dataclass
class FollowerStarPlacement:
    position: str        # "left_shoulder" / "right_foot" / "left_foot"
    position_name: str   # 左肩 / 右足 / 左足
    star: str            # 十二大従星名
    energy_points: int
    twelve_stage: str    # 変換前の十二運名
    target_branch: str   # 導出に使った対象支
    basis: str           # 導出根拠 (例 "日干×年支")

    def as_dict(self) -> dict:
        return {
            "position": self.position,
            "position_name": self.position_name,
            "star": self.star,
            "energy_points": self.energy_points,
            "twelve_stage": self.twelve_stage,
            "target_branch": self.target_branch,
            "basis": self.basis,
        }


@dataclass
class BodyChart:
    """陽占 (人体図)。固定配置の 8 星 + 任意の伴星 (右肩)。"""

    head: MainStarPlacement          # 頭: 日干×年干
    chest: MainStarPlacement         # 胸: 日干×月支の選択蔵干
    belly: MainStarPlacement         # 腹: 日干×月干
    left_hand: MainStarPlacement     # 左手: 日干×年支の選択蔵干
    right_hand: MainStarPlacement    # 右手: 日干×日支の選択蔵干
    left_shoulder: FollowerStarPlacement   # 左肩: 日干×年支
    right_foot: FollowerStarPlacement      # 右足: 日干×月支
    left_foot: FollowerStarPlacement       # 左足: 日干×日支
    companion: MainStarPlacement | None = None  # 伴星 (右肩)。設定で有効化した場合のみ

    def as_dict(self) -> dict:
        return {
            "head": self.head.as_dict(),
            "chest": self.chest.as_dict(),
            "belly": self.belly.as_dict(),
            "left_hand": self.left_hand.as_dict(),
            "right_hand": self.right_hand.as_dict(),
            "left_shoulder": self.left_shoulder.as_dict(),
            "right_foot": self.right_foot.as_dict(),
            "left_foot": self.left_foot.as_dict(),
            "companion": self.companion.as_dict() if self.companion else None,
        }


def _main_placement(position: str, position_name: str, day_stem: str,
                    target_stem: str, basis: str) -> MainStarPlacement:
    return MainStarPlacement(
        position=position,
        position_name=position_name,
        star=main_star(day_stem, target_stem),
        ten_god=ten_god(day_stem, target_stem),
        target_stem=target_stem,
        basis=basis,
    )


def _follower_placement(position: str, position_name: str, day_stem: str,
                        target_branch: str, basis: str) -> FollowerStarPlacement:
    f = follower_star(day_stem, target_branch)
    return FollowerStarPlacement(
        position=position,
        position_name=position_name,
        star=f.star,
        energy_points=f.energy_points,
        twelve_stage=f.twelve_stage,
        target_branch=target_branch,
        basis=basis,
    )


def _build_body_chart(year_p: SanmeiPillar, month_p: SanmeiPillar,
                      day_p: SanmeiPillar, config: MeijutsuConfig) -> BodyChart:
    day_stem = day_p.stem
    companion = None
    if config.sanmei_companion_star:
        partner = STEM_COMBINATION_PARTNER[year_p.stem]
        companion = _main_placement(
            "right_shoulder", "右肩", day_stem, partner,
            "日干×年干の干合相手 (伴星)",
        )
    return BodyChart(
        head=_main_placement("head", "頭", day_stem, year_p.stem, "日干×年干"),
        chest=_main_placement("chest", "胸", day_stem, month_p.hidden_stem,
                              "日干×月支蔵干 (二十八元選択)"),
        belly=_main_placement("belly", "腹", day_stem, month_p.stem, "日干×月干"),
        left_hand=_main_placement("left_hand", "左手", day_stem, year_p.hidden_stem,
                                  "日干×年支蔵干 (二十八元選択)"),
        right_hand=_main_placement("right_hand", "右手", day_stem, day_p.hidden_stem,
                                   "日干×日支蔵干 (二十八元選択)"),
        left_shoulder=_follower_placement("left_shoulder", "左肩", day_stem,
                                          year_p.branch, "日干×年支"),
        right_foot=_follower_placement("right_foot", "右足", day_stem,
                                       month_p.branch, "日干×月支"),
        left_foot=_follower_placement("left_foot", "左足", day_stem,
                                      day_p.branch, "日干×日支"),
        companion=companion,
    )


# ---------------------------------------------------------------------------
# 天中殺
# ---------------------------------------------------------------------------


@dataclass
class TenchusatsuResult:
    day_pair: tuple[str, str]    # 日干支の旬の天中殺 2 支
    year_pair: tuple[str, str]   # 年干支の旬の天中殺 2 支
    # core (基本型)
    birth_year: bool    # 生年天中殺: 日干支の天中殺に年支が含まれる
    birth_month: bool   # 生月天中殺: 日干支の天中殺に月支が含まれる
    # extended (拡張型)
    birth_day: bool     # 生日天中殺: 年干支の天中殺に日支が含まれる
    day_seat: bool      # 日座天中殺: 日干支が甲戌または乙亥
    day_residence: bool  # 日居天中殺: 日干支が甲辰または乙巳
    gokan: bool         # 互換天中殺: 生年かつ生日
    same: bool          # 同中殺: 年干支と日干支の天中殺が同じ
    double: bool        # 宿命二中殺: 生年かつ生月
    full: bool          # 全中殺: 生年・生月・日座が成立

    def as_dict(self) -> dict:
        return {
            "day_pair": list(self.day_pair),
            "year_pair": list(self.year_pair),
            "core": {
                "生年天中殺": self.birth_year,
                "生月天中殺": self.birth_month,
            },
            "extended": {
                "生日天中殺": self.birth_day,
                "日座天中殺": self.day_seat,
                "日居天中殺": self.day_residence,
                "互換天中殺": self.gokan,
                "同中殺": self.same,
                "宿命二中殺": self.double,
                "全中殺": self.full,
            },
        }


def detect_tenchusatsu(year_p: SanmeiPillar, month_p: SanmeiPillar,
                       day_p: SanmeiPillar) -> TenchusatsuResult:
    """宿命天中殺を判定する。基本型 (core) と拡張型 (extended) を分けて返す。

    出生時刻を使わない標準方式のため、生時天中殺は算出しない (対象外)。
    """
    day_pair = tenchusatsu_branches(day_p.cycle_index)
    year_pair = tenchusatsu_branches(year_p.cycle_index)
    birth_year = year_p.branch in day_pair
    birth_month = month_p.branch in day_pair
    birth_day = day_p.branch in year_pair
    day_seat = day_p.name in DAY_SEAT_PILLARS
    day_residence = day_p.name in DAY_RESIDENCE_PILLARS
    return TenchusatsuResult(
        day_pair=day_pair,
        year_pair=year_pair,
        birth_year=birth_year,
        birth_month=birth_month,
        birth_day=birth_day,
        day_seat=day_seat,
        day_residence=day_residence,
        gokan=birth_year and birth_day,
        same=set(day_pair) == set(year_pair),
        double=birth_year and birth_month,
        full=birth_year and birth_month and day_seat,
    )


# ---------------------------------------------------------------------------
# 命式の組み立て
# ---------------------------------------------------------------------------


@dataclass
class SanmeiChart:
    year_pillar: SanmeiPillar
    month_pillar: SanmeiPillar
    day_pillar: SanmeiPillar
    body_chart: BodyChart
    tenchusatsu: TenchusatsuResult
    days_since_jie: int     # 直前の節入り日からの経過日数 (0 始まり)
    jie_date: date          # 直前の節入り日
    config: MeijutsuConfig
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "year": self.year_pillar.as_dict(),
            "month": self.month_pillar.as_dict(),
            "day": self.day_pillar.as_dict(),
            "body_chart": self.body_chart.as_dict(),
            "tenchusatsu": self.tenchusatsu.as_dict(),
            "days_since_jie": self.days_since_jie,
            "jie_date": self.jie_date.isoformat(),
            "boundary_policy": self.config.sanmei_boundary_policy,
            "hidden_stem_profile": self.config.sanmei_hidden_stem_profile,
            "companion_star": self.config.sanmei_companion_star,
            "solar_term_backend": solar_terms.active_backend(self.config.solar_term_backend),
            "notes": self.notes,
        }


def _cycle_index_for(stem_idx: int, branch_idx: int) -> int:
    for i in range(60):
        if i % 10 == stem_idx and i % 12 == branch_idx:
            return i
    raise RuntimeError("unreachable")


def _pillars_by_date(birth: date, backend: str) -> tuple[int, int, int, int, date]:
    """日付方式 (whole_civil_date) で (年柱, 月柱, 日柱, 経過日数, 節入り日) を返す。

    年柱は立春の「日付」で、月柱は節入りの「日付」で切り替える
    (節入り日になった時点で新しい月・新しい年)。
    """
    probe = datetime(birth.year, birth.month, birth.day, 12, 0)
    jie_instant = None
    month_branch_idx = None
    for instant, branch_idx in solar_terms.term_instants_around(probe, backend):
        if instant.date() <= birth:
            jie_instant, month_branch_idx = instant, branch_idx
        else:
            break
    if jie_instant is None:  # 理論上到達しない
        raise RuntimeError("no jie term found before birth date")
    jie_date = jie_instant.date()

    lichun_date = solar_terms.lichun_instant(birth.year, backend).date()
    y_eff = birth.year if birth >= lichun_date else birth.year - 1
    year_idx = (y_eff - 4) % 60

    months_from_yin = (month_branch_idx - 2) % 12
    month_stem_idx = (_MONTH_STEM_START[year_idx % 10] + months_from_yin) % 10
    month_idx = _cycle_index_for(month_stem_idx, month_branch_idx)

    day_idx = day_cycle_index(birth)
    days = (birth - jie_date).days
    return year_idx, month_idx, day_idx, days, jie_date


def _pillars_by_instant(dt: datetime, backend: str) -> tuple[int, int, int, int, date]:
    """瞬間方式 (astronomical_instant) で (年柱, 月柱, 日柱, 経過日数, 節入り日) を返す。

    年柱・月柱は四柱推命と同じ節入りの瞬間で判定する。日柱は民用暦日
    (子初換日を持ち込まない)。
    """
    year_idx = year_cycle_index(dt, backend)
    month_idx = month_cycle_index(dt, year_idx % 10, backend)
    jie_instant, _ = solar_terms.current_jie(dt, backend)
    day_idx = day_cycle_index(dt.date())
    days = (dt.date() - jie_instant.date()).days
    return year_idx, month_idx, day_idx, days, jie_instant.date()


def build_sanmei_chart(
    birth_date: date,
    birth_time: time | None = None,
    config: MeijutsuConfig | None = None,
) -> SanmeiChart:
    """算命学の命式 (陰占 + 陽占 + 天中殺 + 異常干支) を構築する。

    birth_time は境界ポリシー ``astronomical_instant`` の場合にのみ使う
    (節入りの瞬間との比較)。``whole_civil_date`` (初期値) では使わない。
    ``astronomical_instant`` で birth_time が None かつ出生日が境界日
    (立春・節入りの日) に当たる場合は、年柱・月柱が一意に決まらないため
    ValueError を送出する (代表時刻で代用しない)。
    """
    config = config or MeijutsuConfig()
    notes: list[str] = []

    backend_used = solar_terms.active_backend(config.solar_term_backend)
    if backend_used == "sxtwl":
        notes.append("節気計算バックエンド: sxtwl (高精度)")
    else:
        notes.append(
            "節気計算バックエンド: approx (低精度近似。節入り時刻に±30分程度の"
            "誤差があり得るため、節入り日前後の出生では年柱・月柱が誤る可能性がある)"
        )
    notes.append("算命学は出生時刻を使わない三柱方式 (時柱なし)")

    if config.sanmei_boundary_policy == "whole_civil_date":
        if birth_time is not None:
            notes.append(
                "境界ポリシー whole_civil_date (日付方式) のため、出生時刻は計算に使用していない"
            )
        year_idx, month_idx, day_idx, days, jie_date = _pillars_by_date(
            birth_date, config.solar_term_backend
        )
    else:  # astronomical_instant
        notes.append("日柱は民用暦日で算出 (子初換日は算命学の標準処理に持ち込まない)")
        if birth_time is not None:
            dt = datetime.combine(birth_date, birth_time)
            year_idx, month_idx, day_idx, days, jie_date = _pillars_by_instant(
                dt, config.solar_term_backend
            )
        else:
            start = _pillars_by_instant(
                datetime.combine(birth_date, time(0, 0)), config.solar_term_backend
            )
            end = _pillars_by_instant(
                datetime.combine(birth_date, time(23, 59, 59)), config.solar_term_backend
            )
            if start[0] != end[0] or start[1] != end[1]:
                raise ValueError(
                    "境界ポリシー astronomical_instant では、この出生日は立春・節入りの"
                    "境界日に当たり、出生時刻が無いと年柱・月柱が一意に決まらない。"
                    "出生時刻を指定するか、境界ポリシー whole_civil_date を使うこと"
                    " (代表時刻での代用はしない)"
                )
            year_idx, month_idx, day_idx, days, jie_date = end
            notes.append(
                "出生時刻不明だが境界日には当たらないため、年柱・月柱は一意に確定できる"
            )

    profile = config.sanmei_hidden_stem_profile
    year_p = _make_pillar("year", year_idx, days, profile)
    month_p = _make_pillar("month", month_idx, days, profile)
    day_p = _make_pillar("day", day_idx, days, profile)

    return SanmeiChart(
        year_pillar=year_p,
        month_pillar=month_p,
        day_pillar=day_p,
        body_chart=_build_body_chart(year_p, month_p, day_p, config),
        tenchusatsu=detect_tenchusatsu(year_p, month_p, day_p),
        days_since_jie=days,
        jie_date=jie_date,
        config=config,
        notes=notes,
    )
