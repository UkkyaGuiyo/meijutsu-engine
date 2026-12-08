"""奇門遁甲 (時家転盤) (Phase 32)。

三式 (太乙・六壬・奇門) は一つのモジュールに統合せず、奇門は独立
モジュールとして実装する。盤は時家奇門の転盤法で組み立てる:
局数 (節気と符頭の元、拆補法) → 地盤 (洛書九宮への九干配置) →
値符・値使による九星の回転と八門の歩行 → 八神の配置。
命理レイヤーは清末『奇門旨帰』の推命総法に基づく後期古典の派生
体系であり、年干を命主として本命の位置と各宮の六親を抽出する
ところまでで、旺相休囚や格局の総合判断は行わない。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、時家盤は成立しない (QimenTimeUnknownError)。
  12 時支の候補盤は enumerate_qimen_candidates で「候補分析」として
  分離し、標準方式と混同しない。正午での代用はしない。
- 置閏法は境界規則が典籍で割れるため未実装とし、設定で選ばれた
  場合は明示的に拒否する。
- 飛盤は未実装 (転盤のみ)。八神の勾陳・朱雀を使う異説も未実装。
- 年干が甲の場合、本命の位置は判定不能として保持する。
"""
from __future__ import annotations

_CHART_NAMES = (
    "JuInfo",
    "MingliResult",
    "PalaceRelation",
    "QimenChart",
    "QimenTimeUnknownError",
    "YuanInfo",
    "analyze_mingli",
    "build_qimen_chart",
    "build_qimen_plate",
    "determine_ju",
    "dun_for_term",
    "earth_plate",
    "enumerate_qimen_candidates",
    "ju_number",
    "yuan_for_day",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
