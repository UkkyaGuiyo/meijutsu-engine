"""0学占いの計算 (Phase 39)。

0学占いは御射山宇彦氏が 1940 年に確立したと公式が説明する体系で
あり、本モジュールは計算規則 (事実としての手順) のみを実装する。
解釈文 (性格説明など) は収録しない (E.L.I.S. 調査 #16)。

確定済みとして実装する計算:
- 運命数 (公式手順): 交叉数 B + 出生日、61 以上なら 60 を引く
  (60 は 60 のまま。運命数は 1〜60 で、0 は正規値として使わない)
- 六王星: 運命数の範囲で決まる
- 陰陽: 西暦の生年の偶奇 (偶数年=陽、奇数年=陰)
- 12 支配星: 六王星 x 陰陽で決まる
- 0学星座: 出生年の十二支に対応する別軸の 12 分類
- 12 運命期: 順序と季節の対応は確定。年運は基準年 (0地点の年) が
  推定できる 5 星についてのみ計算し、残り 7 星は判定不能とする

交叉数表の扱い (重要):
- 生年月交叉数表の全データは公開資料では未取得である
- 交叉数が与えられた場合は公式手順を正本として使う
- 交叉数が与えられない場合は JDN 仮説 (運命数 = (JDN - 10)
  mod 60、結果 0 は 60) で算出し、結果の根拠が「仮説」である
  ことを必ず明示する (確定として提示しない)

入力について:
- 生年月日のみで決まる。出生時刻は不要であり、要求しない
- 性別は公式サービスでは入力されるが、2016 年の書籍の計算式には
  登場しないため、支配星の計算には接続しない (入力として受け
  取っても記録するだけで、計算結果には影響しない)
- 0学星座の出生年の切り替え日 (年界) は未確定であり、初期値は
  西暦の年区切り (設定 zerogaku_year_boundary="gregorian") と
  する。立春による年界変更は行わない

未確定として型で返す部分 (推測で埋めない):
- 年運の基準年が無い 7 星 (判定不能として返す)
- 月運・日運の基準データ、生まれの性、0王星、運命相性、大運

出典仕様: notes/elis_research_16_zerogaku.md (E.L.I.S. 調査 #16)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..chart import jdn
from ..config import MeijutsuConfig
from ..constants import BRANCHES
from .constants import (
    ANNUAL_ANCHOR_BASIS,
    ANNUAL_ANCHOR_YEARS,
    FATE_NUMBER_BASIS_CROSS_TABLE,
    FATE_NUMBER_BASIS_JDN_HYPOTHESIS,
    FATE_NUMBER_METHOD_CROSS_TABLE,
    FATE_NUMBER_METHOD_JDN_HYPOTHESIS,
    FORTUNE_PHASES,
    UNRESOLVED_ITEMS,
    YEAR_BOUNDARY_BASIS,
    dominant_star_of,
    is_zero_zone,
    king_star_of_fate_number,
    phase_at,
    season_of_phase,
    sign_of_branch,
    yin_yang_of_year,
)

STATUS_DETERMINED = "確定"
STATUS_HYPOTHESIS = "仮説"
STATUS_ESTIMATED = "推定"
STATUS_UNRESOLVED = "未確定"
STATUS_OUT_OF_SCOPE = "対象外"
STATUS_UNDETERMINED = "判定不能"

YEAR_BOUNDARY_GREGORIAN = "gregorian"


# ---------------------------------------------------------------------------
# 運命数
# ---------------------------------------------------------------------------
def reduce_fate_number(total: int) -> int:
    """加算結果を運命数 (1〜60) へ還元する。

    公式手順は「61 以上なら 60 を引く」であり、60 は 60 のまま
    残る (0 は正規の運命数として使わない)。加算結果がさらに
    大きい場合も 60 ずつ引いて 1〜60 に収める。
    """
    if total < 1:
        raise ValueError(f"加算結果は 1 以上です: {total!r}")
    n = total
    while n > 60:
        n -= 60
    return n


def fate_number_from_cross(cross_number: int, day_of_month: int) -> int:
    """公式手順で運命数を出す (正本)。

    交叉数 B は生年月交叉数表から引いた値 (呼び出し側が与える)。
    運命数 = B + 出生日、61 以上なら 60 を引く。
    """
    if not isinstance(cross_number, int) or isinstance(cross_number, bool):
        raise ValueError(f"cross_number は整数です: {cross_number!r}")
    if not 1 <= cross_number <= 60:
        raise ValueError(f"cross_number は 1〜60 です: {cross_number!r}")
    if not 1 <= day_of_month <= 31:
        raise ValueError(f"day_of_month は 1〜31 です: {day_of_month!r}")
    return reduce_fate_number(cross_number + day_of_month)


def fate_number_from_jdn(birth_date: date) -> int:
    """JDN 仮説で運命数を出す。

    運命数 = (JDN - 10) mod 60 (結果 0 は 60 とする)。公開された
    計算例 2 件と一致することだけが確認されている仮説であり、
    公式の計算式として確認されたものではない。
    """
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")
    n = (jdn(birth_date.year, birth_date.month, birth_date.day) - 10) % 60
    return 60 if n == 0 else n


def birth_branch_of_year(year: int) -> str:
    """西暦年から十二支を返す (西暦の年区切り)。

    出生年の切り替え日 (年界) は未確定であり、ここでは西暦の
    年区切りで年そのものに対応する十二支を返す。
    """
    return BRANCHES[(year - 4) % 12]


# ---------------------------------------------------------------------------
# 盤
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class UnresolvedEntry:
    """未確定・対象外の項目を理由付きで保持する型。"""

    item: str
    status: str                      # 未確定 / 対象外
    reason: str


def unresolved_items() -> tuple[UnresolvedEntry, ...]:
    """0学占いの未確定・対象外項目の一覧を返す。"""
    return tuple(
        UnresolvedEntry(item=e["item"], status=e["status"], reason=e["reason"])
        for e in UNRESOLVED_ITEMS
    )


@dataclass(frozen=True)
class ZerogakuChart:
    """0学占いの基本分類 (運命数・六王星・支配星・0学星座)。

    生年月日のみで決まる。出生時刻は使っていない。性別は入力
    として記録するだけで、支配星の計算には使っていない。
    fate_number_basis には運命数の根拠 (公式手順か JDN 仮説か)
    を必ず保持する。
    """

    birth_date: date
    sex: str | None                  # 入力の記録のみ (計算には使わない)
    cross_number: int | None         # 交叉数 (与えられた場合のみ)
    fate_number: int                 # 運命数 (1〜60)
    fate_number_method: str          # cross_table / jdn_hypothesis
    fate_number_basis: str           # 根拠区分 (公式手順 / JDN 仮説)
    king_star: str                   # 六王星
    birth_year: int                  # 西暦の生年
    yin_yang: str                    # 陽 / 陰 (生年の偶奇)
    dominant_star: str               # 12 支配星
    birth_branch: str                # 出生年の十二支
    birth_sign: str                  # 0学星座
    year_boundary: str               # 0学星座の年界 (初期値 gregorian)
    year_boundary_basis: str         # 年界が未確定である旨


def build_zerogaku_chart(
    birth_date: date,
    cross_number: int | None = None,
    sex: str | None = None,
    config: MeijutsuConfig | None = None,
) -> ZerogakuChart:
    """グレゴリオ暦の生年月日から 0学占いの基本分類を作る。

    cross_number (生年月交叉数表の交叉数) が与えられれば公式手順
    を正本として使い、与えられなければ JDN 仮説で算出して根拠が
    仮説であることを結果に明示する。sex は記録するだけで計算には
    使わない。
    """
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")
    cfg = config if config is not None else MeijutsuConfig()
    if cross_number is not None:
        fate_number = fate_number_from_cross(cross_number, birth_date.day)
        method = FATE_NUMBER_METHOD_CROSS_TABLE
        basis = FATE_NUMBER_BASIS_CROSS_TABLE
    else:
        fate_number = fate_number_from_jdn(birth_date)
        method = FATE_NUMBER_METHOD_JDN_HYPOTHESIS
        basis = FATE_NUMBER_BASIS_JDN_HYPOTHESIS
    king_star = king_star_of_fate_number(fate_number)
    yin_yang = yin_yang_of_year(birth_date.year)
    branch = birth_branch_of_year(birth_date.year)
    return ZerogakuChart(
        birth_date=birth_date,
        sex=sex,
        cross_number=cross_number,
        fate_number=fate_number,
        fate_number_method=method,
        fate_number_basis=basis,
        king_star=king_star,
        birth_year=birth_date.year,
        yin_yang=yin_yang,
        dominant_star=dominant_star_of(king_star, yin_yang),
        birth_branch=branch,
        birth_sign=sign_of_branch(branch),
        year_boundary=cfg.zerogaku_year_boundary,
        year_boundary_basis=YEAR_BOUNDARY_BASIS,
    )


# ---------------------------------------------------------------------------
# 年運 (12 年周期)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class AnnualFortune:
    """支配星の年運 (12 年周期)。

    基準年 (0地点の年) が推定できる 5 星については運命期を返す
    (根拠は推定)。基準年が未確定の 7 星については status が
    判定不能となり、phase は None のまま保持する (推測で
    埋めない)。
    """

    dominant_star: str
    year: int
    status: str                      # 推定 / 判定不能
    phase: str | None                # 運命期 (判定不能なら None)
    phase_index: int | None          # 0地点=0 〜 背信=11
    season: str | None               # 春夏秋冬
    zero_zone: bool | None           # 0地帯 (冬の 3 期) か
    zero_point_year: int | None      # 基準年 (0地点の年)
    basis: str                       # 根拠区分


def annual_fortune(dominant_star: str, year: int) -> AnnualFortune:
    """支配星と対象年から年運を返す。

    基準年が推定できるのは 5 星 (水星・小王星・金星・冥王星・
    火星) のみで、その根拠は公式の 2026 年版ガイドの掲載例と
    12 年周期からの逆算 (推定) である。残り 7 星は基準年が
    未確定のため判定不能を返す。
    """
    anchor = ANNUAL_ANCHOR_YEARS.get(dominant_star)
    if anchor is None:
        return AnnualFortune(
            dominant_star=dominant_star,
            year=year,
            status=STATUS_UNDETERMINED,
            phase=None,
            phase_index=None,
            season=None,
            zero_zone=None,
            zero_point_year=None,
            basis=(
                "この支配星の年運の基準年 (0地点の年) は公開資料では"
                "未確定であり、推測で埋めない"
            ),
        )
    index = (year - anchor) % 12
    phase = FORTUNE_PHASES[index]
    return AnnualFortune(
        dominant_star=dominant_star,
        year=year,
        status=STATUS_ESTIMATED,
        phase=phase,
        phase_index=index,
        season=season_of_phase(phase),
        zero_zone=is_zero_zone(phase),
        zero_point_year=anchor,
        basis=ANNUAL_ANCHOR_BASIS,
    )


def annual_fortune_for_chart(chart: ZerogakuChart, year: int) -> AnnualFortune:
    """盤の支配星について対象年の年運を返す。"""
    return annual_fortune(chart.dominant_star, year)


__all__ = [
    "STATUS_DETERMINED",
    "STATUS_ESTIMATED",
    "STATUS_HYPOTHESIS",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNDETERMINED",
    "STATUS_UNRESOLVED",
    "YEAR_BOUNDARY_GREGORIAN",
    "AnnualFortune",
    "UnresolvedEntry",
    "ZerogakuChart",
    "annual_fortune",
    "annual_fortune_for_chart",
    "birth_branch_of_year",
    "build_zerogaku_chart",
    "fate_number_from_cross",
    "fate_number_from_jdn",
    "phase_at",
    "reduce_fate_number",
    "unresolved_items",
]
