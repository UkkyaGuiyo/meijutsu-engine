"""Historical Reference: 古川竹二の団体気質指数の再現 (Phase 41)。

古川竹二は 1927 年の論文で、集団の血液型構成比から集団の
気質を数値化する指標を考案した (民族性係数、後に団体気質・
団体活動性指数と呼ばれた。1992 年の佐藤達哉・渡邊芳之の
歴史研究で紹介されている。E.L.I.S. 調査 #18):

    I = (P_O + P_B) / (P_A + P_AB)

(P_A・P_B・P_AB・P_O は集団内の各血液型の割合)

これは集団全体の構成比に対する歴史的な指標であり、個人の
血液型から個人の結果を計算するものではない。現代の血液型
占い (個人の ABO 分類の参照) の計算規則と混同してはいけない。
本モジュールは歴史的計算の再現としてのみ、この指数を実装
する。

【科学的評価】血液型と性格 (気質) の関連そのものは、心理学の
大規模調査で支持されていない (縄田健悟 2014。詳細は
constants.SCIENTIFIC_EVALUATION_NOTE)。本指数の再現は、
関連の妥当性を認めるものではない。

出典仕様: notes/elis_research_18_birthday_blood.md (E.L.I.S. 調査 #18)
"""
from __future__ import annotations

from dataclasses import dataclass

from .constants import STATUS_DETERMINED, STATUS_NOT_CALCULABLE

HISTORICAL_NOTE = (
    "古川竹二の団体気質指数は、集団の血液型構成比に対する"
    "歴史的な指標 (1927 年) であり、個人の判定には使わない。"
    "血液型と気質の関連は現代の心理学の大規模調査で支持"
    "されていない"
)


@dataclass(frozen=True)
class FurukawaIndexResult:
    """団体気質指数の計算結果。計算不能は値ではなく状態で返す。"""

    value: float | None             # 指数。計算不能なら None
    status: str                     # 確定 / 計算不能
    proportions: dict[str, float]   # 入力した構成比 (a / b / ab / o)
    note: str


def _validate_proportion(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} は数値です: {value!r}")
    result = float(value)
    if result < 0:
        raise ValueError(f"{name} は 0 以上です: {value!r}")
    return result


def furukawa_group_index(
    *,
    a: float,
    b: float,
    ab: float,
    o: float,
) -> FurukawaIndexResult:
    """古川竹二の団体気質指数 I = (P_O + P_B) / (P_A + P_AB) を計算する。

    引数は集団内の各血液型の割合 (パーセントでも比率でもよい。
    比率の指数なので尺度には依存しない)。分母 (P_A + P_AB) が
    0 の場合は計算不能とし、value=None・status="計算不能" を
    返す。個人の血液型から個人の結果を出す関数ではない。
    """
    p_a = _validate_proportion("a", a)
    p_b = _validate_proportion("b", b)
    p_ab = _validate_proportion("ab", ab)
    p_o = _validate_proportion("o", o)
    proportions = {"a": p_a, "b": p_b, "ab": p_ab, "o": p_o}
    denominator = p_a + p_ab
    if denominator == 0.0:
        return FurukawaIndexResult(
            value=None,
            status=STATUS_NOT_CALCULABLE,
            proportions=proportions,
            note=(
                "分母 (P_A + P_AB) が 0 のため計算不能。"
                + HISTORICAL_NOTE
            ),
        )
    return FurukawaIndexResult(
        value=(p_o + p_b) / denominator,
        status=STATUS_DETERMINED,
        proportions=proportions,
        note=HISTORICAL_NOTE,
    )


__all__ = [
    "HISTORICAL_NOTE",
    "FurukawaIndexResult",
    "furukawa_group_index",
]
