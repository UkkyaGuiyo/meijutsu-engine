"""Blood Type Catalog: ABO 式血液型の分類記録 (Phase 41)。

血液型占いは、ABO 式の 4 分類を性格類型に対応させる属性
分類型であり、計算規則 (数値計算・命盤構築・周期計算) は
存在しない (E.L.I.S. 調査 #18)。本モジュールは計算エンジン
ではなく、血液型という属性の記録と、その分類の参照だけを
行う:

- ABO 分類: A・B・AB・O のいずれか。不明 (unknown) の場合は
  自動補完せず「判定不能」として返す
- RhD (陽性・陰性・不明) は ABO とは別の属性として保持し、
  分類には使わない (Rh 式を用いる標準化された占いの規則は
  確認できていない。調査 #18)

【科学的評価 — 必ず併記すること】
血液型と性格の関連は、心理学の大規模調査で支持されて
いない。縄田健悟 (2014) が日本と米国の合計 1 万人以上の
調査データを分析した研究では、68 項目中 65 項目で血液型
間の有意差が認められず、効果量も η² が 0.003 未満 (血液型が
性格の分散を説明する割合は 0.3% 未満) だった。本モジュール
の結果には constants.SCIENTIFIC_EVALUATION_NOTE を必ず
保持し、血液型を入力しただけで性格が科学的に判定された
ような出力はしない。性格説明などの解釈文は収録しない。

歴史的経緯 (調査 #18): 血液型と気質の関連は原来復の仮説
(1916 年とされる) を先行事例とし、古川竹二が 1927 年に
学説化したが 1933 年には学問的妥当性をほぼ否定された。
1971 年以降、能見正比古の著作によって一般向けに再普及
した。古川の団体気質指数 (集団に対する歴史的指標) は
history.py に分離する。

出典仕様: notes/elis_research_18_birthday_blood.md (E.L.I.S. 調査 #18)
"""
from __future__ import annotations

from dataclasses import dataclass

from .constants import (
    ABO_PHENOTYPES,
    BLOOD_TYPE_UNKNOWN,
    RHD_UNKNOWN,
    RHD_VALUES,
    SCIENTIFIC_EVALUATION_NOTE,
    STATUS_DETERMINED,
    STATUS_UNDETERMINED,
)


def _normalize_abo(abo: object) -> str:
    if not isinstance(abo, str):
        raise ValueError(f"abo は文字列です: {abo!r}")
    value = abo.strip().upper()
    if value in ABO_PHENOTYPES:
        return value
    if value.lower() == BLOOD_TYPE_UNKNOWN:
        return BLOOD_TYPE_UNKNOWN
    raise ValueError(
        f"abo は A・B・AB・O・unknown のいずれかです: {abo!r}"
    )


def _normalize_rh_d(rh_d: object) -> str:
    if not isinstance(rh_d, str):
        raise ValueError(f"rh_d は文字列です: {rh_d!r}")
    value = rh_d.strip().lower()
    if value in RHD_VALUES:
        return value
    raise ValueError(
        f"rh_d は positive・negative・unknown のいずれかです: {rh_d!r}"
    )


@dataclass(frozen=True)
class BloodTypeRecord:
    """血液型の属性記録。ABO と RhD は別の属性として保持する。"""

    abo: str = BLOOD_TYPE_UNKNOWN   # A / B / AB / O / unknown
    rh_d: str = RHD_UNKNOWN         # positive / negative / unknown

    def __post_init__(self) -> None:
        object.__setattr__(self, "abo", _normalize_abo(self.abo))
        object.__setattr__(self, "rh_d", _normalize_rh_d(self.rh_d))


@dataclass(frozen=True)
class BloodTypeClassification:
    """ABO 分類の参照結果。

    category は ABO の分類ラベルそのものであり、性格などの
    解釈は含まない。ABO が不明の場合は category=None・
    status="判定不能" とし、自動補完しない。RhD は分類に
    使わず、属性としてそのまま保持する。scientific_note には
    血液型と性格の関連についての科学的評価を必ず保持する。
    """

    record: BloodTypeRecord
    status: str                     # 確定 / 判定不能
    category: str | None            # A / B / AB / O。不明なら None
    scientific_note: str = SCIENTIFIC_EVALUATION_NOTE
    note: str = ""


def classify_blood_type(record: BloodTypeRecord) -> BloodTypeClassification:
    """血液型の記録から ABO 分類を参照する (計算は行わない)。

    分類は ABO のみで決まる。RhD は分類に使わない。ABO が
    不明の場合は判定不能とし、他の属性から推測で補完しない。
    """
    if not isinstance(record, BloodTypeRecord):
        raise ValueError(f"record は BloodTypeRecord です: {record!r}")
    if record.abo == BLOOD_TYPE_UNKNOWN:
        return BloodTypeClassification(
            record=record,
            status=STATUS_UNDETERMINED,
            category=None,
            note=(
                "ABO が不明のため判定不能。RhD などの他の属性から"
                "自動補完はしない"
            ),
        )
    note = "分類は ABO のみで決まる"
    if record.rh_d != RHD_UNKNOWN:
        note += (
            f"。RhD ({record.rh_d}) は別の属性として保持し、"
            "分類には使っていない"
        )
    return BloodTypeClassification(
        record=record,
        status=STATUS_DETERMINED,
        category=record.abo,
        note=note,
    )


__all__ = [
    "BloodTypeClassification",
    "BloodTypeRecord",
    "classify_blood_type",
]
