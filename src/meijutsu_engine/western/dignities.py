"""西洋占星術のディグニティ拡張 (Phase 15)。

Phase 14 の基本ディグニティ (ドミサイル / デトリメント /
エグザルテーション / フォール。chart.essential_dignities) に加え、
伝統占星術の残りのエッセンシャル・ディグニティと、太陽との関係
(アクシデンタルな状態の一部) を機械判定する (E.L.I.S. 調査 #04 §6)。

- トリプリシティ: ドロテウス方式。元素ごとに昼・夜・参加の 3 支配星を持ち、
  主支配はセクトで切り替わる。プトレマイオス方式は表が未確定のため
  未実装として明示的に拒否する。
- ターム / バウンズ: エジプト式の固定表。区間は [開始, 終了)。
- フェイス / デカン: カイデアン順序の固定表。
- 太陽との関係: カジミ / コンバスト / アンダー・ザ・ビームスを黄経差で
  判定する。閾値は流派で割れるためプロファイル (traditional_lilly) で
  保持し、唯一の基準とは扱わない。適用対象は古典 7 天体のみ。

各判定は個別に保持し、総合スコアには集約しない (同調査 §6-9 の推奨:
ルール同士の矛盾を 1 つの点数に押し込めない)。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import MeijutsuConfig
from .chart import _separation, sign_of
from .constants import (
    CLASSICAL_BODIES,
    FACES_CHALDEAN,
    SIGN_ELEMENTS,
    SIGNS,
    SOLAR_RELATION_PROFILES,
    TERMS_EGYPTIAN,
    TRIPLICITY_DOROTHEUS,
)


def _validate_sign_degree(sign: str, degree_in_sign: float) -> None:
    if sign not in SIGNS:
        raise ValueError(f"unknown sign: {sign}")
    if not (0.0 <= degree_in_sign < 30.0):
        raise ValueError(
            f"degree_in_sign は [0, 30) の範囲で指定してください: {degree_in_sign}"
        )


# ---------------------------------------------------------------------------
# トリプリシティ
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TriplicityRulers:
    element: str            # "fire" / "earth" / "air" / "water"
    day_ruler: str          # 昼の支配星
    night_ruler: str        # 夜の支配星
    participating_ruler: str  # 参加支配星
    primary_ruler: str      # 渡されたセクトにおける主支配星
    system: str             # 採用した方式名


def triplicity_rulers(
    sign: str,
    sect: str,
    config: MeijutsuConfig | None = None,
) -> TriplicityRulers:
    """サイン sign のトリプリシティ支配星を返す。

    sect は "day" / "night" (チャートのセクト)。主支配星 (primary_ruler)
    はセクトで切り替わる。方式は設定 western_triplicity_system
    (初期値 "dorotheus")。プトレマイオス方式は未実装のため明示エラー。
    """
    config = config or MeijutsuConfig()
    if sign not in SIGNS:
        raise ValueError(f"unknown sign: {sign}")
    if sect not in ("day", "night"):
        raise ValueError(f"sect must be 'day' or 'night': {sect}")
    system = config.western_triplicity_system
    if system != "dorotheus":
        # config の検証でも拒否されるが、関数単体でも推測で代替しない
        raise NotImplementedError(
            f"トリプリシティ方式 {system!r} は未実装です "
            "(初期実装は 'dorotheus' のみ)"
        )
    element = SIGN_ELEMENTS[sign]
    row = TRIPLICITY_DOROTHEUS[element]
    return TriplicityRulers(
        element=element,
        day_ruler=row["day"],
        night_ruler=row["night"],
        participating_ruler=row["participating"],
        primary_ruler=row["day"] if sect == "day" else row["night"],
        system=system,
    )


# ---------------------------------------------------------------------------
# ターム / バウンズ (エジプト式)
# ---------------------------------------------------------------------------


def term_bounds(sign: str) -> tuple[tuple[str, float, float], ...]:
    """サイン sign のエジプト式ターム表 ((天体, 開始度数, 終了度数) × 5)。"""
    if sign not in SIGNS:
        raise ValueError(f"unknown sign: {sign}")
    return TERMS_EGYPTIAN[sign]


def term_ruler(sign: str, degree_in_sign: float) -> str:
    """サイン内度数 degree_in_sign のターム支配星を返す。

    区間は開始度数を含み終了度数を含まない [開始, 終了)。
    例: 牡羊座 5°59′ は木星、6°00′ は金星 (E.L.I.S. 調査 #04 §6-3)。
    """
    _validate_sign_degree(sign, degree_in_sign)
    for body, start, end in TERMS_EGYPTIAN[sign]:
        if start <= degree_in_sign < end:
            return body
    # 表は [0, 30) を隙間なく覆うため、ここには到達しない
    raise AssertionError(f"ターム表に欠落があります: {sign} {degree_in_sign}")


# ---------------------------------------------------------------------------
# フェイス / デカン (カイデアン順序)
# ---------------------------------------------------------------------------


def face_ruler(sign: str, degree_in_sign: float) -> str:
    """サイン内度数 degree_in_sign のフェイス (デカン) 支配星を返す。

    サインを 10 度ずつ 3 分割する [0,10) / [10,20) / [20,30)。
    例: 牡羊座 0〜10 度は火星 (E.L.I.S. 調査 #04 §6-4)。
    """
    _validate_sign_degree(sign, degree_in_sign)
    index = int(degree_in_sign // 10.0)
    return FACES_CHALDEAN[sign][index]


# ---------------------------------------------------------------------------
# 太陽との関係 (カジミ / コンバスト / アンダー・ザ・ビームス)
# ---------------------------------------------------------------------------


def solar_relation(
    body: str,
    body_longitude: float,
    sun_longitude: float,
    config: MeijutsuConfig | None = None,
) -> str | None:
    """天体 body と太陽の関係を黄経差で判定する。

    戻り値: "cazimi" / "combust" / "under_the_beams" / None (該当なし)。
    閾値は設定 western_solar_relation_profile (初期値 "traditional_lilly":
    カジミ 17 分以内、コンバスト 8 度 30 分以内、アンダー・ザ・ビームス
    17 度以内) で引く。数値には流派差があるため、唯一の伝統的基準とは
    扱わない (E.L.I.S. 調査 #04 §6-6)。

    適用対象は古典 7 天体のみ。それ以外の天体は ValueError にする。
    太陽自身については関係の概念が成り立たないため None を返す。
    """
    config = config or MeijutsuConfig()
    if body not in CLASSICAL_BODIES:
        raise ValueError(
            f"太陽との関係の判定は古典 7 天体のみが対象です: {body}"
        )
    if body == "sun":
        return None
    profile = SOLAR_RELATION_PROFILES[config.western_solar_relation_profile]
    sep = _separation(body_longitude, sun_longitude)
    if sep <= profile["cazimi_max"]:
        return "cazimi"
    if sep <= profile["combust_max"]:
        return "combust"
    if sep <= profile["beams_max"]:
        return "under_the_beams"
    return None


# ---------------------------------------------------------------------------
# 統合ビュー (事実の併記のみ。スコア化しない)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DignityDetail:
    body: str
    sign: str
    degree_in_sign: float
    triplicity: TriplicityRulers
    is_triplicity_ruler: bool        # 昼・夜・参加のいずれかの支配星か
    triplicity_role: str | None      # "day" / "night" / "participating" / None
    term_ruler: str
    in_own_term: bool                # 自分のタームにいるか
    face_ruler: str
    in_own_face: bool                # 自分のフェイスにいるか
    solar_relation: str | None       # 太陽との関係 (古典 7 天体のみ)


def dignity_detail(
    body: str,
    longitude: float,
    sect: str,
    sun_longitude: float,
    config: MeijutsuConfig | None = None,
) -> DignityDetail:
    """天体 body (黄経 longitude) の拡張ディグニティを事実として併記する。

    トリプリシティ・ターム・フェイスの支配星と「自分の区分にいるか」、
    太陽との関係を返す。古典 7 天体以外は太陽との関係の対象外のため
    ValueError にする。各項目は個別に保持し、総合スコアには集約しない。
    """
    config = config or MeijutsuConfig()
    if body not in CLASSICAL_BODIES:
        raise ValueError(
            f"拡張ディグニティの判定は古典 7 天体のみが対象です: {body}"
        )
    sign, degree = sign_of(longitude)
    trip = triplicity_rulers(sign, sect, config)
    role: str | None = None
    if body == trip.day_ruler:
        role = "day"
    elif body == trip.night_ruler:
        role = "night"
    elif body == trip.participating_ruler:
        role = "participating"
    term = term_ruler(sign, degree)
    face = face_ruler(sign, degree)
    return DignityDetail(
        body=body,
        sign=sign,
        degree_in_sign=degree,
        triplicity=trip,
        is_triplicity_ruler=role is not None,
        triplicity_role=role,
        term_ruler=term,
        in_own_term=term == body,
        face_ruler=face,
        in_own_face=face == body,
        solar_relation=solar_relation(body, longitude, sun_longitude, config),
    )
