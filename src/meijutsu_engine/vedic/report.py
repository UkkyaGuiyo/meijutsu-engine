"""インド占星術 (ジョーティシャ) の構造化レポート生成 (Phase 19。
四柱推命側 report.py・紫微斗数側 ziwei/report.py・算命学側
sanmei/report.py・西洋占星術側 western/report.py の作法を踏襲)。

位置づけ:
- 本モジュールはインド占星術エンジン (chart.py のチャート生成、
  varga の分割図、states.py の基礎状態、drishti.py のドリシュティ、
  yogas.py のヨーガ条件判定、karaka.py のチャラカラカ、dasha.py の
  ヴィムショッタリ・ダシャー) の結果を、人間が読める日本語の
  構造化レポート (Markdown) として組み立てるだけである。
- エンジンが出していない解釈・意味付け・吉凶判断を文章で創作しない。
  ヨーガやディグニティの名称そのものは出すが、その意味の説明文や
  強度評価は仕様に無いので書かない。

確度表示の原則 (他命術のレポートと共通):
- レポート内の項目に「確定 (計算) ／候補 (流派依存) ／判定不能」の
  区別を付ける。
  - 確定 (計算): サイデリアル天体位置・サイン割り当て・ナクシャトラ・
    分割図・状態判定・ダシャー期間などの決定的計算の結果。
  - 候補 (流派依存): 設定プロファイル (アヤナムシャ・ノード種別・
    ダシャーの按分方式と 1 年の定義等) に依存する値であることの明示。
  - 判定不能: 入力欠落や仕様未設定のため、エンジンが返せないもの。
    推測で埋めず、最終節「判定不能・未確定の一覧」に明示する。

入力欠落 (出生時刻不明) への対処:
- 時刻不明の入力ではラグナ・ハウスを推測で作らない。
  build_vedic_time_unknown_report が、その日の天体位置の範囲
  (黄経の値域と取り得るサイン候補) と、月のナクシャトラ候補・
  ダシャー開始惑星の候補を保持する形のレポートを生成し、
  ラグナ依存の項目は全節で判定不能と明示する。

使い方 (CLI):
    python -m meijutsu_engine.vedic.report 1990-03-24 10:30 \\
        --tz Asia/Tokyo --lat 35.6762 --lon 139.6503
    python -m meijutsu_engine.vedic.report 1990-03-24 10:30 \\
        --tz Asia/Tokyo --lat 35.6762 --lon 139.6503 --as-of 2026-12-06
    python -m meijutsu_engine.vedic.report 1990-03-24 \\
        --tz Asia/Tokyo --lat 35.6762 --lon 139.6503 --time-unknown
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from ..config import MeijutsuConfig
from ..western.chart import local_to_utc
from ..western.ephemeris import EphemerisUnavailableError
from .chart import (
    VedicChart,
    VedicDayRange,
    build_varga_chart,
    build_vedic_chart,
    build_vedic_day_range,
)
from .constants import (
    GRAHA_NAMES_JA,
    GRAHAS,
    NAKSHATRA_NAMES_JA,
    NAKSHATRAS,
    SIGN_LORDS,
    SIGNS,
)
from .dasha import build_vimshottari, dasha_at
from .drishti import chart_aspects
from .ephemeris import SiderealEphemerisAdapter
from .karaka import KARAKA_NAMES_7, KARAKA_NAMES_JA, chara_karakas
from .states import (
    chart_combustions,
    chart_dignities,
    chart_placement_relations,
    planetary_wars,
)
from .yogas import detect_yogas
from ..western.constants import SIGN_NAMES_JA

# 確度タグ (他命術のレポートと同じ表記)
TAG_CALC = "確定（計算）"
TAG_CAND = "候補（流派依存）"
TAG_UNKNOWN = "判定不能"

_AYANAMSHA_LABELS = {
    "lahiri": "Lahiri（ラヒリ／チトラパクシャ）",
    "raman": "Raman（ラマン）",
    "krishnamurti": "Krishnamurti（KP）",
    "fagan_bradley": "Fagan-Bradley（ファーガン・ブラッドリー）",
}
_NODE_TYPE_LABELS = {"mean": "平均ノード", "true": "真ノード"}
_BALANCE_METHOD_LABELS = {
    "angle": "角度比例法（ナクシャトラ内の月の経過割合で按分）",
    "time": "時間比例法（月の入宿・出宿の実時間で按分）",
}
_YEAR_MODEL_LABELS = {
    "julian_365_25": "365.25 日（ユリウス年）",
    "savana_360": "360 日（サヴァナ年）",
    "gregorian_365_2425": "365.2425 日（グレゴリオ平均年）",
    "calendar_year": "暦年（暦上の年数加算）",
}
# 天体ごとに使われた暦種別の表示名 (western/report.py と同じ作法)
_EPHEMERIS_LABELS = {
    "swiss_ephemeris": "Swiss Ephemeris ファイル",
    "jpl": "JPL",
    "moshier": "Moshier 暦（エフェメリスファイルなし・精度はファイル使用時より落ちる）",
}
_DIGNITY_LABELS = (
    ("exalted", "高揚（ウッチャ）"),
    ("debilitated", "減衰（ニーチャ）"),
    ("own_sign", "自宮（スワクシェートラ）"),
    ("moolatrikona", "ムーラトリコーナ"),
)
_COMPOUND_LABELS = {
    "great_friend": "大友好",
    "friend": "友好",
    "neutral": "中立",
    "enemy": "敵対",
    "great_enemy": "大敵対",
    "own_sign": "自宮（支配星が自身のため合成なし）",
}
_YOGA_LABELS = {
    "gaja_kesari": "ガジャケーサリ・ヨーガ",
    "pancha_mahapurush": "パンチャ・マハープルシャ・ヨーガ",
    "chandra_mangala": "チャンドラ・マンガラ・ヨーガ",
    "raja_yoga": "ラージャ・ヨーガ",
    "dhana_yoga": "ダナ・ヨーガ",
}
_MAHAPURUSHA_LABELS = {
    "ruchaka": "ルチャカ",
    "bhadra": "バドラ",
    "hamsa": "ハンサ",
    "malavya": "マーラヴィヤ",
    "shasha": "シャシャ",
}
_RELATION_LABELS = {
    "conjunction": "合（同一サイン）",
    "mutual_aspect": "相互アスペクト",
    "exchange": "星座交換（相互受容）",
}
_DASHA_LEVEL_LABELS_JA = {
    "mahadasha": "マハーダシャー",
    "antardasha": "アンタルダシャー",
    "pratyantardasha": "プラティヤンタルダシャー",
    "sookshma_dasha": "スークシュマ・ダシャー",
    "prana_dasha": "プラーナ・ダシャー",
}
_NAKSHATRA_LORDS = dict(NAKSHATRAS)


def _graha_ja(body: str) -> str:
    return GRAHA_NAMES_JA.get(body, body)


def _sign_ja(sign: str) -> str:
    return SIGN_NAMES_JA.get(sign, sign)


def _sign_ja_by_index(sign_index: int) -> str:
    return _sign_ja(SIGNS[sign_index])


def _nakshatra_ja(name: str) -> str:
    return NAKSHATRA_NAMES_JA.get(name, name)


def _fmt_deg(degree_in_sign: float) -> str:
    """サイン内度数を 度°分′ 形式にする (例: 9.43 -> 9°26′)。"""
    deg = int(degree_in_sign)
    minutes = int(round((degree_in_sign - deg) * 60.0))
    if minutes == 60:  # 丸めで 60 分になった場合は度へ繰り上げる
        deg += 1
        minutes = 0
    return f"{deg}°{minutes:02d}′"


def _fmt_lon(longitude: float) -> str:
    return f"{longitude % 360.0:.2f}°"


def _fmt_sign_pos(sign: str, degree_in_sign: float) -> str:
    return f"{_sign_ja(sign)} {_fmt_deg(degree_in_sign)}"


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
        by_kind.setdefault(kind, []).append(_graha_ja(body))
    rows = []
    for kind, bodies in by_kind.items():
        label = _EPHEMERIS_LABELS.get(kind, kind)
        rows.append(f"    - {label}: {'・'.join(bodies)}")
    return rows


def _local_date(dt_utc: datetime, tz_name: str) -> str:
    """UTC 日時を出生地のタイムゾーンの暦日で表示する。"""
    return dt_utc.astimezone(ZoneInfo(tz_name)).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# 出生時刻が分かる場合のレポート
# ---------------------------------------------------------------------------


def build_vedic_report(
    local_datetime: datetime,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
    fold: int | None = None,
    adapter: SiderealEphemerisAdapter | None = None,
) -> str:
    """出生チャートから構造化レポート (Markdown 文字列) を組み立てる。

    local_datetime は現地時刻 (naive)、tz_name は IANA タイムゾーン ID、
    latitude / longitude は出生地の地理座標 (北緯・東経を正)。
    as_of は「現在のダシャー階層」の判定基準日。None の場合は現在の
    ダシャーを判定せず、判定不能として明示する (今日で代用しない)。
    占断の文章は生成しない。返すのは計算結果・検出結果・判定結果の
    転記のみ。
    """
    config = config or MeijutsuConfig()
    chart = build_vedic_chart(
        local_datetime, tz_name, latitude, longitude, config,
        fold=fold, adapter=adapter,
    )
    return _render_natal_report(chart, config, as_of=as_of, adapter=adapter)


def _render_natal_report(
    chart: VedicChart,
    config: MeijutsuConfig,
    *,
    as_of: date | None,
    adapter: SiderealEphemerisAdapter | None,
) -> str:
    meta = chart.metadata
    unknown_items: list[tuple[str, str]] = []
    assert chart.lagna is not None  # 出生チャートではラグナが必ずある

    lines: list[str] = []
    lines.append("# インド占星術 構造化レポート")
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
    if as_of is not None:
        lines.append(f"- 判定基準日（現在のダシャーの基準）: {as_of.isoformat()} [{TAG_CALC}]")
    else:
        lines.append("- 判定基準日（現在のダシャーの基準）: 未指定（§8 参照）")
    lines.append("- 使用した設定プロファイル:")
    lines.append(
        "  - 基本体系: パラシャラ／黄道: サイデリアル（ニラヤナ）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - アヤナムシャ: {_AYANAMSHA_LABELS.get(chart.ayanamsha_mode, chart.ayanamsha_mode)}"
        f"（{chart.ayanamsha_mode}）／計算時点の値: {chart.ayanamsha:.4f}°"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - ノード種別: {_NODE_TYPE_LABELS.get(chart.node_type, chart.node_type)}"
        f"（{chart.node_type}） [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        "  - ハウス方式: ホールサイン（ラグナのサイン全体を第 1 ハウスとする）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - ダシャーの残量按分方式: "
        f"{_BALANCE_METHOD_LABELS.get(config.vedic_dasha_balance_method, config.vedic_dasha_balance_method)}"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - ダシャーの 1 年の定義: "
        f"{_YEAR_MODEL_LABELS.get(config.vedic_dasha_year_model, config.vedic_dasha_year_model)}"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"- エフェメリス: {meta.get('ephemeris_library')} "
        f"{meta.get('ephemeris_version')}（pyswisseph 経由・サイデリアル計算） [{TAG_CALC}]"
    )
    lines.append(f"  - エフェメリスファイルのパス: {meta.get('ephe_path')}")
    lines.append("  - 使用した暦の内訳（グラハごと）:")
    pairs = [(b, p.ephemeris) for b, p in chart.grahas.items()]
    lines.extend(_ephemeris_breakdown(pairs))
    for note in chart.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # ② グラハ表
    # ------------------------------------------------------------------
    dignities = chart_dignities(chart)
    relations = chart_placement_relations(chart)
    combustions = chart_combustions(chart)
    lines.append("## 2. グラハ表")
    lines.append("")
    lines.append(
        "地心・見かけの位置、サイデリアル黄道座標。状態は対応表による"
        "機械判定の事実の併記のみで、強さのスコアには集約しない。"
        f" [{TAG_CALC}]"
    )
    lines.append("")
    lines.append(
        "| グラハ | サイン・度数 | 黄経 | ハウス | ナクシャトラ | パダ | 逆行 | 状態 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for body in GRAHAS:
        pos = chart.grahas[body]
        nak = pos.nakshatra
        state_parts: list[str] = []
        if body in dignities:
            dig = dignities[body]
            flags = [
                label for key, label in _DIGNITY_LABELS if getattr(dig, key)
            ]
            state_parts.append(
                "ディグニティ: " + ("・".join(flags) if flags else "該当なし")
            )
            rel = relations[body]
            if rel.compound == "own_sign":
                state_parts.append(
                    f"在宮友好度: {_COMPOUND_LABELS['own_sign']}"
                )
            else:
                state_parts.append(
                    f"在宮友好度: {_COMPOUND_LABELS.get(rel.compound, rel.compound)}"
                    f"（支配星 {_graha_ja(rel.dispositor)}）"
                )
        else:
            state_parts.append("ディグニティ・友好関係: 対象外（対応表なし）")
        if body in combustions:
            comb = combustions[body]
            if comb.is_combust:
                state_parts.append(
                    f"燃焼: 該当（太陽との離角 {comb.separation_degrees:.2f}° "
                    f"< 閾値 {comb.threshold_degrees:.0f}°）"
                )
            else:
                state_parts.append(
                    f"燃焼: 非該当（太陽との離角 {comb.separation_degrees:.2f}°）"
                )
        elif body == "sun":
            state_parts.append("燃焼: 対象外（太陽自身）")
        else:
            state_parts.append("燃焼: 対象外")
        lines.append(
            f"| {_graha_ja(body)} | {_fmt_sign_pos(pos.sign, pos.degree_in_sign)} "
            f"| {_fmt_lon(pos.longitude)} | 第{pos.house}ハウス "
            f"| {_nakshatra_ja(nak.name)}（支配星 {_graha_ja(nak.lord)}） "
            f"| 第{nak.pada}パダ | {'逆行' if pos.retrograde else '-'} "
            f"| {'／'.join(state_parts)} |"
        )
    lines.append("")
    wars = planetary_wars(chart)
    if wars:
        war_text = "、".join(
            f"{_graha_ja(w.planet_a)} ⇔ {_graha_ja(w.planet_b)}"
            f"（黄経差 {w.separation_degrees:.2f}°）"
            for w in wars
        )
        lines.append(
            f"- 惑星戦争（グラハ・ユッダ）の成立: {war_text} "
            "（成立のみを記録し、勝敗は判定しない）"
        )
    else:
        lines.append("- 惑星戦争（グラハ・ユッダ）の成立: 該当なし")
    lines.append(
        "- 注記: ムーラトリコーナの度数範囲と燃焼の惑星別閾値は採用した"
        "候補表の値であり、伝承・流派によって異なる場合がある。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ ラグナとハウス
    # ------------------------------------------------------------------
    lagna = chart.lagna
    lines.append("## 3. ラグナとハウス")
    lines.append("")
    lines.append(
        f"- ラグナ（アセンダント）: {_fmt_sign_pos(lagna.sign, lagna.degree_in_sign)}"
        f"（サイデリアル黄経 {_fmt_lon(lagna.longitude)}） [{TAG_CALC}]"
    )
    lines.append(
        f"  - ラグナのナクシャトラ: {_nakshatra_ja(lagna.nakshatra.name)}"
        f"（支配星 {_graha_ja(lagna.nakshatra.lord)}） 第{lagna.nakshatra.pada}パダ"
    )
    lines.append(
        f"- MC（サイデリアル）: {_fmt_lon(chart.midheaven)}"
        "（参考値として保持し、ホールサインのハウス判定には使わない）"
    )
    lines.append("")
    occupants: dict[int, list[str]] = {}
    for body in GRAHAS:
        occupants.setdefault(chart.grahas[body].house, []).append(_graha_ja(body))
    lines.append("| ハウス | サイン | 支配星 | 在住グラハ |")
    lines.append("|---|---|---|---|")
    for house in range(1, 13):
        sign_index = (lagna.sign_index + house - 1) % 12
        lord = SIGN_LORDS[sign_index]
        occ = "・".join(occupants.get(house, [])) or "-"
        lines.append(
            f"| 第{house}ハウス | {_sign_ja_by_index(sign_index)} "
            f"| {_graha_ja(lord)} | {occ} |"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # ④ 分割図 (D9・D10)
    # ------------------------------------------------------------------
    lines.append("## 4. 分割図（ヴァルガ）")
    lines.append("")
    lines.append(
        "同じサイデリアル黄経を分割規則で変換した配置であり、新しい"
        f"天文位置は計算していない。 [{TAG_CALC}]"
    )
    for division, name_ja in ((9, "ナヴァムシャ"), (10, "ダシャムシャ")):
        varga = build_varga_chart(chart, division)
        lines.append("")
        lines.append(f"### D{division}（{name_ja}）")
        lines.append("")
        lines.append(
            f"- D{division} ラグナ: {_sign_ja(varga.lagna_sign)}"
        )
        lines.append("")
        lines.append("| 対象 | サイン | ハウス |")
        lines.append("|---|---|---|")
        lines.append(
            f"| ラグナ | {_sign_ja(varga.placements['lagna'].sign)} | 第1ハウス |"
        )
        for body in GRAHAS:
            p = varga.placements[body]
            lines.append(
                f"| {_graha_ja(body)} | {_sign_ja(p.sign)} | 第{p.house}ハウス |"
            )
    lines.append("")
    vargottama_hits = [
        _graha_ja(body) for body in GRAHAS if chart.vargottama.get(body)
    ]
    if chart.vargottama.get("lagna"):
        vargottama_hits.append("ラグナ")
    if vargottama_hits:
        lines.append(
            "- ヴァルゴッタマ（D1 と D9 で同じサイン）: "
            + "・".join(vargottama_hits)
            + f" [{TAG_CALC}：判定]"
        )
    else:
        lines.append("- ヴァルゴッタマ（D1 と D9 で同じサイン）: 該当なし")
    lines.append("")

    # ------------------------------------------------------------------
    # ⑤ ドリシュティ
    # ------------------------------------------------------------------
    lines.append("## 5. ドリシュティ（グラハ・ドリシュティ）")
    lines.append("")
    lines.append(
        "パラシャラ式のサイン単位のアスペクト（全グラハが 7 番目、火星は"
        "4・7・8 番目、木星は 5・7・9 番目、土星は 3・7・10 番目）。"
        "成立の有無のみで、部分アスペクトの強度は扱わない。"
        f" [{TAG_CALC}：検出]"
    )
    lines.append("")
    lines.append("| グラハ | 在住サイン | アスペクト先のサイン |")
    lines.append("|---|---|---|")
    aspects = chart_aspects(chart, config)
    for body in GRAHAS:
        pos = chart.grahas[body]
        targets = aspects.get(body, ())
        if targets:
            targets_text = "・".join(_sign_ja_by_index(s) for s in targets)
        else:
            targets_text = "-（初期仕様ではアスペクトしない）"
        lines.append(
            f"| {_graha_ja(body)} | {_sign_ja(pos.sign)} | {targets_text} |"
        )
    lines.append("")
    lines.append(
        "- 注記: ラーフ・ケートゥのアスペクトは流派差があり方式が"
        "未確定のため、初期仕様ではアスペクトしない（§9 参照）。"
    )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑥ ヨーガ
    # ------------------------------------------------------------------
    lines.append("## 6. ヨーガ（条件判定）")
    lines.append("")
    lines.append(
        "条件式に一致した組み合わせのみを転記する。ヨーガの強度評価や"
        "解釈は書かない。"
        f" [{TAG_CALC}：判定]"
    )
    lines.append("")
    matches = detect_yogas(chart, config)
    if matches:
        lines.append("| ヨーガ | 構成惑星 | 成立した関係 | 条件の事実 |")
        lines.append("|---|---|---|---|")
        for m in matches:
            label = _YOGA_LABELS.get(m.yoga, m.yoga)
            if m.variant:
                label += f"（{_MAHAPURUSHA_LABELS.get(m.variant, m.variant)}）"
            planets_text = "・".join(_graha_ja(p) for p in m.planets)
            relations_text = (
                "・".join(_RELATION_LABELS.get(r, r) for r in m.relations)
                if m.relations
                else "-"
            )
            lines.append(
                f"| {label} | {planets_text} | {relations_text} | {m.detail} |"
            )
    else:
        lines.append(
            "検出結果: なし（実装済みのヨーガ条件に一致する組み合わせは無い）。"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑦ チャラカラカ
    # ------------------------------------------------------------------
    lines.append("## 7. チャラカラカ（ジャイミニ）")
    lines.append("")
    lines.append(
        "7 カラカ制: 古典 7 惑星のサイン内度数の降順に役割を割り当てる。"
        "パラシャラの固定カラカ（ナイサルギカカラカ）とは別データ。"
        f" [{TAG_CALC}：判定]"
    )
    lines.append("")
    karaka_result = chara_karakas(chart, scheme=7)
    degree_by_planet = {
        planet: group.effective_degree
        for group in karaka_result.groups
        for planet in group.planets
    }
    lines.append("| カラカ | 惑星 | 有効度数（サイン内度数） |")
    lines.append("|---|---|---|")
    for name in KARAKA_NAMES_7:
        planet = karaka_result.assignments.get(name)
        if planet is None:
            lines.append(
                f"| {KARAKA_NAMES_JA.get(name, name)} | {TAG_UNKNOWN}"
                "（タイのため未割当） | - |"
            )
        else:
            lines.append(
                f"| {KARAKA_NAMES_JA.get(name, name)} | {_graha_ja(planet)} "
                f"| {degree_by_planet[planet]:.2f}° |"
            )
    lines.append("")
    for note in karaka_result.notes:
        lines.append(f"- 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # ⑧ ヴィムショッタリ・ダシャー
    # ------------------------------------------------------------------
    lines.append("## 8. ヴィムショッタリ・ダシャー")
    lines.append("")
    vim = build_vimshottari(chart, config, adapter=adapter)
    balance = vim.balance
    moon_nak = chart.grahas["moon"].nakshatra
    lines.append(
        f"- 開始: 月のナクシャトラ {_nakshatra_ja(moon_nak.name)}"
        f"（支配惑星 {_graha_ja(balance.starting_lord)}）の"
        f"{_graha_ja(balance.starting_lord)}・マハーダシャーから"
        f" [{TAG_CAND}：按分方式は流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - ナクシャトラ内の経過割合: {balance.fraction_elapsed:.4f}"
        f"／出生時の残量: {balance.balance_years:.2f} 年"
        f"（按分方式: {_BALANCE_METHOD_LABELS.get(balance.method, balance.method)}）"
    )
    lines.append(
        f"  - 1 年の定義: {_YEAR_MODEL_LABELS.get(vim.year_model, vim.year_model)}"
    )
    lines.append(
        "  - 開始日時は出生時刻そのものから起算し、日付への丸めはしない。"
        "下表の日付は出生地のタイムゾーンでの暦日表示（内部計算は UTC）"
    )
    lines.append("")
    lines.append("| # | マハーダシャー | 開始日 | 終了日 | 期間（年） |")
    lines.append("|---|---|---|---|---|")
    for i, period in enumerate(vim.mahadashas, start=1):
        lines.append(
            f"| {i} | {_graha_ja(period.lord)} "
            f"| {_local_date(period.start, chart.tz_name)} "
            f"| {_local_date(period.end, chart.tz_name)} "
            f"| {period.years:.2f} |"
        )
    lines.append("")
    if as_of is None:
        lines.append(
            f"- 現在のダシャー階層: {TAG_UNKNOWN}"
            "（判定基準日（--as-of）が未指定のため、現在のダシャーを"
            "判定していない。今日で代用しない）"
        )
        unknown_items.append((
            "現在のダシャー階層",
            "判定基準日（--as-of）が未指定のため判定していない。",
        ))
    else:
        when = datetime.combine(as_of, time(0, 0), tzinfo=ZoneInfo(chart.tz_name))
        try:
            chain = dasha_at(chart, when, config, adapter=adapter, depth=3)
        except ValueError as e:
            lines.append(f"- 現在のダシャー階層: {TAG_UNKNOWN}（{e}）")
            unknown_items.append(("現在のダシャー階層", str(e)))
        else:
            lines.append(
                f"- 現在のダシャー階層（基準日 {as_of.isoformat()}・出生地の"
                f"タイムゾーン {chart.tz_name} の 0 時時点）:"
            )
            for period in chain:
                lines.append(
                    f"  - {_DASHA_LEVEL_LABELS_JA.get(period.level_name, period.level_name)}: "
                    f"{_graha_ja(period.lord)}"
                    f"（{_local_date(period.start, chart.tz_name)} 〜 "
                    f"{_local_date(period.end, chart.tz_name)}）"
                )
    lines.append("")

    # ------------------------------------------------------------------
    # ⑨ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    if "moshier" in meta.get("ephemerides_used", []):
        unknown_items.append((
            "一部のグラハの精度（Moshier 暦で計算）",
            "エフェメリスファイルの対象年代外等のため Moshier 暦で計算されたグラハがあり、ファイル使用時より精度が落ちる。どのグラハがどちらの暦かは §1・§2 に明示した。",
        ))
    if chart.local_datetime.year < 1970:
        unknown_items.append((
            "歴史的タイムゾーンの正確性",
            "1970年以前の現地時刻は IANA Time Zone Database の歴史データの正確性に依存し、地域によっては標準時導入時期等の記録が不完全で、UTC変換が確定できない場合がある。",
        ))
    unknown_items.append((
        "定量評価（シャドバラ／アルシュタカヴァルガ）",
        "惑星の強さの定量評価体系は未実装であり、本レポートでは基礎状態の機械判定のみを転記している。",
    ))
    unknown_items.append((
        "ジャイミニの Rashi Drishti と Chara Dasha",
        "ジャイミニ体系のサイン同士のアスペクトとサイン単位のダシャーは未実装（パラシャラのグラハ・ドリシュティとは別体系として分離する方針）。チャラカラカのみ §7 に転記した。",
    ))
    unknown_items.append((
        "他のダシャー体系（ヨーギニー／アシュトッタリ等）",
        "ヴィムショッタリ以外のダシャー体系は未実装であり、本レポートの時間軸はヴィムショッタリのみである。",
    ))
    unknown_items.append((
        "ヨーガの強度評価と付帯条件",
        "§6 は条件式への一致のみを判定している。ガジャケーサリの追加条件（木星の弱体化等）やチャンドラ・マンガラの相互アスペクトへの拡張、ヨーガの強度評価は未実装。",
    ))
    unknown_items.append((
        "ラーフ・ケートゥのアスペクト方式",
        "5・9 番目を見る説等の流派差があり方式が未確定のため、初期仕様ではアスペクトしないものとして §5 に表示した。",
    ))
    unknown_items.append((
        "分割図 D20・D40・D45・D60 と Bhava Chalit",
        "採用する BPHS の底本・訳本が未確定のため未実装（エンジンは明示的に拒否する）。§4 は実装済みの D9・D10 のみを転記した。",
    ))
    unknown_items.append((
        "惑星戦争の勝敗",
        "黄緯等を含む勝敗判定の規則は底本確認が必要なため、成立のみを §2 に記録し勝敗は判定していない。",
    ))
    unknown_items.append((
        "機能的吉凶（惑星ごとの機能的吉惑星／凶惑星）",
        "ラグナに依存する機能的吉凶の判定は未実装であり、本レポートでは扱っていない。",
    ))
    _unknown_section(lines, unknown_items, 9)

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 出生時刻不明の場合のレポート
# ---------------------------------------------------------------------------


def build_vedic_time_unknown_report(
    local_date: date,
    tz_name: str,
    latitude: float,
    longitude: float,
    config: MeijutsuConfig | None = None,
    *,
    as_of: date | None = None,
    adapter: SiderealEphemerisAdapter | None = None,
) -> str:
    """出生時刻不明の場合の構造化レポート (Markdown 文字列) を組み立てる。

    その日の天体位置の範囲 (build_vedic_day_range) をもとにし、
    ラグナ・ハウス・分割図・ドリシュティ・ヨーガ・チャラカラカは
    判定不能と明示する。月のナクシャトラ候補と、ダシャー開始惑星の
    候補は併記する。代表時刻で代用したチャートは作らない。
    as_of は時刻不明の場合は現在のダシャー階層の判定に使えないため
    受け取るが、階層の引き当ては行わない。
    """
    config = config or MeijutsuConfig()
    adapter = adapter or SiderealEphemerisAdapter(
        config.vedic_ephe_path
        if config.vedic_ephe_path is not None
        else config.western_ephe_path,
        config.vedic_ayanamsha,
    )
    day_range = build_vedic_day_range(
        local_date, tz_name, latitude, longitude, config, adapter=adapter
    )
    return _render_time_unknown_report(day_range, config, adapter)


def _render_time_unknown_report(
    day_range: VedicDayRange,
    config: MeijutsuConfig,
    adapter: SiderealEphemerisAdapter,
) -> str:
    meta = day_range.metadata
    unknown_items: list[tuple[str, str]] = []

    lines: list[str] = []
    lines.append("# インド占星術 構造化レポート（出生時刻不明）")
    lines.append("")
    lines.append(
        "本レポートは計算結果・検出結果・判定結果の構造化転記であり、"
        "占断の文章（解釈・意味付け・吉凶判断）は含まない。"
        f"各項目の確度は「{TAG_CALC}／{TAG_CAND}／{TAG_UNKNOWN}」で表示する。"
        "出生時刻が不明なため、天体位置はその日の範囲として保持し、"
        "時刻に依存する項目は推測で埋めず判定不能と明示する。"
    )
    lines.append("")

    # その日の代表時刻 (現地正午) でアヤナムシャ値と使用暦を確認する
    # (日範囲データ自体は天体ごとの暦種別を持たないため。western の
    # 時刻不明レポートと同じ作法)
    noon_utc = local_to_utc(
        datetime.combine(day_range.local_date, time(12, 0)), day_range.tz_name
    )
    noon_jd = adapter.julian_day_ut(noon_utc)
    ayanamsha_noon = adapter.ayanamsha(noon_jd)
    pairs = [
        (body, adapter.body_position(noon_jd, body).ephemeris)
        for body in ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")
    ]
    pairs.append(
        ("rahu", adapter.node_position(noon_jd, config.vedic_node_type).ephemeris)
    )
    pairs.append(("ketu", pairs[-1][1]))

    # ------------------------------------------------------------------
    # ① 入力情報と計算条件
    # ------------------------------------------------------------------
    lines.append("## 1. 入力情報と計算条件")
    lines.append("")
    lines.append(f"- 生年月日: {day_range.local_date.isoformat()} [{TAG_CALC}]")
    lines.append(
        f"- 出生時刻: 不明 [{TAG_UNKNOWN}：ラグナ・ハウス等に影響。"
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
    lines.append(
        "  - 基本体系: パラシャラ／黄道: サイデリアル（ニラヤナ）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - アヤナムシャ: {_AYANAMSHA_LABELS.get(config.vedic_ayanamsha, config.vedic_ayanamsha)}"
        f"（{config.vedic_ayanamsha}）／その日の代表時刻（現地正午）の値: "
        f"{ayanamsha_noon:.4f}°（1 日を通して緩やかに変化する）"
        f" [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        f"  - ノード種別: {_NODE_TYPE_LABELS.get(config.vedic_node_type, config.vedic_node_type)}"
        f"（{config.vedic_node_type}） [{TAG_CAND}：流派分岐を設定化したもの]"
    )
    lines.append(
        "  - ハウス方式: ホールサイン（ラグナが判定不能のため本レポートでは使用しない）"
    )
    lines.append(
        f"  - ダシャーの残量按分方式: "
        f"{_BALANCE_METHOD_LABELS.get(config.vedic_dasha_balance_method, config.vedic_dasha_balance_method)}"
        f"／1 年の定義: {_YEAR_MODEL_LABELS.get(config.vedic_dasha_year_model, config.vedic_dasha_year_model)}"
        "（開始惑星の候補の併記にのみ関係し、期間は算出しない）"
    )
    lines.append(
        f"- エフェメリス: {meta.get('ephemeris_library')} "
        f"{meta.get('ephemeris_version')}（pyswisseph 経由・サイデリアル計算） [{TAG_CALC}]"
    )
    lines.append(f"  - エフェメリスファイルのパス: {meta.get('ephe_path')}")
    lines.append("  - 使用した暦の内訳（その日の代表時刻＝現地正午の計算で確認）:")
    lines.extend(_ephemeris_breakdown(pairs))
    for note in day_range.notes:
        lines.append(f"  - 注記: {note}")
    lines.append("")

    # ------------------------------------------------------------------
    # ② グラハ表 (範囲)
    # ------------------------------------------------------------------
    lines.append("## 2. グラハ表（その日の黄経範囲）")
    lines.append("")
    lines.append(
        "現地0時から翌日0時までのサイデリアル黄経の範囲と、取り得る"
        "サインの候補。サインが1日にわたって変わらないグラハはサイン"
        "確定、変わるグラハは候補を併記する。状態（ディグニティ・"
        f"友好関係・燃焼）は正確な位置が要るため判定しない。 [{TAG_CALC}：範囲計算]"
    )
    lines.append("")
    lines.append(
        "| グラハ | 0時の黄経 | 翌日0時の黄経 | 黄経の範囲 | 移動量 | サイン候補 | サイン | 逆行 |"
    )
    lines.append("|---|---|---|---|---|---|---|---|")
    for body in GRAHAS:
        r = day_range.grahas[body]
        lo, hi = r.longitude_min, r.longitude_max
        crosses = hi >= 360.0 or lo < 0.0
        range_text = f"{lo % 360.0:.2f}° 〜 {hi % 360.0:.2f}°"
        if crosses:
            range_text += "（0°境界を跨ぐ）"
        signs_text = "・".join(_sign_ja(s) for s in r.possible_signs)
        certain_text = "確定" if r.sign_certain else f"{TAG_UNKNOWN}（候補併記）"
        lines.append(
            f"| {_graha_ja(body)} | {_fmt_lon(r.longitude_start)} "
            f"| {_fmt_lon(r.longitude_end)} | {range_text} | {hi - lo:.2f}° "
            f"| {signs_text} | {certain_text} "
            f"| {'期間あり' if r.retrograde_during else '-'} |"
        )
    lines.append("")
    nak_candidates = day_range.moon_possible_nakshatras
    nak_text = "・".join(
        f"{_nakshatra_ja(n)}（支配星 {_graha_ja(_NAKSHATRA_LORDS[n])}）"
        for n in nak_candidates
    )
    if day_range.moon_nakshatra_certain:
        lines.append(
            f"- 月のナクシャトラ: {nak_text} [{TAG_CALC}：1 日を通して確定]"
        )
    else:
        lines.append(
            f"- 月のナクシャトラ候補: {nak_text} "
            f"[{TAG_UNKNOWN}：月がその日にナクシャトラを跨ぐため候補を併記]"
        )
    lines.append("")

    # ------------------------------------------------------------------
    # ③ ラグナとハウス
    # ------------------------------------------------------------------
    lines.append("## 3. ラグナとハウス")
    lines.append("")
    lines.append(
        f"ラグナ・ハウス・各ハウスの支配星: {TAG_UNKNOWN}"
        "（出生時刻が決まらない限り算出できない。代表時刻での代用はしていない）"
    )
    if day_range.chandra_lagna_sign is not None:
        lines.append(
            f"- チャンドラ・ラグナ（代替ラグナ）: 月のサイン "
            f"{_sign_ja(day_range.chandra_lagna_sign)} が 1 日を通して確定するため、"
            "月を第 1 ハウスとする代替配置の基準には使える。"
            "これは出生ラグナの復元ではない"
            f" [{TAG_CAND}：代替ラグナとしての位置づけ]"
        )
    else:
        lines.append(
            f"- チャンドラ・ラグナ: {TAG_UNKNOWN}"
            "（月がその日にサインを跨ぐため、代替ラグナの基準も確定しない）"
        )
        unknown_items.append((
            "チャンドラ・ラグナ（代替ラグナ）",
            "月が出生日にサインを跨ぐため、月のサインが確定せず代替ラグナの基準も決まらない。",
        ))
    lines.append("")
    unknown_items.append((
        "ラグナ・ハウス・ハウス支配星",
        "出生時刻が不明なため算出できない。チャンドラ・ラグナは代替ラグナであり出生ラグナの復元ではないため、本レポートでは出生ラグナの代用にしない。",
    ))

    # ------------------------------------------------------------------
    # ④ 分割図
    # ------------------------------------------------------------------
    lines.append("## 4. 分割図（ヴァルガ）")
    lines.append("")
    lines.append(
        f"分割図の配置: {TAG_UNKNOWN}"
        "（分割図のラグナは出生ラグナから再配置するため、ラグナが無い"
        "状態では構成できない。グラハの分割サインも正確な黄経が確定"
        "しないため一括して判定しない）"
    )
    lines.append("")
    unknown_items.append((
        "分割図（D9・D10 等）の配置とヴァルゴッタマ",
        "出生ラグナが判定不能であり、グラハの正確な黄経も範囲としてしか保持していないため、分割図を構成していない。",
    ))

    # ------------------------------------------------------------------
    # ⑤ ドリシュティ
    # ------------------------------------------------------------------
    lines.append("## 5. ドリシュティ（グラハ・ドリシュティ）")
    lines.append("")
    lines.append(
        f"アスペクト先の判定: {TAG_UNKNOWN}"
        "（サインが確定しないグラハがあり、ハウス基準となるラグナも"
        "無いため、一括判定しない）"
    )
    lines.append("")
    unknown_items.append((
        "ドリシュティ（アスペクト先のサイン）",
        "出生時刻が不明で各グラハのサインが確定しない場合があるため、成立判定をしていない。",
    ))

    # ------------------------------------------------------------------
    # ⑥ ヨーガ
    # ------------------------------------------------------------------
    lines.append("## 6. ヨーガ（条件判定）")
    lines.append("")
    lines.append(
        f"ヨーガの条件判定: {TAG_UNKNOWN}"
        "（実装済みのヨーガにはラグナを基準とするものが含まれ、"
        "エンジンの判定も出生ラグナを必須とするため）"
    )
    lines.append("")
    unknown_items.append((
        "ヨーガの条件判定",
        "出生ラグナが判定不能なため、ラグナ基準のヨーガを含む一式の判定をしていない。",
    ))

    # ------------------------------------------------------------------
    # ⑦ チャラカラカ
    # ------------------------------------------------------------------
    lines.append("## 7. チャラカラカ（ジャイミニ）")
    lines.append("")
    lines.append(
        f"チャラカラカの割り当て: {TAG_UNKNOWN}"
        "（サイン内度数が出生時刻により変わり、度数の順位が確定しないため）"
    )
    lines.append("")
    unknown_items.append((
        "チャラカラカ（7 カラカ制・8 カラカ制）",
        "出生時刻が不明で各グラハのサイン内度数が確定しないため、順位付けをしていない。",
    ))

    # ------------------------------------------------------------------
    # ⑧ ヴィムショッタリ・ダシャー
    # ------------------------------------------------------------------
    lines.append("## 8. ヴィムショッタリ・ダシャー")
    lines.append("")
    if day_range.moon_nakshatra_certain:
        only = nak_candidates[0]
        lord = _NAKSHATRA_LORDS[only]
        lines.append(
            f"- ダシャー開始惑星: {_graha_ja(lord)} "
            f"[{TAG_CALC}：月のナクシャトラ {_nakshatra_ja(only)} が"
            "1 日を通して確定するため、開始惑星は確定する]"
        )
    else:
        candidate_text = "・".join(
            f"{_nakshatra_ja(n)} → {_graha_ja(_NAKSHATRA_LORDS[n])}"
            for n in nak_candidates
        )
        lines.append(
            "- ダシャー開始惑星の候補（月のナクシャトラ候補 → 支配惑星）: "
            f"{candidate_text} [{TAG_UNKNOWN}：候補を併記]"
        )
    lines.append(
        f"- 出生時の残量・マハーダシャーの期間・現在のダシャー階層: {TAG_UNKNOWN}"
        "（残量の按分には月の正確な黄経が必要であり、出生時刻が不明な"
        "ため算出しない。開始・終了日も出さない）"
    )
    lines.append("")
    unknown_items.append((
        "ダシャーの残量・期間・現在の階層",
        "残量の按分は月の正確な黄経（または入宿・出宿時刻）に依存するため、出生時刻不明では算出できない。開始惑星が確定する場合でも期間は出さない。",
    ))

    # ------------------------------------------------------------------
    # ⑨ 判定不能・未確定の一覧
    # ------------------------------------------------------------------
    if any(kind == "moshier" for _, kind in pairs):
        unknown_items.append((
            "一部のグラハの精度（Moshier 暦で計算）",
            "エフェメリスファイルの対象年代外等のため Moshier 暦で計算されたグラハがあり、ファイル使用時より精度が落ちる。内訳は §1 に明示した。",
        ))
    unknown_items.append((
        "グラハの正確な黄経・状態（ディグニティ・友好関係・燃焼）",
        "出生時刻が不明なため、黄経は §2 の範囲としてのみ保持する。状態判定は正確な位置が確定してから行う。",
    ))
    unknown_items.append((
        "定量評価（シャドバラ／アルシュタカヴァルガ）",
        "惑星の強さの定量評価体系は未実装であり、出生時刻が確定しても本レポートの範囲外である。",
    ))
    unknown_items.append((
        "ジャイミニの Rashi Drishti と Chara Dasha",
        "ジャイミニ体系のサイン同士のアスペクトとサイン単位のダシャーは未実装（チャラカラカも時刻不明では §7 のとおり判定不能）。",
    ))
    _unknown_section(lines, unknown_items, 9)

    return "\n".join(lines)


# 後方互換・別名
generate_vedic_report = build_vedic_report
build_vedic_markdown_report = build_vedic_report
generate_vedic_time_unknown_report = build_vedic_time_unknown_report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="meijutsu_engine.vedic.report",
        description="インド占星術 構造化レポートを標準出力に出す",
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
    parser.add_argument("--as-of", default=None,
                        help="現在のダシャー階層の判定基準日 YYYY-MM-DD "
                             "(未指定なら現在のダシャーを判定しない)")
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
    as_of: date | None = None
    if args.as_of is not None:
        try:
            as_of = date.fromisoformat(args.as_of)
        except ValueError as e:
            print(
                f"入力形式エラー: {e} (--as-of は YYYY-MM-DD)", file=sys.stderr
            )
            return 2
    try:
        if args.time_unknown:
            if args.birth_time is not None:
                print(
                    "入力形式エラー: --time-unknown と出生時刻は同時に指定できません",
                    file=sys.stderr,
                )
                return 2
            report = build_vedic_time_unknown_report(
                birth_date, args.tz, args.lat, args.lon, as_of=as_of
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
            report = build_vedic_report(
                datetime.combine(birth_date, birth_time),
                args.tz, args.lat, args.lon, as_of=as_of, fold=args.fold,
            )
    except (
        ValueError,
        KeyError,  # ZoneInfoNotFoundError (存在しないタイムゾーン ID)
        EphemerisUnavailableError,
    ) as e:
        print(f"計算エラー: {e}", file=sys.stderr)
        return 2
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
