"""補助レイヤー (Phase 41)。

E.L.I.S. 調査 #18 の裁定により、誕生日占いと血液型占いは
17 の計算体系 (命術) と同格の体系としては追加しない。
代わりに、本パッケージが補助機能として次を提供する:

- catalog: Birthday Catalog — 出典別 366 日対応表の枠組み
  (登録・検索・検証)。特定の書籍の対応表データそのものは
  収録しない (採用データセットは未選定)
- composite: Birthday Composite — 既存モジュール (数秘術・
  西洋占星術) の計算結果の集約。新規の占術体系ではない
- blood: Blood Type Catalog — ABO 分類の記録・参照。
  血液型と性格の関連は心理学の大規模調査で支持されて
  いないことを必ず明記し、性格が科学的に判定されたような
  出力はしない
- history: Historical Reference — 古川竹二の団体気質指数
  (集団の構成比に対する歴史的指標) の再現
- report: 補助レイヤーの構造化レポート

解釈文 (性格説明など) は一切収録しない。
出典仕様: notes/elis_research_18_birthday_blood.md (E.L.I.S. 調査 #18)
"""
from __future__ import annotations

_MODULE_OF: dict[str, str] = {
    # constants
    "ABO_PHENOTYPES": "constants",
    "ABO_VALUES": "constants",
    "BLOOD_TYPE_UNKNOWN": "constants",
    "LEAP_DAY_AS_FEB28": "constants",
    "LEAP_DAY_AS_MAR1": "constants",
    "LEAP_DAY_DEDICATED": "constants",
    "LEAP_DAY_POLICIES": "constants",
    "LEAP_DAY_POLICY_DESCRIPTIONS": "constants",
    "LEAP_DAY_UNSUPPORTED": "constants",
    "RHD_NEGATIVE": "constants",
    "RHD_POSITIVE": "constants",
    "RHD_UNKNOWN": "constants",
    "RHD_VALUES": "constants",
    "SCIENTIFIC_EVALUATION_NOTE": "constants",
    "STATUS_DETERMINED": "constants",
    "STATUS_NOT_CALCULABLE": "constants",
    "STATUS_REGISTERED": "constants",
    "STATUS_UNDETERMINED": "constants",
    "STATUS_UNREGISTERED": "constants",
    "UNRESOLVED_ITEMS": "constants",
    # catalog
    "ALL_MONTH_DAYS": "catalog",
    "BirthdayCatalog": "catalog",
    "CatalogLookupResult": "catalog",
    "CatalogRegistry": "catalog",
    "CatalogSource": "catalog",
    "CatalogValidation": "catalog",
    "all_month_days": "catalog",
    "lookup_in_catalog": "catalog",
    "normalize_month_day": "catalog",
    "validate_catalog": "catalog",
    "validate_entries": "catalog",
    # composite
    "COMPOSITE_NOTE": "composite",
    "BirthdayComposite": "composite",
    "SunSignResult": "composite",
    "build_birthday_composite": "composite",
    # blood
    "BloodTypeClassification": "blood",
    "BloodTypeRecord": "blood",
    "classify_blood_type": "blood",
    # history
    "HISTORICAL_NOTE": "history",
    "FurukawaIndexResult": "history",
    "furukawa_group_index": "history",
    # report (遅延 import。他命術の report と同じ作法)
    "build_auxiliary_markdown_report": "report",
    "build_auxiliary_report": "report",
    "generate_auxiliary_report": "report",
    "render_auxiliary_report": "report",
}

__all__ = sorted(_MODULE_OF)


def __getattr__(name: str):
    module_name = _MODULE_OF.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    import importlib

    module = importlib.import_module(f".{module_name}", __name__)
    return getattr(module, name)
