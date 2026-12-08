"""算命学の構造化レポート生成 (Phase 13。四柱推命側 report.py・紫微斗数側
ziwei/report.py の作法を踏襲)。

位置づけ:
- 本モジュールは算命学エンジン (chart.py の陰占・陽占・天中殺・異常干支、
  phases.py の位相法、timeline.py の大運) の結果を、人間が読める日本語の
  構造化レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  星や特殊条件の名称そのものは出すが、その意味の説明文は仕様に無いので
  書かない。位相法の合法／散法は分類ラベルの転記であり、吉凶の評価は
  付けない。天中殺・異常干支も成立／該当の記録のみで、吉凶は付けない。

確度表示の原則 (四柱推命側・紫微斗数側と共通):
- レポート内の項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): 三柱・蔵干選択・星の配置・特殊条件の成立判定などの
    決定的計算の結果。
  - 候補 (流派依存): 設定プロファイルに依存する値であることの明示。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、最終節「判定不能・未確定の一覧」に明示する。

算命学は出生時刻を使わない三柱方式であるため、時刻不明による縮退は
無い (陰占・陽占は生年月日だけで完結する)。判定不能になり得るのは
性別不明時の大運の順逆など、時刻以外の入力欠落である。

使い方 (CLI):
    python -m meijutsu_engine.sanmei.report 1990-03-24 --sex male --as-of 2026-12-06
    python -m meijutsu_engine.sanmei.report 1990-03-24   # 性別省略 = 大運は判定不能として明示
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from .. import solar_terms
from ..config import MeijutsuConfig
from ..cycles import normalize_sex
from .chart import SanmeiChart, build_sanmei_chart
from .phases import detect_sanmei_phases
from .timeline import build_sanmei_da_yun

# 確度タグ (四柱推命側 report.py と同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

_PILLAR_LABELS = {"year": "年柱", "month": "月柱", "day": "日柱"}

# 宿命天中殺の類型ごとの成立条件の説明 (判定条件の転記。解釈は書かない)
_TENCHUSATSU_CORE = (
    ("生年天中殺", "日干支の天中殺2支に年支が含まれる", "birth_year"),
    ("生月天中殺", "日干支の天中殺2支に月支が含まれる", "birth_month"),
)
_TENCHUSATSU_EXTENDED = (
    ("生日天中殺", "年干支の天中殺2支に日支が含まれる", "birth_day"),
    ("日座天中殺", "日干支が甲戌または乙亥", "day_seat"),
    ("日居天中殺", "日干支が甲辰または乙巳", "day_residence"),
    ("互換天中殺", "生年天中殺と生日天中殺が両方成立", "gokan"),
    ("同中殺", "年干支と日干支の天中殺が同じ", "same"),
    ("宿命二中殺", "生年天中殺と生月天中殺が両方成立", "double"),
    ("全中殺", "生年天中殺・生月天中殺・日座天中殺が成立", "full"),
)


def _verdict(established: bool) -> str:
    return "成立（計算）" if established else "不成立（計算）"


def _age_at(birth: date, as_of: date) -> int:
    """as_of 時点の満年齢 (現在の大運の判定に使う)。"""
    age = as_of.year - birth.year
    if (as_of.month, as_of.day) < (birth.month, birth.day):
        age -= 1
    return age


def _unknown_section(lines: list[str], items: list[tuple[str, str]], number: int) -> None:
    """判定不能・未確定の一覧 (重複を除いて順序を保つ)。"""
    lines.append(f"## {number}. 判定不能・未確定の一覧")
    lines.append("")
    seen: set[str] = set()
    unique: list[tuple[str, str]] = []
    for item, reason in items:
        if item not in seen:
            seen.add(item)
            unique.append((item, reason))
    lines.append("| 項目 | 状態 | 理由 |")
    lines.append("|---|---|---|")
    for item, reason in unique:
        lines.append(f"| {item} | {TAG_UNKNOWN} | {reason} |")
    lines.append("")
    lines.append(
        "以上は推測で埋めていない項目の一覧である。"
        "本レポートに占断の文章（解釈・意味付け・吉凶判断）は含まれない。"
    )
    lines.append("")


def build_sanmei_report(
    birth_date: date,
    sex: str | None = None,
    config: MeijutsuConfig | None = None,
    as_of: date | None = None,
) -> str:
    """算命学エンジンの計算結果から構造化レポート (Markdown 文字列) を組み立てる。

    - sex が None の場合、大運は順逆を確定できないため計算せず、
      §7 と §8 にその旨を明示する。
    - as_of は「現在の大運」の判定基準日。None の場合は現在の大運を
      判定せず、§7 と §8 にその旨を明示する (今日で代用しない)。
    - 占断の文章は生成しない。返すのは計算結果・検出結果・判定結果の
      転記のみ。
    """
    config = config or MeijutsuConfig()
    sex_norm = normalize_sex(sex) if sex is not None else None
    chart = build_sanmei_chart(birth_date, config=config)
    backend_used = solar_terms.active_backend(config.solar_term_backend)

    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 算命学 構造化レポート")
    lines.append("")
    lines.append(
        "本レポートは計算結果・検出結果・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と精度
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と精度")
    lines.append("")
    lines.append(f"- 生年月日: {birth_date.isoformat()} [{TAG_CALC}]")
    lines.append(
        "- 出生時刻: 使用しない（算命学は出生時刻を使わない三柱方式であり、"
        "時柱は無い。陰占・陽占は生年月日だけで完結する）"
    )
    lines.append(
        f"- 性別: {sex_norm if sex_norm else '未指定'}"
        + (f" [{TAG_CALC}]" if sex_norm else f" [{TAG_UNKNOWN}：大運の順逆に影響]")
    )
    if as_of is not None:
        lines.append(f"- 判定基準日（現在の大運の基準）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定基準日: 未指定（現在の大運は §7 で判定不能として明示する）")
    lines.append("- 使用した設定プロファイル:")
    lines.append(
        f"  - 境界ポリシー: {config.sanmei_boundary_policy} [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - 二十八元プロファイル: {config.sanmei_hidden_stem_profile}"
        "（高尾学館方式のみ実装。朱学院方式は未実装）"
    )
    lines.append(
        f"  - 大運の起運年齢の丸め方式: {config.sanmei_luck_rounding}"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - 伴星（右肩）: {'有効' if config.sanmei_companion_star else '無効（初期値）'}"
    )
    lines.append(
        f"- 節気バックエンド: 設定={config.solar_term_backend}／実際に使用={backend_used} [{TAG_CALC}]"
    )
    for note in chart.notes:
        lines.append(f"  - 注記: {note}")
    if backend_used == "approx":
        unknown_items.append((
            "節気日の精度（節入り日・立春日の境界付近）",
            "節気バックエンドが approx（近似）のため、節入り日・立春日の日付判定が前後する可能性があり、その前後の出生日では年柱・月柱が未確定になり得る。",
        ))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 陰占
    # ------------------------------------------------------------------
    lines.append("## 2. 陰占（三柱と選択蔵干）")
    lines.append("")
    lines.append(
        f"直前の節入り日: {chart.jie_date.isoformat()}／節入りからの経過日数: "
        f"{chart.days_since_jie} 日（0始まり） [{TAG_CALC}]"
    )
    lines.append(
        "蔵干は二十八元（節入りからの経過日数で選択する表）により各柱1つを"
        "選択する。二十八元の選択表は算命学Stock 掲載の高尾学館方式"
        "（二次資料）に基づき、原典（『原典算命学大系』）との直接照合は未了。"
    )
    lines.append("")
    lines.append("| 柱 | 干支 | 天干 | 地支 | 選択蔵干（二十八元） | 確度 |")
    lines.append("|---|---|---|---|---|---|")
    for label, p in (
        ("年柱", chart.year_pillar),
        ("月柱", chart.month_pillar),
        ("日柱", chart.day_pillar),
    ):
        lines.append(
            f"| {label} | {p.name} | {p.stem} | {p.branch} | {p.hidden_stem} | {TAG_CALC} |"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ 陽占（人体図）
    # ------------------------------------------------------------------
    lines.append("## 3. 陽占（人体図）")
    lines.append("")
    lines.append(
        "固定配置の8星（十大主星5 + 十二大従星3）。星の配置と導出の転記のみで、"
        f"意味付けは書かない。 [{TAG_CALC}]"
    )
    lines.append("")
    lines.append("| 位置 | 種別 | 星 | エネルギー点 | 導出に使った組み合わせ | 変換前 | 対象 |")
    lines.append("|---|---|---|---|---|---|---|")
    body = chart.body_chart
    main_rows = [body.head, body.right_hand, body.chest, body.left_hand, body.belly]
    if body.companion is not None:
        main_rows.append(body.companion)
    for mp in main_rows:
        kind = "主星（伴星）" if mp.position == "right_shoulder" else "主星"
        lines.append(
            f"| {mp.position_name} | {kind} | {mp.star} | - | {mp.basis} "
            f"| {mp.ten_god} | {mp.target_stem} |"
        )
    for fp in (body.left_shoulder, body.right_foot, body.left_foot):
        lines.append(
            f"| {fp.position_name} | 従星 | {fp.star} | {fp.energy_points} "
            f"| {fp.basis} | {fp.twelve_stage} | {fp.target_branch} |"
        )
    lines.append("")
    if body.companion is None:
        lines.append(
            "- 右肩（伴星）: 設定 sanmei_companion_star が無効のため配置していない"
            "（伴星は任意モジュール）。"
        )
        lines.append("")

    # ------------------------------------------------------------------
    # ④ 天中殺
    # ------------------------------------------------------------------
    lines.append("## 4. 天中殺")
    lines.append("")
    t = chart.tenchusatsu
    lines.append(
        f"日干支（{chart.day_pillar.name}）の天中殺: {'・'.join(t.day_pair)}"
        f"（日干支が属する旬の空亡） [{TAG_CALC}]"
    )
    lines.append(
        f"年干支（{chart.year_pillar.name}）の天中殺: {'・'.join(t.year_pair)} [{TAG_CALC}]"
    )
    lines.append("")
    lines.append("宿命天中殺 ― 基本型（core）:")
    lines.append("")
    lines.append("| 類型 | 成立条件 | 成立 |")
    lines.append("|---|---|---|")
    for name, condition, attr in _TENCHUSATSU_CORE:
        lines.append(f"| {name} | {condition} | {_verdict(getattr(t, attr))} |")
    lines.append("")
    lines.append("宿命天中殺 ― 拡張型（extended）:")
    lines.append("")
    lines.append("| 類型 | 成立条件 | 成立 |")
    lines.append("|---|---|---|")
    for name, condition, attr in _TENCHUSATSU_EXTENDED:
        lines.append(f"| {name} | {condition} | {_verdict(getattr(t, attr))} |")
    lines.append("")
    lines.append(
        "- 注記: 生時天中殺は、出生時刻を使わない標準方式では算出しない（対象外）。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑤ 異常干支
    # ------------------------------------------------------------------
    lines.append("## 5. 異常干支")
    lines.append("")
    lines.append(
        "高尾系13種の固定表による該当の記録のみ。該当があっても陰占・陽占の"
        f"基本配置は変更しない。 [{TAG_CALC}：判定]"
    )
    lines.append("")
    lines.append("| 柱 | 干支 | 該当 |")
    lines.append("|---|---|---|")
    any_abnormal = False
    for label, p in (
        ("年柱", chart.year_pillar),
        ("月柱", chart.month_pillar),
        ("日柱", chart.day_pillar),
    ):
        if p.abnormal:
            any_abnormal = True
            lines.append(f"| {label} | {p.name} | {p.abnormal} |")
        else:
            lines.append(f"| {label} | {p.name} | 該当なし |")
    lines.append("")
    if not any_abnormal:
        lines.append("該当なし: 高尾系13種の固定表に一致する干支は命式内に無い。")
        lines.append("")

    # ------------------------------------------------------------------
    # ⑥ 位相法
    # ------------------------------------------------------------------
    lines.append("## 6. 位相法（宿命内の干支関係）")
    lines.append("")
    lines.append(
        "陰占3柱同士の関係の検出結果。合法／散法は分類ラベルの転記であり、"
        "吉凶の評価はしない。検出した関係は消去しない（複合関係と基本条件を"
        f"両方記録する）。 [{TAG_CALC}：検出]"
    )
    lines.append("")
    relations = detect_sanmei_phases(chart)
    if relations:
        lines.append("| 分類 | 種類 | 構成 | 対象の柱 | 詳細 | 完成／部分 |")
        lines.append("|---|---|---|---|---|---|")
        for r in relations:
            pillars_jp = "・".join(_PILLAR_LABELS.get(p, p) for p in r.pillars)
            if r.complete is True:
                completeness = "完成"
            elif r.complete is False:
                completeness = "部分成立"
            else:
                completeness = "-"
            lines.append(
                f"| {r.category} | {r.type} | {r.members} | {pillars_jp} "
                f"| {r.detail or '-'} | {completeness} |"
            )
    else:
        lines.append("検出結果: なし（基本8分類・特殊・拡張のいずれの条件にも一致しない）。")
    lines.append("")
    unknown_items.append((
        "位相法の天剋地冲・暗合",
        "適用条件・詳細な陰陽条件が原典未確認のため未実装であり、本レポートでは判定していない。",
    ))

    # ------------------------------------------------------------------
    # ⑦ 大運表
    # ------------------------------------------------------------------
    lines.append("## 7. 大運")
    lines.append("")
    current_found = False
    if sex_norm is None:
        lines.append(
            f"大運: 性別が未指定のため順逆を確定できず、計算していない。 [{TAG_UNKNOWN}]"
        )
        unknown_items.append((
            "大運（順逆・干支列・起運年齢）",
            "性別が未指定のため順逆（陽年男・陰年女=順行／陰年男・陽年女=逆行）を確定できない。",
        ))
    else:
        da_yun = build_sanmei_da_yun(chart, sex_norm, config)
        direction_jp = "順行" if da_yun.direction == "forward" else "逆行"
        lines.append(f"- 順逆: {direction_jp} [{TAG_CALC}]")
        lines.append(
            f"- 起運年齢: {da_yun.start_age_years} 歳運"
            f"（対象節までの日数 {da_yun.days_counted} 日 ÷ 3 を "
            f"{da_yun.rounding} で丸め、補正を適用） [{TAG_CALC}]"
        )
        for note in da_yun.notes:
            lines.append(f"- 注記: {note}")
        age_now = _age_at(birth_date, as_of) if as_of is not None else None
        if age_now is not None:
            lines.append(
                f"- 判定基準日時点の満年齢: {age_now} 歳（現在の大運の判定に使用）"
            )
        lines.append("")
        lines.append(
            "| # | 年齢範囲 | 干支 | 十大主星 | 十二大従星 | エネルギー点 | 大運天中殺 | 現在 |"
        )
        lines.append("|---|---|---|---|---|---|---|---|")
        for p in da_yun.pillars:
            is_current = (
                age_now is not None and p.start_age <= age_now <= p.end_age
            )
            current_found = current_found or is_current
            lines.append(
                f"| {p.index + 1} | {p.start_age}〜{p.end_age} 歳 | {p.name} "
                f"| {p.main_star} | {p.follower.star} | {p.follower.energy_points} "
                f"| {'該当' if p.tenchusatsu else '-'} | {'現在' if is_current else ''} |"
            )
        lines.append("")
        if as_of is None:
            unknown_items.append((
                "現在の大運",
                "判定基準日（--as-of）が未指定のため、現在の大運を判定していない。",
            ))
        elif not current_found:
            if age_now is not None and age_now < da_yun.start_age_years:
                lines.append(
                    "現在の大運: 判定基準日時点の満年齢が起運年齢に満たないため、"
                    "大運はまだ始まっていない（起運前）。"
                )
                unknown_items.append((
                    "現在の大運（起運前）",
                    "判定基準日時点では起運前のため、現在の大運は無い。起運前期間の扱いは算命学エンジンでは未実装（判定不能）。",
                ))
            else:
                lines.append(
                    "現在の大運: 判定基準日時点の満年齢が表示範囲（10運分）の外にある。"
                )
                unknown_items.append((
                    "現在の大運（表示範囲外）",
                    "大運表は10運分を表示しており、判定基準日時点の年齢がその範囲外のため現在の大運は判定不能。",
                ))
    lines.append("")

    # ------------------------------------------------------------------
    # ⑧ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    unknown_items.append((
        "二十八元の朱学院方式プロファイル",
        "節入り日の数え方が異なる朱学院方式は、境界の表データが未確定のため未実装。現行は高尾学館方式（takao）のみ。",
    ))
    unknown_items.append((
        "異常干支の朱学院7種",
        "朱学院の7種は一覧が未確定（甲午のみ確認）のため判定していない。現行は高尾系13種のみ。",
    ))
    if any(
        p.abnormal == "暗合異常干支"
        for p in (chart.year_pillar, chart.month_pillar, chart.day_pillar)
    ):
        unknown_items.append((
            "暗合異常干支に伴う十二大従星の再計算",
            "この命式には暗合異常干支が含まれるが、暗合に伴う従星の再計算（時間移動等の追加占技）は未実装であり、人体図は基本配置のままである。",
        ))
    _unknown_section(lines, unknown_items, 8)

    return "\n".join(lines)


# 後方互換・別名
generate_sanmei_report = build_sanmei_report
build_sanmei_markdown_report = build_sanmei_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.sanmei.report",
        description="算命学 構造化レポートを標準出力に出す",
    )
    parser.add_argument("birth_date", help="生年月日 YYYY-MM-DD")
    parser.add_argument("--sex", choices=["male", "female"], default=None,
                        help="性別 (大運の順逆に必要。省略時は大運を判定不能として明示)")
    parser.add_argument("--as-of", default=None,
                        help="判定基準日 YYYY-MM-DD (現在の大運用。省略時は現在の大運を判定不能として明示)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
    except ValueError as e:
        print(f"入力形式エラー: {e} (日付は YYYY-MM-DD)", file=sys.stderr)
        return 2
    try:
        report = build_sanmei_report(
            birth_date, sex=args.sex, as_of=as_of
        )
    except ValueError as e:
        print(f"計算エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
