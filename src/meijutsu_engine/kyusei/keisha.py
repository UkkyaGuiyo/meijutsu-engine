"""九星気学の傾斜宮 (Phase 23)。

傾斜宮は、本命星と月命星の位置関係から求める (調査 #07 §1-4)。
性別や出生時刻を直接投入するものではない。

基本アルゴリズム:
1. 月命星を中宮に置いた月盤 (飛泊盤) を作る。
2. 本命星が入った宮を探し、その宮を傾斜宮とする。

本命星と月命星が同じ場合は本命星が中宮から動かないため、通常計算では
8 つの傾斜宮のどれにも当てはまらない。特例の方式は流派で割れるため、
3 プロファイルを設定 (kyusei_keisha_profile) として分離する:

- "centered" (初期値): 中宮傾斜として扱う。
- "opposite_home_palace": 自分の九星の定位の裏卦 (錯卦) を採用する
  (東洋運勢学会方式)。対応は星ごとに固定: 一白->離宮 / 二黒->乾宮 /
  三碧->巽宮 / 四緑->震宮 / 六白->坤宮 / 七赤->艮宮 / 八白->兌宮 /
  九紫->坎宮。**五黄はこの方式では傾斜なし** (「なし」は確定した
  判定結果として返し、未確定とは区別する)。
- "gender_specific": 五黄・五黄のみ男女別表 (男性=兌宮 / 女性=乾宮、
  八雲院方式)、その他の同星は裏卦方式と同じ。五黄・五黄で性別不明の
  場合は兌宮・乾宮の候補を併記する。

入力欠落の原則: 本命星・月命星のどちらかが候補併記 (出生時刻不明で
立春・節入り当日に当たる等) の場合は、全ての組み合わせについて
傾斜宮を求め、結果が分かれれば候補として併記する。どちらかが
判定不能なら傾斜宮も判定不能にする (推測で埋めない)。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import MeijutsuConfig
from .chart import KyuseiChart, StarResult, flying_chart, star_palace
from .constants import (
    STATUS_CANDIDATES,
    STATUS_CONFIRMED,
    STATUS_UNDETERMINED,
)

# 同星特例: 定位の裏卦 (錯卦) による傾斜宮 (星 -> 宮キー)。
# 五黄は裏卦方式では「なし」のため含めない (None として扱う)。
# 対応の根拠は卦の錯卦関係: 坎<->離 / 坤<->乾 / 震<->巽 / 兌<->艮。
OPPOSITE_HOME_KEISHA: dict[int, str] = {
    1: "south",       # 一白: 坎の裏卦は離 (離宮・南)
    2: "northwest",   # 二黒: 坤の裏卦は乾 (乾宮・北西)
    3: "southeast",   # 三碧: 震の裏卦は巽 (巽宮・南東)
    4: "east",        # 四緑: 巽の裏卦は震 (震宮・東)
    6: "southwest",   # 六白: 乾の裏卦は坤 (坤宮・南西)
    7: "northeast",   # 七赤: 兌の裏卦は艮 (艮宮・北東)
    8: "west",        # 八白: 艮の裏卦は兌 (兌宮・西)
    9: "north",       # 九紫: 離の裏卦は坎 (坎宮・北)
}

# 五黄・五黄の男女別表 (gender_specific プロファイル、八雲院方式)
GOOU_KEISHA_BY_GENDER: dict[str, str] = {
    "male": "west",        # 男性: 兌宮
    "female": "northwest",  # 女性: 乾宮
}

GENDERS = ("male", "female")


@dataclass(frozen=True)
class KeishaResult:
    """傾斜宮の判定結果。状態 (確定/候補/判定不能) を必ず伴う。

    palace が None で status が confirmed の場合は、そのプロファイル
    では「傾斜なし」と確定したことを表す (未確定ではない)。
    """

    status: str                        # confirmed / candidates / undetermined / not_applicable
    palace: str | None = None          # 確定した場合の宮キー (傾斜なしは None)
    candidates: tuple[str, ...] = ()   # 候補併記の場合の宮キー (重複なし)
    profile: str = "centered"          # 適用した同星特例プロファイル
    honmei_star: int | None = None
    getsumei_star: int | None = None
    reason: str | None = None
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {
            "status": self.status,
            "palace": self.palace,
            "candidates": list(self.candidates),
            "profile": self.profile,
            "honmei_star": self.honmei_star,
            "getsumei_star": self.getsumei_star,
            "reason": self.reason,
            "notes": list(self.notes),
        }


def _resolve_profile(
    profile: str | None, config: MeijutsuConfig | None
) -> str:
    if profile is not None:
        return profile
    if config is not None:
        return config.kyusei_keisha_profile
    return MeijutsuConfig().kyusei_keisha_profile


def _same_star_keisha(
    star: int, profile: str, gender: str | None
) -> KeishaResult:
    """本命星 = 月命星 の場合の特例判定 (星は確定済みが前提)。"""
    if profile == "centered":
        return KeishaResult(
            STATUS_CONFIRMED,
            palace="center",
            profile=profile,
            honmei_star=star,
            getsumei_star=star,
            notes=(
                "本命星と月命星が同じため、特例プロファイル 'centered' で"
                "中宮傾斜として扱う",
            ),
        )
    if profile == "gender_specific" and star == 5:
        if gender is not None:
            return KeishaResult(
                STATUS_CONFIRMED,
                palace=GOOU_KEISHA_BY_GENDER[gender],
                profile=profile,
                honmei_star=star,
                getsumei_star=star,
                notes=(
                    "五黄・五黄の男女別表 (八雲院方式) による傾斜宮",
                ),
            )
        return KeishaResult(
            STATUS_CANDIDATES,
            candidates=("west", "northwest"),
            profile=profile,
            honmei_star=star,
            getsumei_star=star,
            reason="gender_unknown_for_goou_gender_specific",
            notes=(
                "五黄・五黄で男女別表を使う方式だが性別が不明なため、"
                "男性=兌宮・女性=乾宮の候補を併記する",
            ),
        )
    # opposite_home_palace、および gender_specific の五黄以外は裏卦方式
    palace = OPPOSITE_HOME_KEISHA.get(star)
    if palace is None:  # 五黄は裏卦方式では傾斜なし
        return KeishaResult(
            STATUS_CONFIRMED,
            palace=None,
            profile=profile,
            honmei_star=star,
            getsumei_star=star,
            reason="keisha_none_in_opposite_home_palace",
            notes=(
                "五黄・五黄は定位の裏卦方式では傾斜なしとされる "
                "(この方式での確定結果であり、未確定ではない)",
            ),
        )
    return KeishaResult(
        STATUS_CONFIRMED,
        palace=palace,
        profile=profile,
        honmei_star=star,
        getsumei_star=star,
        notes=("同星特例: 自分の九星の定位の裏卦を傾斜宮とする方式",),
    )


def inclination_palace(
    honmei_star: int,
    getsumei_star: int,
    profile: str | None = None,
    gender: str | None = None,
    config: MeijutsuConfig | None = None,
) -> KeishaResult:
    """本命星と月命星 (どちらも確定した星番号) から傾斜宮を求める。

    profile が None の場合は設定 kyusei_keisha_profile (初期値
    "centered") を使う。gender は "male" / "female" / None
    (五黄・五黄の gender_specific 方式でのみ使う)。
    """
    profile = _resolve_profile(profile, config)
    if profile not in ("centered", "opposite_home_palace", "gender_specific"):
        raise ValueError(f"unknown keisha profile: {profile}")
    if gender is not None and gender not in GENDERS:
        raise ValueError(f"unknown gender: {gender}")
    for star in (honmei_star, getsumei_star):
        if not 1 <= star <= 9:
            raise ValueError(f"star must be 1..9: {star}")
    if honmei_star == getsumei_star:
        return _same_star_keisha(honmei_star, profile, gender)
    month_chart = flying_chart(getsumei_star)
    return KeishaResult(
        STATUS_CONFIRMED,
        palace=star_palace(month_chart, honmei_star),
        profile=profile,
        honmei_star=honmei_star,
        getsumei_star=getsumei_star,
        notes=("月命星を中宮に置いた月盤で本命星が入った宮を傾斜宮とする",),
    )


def _star_options(result: StarResult) -> tuple[int, ...] | None:
    """StarResult から取り得る星番号の組を返す。判定不能なら None。"""
    if result.status == STATUS_CONFIRMED and result.value is not None:
        return (result.value,)
    if result.status == STATUS_CANDIDATES:
        return result.candidates
    return None


def inclination_for_chart(
    chart: KyuseiChart,
    profile: str | None = None,
    gender: str | None = None,
    config: MeijutsuConfig | None = None,
) -> KeishaResult:
    """出生盤 (KyuseiChart) から傾斜宮を求める。

    本命星・月命星が候補併記の場合は全組み合わせを計算し、傾斜宮が
    1 つに定まれば確定、複数に分かれれば候補併記にする。どちらかが
    判定不能・対象外の場合は傾斜宮も判定不能にする。
    """
    profile = _resolve_profile(profile, config)
    honmei_opts = _star_options(chart.honmei)
    getsumei_opts = _star_options(chart.getsumei)
    if honmei_opts is None or getsumei_opts is None:
        return KeishaResult(
            STATUS_UNDETERMINED,
            profile=profile,
            reason="honmei_or_getsumei_undetermined",
            notes=(
                "本命星・月命星のどちらかが確定していないため、"
                "傾斜宮も判定不能とする (推測で埋めない)",
            ),
        )
    outcomes: list[str | None] = []
    sub_statuses: set[str] = set()
    for h in honmei_opts:
        for g in getsumei_opts:
            r = inclination_palace(h, g, profile=profile, gender=gender,
                                   config=config)
            sub_statuses.add(r.status)
            if r.status == STATUS_CANDIDATES:
                for c in r.candidates:
                    if c not in outcomes:
                        outcomes.append(c)
            else:
                if r.palace not in outcomes:
                    outcomes.append(r.palace)
    if len(outcomes) == 1 and STATUS_CANDIDATES not in sub_statuses:
        return KeishaResult(
            STATUS_CONFIRMED,
            palace=outcomes[0],
            profile=profile,
            honmei_star=chart.honmei.value,
            getsumei_star=chart.getsumei.value,
            notes=("出生盤の本命星・月命星から求めた傾斜宮",),
        )
    palaces = tuple(o for o in outcomes if o is not None)
    notes = ["本命星・月命星の候補の組み合わせにより傾斜宮が複数に分かれるため候補を併記する"]
    if None in outcomes:
        notes.append("組み合わせの一部では傾斜なし (裏卦方式の五黄) になる")
    return KeishaResult(
        STATUS_CANDIDATES,
        candidates=palaces,
        profile=profile,
        honmei_star=chart.honmei.value,
        getsumei_star=chart.getsumei.value,
        reason="keisha_depends_on_star_candidates",
        notes=tuple(notes),
    )
