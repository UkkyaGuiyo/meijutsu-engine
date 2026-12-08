"""西洋占星術の構造化レポート生成 (Phase 16。四柱推命側 report.py・
紫微斗数側 ziwei/report.py・算命学側 sanmei/report.py の作法を踏襲)。

位置づけ:
- 本モジュールは西洋占星術エンジン (chart.py のチャート生成・
  アスペクト・パターン・基本ディグニティ、dignities.py の拡張
  ディグニティ) の結果を、人間が読める日本語の構造化レポート
  (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  アスペクトやディグニティの名称そのものは出すが、その意味の説明文は
  仕様に無いので書かない。ディグニティは事実の併記のみで、
  スコア化しない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): 天体位置・サイン割り当て・アスペクト成立・
    ディグニティ判定などの決定的計算の結果。
  - 候補 (流派依存): 設定プロファイルに依存する値であることの明示。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、最終節「判定不能・未確定の一覧」に明示する。

入力欠落 (出生時刻不明) への対処:
- 時刻不明の入力では ASC・MC・ハウス・パート・オブ・フォーチュンを
  推測で作らない。build_western_time_unknown_report が、その日の
  天体位置の範囲 (黄経の値域と取り得るサイン候補) を保持する形の
  レポートを生成し、角度・ハウス系は全節で判定不能と明示する。

使い方 (CLI):
    python -m meijutsu_engine.western.report 1990-03-24 10:30 \\
        --tz Asia/Tokyo --lat 35.6762 --lon 139.6503
    python -m meijutsu_engine.western.report 1990-03-24 \\
        --tz Asia/Tokyo --lat 35.6762 --lon 139.6503 --time-unknown
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time

from ..config import MeijutsuConfig
from .chart import (
    WesternChart,
    WesternDayRange,
    _house_of_cusps,
    _house_of_whole_sign,
    build_western_chart,
    build_western_day_range,
)
from .constants import (
    ASPECT_NAMES_JA,
    BODY_NAMES_JA,
    CLASSICAL_BODIES,
    SIGN_NAMES_JA,
)
from .dignities import face_ruler, solar_relation, term_ruler, triplicity_rulers
from .ephemeris import (
    EphemerisUnavailableError,
    HouseCalculationError,
    SwissEphemerisAdapter,
)

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

_DIGNITY_LABELS = {
    "domicile": "ドミサイル（支配）",
    "detriment": "デトリメント（障害）",
    "exaltation": "エグザルテーション（高揚）",
    "fall": "フォール（下降）",
}
_ASPECT_STATE_LABELS = {
    "applying": "適用（アプリケイション）",
    "separating": "分離（セパレーション）",
    "stationary": "静止（オーブの変化なし）",
}
_PATTERN_LABELS = {
    "grand_trine": "グランドトライン",
    "t_square": "Tスクエア",
    "grand_cross": "グランドクロス",
    "yod": "ヨッド",
    "kite": "カイト",
}
_SOLAR_RELATION_LABELS = {
    "cazimi": "カジミ",
    "combust": "コンバスト",
    "under_the_beams": "アンダー・ザ・ビームス",
}
_ELEMENT_LABELS = {"fire": "火", "earth": "地", "air": "風", "water": "水"}
_TRIPLICITY_ROLE_LABELS = {
    "day": "昼の支配星",
    "night": "夜の支配星",
    "participating": "参加支配星",
}
# 天体ごとに使われた暦種別の表示名。ファイル使用時と Moshier 暦を
# 必ず区別して表示する (黙って精度の落ちる暦に切り替えない)
_EPHEMERIS_LABELS = {
    "swiss_ephemeris": "Swiss Ephemeris ファイル",
    "jpl": "JPL",
    "moshier": "Moshier 暦（エフェメリスファイルなし・精度はファイル使用時より落ちる）",
}
_NODE_TYPE_LABELS = {"true": "真ノード", "mean": "平均ノード"}
_ZODIAC_LABELS = {"tropical": "トロピカル", "sidereal": "サイデリアル"}


def _body_ja(body: str) -> str:
    return BODY_NAMES_JA.get(body, body)


def _sign_ja(sign: str) -> str:
    return SIGN_NAMES_JA.get(sign, sign)


def _fmt_deg(degree_in_sign: float) -> str:
    """サイン内度数を 度°分′ 形式にする (例: 3.151 -> 3°09′)。"""
    deg = int(degree_in_sign)
    minutes = int(round((degree_in_sign - deg) * 60.0))
    if minutes == 60:  # 丸めで 60 分になった場合は度へ繰り上げる
        deg += 1
        minutes = 0
    return f"{deg}°{minutes:02d}′"


def _fmt_sign_pos(longitude: float) -> str:
    """黄経を「サイン 度°分′」形式にする。"""
    from .chart import sign_of

    sign, deg = sign_of(longitude)
    return f"{_sign_ja(sign)} {_fmt_deg(deg)}"


def _fmt_lon(longitude: float) -> str:
    return f"{longitude % 360.0:.2f}°"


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


def _ephemeris_breakdown(pairs: list[tuple[str, str]]) -> list[str]:
    """(天体, 暦種別) の列から、使用暦の内訳の表示行を作る。"""
    by_kind: dict[str, list[str]] = {}
    for body, kind in pairs:
        by_kind.setdefault(kind, []).append(_body_ja(body))
    rows = []
    for kind, bodies in by_kind.items():
        label = _EPHEMERIS_LABELS.get(kind, kind)
        rows.append(f"    - {label}: {'・'.join(bodies)}")
    return rows


# ---------------------------------------------------------------------------
# 出生時刻が分かる場合のレポート
# ---------------------------------------------------------------------------


def build_western_report(
    local_datetime: datetime,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    fold: int | None = None,
    adapter: SwissEphemerisAdapter | None = None,
) -> str:
    """出生チャートから構造化レポート (Markdown 文字列) を組み立てる。

    local_datetime は現地時刻 (naive)、tz_name は IANA タイムゾーン ID、
    latitude / longitude は出生地の地理座標 (北緯・東経を正)。
    占断の文章は生成しない。返すのは計算結果・検出結果・判定結果の
    転記のみ。
    """
    config = config or MeijutsuConfig()
    chart = build_western_chart(
        local_datetime, tz_name, latitude, longitude, config,
        fold=fold, adapter=adapter,
    )
    return _render_natal_report(chart, config)


def _render_natal_report(chart: WesternChart, config: MeijutsuConfig) -> str:
    meta = chart.metadata
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 西洋占星術 構造化レポート")
    lines.append("")
    lines.append(
        "本レポートは計算結果・検出結果・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と計算条件
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と計算条件")
    lines.append("")
    lines.append(
        f"- 出生日時（現地）: {chart.local_datetime.strftime('%Y-%m-%d %H:%M')} "
        f"（タイムゾーン: {chart.tz_name}、UTCオフセット: {meta.get('utc_offset')}）"
        f" [{TAG_CALC}]"
    )
    lines.append(
        f"- 出生日時（UTC）: {chart.utc_datetime.strftime('%Y-%m-%d %H:%M')} UTC"
        f"／ユリウス日（UT）: {chart.julian_day:.5f} [{TAG_CALC}]"
    )
    lines.append(
        f"- 出生地: 緯度 {chart.latitude}／経度 {chart.longitude} [{TAG_CALC}]"
    )
    kind_note = ""
    if chart.chart_kind == "noon_reference":
        kind_note = "（ヌーンチャート: 参考用の代表時刻チャート）"
    elif chart.chart_kind == "solar_return":
        kind_note = "（ソーラーリターンチャート）"
    lines.append(f"- チャート種別: {chart.chart_kind}{kind_note}")
    lines.append("- 使用した設定プロファイル:")
    zodiac = meta.get("zodiac", "tropical")
    lines.append(
        f"  - 黄道方式: {_ZODIAC_LABELS.get(zodiac, zodiac)} [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - ハウス方式: 要求={chart.house_system_requested}／実効={chart.house_system_effective}"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - オーブプロファイル: {config.western_orb_profile} [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    node_type = meta.get("node_type", config.western_node_type)
    lines.append(
        f"  - ノード種別: {_NODE_TYPE_LABELS.get(node_type, node_type)}（{node_type}）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - トリプリシティ方式: {config.western_triplicity_system}"
        f"／太陽との関係のプロファイル: {config.western_solar_relation_profile}"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"- エフェメリス: {meta.get('ephemeris_library')} "
        f"{meta.get('ephemeris_version')}（pyswisseph 経由） [{TAG_CALC}]"
    )
    lines.append(f"  - エフェメリスファイルのパス: {meta.get('ephe_path')}")
    lines.append("  - 使用した暦の内訳（天体ごと）:")
    pairs = [(b, p.ephemeris) for b, p in chart.bodies.items()]
    pairs.append(("north_node", chart.north_node.ephemeris))
    pairs.append(("south_node", chart.south_node.ephemeris))
    lines.extend(_ephemeris_breakdown(pairs))
    for note in chart.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # ② 天体表
    # ------------------------------------------------------------------
    lines.append("## 2. 天体表")
    lines.append("")
    lines.append(
        f"地心・見かけの位置、黄道座標（トロピカル）。 [{TAG_CALC}]"
    )
    lines.append("")
    lines.append(
        "| 天体 | サイン・度数 | 黄経 | 黄緯 | ハウス | 逆行 | 速度（度/日） | 使用暦 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    all_positions = list(chart.bodies.values()) + [chart.north_node, chart.south_node]
    for p in all_positions:
        lines.append(
            f"| {_body_ja(p.body)} | {_sign_ja(p.sign)} {_fmt_deg(p.degree_in_sign)} "
            f"| {_fmt_lon(p.longitude)} | {p.latitude:+.3f}° | 第{p.house}ハウス "
            f"| {'逆行' if p.retrograde else '-'} | {p.speed_longitude:+.3f} "
            f"| {_EPHEMERIS_LABELS.get(p.ephemeris, p.ephemeris)} |"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ アングルとハウスカスプ
    # ------------------------------------------------------------------
    lines.append("## 3. アングルとハウスカスプ")
    lines.append("")
    if chart.house_fallback_reason is not None:
        lines.append(
            f"- ハウス方式のフォールバック: 要求方式 {chart.house_system_requested} では"
            f"計算できず、{chart.house_system_effective} で計算した。"
        )
        lines.append(f"  - 理由: {chart.house_fallback_reason}")
    else:
        lines.append(
            f"- ハウス方式: {chart.house_system_effective}（フォールバックなし）"
        )
    lines.append(
        f"- ASC（アセンダント）: {_fmt_sign_pos(chart.ascendant)}"
        f"（黄経 {_fmt_lon(chart.ascendant)}） [{TAG_CALC}]"
    )
    lines.append(
        f"- MC（ミディアム・コエリ）: {_fmt_sign_pos(chart.midheaven)}"
        f"（黄経 {_fmt_lon(chart.midheaven)}） [{TAG_CALC}]"
    )
    lines.append("")
    lines.append("| ハウス | カスプ（サイン・度数） | カスプ黄経 |")
    lines.append("|---|---|---|")
    for i, cusp in enumerate(chart.cusps, start=1):
        lines.append(f"| 第{i}ハウス | {_fmt_sign_pos(cusp)} | {_fmt_lon(cusp)} |")
    lines.append("")

    # ------------------------------------------------------------------
    # ④ アスペクト表
    # ------------------------------------------------------------------
    lines.append("## 4. アスペクト")
    lines.append("")
    lines.append(
        "10天体間の成立アスペクトのみを転記する（ノード・アングルとの"
        f"アスペクトは未実装で、判定していない）。 [{TAG_CALC}：検出]"
    )
    lines.append("")
    if chart.aspects:
        lines.append(
            "| 天体A | 天体B | アスペクト | 正確な角度 | オーブ | オーブ上限 | 状態 |"
        )
        lines.append("|---|---|---|---|---|---|---|")
        for a in chart.aspects:
            lines.append(
                f"| {_body_ja(a.body_a)} | {_body_ja(a.body_b)} "
                f"| {ASPECT_NAMES_JA.get(a.aspect, a.aspect)} | {a.angle:.0f}° "
                f"| {a.orb:.2f}° | {a.orb_limit:.0f}° "
                f"| {_ASPECT_STATE_LABELS.get(a.state, a.state)} |"
            )
    else:
        lines.append("検出結果: なし（採用したオーブの範囲で成立するアスペクトは無い）。")
    lines.append("")

    # ------------------------------------------------------------------
    # ⑤ アスペクトパターン
    # ------------------------------------------------------------------
    lines.append("## 5. アスペクトパターン")
    lines.append("")
    lines.append(
        "幾何条件による機械判定の結果のみを転記し、パターンの解釈は"
        f"書かない。 [{TAG_CALC}：検出]"
    )
    lines.append("")
    if chart.patterns:
        lines.append("| パターン | 構成天体 | 頂点天体 |")
        lines.append("|---|---|---|")
        for pat in chart.patterns:
            members = "・".join(_body_ja(b) for b in pat.bodies)
            apex = _body_ja(pat.apex) if pat.apex else "-"
            lines.append(
                f"| {_PATTERN_LABELS.get(pat.pattern, pat.pattern)} | {members} | {apex} |"
            )
    else:
        lines.append("検出結果: なし（対象パターンの幾何条件に一致する組み合わせは無い）。")
    lines.append("")

    # ------------------------------------------------------------------
    # ⑥ ディグニティ
    # ------------------------------------------------------------------
    lines.append("## 6. ディグニティ")
    lines.append("")
    lines.append(
        "対応表による機械判定の事実の併記のみで、総合スコアには集約しない。"
        "基本ディグニティの判定には古典ルーラーのみを使う（現代ルーラーは"
        f"判定に使わない）。 [{TAG_CALC}：判定]"
    )
    lines.append("")
    lines.append(
        "| 天体 | サイン | 基本ディグニティ | トリプリシティ（元素／主支配星） "
        "| トリプリシティ該当 | ターム支配星 | フェイス支配星 | 太陽との関係 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    sun_lon = chart.bodies["sun"].longitude
    for body, pos in chart.bodies.items():
        basic = chart.dignities.get(body, ())
        basic_text = (
            "・".join(_DIGNITY_LABELS.get(d, d) for d in basic) if basic else "該当なし"
        )
        trip = triplicity_rulers(pos.sign, chart.sect, config)
        trip_text = (
            f"{_ELEMENT_LABELS.get(trip.element, trip.element)}／{_body_ja(trip.primary_ruler)}"
        )
        role = None
        if body == trip.day_ruler:
            role = "day"
        elif body == trip.night_ruler:
            role = "night"
        elif body == trip.participating_ruler:
            role = "participating"
        role_text = _TRIPLICITY_ROLE_LABELS[role] if role else "-"
        term = term_ruler(pos.sign, pos.degree_in_sign)
        term_text = _body_ja(term) + ("（自身）" if term == body else "")
        face = face_ruler(pos.sign, pos.degree_in_sign)
        face_text = _body_ja(face) + ("（自身）" if face == body else "")
        if body == "sun":
            solar_text = "対象外（太陽自身）"
        elif body in CLASSICAL_BODIES:
            rel = solar_relation(body, pos.longitude, sun_lon, config)
            solar_text = _SOLAR_RELATION_LABELS.get(rel, "該当なし") if rel else "該当なし"
        else:
            solar_text = "対象外（古典7天体のみ判定）"
        lines.append(
            f"| {_body_ja(body)} | {_sign_ja(pos.sign)} | {basic_text} "
            f"| {trip_text} | {role_text} | {term_text} | {face_text} | {solar_text} |"
        )
    lines.append("")
    if chart.mutual_receptions:
        rec_text = "、".join(
            f"{_body_ja(a)} ⇔ {_body_ja(b)}" for a, b in chart.mutual_receptions
        )
        lines.append(
            f"- 相互受容（ドミサイル同士の交換）: {rec_text} [{TAG_CALC}：判定]"
        )
    else:
        lines.append("- 相互受容（ドミサイル同士の交換）: 該当なし")
    lines.append(
        "- 注記: 太陽との関係（カジミ／コンバスト／アンダー・ザ・ビームス）は"
        f"プロファイル {config.western_solar_relation_profile} の閾値で判定した。"
        "閾値には流派差があり、唯一の伝統的基準ではない。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑦ セクトとパート・オブ・フォーチュン
    # ------------------------------------------------------------------
    lines.append("## 7. セクトとパート・オブ・フォーチュン")
    lines.append("")
    sect_text = "昼生まれ（day）" if chart.sect == "day" else "夜生まれ（night）"
    lines.append(
        f"- セクト: {sect_text}（太陽が地平線の上か下かで判定） [{TAG_CALC}]"
    )
    if chart.house_system_effective == "whole_sign":
        pof_house = _house_of_whole_sign(chart.part_of_fortune, chart.ascendant)
    else:
        pof_house = _house_of_cusps(chart.part_of_fortune, chart.cusps)
    if chart.sect == "night" and config.western_pof_night_reversal:
        formula = "ASC + 太陽 − 月（夜の伝統方式：昼夜で太陽と月を入れ替える）"
    else:
        formula = "ASC + 月 − 太陽（昼の方式）"
    lines.append(
        f"- パート・オブ・フォーチュン: {_fmt_sign_pos(chart.part_of_fortune)}"
        f"（黄経 {_fmt_lon(chart.part_of_fortune)}、第{pof_house}ハウス） [{TAG_CALC}]"
    )
    lines.append(f"  - 計算式: {formula}")
    lines.append("")

    # ------------------------------------------------------------------
    # ⑧ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    if "moshier" in meta.get("ephemerides_used", []):
        unknown_items.append((
            "一部の天体の精度（Moshier 暦で計算）",
            "エフェメリスファイルの対象年代外等のため Moshier 暦で計算された天体があり、ファイル使用時より精度が落ちる。どの天体がどちらの暦かは §1・§2 に明示した。",
        ))
    if chart.local_datetime.year < 1970:
        unknown_items.append((
            "歴史的タイムゾーンの正確性",
            "1970年以前の現地時刻は IANA Time Zone Database の歴史データの正確性に依存し、地域によっては標準時導入時期等の記録が不完全で、UTC変換が確定できない場合がある。",
        ))
    unknown_items.append((
        "留（ステーション）の判定",
        "黄経速度がゼロ付近の閾値が仕様未確定のため未実装。天体の順行／逆行は速度の符号で §2 に表示しているが、留そのものは判定していない。",
    ))
    unknown_items.append((
        "ノード・ASC・MC とのアスペクト",
        "アスペクト判定は10天体間のみが対象で、月ノード・アセンダント・MCとのアスペクトは未実装のため、本レポートでは判定していない。",
    ))
    unknown_items.append((
        "相互受容の拡張条件",
        "相互受容はドミサイル同士の交換のみで判定している。高揚・トリプリシティ等を含む方式や、アスペクトを伴うことを条件とする方式は未実装。",
    ))
    unknown_items.append((
        "感受点の拡張と小惑星",
        "パート・オブ・スピリット等のロット、バーテックス、リリス、キロン等の小惑星は未実装であり、本レポートには含まれない。",
    ))
    unknown_items.append((
        "サイデリアル黄道（アヤナムシャ）",
        "黄道方式はトロピカルのみ実装。サイデリアル方式は未実装であり、本レポートの黄経はすべてトロピカルである。",
    ))
    _unknown_section(lines, unknown_items, 8)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 出生時刻不明の場合のレポート
# ---------------------------------------------------------------------------


def build_western_time_unknown_report(
    local_date: date,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    adapter: SwissEphemerisAdapter | None = None,
) -> str:
    """出生時刻不明の場合の構造化レポート (Markdown 文字列) を組み立てる。

    その日の天体位置の範囲 (build_western_day_range) をもとにし、
    ASC・MC・ハウス・パート・オブ・フォーチュン・セクトは判定不能と
    明示する。代表時刻で代用したチャートは作らない。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SwissEphemerisAdapter(config.western_ephe_path)
    day_range = build_western_day_range(
        local_date, tz_name, latitude, longitude, config, adapter=adapter
    )
    return _render_time_unknown_report(day_range, config, adapter)


def _render_time_unknown_report(
    day_range: WesternDayRange,
    config: MeijutsuConfig,
    adapter: SwissEphemerisAdapter,
) -> str:
    meta = day_range.metadata
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# 西洋占星術 構造化レポート（出生時刻不明）")
    lines.append("")
    lines.append(
        "本レポートは計算結果・検出結果・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
        "出生時刻が不明なため、天体位置はその日の範囲として保持し、"
        "時刻に依存する項目は推測で埋めず判定不能と明示する。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ① 入力情報と計算条件
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と計算条件")
    lines.append("")
    lines.append(f"- 生年月日: {day_range.local_date.isoformat()} [{TAG_CALC}]")
    lines.append(
        f"- 出生時刻: 不明 [{TAG_UNKNOWN}：ASC・MC・ハウス等に影響。"
        "代表時刻での代用はしていない]"
    )
    lines.append(f"- タイムゾーン: {day_range.tz_name}")
    lines.append(
        f"- 出生地: 緯度 {day_range.latitude}／経度 {day_range.longitude} [{TAG_CALC}]"
    )
    lines.append(
        f"- 計算範囲: 現地 {day_range.local_date.isoformat()} 0時から翌日0時まで"
        f"（その日の長さ {meta.get('day_length_hours')} 時間、"
        f"{meta.get('sample_interval_minutes')} 分刻みでサンプリング） [{TAG_CALC}]"
    )
    lines.append("- 使用した設定プロファイル:")
    zodiac = meta.get("zodiac", "tropical")
    lines.append(
        f"  - 黄道方式: {_ZODIAC_LABELS.get(zodiac, zodiac)} [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    node_type = meta.get("node_type", config.western_node_type)
    lines.append(
        f"  - ノード種別: {_NODE_TYPE_LABELS.get(node_type, node_type)}（{node_type}）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        "  - ハウス方式・オーブプロファイル: 時刻不明のため使用しない"
        "（ハウスとアスペクトは判定不能）"
    )
    lines.append(
        f"- エフェメリス: {meta.get('ephemeris_library')} "
        f"{meta.get('ephemeris_version')}（pyswisseph 経由） [{TAG_CALC}]"
    )
    lines.append(f"  - エフェメリスファイルのパス: {meta.get('ephe_path')}")
    # 日範囲データ自体は天体ごとの暦種別を持たないため、その日の
    # 代表時刻 (現地正午) の計算で使用暦を確認して内訳を表示する
    from datetime import datetime as _dt
    from datetime import time as _time

    from .chart import local_to_utc

    noon_utc = local_to_utc(
        _dt.combine(day_range.local_date, _time(12, 0)), day_range.tz_name
    )
    noon_jd = adapter.julian_day_ut(noon_utc)
    pairs = [
        (body, adapter.body_position(noon_jd, body).ephemeris)
        for body in day_range.bodies
    ]
    pairs.append(
        ("north_node", adapter.node_position(noon_jd, node_type).ephemeris)
    )
    lines.append("  - 使用した暦の内訳（その日の代表時刻＝現地正午の計算で確認）:")
    lines.extend(_ephemeris_breakdown(pairs))
    for note in day_range.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # ② 天体表 (範囲)
    # ------------------------------------------------------------------
    lines.append("## 2. 天体表（その日の黄経範囲）")
    lines.append("")
    lines.append(
        "現地0時から翌日0時までの黄経の範囲と、取り得るサインの候補。"
        "サインが1日にわたって変わらない天体はサイン確定、変わる天体は"
        f"候補を併記する。 [{TAG_CALC}：範囲計算]"
    )
    lines.append("")
    lines.append(
        "| 天体 | 0時の黄経 | 翌日0時の黄経 | 黄経の範囲 | 移動量 | サイン候補 | サイン | 逆行 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    all_ranges = list(day_range.bodies.values()) + [day_range.north_node]
    for r in all_ranges:
        lo, hi = r.longitude_min, r.longitude_max
        crosses = hi >= 360.0 or lo < 0.0
        range_text = f"{lo % 360.0:.2f}° 〜 {hi % 360.0:.2f}°"
        if crosses:
            range_text += "（0°境界を跨ぐ）"
        signs_text = "・".join(_sign_ja(s) for s in r.possible_signs)
        certain_text = "確定" if r.sign_certain else f"{TAG_UNKNOWN}（候補併記）"
        lines.append(
            f"| {_body_ja(r.body)} | {_fmt_lon(r.longitude_start)} "
            f"| {_fmt_lon(r.longitude_end)} | {range_text} | {hi - lo:.2f}° "
            f"| {signs_text} | {certain_text} "
            f"| {'期間あり' if r.retrograde_during else '-'} |"
        )
    lines.append("")
    lines.append(
        "- 注記: 月南ノードは月北ノードの範囲に180°を加えたものとして"
        "導けるため、個別の範囲は表示しない。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ アングルとハウスカスプ
    # ------------------------------------------------------------------
    lines.append("## 3. アングルとハウスカスプ")
    lines.append("")
    lines.append(
        f"ASC・MC・ハウスカスプ・各天体のハウス所属: {TAG_UNKNOWN}"
        "（出生時刻が決まらない限り算出できない。代表時刻での代用はしていない）"
    )
    lines.append("")
    unknown_items.append((
        "ASC・MC・ハウスカスプ・ハウス所属",
        "出生時刻が不明なため算出できない。ヌーンチャート等の代表時刻チャートは本レポートでは生成していない（必要な場合は build_noon_chart で参考用として明示的に生成する）。",
    ))

    # ------------------------------------------------------------------
    # ④ アスペクト
    # ------------------------------------------------------------------
    lines.append("## 4. アスペクト")
    lines.append("")
    lines.append(
        f"アスペクトの成立: {TAG_UNKNOWN}"
        "（天体の正確な黄経が時刻により変わるため、1日の範囲だけでは"
        "成立・不成立を確定しない。特に月が関わるアスペクトは時刻により"
        "成立が変わり得る）"
    )
    lines.append("")
    unknown_items.append((
        "アスペクトの成立とパターン",
        "出生時刻が不明で正確な黄経が確定しないため、成立判定をしていない。",
    ))

    # ------------------------------------------------------------------
    # ⑤ アスペクトパターン
    # ------------------------------------------------------------------
    lines.append("## 5. アスペクトパターン")
    lines.append("")
    lines.append(
        f"アスペクトパターンの検出: {TAG_UNKNOWN}（アスペクトの成立が確定しないため）"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑥ ディグニティ
    # ------------------------------------------------------------------
    lines.append("## 6. ディグニティ")
    lines.append("")
    lines.append(
        "サインが1日にわたって確定する天体については、サインのみで決まる"
        "基本ディグニティを確定として転記する。サインが確定しない天体と、"
        "度数に依存する項目（トリプリシティの該当・ターム・フェイス・"
        f"太陽との関係）は {TAG_UNKNOWN}。"
    )
    lines.append("")
    lines.append("| 天体 | サイン | 基本ディグニティ |")
    lines.append("|---|---|---|")
    from .chart import essential_dignities

    for r in all_ranges:
        if r.body == "north_node":
            lines.append(
                f"| {_body_ja(r.body)} | "
                f"{'・'.join(_sign_ja(s) for s in r.possible_signs)} | 対象外（ノードは判定対象外） |"
            )
            continue
        if r.sign_certain:
            sign = r.possible_signs[0]
            basic = essential_dignities(r.body, sign)
            basic_text = (
                "・".join(_DIGNITY_LABELS.get(d, d) for d in basic)
                if basic
                else "該当なし"
            )
            lines.append(
                f"| {_body_ja(r.body)} | {_sign_ja(sign)} | {basic_text} |"
            )
        else:
            signs_text = "・".join(_sign_ja(s) for s in r.possible_signs)
            lines.append(
                f"| {_body_ja(r.body)} | {signs_text}（候補） | {TAG_UNKNOWN}（サイン未確定） |"
            )
    lines.append("")
    unknown_items.append((
        "ディグニティの度数依存項目",
        "トリプリシティの該当・ターム・フェイス・太陽との関係は正確な度数が要るため、出生時刻不明では判定しない。",
    ))

    # ------------------------------------------------------------------
    # ⑦ セクトとパート・オブ・フォーチュン
    # ------------------------------------------------------------------
    lines.append("## 7. セクトとパート・オブ・フォーチュン")
    lines.append("")
    lines.append(
        f"- セクト: {TAG_UNKNOWN}（昼夜は出生時刻により変わるため確定しない）"
    )
    lines.append(
        f"- パート・オブ・フォーチュン: {TAG_UNKNOWN}（ASCが算出できないため）"
    )
    lines.append("")
    unknown_items.append((
        "セクト（昼生まれ／夜生まれ）",
        "出生時刻が不明なため、太陽が地平線の上か下かが確定しない。",
    ))
    unknown_items.append((
        "パート・オブ・フォーチュン",
        "ASCを必要とする計算点であり、出生時刻不明では算出できない。",
    ))

    # ------------------------------------------------------------------
    # ⑧ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    if any(kind == "moshier" for _, kind in pairs):
        unknown_items.append((
            "一部の天体の精度（Moshier 暦で計算）",
            "エフェメリスファイルの対象年代外等のため Moshier 暦で計算された天体があり、ファイル使用時より精度が落ちる。内訳は §1 に明示した。",
        ))
    unknown_items.append((
        "天体の正確な黄経・黄緯・速度",
        "出生時刻が不明なため、黄経は §2 の範囲としてのみ保持する。黄緯・速度の範囲は本レポートでは算出していない。",
    ))
    unknown_items.append((
        "サイデリアル黄道（アヤナムシャ）",
        "黄道方式はトロピカルのみ実装。サイデリアル方式は未実装であり、本レポートの黄経はすべてトロピカルである。",
    ))
    _unknown_section(lines, unknown_items, 8)

    return "\n".join(lines)


# 後方互換・別名
generate_western_report = build_western_report
build_western_markdown_report = build_western_report
generate_western_time_unknown_report = build_western_time_unknown_report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.western.report",
        description="西洋占星術 構造化レポートを標準出力に出す",
    )
    parser.add_argument("birth_date", help="生年月日 YYYY-MM-DD")
    parser.add_argument(
        "birth_time", nargs="?", default=None,
        help="出生時刻 HH:MM (現地時刻。--time-unknown の場合は不要)",
    )
    parser.add_argument("--tz", required=True,
                        help="IANA タイムゾーン ID (例: Asia/Tokyo)")
    parser.add_argument("--lat", type=float, required=True,
                        help="出生地の緯度 (北緯を正)")
    parser.add_argument("--lon", type=float, required=True,
                        help="出生地の経度 (東経を正)")
    parser.add_argument("--time-unknown", action="store_true",
                        help="出生時刻不明として、その日の天体位置の範囲のレポートを出す")
    parser.add_argument("--fold", type=int, choices=[0, 1], default=None,
                        help="夏時間終了時の重複時刻の区別 (0=夏時間側, 1=標準時側)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        birth_date = date.fromisoformat(args.birth_date)
    except ValueError as e:
        print(f"入力形式エラー: {e} (日付は YYYY-MM-DD)", file=sys.stderr)
        return 2
    try:
        if args.time_unknown:
            if args.birth_time is not None:
                print(
                    "入力形式エラー: --time-unknown と出生時刻は同時に指定できません",
                    file=sys.stderr,
                )
                return 2
            report = build_western_time_unknown_report(
                birth_date, args.tz, args.lat, args.lon
            )
        else:
            if args.birth_time is None:
                print(
                    "入力形式エラー: 出生時刻 HH:MM が必要です"
                    " (時刻不明の場合は --time-unknown を指定してください)",
                    file=sys.stderr,
                )
                return 2
            try:
                birth_time = time.fromisoformat(args.birth_time)
            except ValueError as e:
                print(
                    f"入力形式エラー: {e} (時刻は HH:MM)", file=sys.stderr
                )
                return 2
            report = build_western_report(
                datetime.combine(birth_date, birth_time),
                args.tz, args.lat, args.lon, fold=args.fold,
            )
    except (
        ValueError,
        KeyError,  # ZoneInfoNotFoundError (存在しないタイムゾーン ID)
        EphemerisUnavailableError,
        HouseCalculationError,
    ) as e:
        print(f"計算エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
