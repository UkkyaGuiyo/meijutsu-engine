"""Birthday Catalog: 出典別 366 日対応表の枠組み (Phase 41)。

誕生日占いの日付対応型 (月日への固定対応) は、計算ではなく
出典ごとの編集物である (E.L.I.S. 調査 #18)。同じ月日でも
資料によって対応する花・キャラクター等が異なるため、出典の
異なるデータを混ぜず、カタログ (出典別の対応表) 単位で
保持する。

本モジュールが提供するのは枠組みだけである:
- カタログの型 (識別子・名称・出典・閏日の扱い・エントリ)
- 出典別カタログの登録簿 (CatalogRegistry)
- 月日 (MM-DD) をキーとする検索。登録されたエントリだけを
  返し、未登録の日付・未登録のカタログは「未登録」として
  明示的に返す (推測で埋めない)
- 366 件の一意性・欠損を検査する検証関数

特定の書籍の対応表データそのものは収録しない (採用する
データセットは未選定であり、無断転載も避ける。調査 #18)。
エントリの値は、利用者が出典を確認して登録する文字列
ラベルとして保持する (花の名前、キャラクター名など。
解釈文は保持しない)。

出典仕様: notes/elis_research_18_birthday_blood.md (E.L.I.S. 調査 #18)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping

from .constants import (
    LEAP_DAY_AS_FEB28,
    LEAP_DAY_AS_MAR1,
    LEAP_DAY_DEDICATED,
    LEAP_DAY_POLICIES,
    LEAP_DAY_UNSUPPORTED,
    STATUS_REGISTERED,
    STATUS_UNREGISTERED,
)

# 閏年 (366 日) の月ごとの日数。02-29 を含む全月日がキーの対象。
_DAYS_IN_MONTH_LEAP = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def all_month_days() -> tuple[str, ...]:
    """全 366 通りの月日キー ("MM-DD") を暦順に返す (02-29 を含む)。"""
    keys: list[str] = []
    for month, days in enumerate(_DAYS_IN_MONTH_LEAP, start=1):
        for day in range(1, days + 1):
            keys.append(f"{month:02d}-{day:02d}")
    return tuple(keys)


ALL_MONTH_DAYS: tuple[str, ...] = all_month_days()
_ALL_MONTH_DAY_SET = frozenset(ALL_MONTH_DAYS)


def normalize_month_day(month: int, day: int) -> str:
    """(月, 日) を "MM-DD" キーへ正規化する。実在しない月日は ValueError。"""
    if not isinstance(month, int) or isinstance(month, bool):
        raise ValueError(f"month は整数です: {month!r}")
    if not isinstance(day, int) or isinstance(day, bool):
        raise ValueError(f"day は整数です: {day!r}")
    if not 1 <= month <= 12:
        raise ValueError(f"month は 1〜12 です: {month!r}")
    if not 1 <= day <= _DAYS_IN_MONTH_LEAP[month - 1]:
        raise ValueError(f"その月に存在しない日です: {month:02d}-{day:02d}")
    return f"{month:02d}-{day:02d}"


def _validate_key(key: object) -> str:
    """エントリのキーが "MM-DD" 形式で実在する月日か検証する。"""
    if not isinstance(key, str):
        raise ValueError(f"エントリのキーは文字列です: {key!r}")
    parts = key.split("-")
    if len(parts) != 2 or len(parts[0]) != 2 or len(parts[1]) != 2:
        raise ValueError(f"エントリのキーは MM-DD 形式です: {key!r}")
    try:
        month = int(parts[0])
        day = int(parts[1])
    except ValueError:
        raise ValueError(f"エントリのキーは MM-DD 形式です: {key!r}") from None
    return normalize_month_day(month, day)


# ---------------------------------------------------------------------------
# カタログの型
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CatalogSource:
    """カタログの出典。異なる出典のデータは混ぜないための識別情報。"""

    author: str | None = None    # 著者・選定者
    title: str | None = None     # 出典書籍・資料名
    edition: str | None = None   # 版・発行年


@dataclass(frozen=True)
class BirthdayCatalog:
    """出典別の 366 日対応表。

    entries は "MM-DD" -> 登録値 (文字列ラベル) の対応。部分的な
    登録も許す (未登録の日付は検索時に「未登録」として返る)。
    366 件すべてが揃っているかは validate_catalog で検査する。
    """

    catalog_id: str
    name: str
    source: CatalogSource = field(default_factory=CatalogSource)
    leap_day_policy: str = LEAP_DAY_DEDICATED
    entries: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.catalog_id, str) or not self.catalog_id:
            raise ValueError("catalog_id は空でない文字列です")
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name は空でない文字列です")
        if self.leap_day_policy not in LEAP_DAY_POLICIES:
            raise ValueError(
                f"leap_day_policy は {LEAP_DAY_POLICIES} のいずれかです: "
                f"{self.leap_day_policy!r}"
            )
        normalized: dict[str, str] = {}
        for key, value in self.entries.items():
            canonical = _validate_key(key)
            if canonical != key:
                raise ValueError(
                    f"エントリのキーは MM-DD 形式 (ゼロ埋め) です: {key!r}"
                )
            if not isinstance(value, str) or not value:
                raise ValueError(
                    f"エントリの値は空でない文字列です: {key!r} -> {value!r}"
                )
            normalized[key] = value
        object.__setattr__(self, "entries", normalized)


# ---------------------------------------------------------------------------
# 検索
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CatalogLookupResult:
    """カタログ検索の結果。未登録は推測で埋めず、状態として返す。"""

    catalog_id: str | None       # 対象カタログ (未登録カタログなら要求された ID)
    month_day: str               # 要求された月日 ("MM-DD")
    status: str                  # 登録済み / 未登録
    value: str | None            # 登録値。未登録なら None
    resolved_month_day: str | None  # 実際に引いたキー (閏日ポリシーで
    #                                 解決された場合はそちら)。未登録なら None
    note: str


def lookup_in_catalog(
    catalog: BirthdayCatalog, month: int, day: int
) -> CatalogLookupResult:
    """1 つのカタログから月日を引く。

    登録されたエントリだけを返し、未登録の日付は status="未登録"、
    value=None で返す。2 月 29 日に専用エントリが無い場合は、
    カタログの leap_day_policy に従って解決する。
    """
    key = normalize_month_day(month, day)
    if key in catalog.entries:
        note = "登録済みのエントリを返した"
        if key == "02-29":
            note = "2 月 29 日専用のエントリを返した"
        return CatalogLookupResult(
            catalog_id=catalog.catalog_id,
            month_day=key,
            status=STATUS_REGISTERED,
            value=catalog.entries[key],
            resolved_month_day=key,
            note=note,
        )
    if key == "02-29":
        policy = catalog.leap_day_policy
        if policy == LEAP_DAY_AS_FEB28:
            return _lookup_leap_substitute(catalog, key, "02-28")
        if policy == LEAP_DAY_AS_MAR1:
            return _lookup_leap_substitute(catalog, key, "03-01")
        if policy == LEAP_DAY_UNSUPPORTED:
            return CatalogLookupResult(
                catalog_id=catalog.catalog_id,
                month_day=key,
                status=STATUS_UNREGISTERED,
                value=None,
                resolved_month_day=None,
                note=(
                    "このカタログは閏日 (2 月 29 日) を扱わない設定"
                    " (leap_day_policy=unsupported) のため未登録"
                ),
            )
        return CatalogLookupResult(
            catalog_id=catalog.catalog_id,
            month_day=key,
            status=STATUS_UNREGISTERED,
            value=None,
            resolved_month_day=None,
            note=(
                "2 月 29 日専用のエントリが未登録"
                " (leap_day_policy=dedicated)。他の日で代用しない"
            ),
        )
    return CatalogLookupResult(
        catalog_id=catalog.catalog_id,
        month_day=key,
        status=STATUS_UNREGISTERED,
        value=None,
        resolved_month_day=None,
        note=f"{key} のエントリはこのカタログに未登録",
    )


def _lookup_leap_substitute(
    catalog: BirthdayCatalog, requested: str, substitute: str
) -> CatalogLookupResult:
    if substitute in catalog.entries:
        return CatalogLookupResult(
            catalog_id=catalog.catalog_id,
            month_day=requested,
            status=STATUS_REGISTERED,
            value=catalog.entries[substitute],
            resolved_month_day=substitute,
            note=(
                f"閏日の扱い (leap_day_policy={catalog.leap_day_policy}) "
                f"により {substitute} のエントリを返した"
            ),
        )
    return CatalogLookupResult(
        catalog_id=catalog.catalog_id,
        month_day=requested,
        status=STATUS_UNREGISTERED,
        value=None,
        resolved_month_day=None,
        note=(
            f"閏日の扱い (leap_day_policy={catalog.leap_day_policy}) で"
            f"代用する {substitute} のエントリも未登録"
        ),
    )


# ---------------------------------------------------------------------------
# 登録簿 (出典別カタログの保持)
# ---------------------------------------------------------------------------
class CatalogRegistry:
    """出典別カタログの登録簿。出典の異なるカタログは別々に保持する。"""

    def __init__(self) -> None:
        self._catalogs: dict[str, BirthdayCatalog] = {}

    def register(self, catalog: BirthdayCatalog) -> BirthdayCatalog:
        """カタログを登録する。同じ catalog_id の再登録は ValueError。"""
        if catalog.catalog_id in self._catalogs:
            raise ValueError(
                f"catalog_id が重複しています: {catalog.catalog_id!r}"
                " (出典の異なるデータは別の catalog_id で登録すること)"
            )
        self._catalogs[catalog.catalog_id] = catalog
        return catalog

    def get(self, catalog_id: str) -> BirthdayCatalog | None:
        """登録済みカタログを返す。未登録なら None。"""
        return self._catalogs.get(catalog_id)

    def catalog_ids(self) -> tuple[str, ...]:
        return tuple(self._catalogs.keys())

    def lookup(
        self, catalog_id: str, month: int, day: int
    ) -> CatalogLookupResult:
        """登録簿からカタログを特定して月日を引く。

        カタログ自体が未登録の場合は、例外ではなく status="未登録"
        の結果を返す (推測で他のカタログを代用しない)。
        """
        key = normalize_month_day(month, day)
        catalog = self._catalogs.get(catalog_id)
        if catalog is None:
            return CatalogLookupResult(
                catalog_id=catalog_id,
                month_day=key,
                status=STATUS_UNREGISTERED,
                value=None,
                resolved_month_day=None,
                note=(
                    f"カタログ {catalog_id!r} は未登録。"
                    "他のカタログで代用しない"
                ),
            )
        return lookup_in_catalog(catalog, month, day)


# ---------------------------------------------------------------------------
# 検証 (366 件の一意性・欠損)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CatalogValidation:
    """カタログ (または生のエントリ列) の検証結果。"""

    entry_count: int                     # 有効なエントリの件数
    expected_count: int                  # 期待件数 (366)
    missing: tuple[str, ...]             # 未登録の月日
    duplicates: tuple[str, ...]          # 重複したキー (生データ検査用)
    invalid_keys: tuple[str, ...]        # 形式不正・実在しない月日のキー
    is_complete: bool                    # 366 件が一意に揃っているか


def validate_entries(pairs: Iterable[tuple[str, str]]) -> CatalogValidation:
    """生の (キー, 値) 列を検査する。

    重複・形式不正・欠損を検出する。カタログ構築前のデータ
    検査用 (dict では重複キーを保持できないため、重複の検出は
    この関数で行う)。
    """
    seen: dict[str, int] = {}
    duplicates: list[str] = []
    invalid: list[str] = []
    for key, _value in pairs:
        try:
            canonical = _validate_key(key)
        except ValueError:
            invalid.append(str(key))
            continue
        if canonical in seen and canonical not in duplicates:
            duplicates.append(canonical)
        seen[canonical] = seen.get(canonical, 0) + 1
    missing = tuple(k for k in ALL_MONTH_DAYS if k not in seen)
    return CatalogValidation(
        entry_count=len(seen),
        expected_count=len(ALL_MONTH_DAYS),
        missing=missing,
        duplicates=tuple(duplicates),
        invalid_keys=tuple(invalid),
        is_complete=not missing and not duplicates and not invalid,
    )


def validate_catalog(catalog: BirthdayCatalog) -> CatalogValidation:
    """登録済みカタログの完全性を検査する (366 件の一意性・欠損)。"""
    return validate_entries(catalog.entries.items())


__all__ = [
    "ALL_MONTH_DAYS",
    "BirthdayCatalog",
    "CatalogLookupResult",
    "CatalogRegistry",
    "CatalogSource",
    "CatalogValidation",
    "all_month_days",
    "lookup_in_catalog",
    "normalize_month_day",
    "validate_catalog",
    "validate_entries",
]
