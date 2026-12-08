"""L4 v1 ― 構造化レポート生成 (占断の文章を創作する層ではない)。

位置づけ (仕様 §1.1 の4層分離):
- 本モジュールは L1/L2 の計算結果、Phase 3 の周期展開、神煞モジュールの
  検出結果、L3 理論エンジンの候補列挙を、人間が読める日本語の
  構造化レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  十神や神煞の名称そのものは出すが、その意味の説明文は仕様に無いので
  書かない。旺衰の証拠文などは L3 が生成した文字列をそのまま転記する。

確度表示の原則:
- レポート内の全項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): L1/L2 の決定的計算・対応表による検出の結果。
  - 候補 (流派依存): L3 が候補段階で返すもの (旺衰・格局・用神)。
    最終確定はしていない。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、§7「判定不能・未確定の一覧」に明示する。

使い方 (CLI):
    python -m meijutsu_engine.report 1990-03-24 10:30 --sex male
    python -m meijutsu_engine.report 1990-03-24            # 時刻省略 = 三柱
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time

from . import solar_terms
from .chart import Chart, build_chart
from .config import MeijutsuConfig
from .cycles import build_da_yun, flow_pillars, normalize_sex
from .shensha import shensha_report
from .theory import theory_report

# 確度タグ (レポート内の全項目に付ける)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

_PILLAR_LABELS = {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "時柱"}
_BASIS_LABELS = {
    "day_stem": "日干基準",
    "year_stem": "年干基準",
    "day_branch": "日支基準",
    "year_branch": "年支基準",
}
_ELEMENT_ORDER = ["木", "火", "土", "金", "水"]


def _fmt_zanggan(pillar) -> str:
    if not pillar.zanggan:
        return "-"
    return "、".join(
        f"{stem}（{kind}・{god}）" if god else f"{stem}（{kind}）"
        for stem, kind, god in pillar.zanggan
    )


def _input_status(chart: Chart, birth_time: time | None) -> list[str]:
    """§7 に載せるべき入力起因の未確定事項を (項目, 理由) で集める前段の材料。"""
    items: list[tuple[str, str]] = []
    if chart.hour_pillar is None:
        items.append((
            "時柱および時柱に基づく項目",
            "出生時刻が不明のため時柱を生成していない（補完していない）。",
        ))
        items.append((
            "神煞の検出範囲",
            "時刻不明のため検出対象は3柱分の地支に限られる（時柱は対象外）。",
        ))
        items.append((
            "L3 旺衰の得地・得勢の材料",
            "時刻不明のため材料は3柱分に限られる（L3 の注記のとおり）。",
        ))
    if chart.birth_time_hypothesis:
        items.append((
            "推定出生時刻に基づく計算",
            f"推定時刻「{chart.birth_time_hypothesis}」は hypothesis として保持するのみで、計算には使用していない。",
        ))
    return items


def build_report(
    birth_date: date,
    birth_time: time | None = None,
    sex: str | None = None,
    config: MeijutsuConfig | None = None,
    birth_time_hypothesis: str | None = None,
    as_of: date | None = None,
) -> str:
    """エンジンの計算結果から構造化レポート (Markdown 文字列) を組み立てる。

    - sex が None の場合、大運は順逆を確定できないため計算せず、
      §4 と §7 にその旨を明示する。
    - as_of は「現在」の流年・現在の大運の判定基準日 (デフォルト: 今日)。
      テスト等の再現性のため明示指定できる。
    - 占断の文章は生成しない。返すのは計算結果・検出結果・候補の転記のみ。
    """
    config = config or MeijutsuConfig()
    as_of = as_of or date.today()
    chart = build_chart(birth_date, birth_time, config, birth_time_hypothesis)
    backend_used = solar_terms.active_backend(config.solar_term_backend)
    sex_norm = normalize_sex(sex) if sex is not None else None

    unknown_items: list[tuple[str, str]] = _input_status(chart, birth_time)

    lines: list[str] = []
    lines.append("# 四柱推命 構造化レポート（L4 v1）")
    lines.append("")
    lines.append(
        "本レポートは計算結果・検出結果・候補の構造化転記であり、"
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
    if birth_time is None:
        lines.append(f"- 出生時刻: 不明（入力なし） [{TAG_UNKNOWN}]")
        lines.append("  - 時刻は補完していない。本レポートは三柱（年柱・月柱・日柱）で構成する。")
    else:
        lines.append(f"- 出生時刻: {birth_time.strftime('%H:%M')}（入力値） [{TAG_CALC}]")
    if chart.birth_time_hypothesis:
        lines.append(
            f"- 推定出生時刻 (hypothesis): {chart.birth_time_hypothesis}"
            "（確定情報とは分離して保持し、計算には使用していない）"
        )
    lines.append(f"- 性別: {sex_norm if sex_norm else '未指定'}"
                 + (f" [{TAG_CALC}]" if sex_norm else f" [{TAG_UNKNOWN}：大運の順逆に影響]"))
    lines.append(f"- 判定基準日（現在の大運・流年の基準）: {as_of.isoformat()} [{TAG_CALC}]")
    lines.append("- 使用した設定プロファイル:")
    lines.append(f"  - 子時方式: {config.zi_hour_mode} [{TAG_CAND}：流派分岐を設定化したもの]")
    lines.append(f"  - 真太陽時: {config.true_solar_time}"
                 f"（経度: {config.longitude if config.longitude is not None else '未指定'}、"
                 f"標準時中央経度: {config.standard_meridian}）")
    lines.append(f"  - 蔵干プロファイル: {config.zanggan_profile}")
    lines.append(f"  - 五行集計方式: {config.element_count_method}方式")
    lines.append(f"  - 大運の起運方式: {config.luck_start_method}")
    lines.append(f"  - 六破の検出: {'有効（拡張扱い）' if config.detect_liupo else '無効（デフォルト）'}")
    lines.append(f"- 節気バックエンド: 設定={config.solar_term_backend}／実際に使用={backend_used} [{TAG_CALC}]")
    for note in chart.notes:
        lines.append(f"  - 注記: {note}")
    if backend_used == "approx":
        unknown_items.append((
            "節気時刻の精度（年柱・月柱の境界付近）",
            "節気バックエンドが approx（近似）のため、節入り前後おおよそ30分以内の出生では年柱・月柱が未確定になり得る。",
        ))
    lines.append("")

    # ------------------------------------------------------------------
    # ② 命式
    # ------------------------------------------------------------------
    pillar_title = "三柱" if chart.is_three_pillar else "四柱"
    lines.append(f"## 2. 命式（{pillar_title}）")
    lines.append("")
    lines.append(f"空亡（日柱の旬による）: {'・'.join(chart.kongwang)} [{TAG_CALC}]")
    lines.append("")
    lines.append("| 柱 | 干支 | 十神 | 蔵干（区分・十神） | 十二運 | 空亡該当 | 納音 | 確度 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    pillar_rows = [
        ("年柱", chart.year_pillar),
        ("月柱", chart.month_pillar),
        ("日柱", chart.day_pillar),
    ]
    if chart.hour_pillar is not None:
        pillar_rows.append(("時柱", chart.hour_pillar))
    for label, p in pillar_rows:
        kong = "該当" if p.branch in chart.kongwang else "-"
        lines.append(
            f"| {label} | {p.name} | {p.ten_god or '-'} | {_fmt_zanggan(p)} "
            f"| {p.twelve_stage or '-'} | {kong} | {p.nayin} | {TAG_CALC} |"
        )
    if chart.hour_pillar is None:
        lines.append("")
        lines.append(f"時柱: なし（出生時刻不明） [{TAG_UNKNOWN}]")
    lines.append("")

    # ------------------------------------------------------------------
    # ③ 五行集計
    # ------------------------------------------------------------------
    lines.append("## 3. 五行集計")
    lines.append("")
    lines.append(
        f"集計方式: {config.element_count_method}方式"
        "（各柱の天干の五行 + 地支本気の五行をカウント）。"
        "本集計は単なるカウントであり、旺衰判定ではない。"
        f" [{TAG_CALC}]"
    )
    lines.append("")
    lines.append("| 五行 | " + " | ".join(_ELEMENT_ORDER) + " |")
    lines.append("|---|" + "---|" * len(_ELEMENT_ORDER))
    lines.append("| 件数 | " + " | ".join(str(chart.element_counts.get(e, 0)) for e in _ELEMENT_ORDER) + " |")
    if chart.is_three_pillar:
        lines.append("")
        lines.append("注記: 時刻不明のため集計は3柱分（時柱を含まない）。")
    lines.append("")

    # ------------------------------------------------------------------
    # ④ 大運・現在の流年
    # ------------------------------------------------------------------
    lines.append("## 4. 大運・現在の流年")
    lines.append("")
    if sex_norm is None:
        lines.append(f"大運: 性別が未指定のため順逆を確定できず、計算していない。 [{TAG_UNKNOWN}]")
        unknown_items.append((
            "大運（順逆・干支列・起運年齢）",
            "性別が未指定のため順逆（陽年男・陰年女=順行／陰年男・陽年女=逆行）を確定できない。",
        ))
    else:
        da_yun = build_da_yun(birth_date, birth_time, sex_norm, config)
        direction_jp = "順行" if da_yun.direction == "forward" else "逆行"
        lines.append(f"- 順逆: {direction_jp} [{TAG_CALC}]")
        lines.append(f"- 起運方式: {da_yun.start_method}")
        if birth_time is None:
            lines.append(
                f"- 起運年齢: 約 {da_yun.start_age_years:.2f} 歳"
                "（出生時刻不明のため当日の正午を代表値とした近似。補完ではない） [未確定：時刻精度に依存]"
            )
            unknown_items.append((
                "大運の起運年齢の時刻精度",
                "出生時刻不明のため正午を代表値として計算した近似であり、時刻精度の確定はできない。",
            ))
        else:
            lines.append(f"- 起運年齢: 約 {da_yun.start_age_years:.2f} 歳 [{TAG_CALC}]")
        lines.append(f"- 起運日時（近似変換・提示用）: {da_yun.start_datetime.isoformat()}")
        for note in da_yun.notes:
            lines.append(f"- 注記: {note}")
        lines.append("")
        lines.append("| # | 干支 | 十神 | 開始年齢 | 期間 | 現在 |")
        lines.append("|---|---|---|---|---|---|")
        current_found = False
        for p in da_yun.pillars:
            is_current = p.start_date <= as_of < p.end_date
            current_found = current_found or is_current
            lines.append(
                f"| {p.index + 1} | {p.name} | {p.ten_god} | 約 {p.start_age_years:.2f} 歳 "
                f"| {p.start_date.isoformat()} 〜 {(p.end_date.isoformat())} の前日まで "
                f"| {'現在' if is_current else ''} |"
            )
        if not current_found:
            lines.append("")
            lines.append(
                "現在の大運: 判定基準日が起運前、または表示範囲（10運分）の外にある。"
                "起運前期間（小運・童限）の扱いは未実装のため、その期間については判定不能。"
            )
            unknown_items.append((
                "現在の大運（起運前期間の場合）",
                "起運前期間（小運・童限）の扱いが未実装のため、起運前の期間の大運は判定不能。",
            ))
    # 流年は性別・時刻に依存せず計算できる
    flow = flow_pillars(
        datetime(as_of.year, as_of.month, as_of.day, 12, 0),
        day_stem=chart.day_pillar.stem,
        config=config,
    )
    fy = flow["year"]
    lines.append("")
    lines.append(
        f"現在の流年（{as_of.isoformat()} 時点・立春切替）: {fy.name}"
        f"（日主 {chart.day_pillar.stem} に対する十神: {fy.ten_god}） [{TAG_CALC}]"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑤ 神煞
    # ------------------------------------------------------------------
    lines.append("## 5. 神煞の検出結果")
    lines.append("")
    lines.append(
        "対応表に基づく存在の検出のみ。吉凶は付けない。各検出には算出基準と典拠を付す。"
        f" [{TAG_CALC}：検出]"
    )
    lines.append("")
    shensha = shensha_report(chart)
    if shensha["hits"]:
        lines.append("| 神煞 | 対象地支 | 検出された柱 | 算出基準 | 典拠 |")
        lines.append("|---|---|---|---|---|")
        for h in shensha["hits"]:
            basis = f"{_BASIS_LABELS.get(h['basis_kind'], h['basis_kind'])}（{h['basis_value']}）"
            lines.append(
                f"| {h['name']} | {h['branch']} | {_PILLAR_LABELS.get(h['pillar'], h['pillar'])} "
                f"| {basis} | {h['source']} |"
            )
    else:
        lines.append("検出結果: なし（第1段階の対象6種の対応表に一致する地支は命式内に無い）。")
    lines.append("")
    for note in shensha["notes"]:
        lines.append(f"- 注記: {note}")
        if "未設定" in note and "羊刃" in note:
            unknown_items.append((
                "羊刃（陰干）",
                "E.L.I.S. 仕様の第1段階では陰干の羊刃は未設定のため検出対象外（判定不能）。",
            ))
    lines.append("")

    # ------------------------------------------------------------------
    # ⑥ L3 の結果
    # ------------------------------------------------------------------
    lines.append("## 6. L3 子平理論エンジンの結果")
    lines.append("")
    theory = theory_report(chart)

    strength = theory["strength"]
    lines.append(f"### 旺衰 [{TAG_CAND}]")
    lines.append("")
    lines.append(f"- 結論: {strength['conclusion']}")
    lines.append(f"- 確度: {strength['confidence']}")
    lines.append("- 証拠（結論を支持する材料）:")
    for e in strength["evidence"]:
        lines.append(f"  - {e}")
    lines.append("- 反証（結論と逆向きの材料）:")
    if strength["counter_evidence"]:
        for e in strength["counter_evidence"]:
            lines.append(f"  - {e}")
    else:
        lines.append("  - なし")
    lines.append("")

    lines.append(f"### 格局候補 [{TAG_CAND}]")
    lines.append("")
    if theory["patterns"]:
        lines.append("| 格局候補 | 十神 | 根拠（月支蔵干） | 状態 | 透干 |")
        lines.append("|---|---|---|---|---|")
        for p in theory["patterns"]:
            lines.append(
                f"| {p['name']} | {p['ten_god']} | {p['basis_stem']}（{p['basis_kind']}） "
                f"| {p['status']} | {'あり' if p['transparent'] else 'なし'} |"
            )
    else:
        lines.append("格局候補: なし")
    lines.append("")

    lines.append(f"### 用神候補（方式別・統合しない） [{TAG_CAND}]")
    lines.append("")
    yojin = theory["yojin"]
    for key, label in (("fuyoku", "扶抑"), ("choko", "調候"), ("kakkyoku", "格局")):
        section = yojin[key]
        lines.append(f"#### {label}方式")
        if key == "kakkyoku":
            lines.append(
                f"- 候補: 月令の十神「{section['ten_god']}」（干: {section['stem']}、五行: {section['element']}、格局候補: {section['pattern']}）"
            )
        else:
            if "basis" in section:
                lines.append(f"- 基準: {section['basis']}")
            if "season" in section:
                lines.append(f"- 季節区分: {section['season']}")
            cands = section.get("candidates", [])
            if cands:
                lines.append("- 候補: " + "、".join(f"{c['element']}（{c['role']}）" for c in cands))
            else:
                lines.append("- 候補: なし（未確定）")
                unknown_items.append((
                    f"用神候補（{label}方式）",
                    f"{label}方式の候補は未確定である（{section.get('note', '')}）。",
                ))
        if section.get("note"):
            lines.append(f"- 注記: {section['note']}")
        lines.append("")
    if yojin["conflicts"]:
        lines.append("方式間の食い違い（統合はしない）:")
        for c in yojin["conflicts"]:
            lines.append(f"- {' × '.join(c['methods'])}: {c['detail']}")
        unknown_items.append((
            "用神の方式間一致",
            "方式間で候補が食い違う項目がある（§6 の conflicts 参照）。方式を統合した最終決定はしていない。",
        ))
        lines.append("")

    lines.append(f"### 干支関係の一覧 [{TAG_CALC}：検出]")
    lines.append("")
    lines.append("検出した関係は消去しない（合があっても冲は冲として残す）。")
    lines.append("")
    if theory["relations"]:
        lines.append("| 区分 | 種別 | 構成 | 柱 | 詳細 |")
        lines.append("|---|---|---|---|---|")
        for r in theory["relations"]:
            pillars_jp = "・".join(_PILLAR_LABELS.get(p, p) for p in r["pillars"])
            detail = r["detail"] or "-"
            if r["extension"]:
                detail += "（拡張扱い）"
            lines.append(f"| {r['category']} | {r['type']} | {r['members']} | {pillars_jp} | {detail} |")
    else:
        lines.append("検出結果: なし")
    lines.append("")
    for note in theory["notes"]:
        lines.append(f"- 注記（L3）: {note}")
    lines.append("")

    # L3 由来の恒常的な未確定事項
    unknown_items.append((
        "旺衰の最終確定",
        "L3 v1 は候補（身強候補／身弱候補／中和候補）までであり、流派により判定が変わり得るため最終確定はしていない。",
    ))
    unknown_items.append((
        "格局の成格／破格の最終判定",
        "L3 v1 は「成立候補」までであり、成格／破格の最終判定は未実装（判定不能）。",
    ))
    unknown_items.append((
        "用神の最終決定",
        "L3 v1 は方式別（扶抑／調候／格局）の候補列挙までであり、方式を統合した最終決定はしていない。",
    ))
    if not config.detect_liupo:
        unknown_items.append((
            "六破",
            "古典的統一性がないため拡張扱いとし、デフォルトでは検出していない。本レポートでは判定していない（設定で有効化可能）。",
        ))

    # ------------------------------------------------------------------
    # ⑦ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    lines.append("## 7. 判定不能・未確定の一覧")
    lines.append("")
    # 重複を除いて順序を保つ
    seen: set[str] = set()
    unique_items: list[tuple[str, str]] = []
    for item, reason in unknown_items:
        if item not in seen:
            seen.add(item)
            unique_items.append((item, reason))
    lines.append("| 項目 | 状態 | 理由 |")
    lines.append("|---|---|---|")
    for item, reason in unique_items:
        lines.append(f"| {item} | {TAG_UNKNOWN} | {reason} |")
    lines.append("")
    lines.append(
        "以上は推測で埋めていない項目の一覧である。"
        "本レポートに占断の文章（解釈・意味付け・吉凶判断）は含まれない（L4 v1 の範囲外）。"
    )
    lines.append("")
    return "\n".join(lines)


# 後方互換・別名
generate_report = build_report
build_markdown_report = build_report


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.report",
        description="四柱推命 構造化レポート (L4 v1) を標準出力に出す",
    )
    parser.add_argument("birth_date", help="生年月日 YYYY-MM-DD")
    parser.add_argument(
        "birth_time",
        nargs="?",
        default=None,
        help="出生時刻 HH:MM (省略時は時刻不明として三柱レポートになる)",
    )
    parser.add_argument("--sex", choices=["male", "female"], default=None,
                        help="性別 (大運の順逆に必要。省略時は大運を判定不能として明示)")
    parser.add_argument("--as-of", default=None,
                        help="判定基準日 YYYY-MM-DD (現在の大運・流年用。省略時は今日)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
        birth_time = None
        if args.birth_time is not None:
            hh, mm = args.birth_time.split(":")
            birth_time = time(int(hh), int(mm))
        as_of = date.fromisoformat(args.as_of) if args.as_of else None
    except ValueError as e:
        print(f"入力形式エラー: {e} (日付は YYYY-MM-DD、時刻は HH:MM)", file=sys.stderr)
        return 2
    report = build_report(birth_date, birth_time, sex=args.sex, as_of=as_of)
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
