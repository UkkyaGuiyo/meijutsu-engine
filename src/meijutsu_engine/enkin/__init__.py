"""演禽命理 (Phase 36)。

対象は『演禽通纂』(四庫全書収録) 系の出生命理であり、古典に
出生命理としての体系がある (E.L.I.S. 調査 #13)。占事式の
『禽星易見』(翻禽・倒将) は別系統であり、本モジュールには
混入させない。

確定済みとして実装する部分:
- 中国の二十八宿と禽星の対応・三十六禽・三元旬頭表・合宿 (定数)
- 身宮 (月 × 2 + 日 を子宮から逆行に数える。五虎遁で天干を付す)
- 寿宮 (年支の冲の前後を年干の陰陽と性別で選ぶ。ただし「前」
  「後」の方向の解釈は原典照合待ちであり、注記を添える)
- 流星 (胎星が外部から与えられた場合にのみ、年齢分進める)
- 主星・胎星の数え順の列挙 (旬頭の起点宿から日数を数える。
  牛・女の除外規則を適用でき、除外の有無を明示する)

未確定として型で返す部分 (推測で埋めない):
- 三元の暦年割当て (基準年が未確定。一般の三元九運表は流用しない)
- 主星・胎星の最終決定と命宮 (中間規則・配置規則の原典照合待ち)
- 命星・身星・寿星 (命宮・命星に依存する)
- 年星・日星 (規則の一部が未確定のため未実装) と時星

欠けた情報を推測で埋めない:
- 出生時刻が不明でも計算可能な項目 (身宮など) は返し、時刻依存の
  項目は入力不足による「不明」として保持する (子時で代用しない)。
"""
from __future__ import annotations

_CHART_NAMES = (
    "BodyPalace",
    "BodyPalaceStep",
    "CountingSequence",
    "EnkinChart",
    "FlowingStar",
    "LongevityPalace",
    "STATUS_DETERMINED",
    "STATUS_UNIMPLEMENTED",
    "STATUS_UNKNOWN",
    "STATUS_UNRESOLVED",
    "UnresolvedEntry",
    "compute_body_palace",
    "compute_enkin_chart",
    "compute_longevity_palace",
    "decade_of_pillar",
    "enumerate_counting",
    "flowing_star_at_age",
    "palace_stem",
    "unresolved_items",
)

__all__ = [*_CHART_NAMES]


def __getattr__(name: str):
    if name in _CHART_NAMES:
        from . import chart

        return getattr(chart, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
