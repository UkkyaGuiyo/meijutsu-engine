"""神煞モジュール (拡張モジュール・L2 本体から分離)。

仕様: E.L.I.S. 調査 #01 の神煞仕様。仕様要約
(notes/elis_spec_01_shichusuimei_summary.md §3.4) では神煞は種類が多く
流派差も大きいため L2 本体には含めず拡張モジュールとして分離する、
とされている。本モジュールはその第1段階である。

設計原則:
- 神煞の「存在の検出」と「吉凶の意味付け」を分離する。本モジュールは
  対応表に基づく検出結果だけを返し、吉凶の意味付けは一切付けない
  (それは L3/L4 の領分であり、ここには混ぜない)。
- 格局判定 (L3) には混ぜない。独立モジュールとして命式 (Chart) を
  入力に取るだけであり、Chart の構築には関与しない。
- 各検出結果 (ShenshaHit) には算出基準 (日干/年干/年支/日支) と
  典拠 (source) を必ず持たせる。
- 仕様に無い対応表は推測で作らない。未設定のものは明示する
  (下記「羊刃の陰干」参照)。

第1段階の対象 (6種):
- 天乙貴人: 日干/年干基準の対応表で、地支が命式内にあるかを検出
- 文昌貴人 (文昌): 日干/年干基準の対応表
- 桃花 (咸池)・驛馬・華蓋: 年支/日支の三合グループ表で検出
- 羊刃: 日干基準。陽干のみ対応表があり、陰干は未設定 (残件)

検出方法: 基準から定まる対象地支が、命式の地支 (年・月・日・時、
時刻不明時は3柱分) のいずれかと一致すれば検出とする。検出された
柱の位置 (year/month/day/hour) も結果に記録する。
"""
from __future__ import annotations

from dataclasses import dataclass

from .chart import Chart
from .constants import STEMS, STEM_YANG

# 典拠表記 (各 ShenshaHit.source に載せる)
SOURCE_TIANYI = "E.L.I.S. 神煞仕様: 天乙貴人表 (日干/年干基準)"
SOURCE_WENCHANG = "E.L.I.S. 神煞仕様: 文昌貴人表 (日干/年干基準)"
SOURCE_TRIAD = "E.L.I.S. 神煞仕様: 三合グループ表 (年支/日支基準)"
SOURCE_YANGREN = "E.L.I.S. 神煞仕様: 羊刃表 (日干基準・陽干のみ)"

# ---------------------------------------------------------------------------
# 天乙貴人: 干 -> 対象地支の組 (日干/年干基準)
#   甲戊庚→丑未、乙己→子申、丙丁→亥酉、壬癸→卯巳、辛→寅午
# ---------------------------------------------------------------------------
TIANYI_GUIREN = {
    "甲": ("丑", "未"),
    "乙": ("子", "申"),
    "丙": ("亥", "酉"),
    "丁": ("亥", "酉"),
    "戊": ("丑", "未"),
    "己": ("子", "申"),
    "庚": ("丑", "未"),
    "辛": ("寅", "午"),
    "壬": ("卯", "巳"),
    "癸": ("卯", "巳"),
}

# ---------------------------------------------------------------------------
# 文昌貴人 (文昌): 干 -> 対象地支 (日干/年干基準)
#   甲巳・乙午・丙申・丁酉・戊申・己酉・庚亥・辛子・壬寅・癸卯
# ---------------------------------------------------------------------------
WENCHANG = {
    "甲": "巳",
    "乙": "午",
    "丙": "申",
    "丁": "酉",
    "戊": "申",
    "己": "酉",
    "庚": "亥",
    "辛": "子",
    "壬": "寅",
    "癸": "卯",
}

# ---------------------------------------------------------------------------
# 三合グループ: グループを構成する地支の組 -> {神煞名: 対象地支}
#   申子辰→桃花酉・驛馬寅・華蓋辰
#   寅午戌→桃花卯・驛馬申・華蓋戌
#   巳酉丑→桃花午・驛馬亥・華蓋丑
#   亥卯未→桃花子・驛馬巳・華蓋未
# 年支/日支がどのグループに属するかで対象地支が決まる。
# ---------------------------------------------------------------------------
TRIAD_GROUPS = [
    (frozenset("申子辰"), {"桃花": "酉", "驛馬": "寅", "華蓋": "辰"}),
    (frozenset("寅午戌"), {"桃花": "卯", "驛馬": "申", "華蓋": "戌"}),
    (frozenset("巳酉丑"), {"桃花": "午", "驛馬": "亥", "華蓋": "丑"}),
    (frozenset("亥卯未"), {"桃花": "子", "驛馬": "巳", "華蓋": "未"}),
]

# 桃花の別名 (結果の name には「桃花」を用い、別名はここに記録する)
TAOHUA_ALIAS = "咸池"

# ---------------------------------------------------------------------------
# 羊刃: 陽干 -> 対象地支 (日干基準)
#   甲卯・丙午・戊午・庚酉・壬子
# 陰干 (乙丁己辛癸) の羊刃は E.L.I.S. 仕様の第1段階では未設定。
# 推測で表を作らず、未設定として明示し残件に記録する。
# ---------------------------------------------------------------------------
YANGREN = {
    "甲": "卯",
    "丙": "午",
    "戊": "午",
    "庚": "酉",
    "壬": "子",
}
YANGREN_UNSET_STEMS = ("乙", "丁", "己", "辛", "癸")  # 陰干: 未設定


def tianyi_targets(stem: str) -> tuple[str, ...]:
    """天乙貴人の対象地支 (日干/年干基準の対応表)。"""
    return TIANYI_GUIREN[stem]


def wenchang_target(stem: str) -> str:
    """文昌の対象地支 (日干/年干基準の対応表)。"""
    return WENCHANG[stem]


def triad_targets(branch: str) -> dict[str, str]:
    """年支/日支が属する三合グループの {桃花/驛馬/華蓋: 対象地支} を返す。"""
    for members, targets in TRIAD_GROUPS:
        if branch in members:
            return dict(targets)
    raise ValueError(f"unknown branch: {branch!r}")


def yangren_target(day_stem: str) -> str | None:
    """羊刃の対象地支 (日干基準)。陰干は仕様未設定のため None を返す。"""
    return YANGREN.get(day_stem)


@dataclass
class ShenshaHit:
    """神煞の検出結果1件。吉凶の意味付けは含まない (検出のみ)。"""

    name: str          # 神煞名: 天乙貴人/文昌貴人/桃花/驛馬/華蓋/羊刃
    branch: str        # 検出された対象地支
    pillar: str        # 検出された柱: "year"/"month"/"day"/"hour"
    basis_kind: str    # 算出基準の種別: "day_stem"/"year_stem"/"day_branch"/"year_branch"
    basis_value: str   # 算出基準となった干または支 (例 "甲")
    source: str        # 典拠

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "branch": self.branch,
            "pillar": self.pillar,
            "basis_kind": self.basis_kind,
            "basis_value": self.basis_value,
            "source": self.source,
        }


def _pillar_branches(chart: Chart) -> list[tuple[str, str]]:
    """命式の (柱名, 地支) リスト。時刻不明時は時柱を含まない (3柱分)。"""
    pillars = [
        ("year", chart.year_pillar.branch),
        ("month", chart.month_pillar.branch),
        ("day", chart.day_pillar.branch),
    ]
    if chart.hour_pillar is not None:
        pillars.append(("hour", chart.hour_pillar.branch))
    return pillars


def _scan(
    hits: list[ShenshaHit],
    *,
    name: str,
    targets: tuple[str, ...] | list[str],
    basis_kind: str,
    basis_value: str,
    source: str,
    branches: list[tuple[str, str]],
) -> None:
    for pillar_name, branch in branches:
        if branch in targets:
            hits.append(
                ShenshaHit(
                    name=name,
                    branch=branch,
                    pillar=pillar_name,
                    basis_kind=basis_kind,
                    basis_value=basis_value,
                    source=source,
                )
            )


def detect_shensha(chart: Chart) -> list[ShenshaHit]:
    """命式から神煞 (第1段階の6種) の存在を検出して返す。

    吉凶の意味付けは行わない。返るのは対応表に一致した検出結果のみで、
    存在しない神煞は結果に現れない。
    """
    hits: list[ShenshaHit] = []
    branches = _pillar_branches(chart)
    day_stem = chart.day_pillar.stem
    year_stem = chart.year_pillar.stem
    day_branch = chart.day_pillar.branch
    year_branch = chart.year_pillar.branch

    # 天乙貴人・文昌: 日干基準と年干基準の両方で検出する
    for basis_kind, stem in (("day_stem", day_stem), ("year_stem", year_stem)):
        _scan(
            hits,
            name="天乙貴人",
            targets=tianyi_targets(stem),
            basis_kind=basis_kind,
            basis_value=stem,
            source=SOURCE_TIANYI,
            branches=branches,
        )
        _scan(
            hits,
            name="文昌貴人",
            targets=(wenchang_target(stem),),
            basis_kind=basis_kind,
            basis_value=stem,
            source=SOURCE_WENCHANG,
            branches=branches,
        )

    # 桃花・驛馬・華蓋: 年支基準と日支基準の両方で検出する (三合グループ表)
    for basis_kind, branch in (("year_branch", year_branch), ("day_branch", day_branch)):
        targets = triad_targets(branch)
        for name in ("桃花", "驛馬", "華蓋"):
            _scan(
                hits,
                name=name,
                targets=(targets[name],),
                basis_kind=basis_kind,
                basis_value=branch,
                source=SOURCE_TRIAD,
                branches=branches,
            )

    # 羊刃: 日干基準。陽干のみ。陰干は未設定のため検出しない (推測で埋めない)
    target = yangren_target(day_stem)
    if target is not None:
        _scan(
            hits,
            name="羊刃",
            targets=(target,),
            basis_kind="day_stem",
            basis_value=day_stem,
            source=SOURCE_YANGREN,
            branches=branches,
        )

    return hits


def shensha_notes(chart: Chart) -> list[str]:
    """検出に付随する注記 (未設定・対象外の明示)。"""
    notes: list[str] = []
    day_stem = chart.day_pillar.stem
    if not STEM_YANG[STEMS.index(day_stem)]:
        notes.append(
            f"羊刃: 日干 {day_stem} は陰干であり、E.L.I.S. 仕様の第1段階では"
            "陰干の羊刃は未設定のため検出対象外 (推測で補っていない)。"
        )
    if chart.hour_pillar is None:
        notes.append("出生時刻不明: 神煞の検出は3柱分の地支を対象とする (時柱は対象外)。")
    notes.append("神煞は存在の検出のみ。吉凶の意味付けは本モジュールでは行わない。")
    return notes


def shensha_report(chart: Chart) -> dict:
    """検出結果と注記を辞書形式で返す (JSON 化可能)。"""
    return {
        "hits": [h.as_dict() for h in detect_shensha(chart)],
        "notes": shensha_notes(chart),
    }
