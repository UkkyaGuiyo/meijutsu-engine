"""補助レイヤーの構造化レポート生成 (Phase 41。他命術の
レポート (tensei/report.py など) の作法を踏襲)。

位置づけ:
- 本モジュールは補助レイヤー (catalog / composite / blood /
  history) の枠組みと結果を、人間が読める日本語の構造化
  レポート (Markdown) として組み立てるだけである。
- E.L.I.S. 調査 #18 の結論 (誕生日占いと血液型占いを 18 番目
  の命術として追加せず、補助レイヤーとした理由) を必ず
  表示する。
- 血液型と性格の関連についての科学的評価 (大規模調査で支持
  されていない) を必ず表示する。
- 採用する誕生日カタログのデータセットが未選定である旨を
  明示する。解釈文 (性格説明など) は生成しない。

使い方 (CLI):
    python -m meijutsu_engine.auxiliary.report
    python -m meijutsu_engine.auxiliary.report --birth-date 1990-05-14
    python -m meijutsu_engine.auxiliary.report --blood-type A \
        --rh-d positive
    python -m meijutsu_engine.auxiliary.report --group-index 40,20,10,30
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .blood import BloodTypeRecord, classify_blood_type
from .catalog import CatalogRegistry, validate_catalog
from .composite import BirthdayComposite, build_birthday_composite
from .constants import SCIENTIFIC_EVALUATION_NOTE, UNRESOLVED_ITEMS
from .history import furukawa_group_index

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CLASSIFY = "確定（分類の参照）"


def _section_position(number: int) -> list[str]:
    lines = [
        f"## {number}. 補助レイヤーの位置づけ（調査 #18 の結論）",
        "",
        "誕生日占いと血液型占いは、17 の計算体系（命術）と同格の",
        "体系としては追加しない。理由は次のとおり:",
        "",
        "- 誕生日占い: 単一の計算体系を指す固有名称ではない。",
        "  実態は、月日への固定対応表を参照する日付対応型か、",
        "  数秘術・西洋占星術など既存体系の計算結果を集約する",
        "  複合型であり、独自の命盤計算を持たない",
        "- 血液型占い: ABO 式の 4 分類を性格類型に対応させる",
        "  属性分類型であり、生年月日から命盤を構築する体系とは",
        "  根本的に異なる。数値計算・命盤構築・周期計算は",
        "  存在しない",
        "",
        "代わりに、補助レイヤーとして次の 4 機能を提供する:",
        "",
        "- Birthday Catalog: 出典別 366 日対応表の枠組み",
        "  （登録・検索・検証）",
        "- Birthday Composite: 既存モジュール（数秘術・西洋",
        "  占星術）の計算結果の集約",
        "- Blood Type Catalog: ABO 分類の記録・参照",
        "- Historical Reference: 古川竹二の団体気質指数",
        "  （歴史的再現）",
        "",
        "本レポートは分類の記録・参照と計算の集約のみを示し、",
        "解釈文（性格説明など）は含まない。",
        "",
    ]
    return lines


def _section_catalog(registry: CatalogRegistry | None, number: int) -> list[str]:
    lines = [
        f"## {number}. Birthday Catalog（出典別 366 日対応表の枠組み）",
        "",
        "対応表は出典ごとの編集物であり、同じ月日でも資料に",
        "よって内容が異なるため、出典の異なるデータは混ぜない。",
        "本実装は枠組み（登録・検索・検証）のみを提供し、特定の",
        "書籍の対応表データそのものは収録しない（採用する",
        "データセットは未選定）。未登録の日付・カタログは",
        "推測で埋めず「未登録」として返す。",
        "",
    ]
    ids = registry.catalog_ids() if registry is not None else ()
    if not ids:
        lines += [
            "- 登録済みカタログ: なし（採用データセット未選定）",
            "",
        ]
        return lines
    lines.append("登録済みカタログ:")
    lines.append("")
    for catalog_id in ids:
        catalog = registry.get(catalog_id)
        assert catalog is not None
        validation = validate_catalog(catalog)
        source = catalog.source
        source_text = "・".join(
            part
            for part in (source.author, source.title, source.edition)
            if part
        ) or "出典未記録"
        lines.append(
            f"- {catalog.catalog_id}: {catalog.name}"
            f"（出典: {source_text}、"
            f"エントリ {validation.entry_count}/366 件、"
            f"閏日の扱い: {catalog.leap_day_policy}、"
            f"完全性: {'完全' if validation.is_complete else '未完'}）"
        )
    lines.append("")
    return lines


def _section_composite(composite: BirthdayComposite, number: int) -> list[str]:
    lp = composite.life_path
    lines = [
        f"## {number}. Birthday Composite（既存計算の集約）",
        "",
        "新しい占術体系ではなく、既存モジュール（数秘術・西洋",
        "占星術）の計算結果の集約である:",
        "",
        f"- 生年月日: {composite.birth_date.isoformat()}（西暦・グレゴリオ暦）",
        "",
        f"### 数秘術ライフパス（{TAG_CALC}）",
        "",
        f"- 計算方式: {lp.method}（numerology モジュールの計算をそのまま使用）",
    ]
    if lp.month is not None and lp.day is not None and lp.year is not None:
        lines.append(
            f"- 構成要素: 月 {lp.month.notation}・日 {lp.day.notation}"
            f"・年 {lp.year.notation}"
        )
    lines.append(
        f"- ライフパス: {lp.result.notation}"
        f"（採用値 {lp.result.value}、数字根 {lp.result.root}）"
    )
    lines += ["", f"### 西洋占星術の太陽サイン（{TAG_CALC}）", ""]
    sun = composite.sun
    if sun is None:
        lines.append(
            "- 太陽サイン: 判定不能（天体計算に必要な pyswisseph が"
            "利用できない環境。詳細は注記を参照）"
        )
    elif sun.determined:
        lines.append(
            f"- 太陽サイン: {sun.sign_name_ja}（{sun.sign}）"
            " ― その日を通して同じサインのため確定"
        )
        lines.append(
            f"- 太陽黄経の範囲（現地 {sun.tz_name}）: "
            f"{sun.longitude_min:.2f}〜{sun.longitude_max:.2f} 度"
        )
    else:
        names = "・".join(sun.possible_signs)
        lines.append(
            f"- 太陽サイン: 境界日のため確定しない（候補: {names}）。"
            "出生時刻が分かれば確定できる"
        )
        lines.append(
            f"- 太陽黄経の範囲（現地 {sun.tz_name}）: "
            f"{sun.longitude_min:.2f}〜{sun.longitude_max:.2f} 度"
        )
    if composite.notes:
        lines += ["", "注記:"]
        for note in composite.notes:
            lines.append(f"- {note}")
    lines.append("")
    return lines


def _section_blood(record: BloodTypeRecord | None, number: int) -> list[str]:
    lines = [
        f"## {number}. Blood Type Catalog（ABO 分類の記録・参照）",
        "",
        "血液型は計算の対象ではなく、属性の記録と分類の参照",
        "のみを行う。RhD は ABO とは別の属性として保持し、",
        "分類には使わない。",
        "",
    ]
    if record is None:
        lines += [
            "- 分類の参照: 未指定（--blood-type で ABO を指定すると"
            "分類を参照できる）",
            "",
        ]
        return lines
    result = classify_blood_type(record)
    lines.append(f"- ABO: {result.record.abo}")
    lines.append(f"- RhD: {result.record.rh_d}（分類には使わない）")
    if result.category is not None:
        lines.append(
            f"- 分類（{TAG_CLASSIFY}）: {result.category}（状態: {result.status}）"
        )
    else:
        lines.append(f"- 分類: 判定不能（状態: {result.status}）")
    lines.append(f"- 注記: {result.note}")
    lines.append("")
    return lines


def _section_history(
    proportions: dict[str, float] | None, number: int
) -> list[str]:
    lines = [
        f"## {number}. Historical Reference（古川竹二の団体気質指数）",
        "",
        "古川竹二が 1927 年に考案した、集団の血液型構成比に",
        "対する歴史的な指標の再現:",
        "",
        "- 式: I = (P_O + P_B) / (P_A + P_AB)",
        "  （P_A・P_B・P_AB・P_O は集団内の各血液型の割合）",
        "- 個人の血液型から個人の結果を計算するものではない。",
        "  現代の血液型占い（個人の ABO 分類の参照）の計算規則",
        "  と混同しない",
        "",
    ]
    if proportions is None:
        lines += [
            "- 計算例: 未指定（--group-index A,B,AB,O の割合で"
            "計算できる）",
            "",
        ]
        return lines
    result = furukawa_group_index(
        a=proportions["a"],
        b=proportions["b"],
        ab=proportions["ab"],
        o=proportions["o"],
    )
    p = result.proportions
    lines.append(
        f"- 構成比: A {p['a']:g}%・B {p['b']:g}%・AB {p['ab']:g}%"
        f"・O {p['o']:g}%"
    )
    if result.value is not None:
        lines.append(f"- 団体気質指数 I: {result.value:g}（状態: {result.status}）")
    else:
        lines.append(f"- 団体気質指数 I: 計算不能（状態: {result.status}）")
    lines.append(f"- 注記: {result.note}")
    lines.append("")
    return lines


def _section_scientific(number: int) -> list[str]:
    lines = [
        f"## {number}. 科学的評価（血液型と性格の関連）",
        "",
        SCIENTIFIC_EVALUATION_NOTE,
        "",
        "分類結果の正確性（入力した血液型がそのまま分類される",
        "こと）と、性格との関連性は別の評価項目である。血液型を",
        "入力しただけで性格が科学的に判定されたような出力は",
        "しない。",
        "",
    ]
    return lines


def _section_unresolved(number: int) -> list[str]:
    lines = [
        f"## {number}. 未確定・対象外の一覧",
        "",
        "以下は規則が確定していない、または本実装の対象外のため、",
        "推測で埋めずに明示する:",
        "",
        "| 項目 | 状態 | 理由 |",
        "|---|---|---|",
    ]
    for entry in UNRESOLVED_ITEMS:
        lines.append(f"| {entry['item']} | {entry['status']} | {entry['reason']} |")
    lines.append("")
    return lines


def render_auxiliary_report(
    *,
    birth_date: date | None = None,
    blood_record: BloodTypeRecord | None = None,
    group_proportions: dict[str, float] | None = None,
    registry: CatalogRegistry | None = None,
    config=None,
) -> str:
    """補助レイヤーの構造化レポート (Markdown) を組み立てる。

    birth_date が与えられれば Birthday Composite の節を含める。
    blood_record / group_proportions が与えられれば、それぞれの
    計算・参照結果を含める。位置づけ・科学的評価・未確定一覧は
    常に含める。
    """
    lines = [
        "# 補助レイヤーレポート（誕生日占い／血液型占い）",
        "",
        "本レポートは、調査 #18 の結論に基づく補助レイヤーの",
        "枠組みと結果を示す。誕生日占いと血液型占いは 17 の",
        "計算体系（命術）とは別レイヤーとして扱い、解釈文は",
        "含まない。",
        "",
    ]
    sections = []
    sections.append(lambda n: _section_position(n))
    sections.append(lambda n: _section_catalog(registry, n))
    if birth_date is not None:
        composite = build_birthday_composite(birth_date, config)
        sections.append(lambda n: _section_composite(composite, n))
    sections.append(lambda n: _section_blood(blood_record, n))
    sections.append(lambda n: _section_history(group_proportions, n))
    sections.append(lambda n: _section_scientific(n))
    sections.append(lambda n: _section_unresolved(n))
    number = 1
    for section in sections:
        lines += section(number)
        number += 1
    return "\n".join(lines)


def build_auxiliary_report(
    *,
    birth_date: date | None = None,
    blood_record: BloodTypeRecord | None = None,
    group_proportions: dict[str, float] | None = None,
    registry: CatalogRegistry | None = None,
    config=None,
) -> str:
    """補助レイヤーの構造化レポートを生成する。"""
    return render_auxiliary_report(
        birth_date=birth_date,
        blood_record=blood_record,
        group_proportions=group_proportions,
        registry=registry,
        config=config,
    )


# 別名 (他モジュールのレポートと同じ命名)
generate_auxiliary_report = build_auxiliary_report
build_auxiliary_markdown_report = build_auxiliary_report


def _parse_group_index(text: str) -> dict[str, float]:
    parts = [part.strip() for part in text.split(",")]
    if len(parts) != 4:
        raise ValueError(
            "--group-index は A,B,AB,O の順に 4 つの割合を"
            f"カンマ区切りで指定します: {text!r}"
        )
    try:
        values = [float(part) for part in parts]
    except ValueError:
        raise ValueError(
            f"--group-index の割合は数値です: {text!r}"
        ) from None
    return {"a": values[0], "b": values[1], "ab": values[2], "o": values[3]}


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.auxiliary.report",
        description="補助レイヤー (誕生日占い／血液型占い) の構造化レポート (Markdown) を生成する",
    )
    parser.add_argument(
        "--birth-date",
        default=None,
        help="生年月日 (YYYY-MM-DD)。Birthday Composite の節を含める",
    )
    parser.add_argument(
        "--blood-type",
        default=None,
        help="ABO 式血液型 (A / B / AB / O / unknown)",
    )
    parser.add_argument(
        "--rh-d",
        default="unknown",
        help="RhD (positive / negative / unknown。分類には使わない)",
    )
    parser.add_argument(
        "--group-index",
        default=None,
        help="古川竹二の団体気質指数の構成比 (A,B,AB,O の順に割合をカンマ区切り)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = (
            date.fromisoformat(args.birth_date) if args.birth_date else None
        )
        blood_record = (
            BloodTypeRecord(abo=args.blood_type, rh_d=args.rh_d)
            if args.blood_type
            else None
        )
        proportions = (
            _parse_group_index(args.group_index) if args.group_index else None
        )
        report = build_auxiliary_report(
            birth_date=birth_date,
            blood_record=blood_record,
            group_proportions=proportions,
        )
    except ValueError as e:
        print(f"入力形式エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "build_auxiliary_markdown_report",
    "build_auxiliary_report",
    "generate_auxiliary_report",
    "main",
    "render_auxiliary_report",
]
