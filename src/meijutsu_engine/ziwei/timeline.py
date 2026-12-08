"""紫微斗数の時間軸 (Phase 8: 大限・流年・流月・層別四化)。

設計原則 (命盤生成と共通):
- 流派分岐は MeijutsuConfig の ziwei_* 設定を経由する。
- 計算と解釈は分離する。本モジュールは大限の配分、流年・流月の宮位、
  層別四化の発生記録だけを行い、重なりの吉凶評価などは返さない。
- 流年・流月は本命盤を書き換えないレイヤーとして生成する
  (本命盤の星配置は出生時に決まった位置を維持する。E.L.I.S. 仕様 #02 §2-3)。
- 欠落を推測で埋めない。性別が未指定の場合は大限の順逆が決まらないため、
  大限は判定不能として明示する。
- 層別四化は発生元の層ごとに保持し、同じ星・同じ宮に重なっても
  一つに統合しない (E.L.I.S. 仕様 #02 §2-5)。

出典仕様: notes/elis_research_02_ziwei.md (E.L.I.S. 調査 #02 §2)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..constants import BRANCHES, STEMS
from . import constants as Z
from .chart import ZiweiChart, palace_stem_index, sihua_for_year_stem

# 陽干 (甲丙戊庚壬)。干 index の偶数側。
YANG_STEMS = frozenset({0, 2, 4, 6, 8})

AGE_SYSTEM_NOTE = (
    "年齢は虚歳基準 (出生年を1歳とし、農暦新年を迎えるたびに加算する)。"
    "満年齢ではない"
)


# ---------------------------------------------------------------------------
# 大限
# ---------------------------------------------------------------------------


def da_xian_direction(year_stem: str, sex: str) -> str:
    """大限の順逆: "forward" / "reverse"。

    forward = (男性 AND 陽年干) OR (女性 AND 陰年干)。
    sex は "male" / "female" のみ受け付ける (それ以外は ValueError)。
    """
    if sex not in ("male", "female"):
        raise ValueError(f"sex must be 'male' or 'female': {sex!r}")
    yang = STEMS.index(year_stem) in YANG_STEMS
    forward = (sex == "male") == yang
    return "forward" if forward else "reverse"


@dataclass
class DaXianPeriod:
    """一つの大限 (10年間)。年齢は虚歳基準。"""

    index: int            # 0 = 第一大限
    branch_index: int     # 大限命宮の地支 index
    stem_index: int       # 大限命宮の宮干 index (本命盤の宮干)
    palace_name: str      # 本命盤での宮名 (命宮・兄弟宮・...)
    start_age: int        # 虚歳
    end_age: int          # 虚歳

    @property
    def branch(self) -> str:
        return BRANCHES[self.branch_index]

    @property
    def stem(self) -> str:
        return STEMS[self.stem_index]

    @property
    def pillar_name(self) -> str:
        return self.stem + self.branch

    def as_dict(self) -> dict:
        return {
            "index": self.index,
            "palace_name": self.palace_name,
            "branch": self.branch,
            "stem": self.stem,
            "pillar": self.pillar_name,
            "start_age": self.start_age,
            "end_age": self.end_age,
            "age_system": "虚歳",
        }


def da_xian_periods(ming_branch_index: int, bureau: int, forward: bool,
                    year_stem_index: int) -> list[DaXianPeriod]:
    """12大限の配分 (純粋計算)。

    第一大限は命宮から始まり、開始年齢 = 五行局数 (虚歳)。一宮10年で、
    順行なら地支の順方向 (index +1) へ、逆行なら逆方向 (index -1) へ進む。
    十二宮の配置方向 (命宮から逆行配置) と大限の進行方向は別物であり、
    ここでは地支 index の増減として直接処理する。
    宮干は本命盤の宮干 (生年干からの五虎遁) をそのまま使う。
    """
    periods: list[DaXianPeriod] = []
    step = 1 if forward else -1
    for k in range(12):
        b = (ming_branch_index + step * k) % 12
        start = bureau + 10 * k
        periods.append(DaXianPeriod(
            index=k,
            branch_index=b,
            stem_index=palace_stem_index(year_stem_index, b),
            palace_name=Z.PALACE_NAMES[(ming_branch_index - b) % 12],
            start_age=start,
            end_age=start + 9,
        ))
    return periods


@dataclass
class DaXianResult:
    """大限の展開結果。性別未指定の場合は determined=False で返る。"""

    determined: bool
    direction: str | None          # "forward" / "reverse"
    start_age: int | None          # 第一大限の開始年齢 (虚歳)
    periods: list[DaXianPeriod] = field(default_factory=list)
    undetermined_reason: str | None = None
    notes: list[str] = field(default_factory=list)

    def period_at_age(self, nominal_age: int) -> DaXianPeriod | None:
        """虚歳年齢が属する大限を返す。範囲外 (第一大限開始前・12大限の
        終了後) は None (童限等の扱いは仕様未確定のため作らない)。"""
        for p in self.periods:
            if p.start_age <= nominal_age <= p.end_age:
                return p
        return None

    def as_dict(self) -> dict:
        return {
            "determined": self.determined,
            "direction": self.direction,
            "start_age": self.start_age,
            "age_system": "虚歳",
            "periods": [p.as_dict() for p in self.periods],
            "undetermined_reason": self.undetermined_reason,
            "notes": self.notes,
        }


def build_da_xian(chart: ZiweiChart, sex: str | None) -> DaXianResult:
    """命盤から大限を展開する。

    sex が None の場合は順逆が決まらないため、推測で埋めず
    determined=False (periods は空) で返す。不正な sex 文字列は ValueError。
    """
    if sex is None:
        return DaXianResult(
            determined=False,
            direction=None,
            start_age=None,
            periods=[],
            undetermined_reason="性別未指定のため大限の順逆が決まらない (判定不能)",
            notes=[AGE_SYSTEM_NOTE, "性別が指定されれば順逆と全12大限が決まる"],
        )
    direction = da_xian_direction(chart.year_stem, sex)  # 不正な sex は ValueError
    forward = direction == "forward"
    periods = da_xian_periods(
        chart.ming_gong_branch, chart.bureau, forward, STEMS.index(chart.year_stem)
    )
    return DaXianResult(
        determined=True,
        direction=direction,
        start_age=chart.bureau,
        periods=periods,
        notes=[
            AGE_SYSTEM_NOTE,
            f"順逆: {direction} (生年干 {chart.year_stem} の陰陽 × 性別 {sex} による)",
            f"第一大限は命宮 ({BRANCHES[chart.ming_gong_branch]}) から開始、開始年齢は五行局数 = {chart.bureau}歳 (虚歳)",
        ],
    )


# ---------------------------------------------------------------------------
# 流年レイヤー (本命盤を書き換えない)
# ---------------------------------------------------------------------------


@dataclass
class AnnualLayer:
    """流年レイヤー。本命盤とは別オブジェクトで、本命盤を変更しない。"""

    year: int               # 西暦年 (干支は (year - 4) mod 60 で決まる)
    year_stem: str
    year_branch: str
    ming_branch_index: int  # 流年命宮の地支 index (= 太歳地支)
    palace_names: dict[int, str]  # 地支 index -> 流年での宮名 (役割名)

    @property
    def year_branch_index(self) -> int:
        return BRANCHES.index(self.year_branch)

    def palace_name_at(self, branch_index: int) -> str:
        return self.palace_names[branch_index]

    def as_dict(self) -> dict:
        return {
            "year": self.year,
            "year_stem": self.year_stem,
            "year_branch": self.year_branch,
            "ming_gong": BRANCHES[self.ming_branch_index],
            "palace_names": {BRANCHES[b]: name for b, name in self.palace_names.items()},
        }


def build_annual_layer(chart: ZiweiChart, year: int) -> AnnualLayer:
    """指定した西暦年の流年レイヤーを生成する。

    流年命宮はその年の太歳地支が位置する宮。十二宮の役割名は流年命宮を
    起点に本命盤と同じ順序 (命宮から地支の逆方向) で再配置する。
    本命盤の星は再配置せず、本オブジェクトにも星は持たない。
    chart は読み取るだけで変更しない。
    """
    cycle = (year - 4) % 60
    stem = STEMS[cycle % 10]
    branch_idx = cycle % 12
    names = {b: Z.PALACE_NAMES[(branch_idx - b) % 12] for b in range(12)}
    return AnnualLayer(
        year=year,
        year_stem=stem,
        year_branch=BRANCHES[branch_idx],
        ming_branch_index=branch_idx,
        palace_names=names,
    )


# ---------------------------------------------------------------------------
# 流月レイヤー (斗君)
# ---------------------------------------------------------------------------


def dou_jun_branch(annual_branch_index: int, effective_birth_month: int,
                   hour_branch_index: int) -> int:
    """斗君の地支 index (純粋計算)。

    斗君 = (流年支 - (出生月 - 1) + 出生時辰) mod 12。
    出生月は採用中の閏月ルールを適用した有効月番号を使うこと
    (chart.effective_lunar_month)。
    """
    return (annual_branch_index - (effective_birth_month - 1) + hour_branch_index) % 12


@dataclass
class MonthlyLayer:
    """ある流年の・ある農暦月の流月レイヤー。本命盤を変更しない。"""

    annual: AnnualLayer
    month: int                       # 農暦月 (1-12)
    dou_jun_branch_index: int        # 斗君 (流年正月の流月命宮)
    ming_branch_index: int           # 当月の流月命宮の地支 index
    palace_names: dict[int, str]     # 地支 index -> 流月での宮名 (役割名)

    def palace_name_at(self, branch_index: int) -> str:
        return self.palace_names[branch_index]

    def as_dict(self) -> dict:
        return {
            "year": self.annual.year,
            "month": self.month,
            "dou_jun": BRANCHES[self.dou_jun_branch_index],
            "ming_gong": BRANCHES[self.ming_branch_index],
            "palace_names": {BRANCHES[b]: name for b, name in self.palace_names.items()},
        }


def build_monthly_layer(chart: ZiweiChart, annual: AnnualLayer, month: int) -> MonthlyLayer:
    """流月レイヤーを生成する。流月命宮は斗君から正月を起点に順行し、
    一月一宮ずつ進む (地支 index の順方向)。宮の役割名は流月命宮を起点に
    本命盤と同じ順序で付ける。chart は読み取るだけで変更しない。

    流日・流時は本フェーズでは実装しない (README の残件)。
    """
    if not 1 <= month <= 12:
        raise ValueError(f"month must be 1..12: {month}")
    dj = dou_jun_branch(annual.year_branch_index, chart.effective_lunar_month,
                        chart.hour_branch_index)
    ming = (dj + (month - 1)) % 12
    names = {b: Z.PALACE_NAMES[(ming - b) % 12] for b in range(12)}
    return MonthlyLayer(
        annual=annual,
        month=month,
        dou_jun_branch_index=dj,
        ming_branch_index=ming,
        palace_names=names,
    )


# ---------------------------------------------------------------------------
# 層別四化 (発生元ごとに保持し、統合しない)
# ---------------------------------------------------------------------------


@dataclass
class SihuaEvent:
    """四化の発生イベント1件。層・基準干・対象星・落宮を保持する。"""

    layer: str                # "natal" (生年) / "da_xian" (大限) / "annual" (流年)
    basis: str                # 基準の種別: "birth_year_stem" / "da_xian_palace_stem" /
                              # "annual_year_stem" / "annual_ming_palace_stem"
    basis_stem: str           # 基準となった天干
    kind: str                 # 化禄 / 化権 / 化科 / 化忌
    star: str                 # 対象星
    palace_branch_index: int | None   # 落宮 (本命盤での地支 index)。対象星が盤上に無い場合は None
    palace_name: str | None           # 落宮の本命盤での宮名
    context: dict = field(default_factory=dict)  # 大限の index・年齢範囲、流年の年 など

    @property
    def palace_branch(self) -> str | None:
        return BRANCHES[self.palace_branch_index] if self.palace_branch_index is not None else None

    def as_dict(self) -> dict:
        return {
            "layer": self.layer,
            "basis": self.basis,
            "basis_stem": self.basis_stem,
            "kind": self.kind,
            "star": self.star,
            "palace_branch": self.palace_branch,
            "palace_name": self.palace_name,
            "context": self.context,
        }


def _events_for_stem(chart: ZiweiChart, layer: str, basis: str, basis_stem: str,
                     context: dict) -> list[SihuaEvent]:
    """基準干から四化イベント (4件) を作る。対応表は命盤生成時と同じ
    プロファイル (config.ziwei_sihua_profile) を全層で使う
    (層の違いは参照する天干の違いだけ。E.L.I.S. 仕様 #02 §2-5)。"""
    table = sihua_for_year_stem(basis_stem, chart.config.ziwei_sihua_profile)
    events: list[SihuaEvent] = []
    for kind in Z.SIHUA_KINDS:
        star = table[kind]
        try:
            b = chart.star_branch(star)
            palace_name = chart.palace_at(b).name
        except KeyError:
            b, palace_name = None, None
        events.append(SihuaEvent(
            layer=layer, basis=basis, basis_stem=basis_stem, kind=kind, star=star,
            palace_branch_index=b, palace_name=palace_name, context=dict(context),
        ))
    return events


def natal_sihua_events(chart: ZiweiChart) -> list[SihuaEvent]:
    """生年四化のイベント (基準 = 出生年干)。"""
    return _events_for_stem(chart, "natal", "birth_year_stem", chart.year_stem, {})


def da_xian_sihua_events(chart: ZiweiChart, da_xian: DaXianResult) -> list[SihuaEvent]:
    """大限四化のイベント (基準 = 各大限命宮の宮干)。全12大限分を返す。

    大限が判定不能 (性別未指定) の場合は空リストを返す
    (順逆が決まらなければ大限命宮の並び自体が無いため)。
    """
    events: list[SihuaEvent] = []
    for p in da_xian.periods:
        events.extend(_events_for_stem(
            chart, "da_xian", "da_xian_palace_stem", p.stem,
            {"da_xian_index": p.index, "start_age": p.start_age,
             "end_age": p.end_age, "age_system": "虚歳"},
        ))
    return events


def annual_sihua_events(chart: ZiweiChart, annual: AnnualLayer) -> list[SihuaEvent]:
    """流年四化のイベント。基準は設定 ziwei_annual_sihua_basis で切り替える:
    "year_stem" (流年干・初期値) / "ming_palace_stem" (流年命宮の宮干・飛星系)。
    """
    if chart.config.ziwei_annual_sihua_basis == "ming_palace_stem":
        basis = "annual_ming_palace_stem"
        stem = chart.palace_at(annual.ming_branch_index).stem
    else:
        basis = "annual_year_stem"
        stem = annual.year_stem
    return _events_for_stem(chart, "annual", basis, stem, {"year": annual.year})
