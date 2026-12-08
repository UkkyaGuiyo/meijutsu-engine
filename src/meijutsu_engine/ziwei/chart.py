"""紫微斗数の命盤生成 (Phase 7: 農暦・基本命盤・輔星 Core・生年四化)。

設計原則 (四柱推命側と共通):
- 流派分岐はコードに埋め込まず MeijutsuConfig の ziwei_* 設定を経由する。
- 計算 (命盤生成) と解釈は分離する。本モジュールは配置の計算だけを行い、
  廟旺・格局・吉凶などの解釈は返さない。
- 欠落を推測で埋めない。出生時刻が不明な場合、命宮・身宮・五行局・14主星は
  時刻なしでは決まらないため、build_ziwei_chart は明示エラーにし、
  代わりに build_ziwei_partial (時刻不明でも決まる要素だけの部分結果) と
  enumerate_ziwei_candidates (12時辰の候補盤列挙) を用意する。
  なお候補盤の列挙と共通要素の抽出は伝統方式ではなく、当エンジンの
  不確実性保持機能である。

出典仕様: notes/elis_research_02_ziwei.md (E.L.I.S. 調査 #02)
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, time

from .. import solar_terms
from ..config import MeijutsuConfig
from ..constants import BRANCHES, STEMS, nayin
from . import constants as Z
from .lunar import LunarDate, to_lunar


class ZiweiTimeUnknownError(ValueError):
    """出生時刻不明のまま完全な命盤を要求された場合の明示エラー。"""


# ---------------------------------------------------------------------------
# 純粋計算 (農暦・設定が決まれば決定的に計算できる部分)
# ---------------------------------------------------------------------------


def hour_branch_index(t: time) -> int:
    """時刻 -> 時辰の地支 index (子=0)。四柱推命の時柱と同じ2時間区切り。"""
    return ((t.hour + 1) // 2) % 12


def ming_shen_gong(lunar_month: int, hour_branch: int) -> tuple[int, int]:
    """(命宮, 身宮) の地支 index。

    命宮 = (2 + m - 1 - h) mod 12、身宮 = (2 + m - 1 + h) mod 12
    (2=寅、m=農暦月 (閏月調整後の有効月)、h=時辰 index)。
    子時 (h=0) と午時 (h=6) では命宮・身宮が同宮になる。
    """
    ming = (2 + (lunar_month - 1) - hour_branch) % 12
    shen = (2 + (lunar_month - 1) + hour_branch) % 12
    return ming, shen


# 五虎遁: 年干 index -> 寅宮の宮干 index (四柱推命の月干と同じ表)
_PALACE_STEM_START = {0: 2, 5: 2, 1: 4, 6: 4, 2: 6, 7: 6, 3: 8, 8: 8, 4: 0, 9: 0}


def palace_stem_index(year_stem_index: int, branch_index: int) -> int:
    """宮干: 生年干からの五虎遁で決まる、指定地支の宮の天干 index。"""
    start = _PALACE_STEM_START[year_stem_index]
    return (start + (branch_index - 2) % 12) % 10


def _cycle_index(stem_index: int, branch_index: int) -> int:
    for i in range(60):
        if i % 10 == stem_index and i % 12 == branch_index:
            return i
    raise RuntimeError("unreachable")


def bureau_of_pillar(stem_index: int, branch_index: int) -> int:
    """干支の納音五行 -> 五行局の局数。四柱側の納音表 (..constants.nayin) を再利用。"""
    nayin_name = nayin(_cycle_index(stem_index, branch_index))
    return Z.ELEMENT_TO_BUREAU[nayin_name[-1]]


def ziwei_branch_index(bureau: int, lunar_day: int) -> int:
    """紫微星の地支 index。

    q = ceil(d / n)、r = q*n - d、B = 寅 + (q - 1) とし、
    補数 r が奇数なら紫微 = B - r、偶数なら紫微 = B + r (mod 12)。
    d は実際の農暦日 (閏月調整で月が変わっても日は維持する)。
    検算例 (仕様): 水二局初一=丑、二日=寅、木三局初一=辰、金四局初一=亥、
    土五局初一=午、火六局初一=酉。
    """
    q = math.ceil(lunar_day / bureau)
    r = q * bureau - lunar_day
    b = (2 + (q - 1)) % 12
    if r % 2 == 1:
        return (b - r) % 12
    return (b + r) % 12


def main_star_placements(ziwei_branch: int) -> dict[str, int]:
    """14主星の配置: 星名 -> 地支 index。

    紫微星系は紫微から逆行オフセット、天府 = (4 - 紫微) mod 12
    (寅申軸に対する対称)、天府星系は天府から順行オフセット。
    """
    out: dict[str, int] = {}
    for star, off in Z.ZIWEI_OFFSETS.items():
        out[star] = (ziwei_branch + off) % 12
    tianfu = (4 - ziwei_branch) % 12
    for star, off in Z.TIANFU_OFFSETS.items():
        out[star] = (tianfu + off) % 12
    return out


def sihua_for_year_stem(year_stem: str, profile: str = "basic") -> dict[str, str]:
    """生年四化: {化禄/化権/化科/化忌: 星名}。

    基本表 (constants.SIHUA_BASIC) にプロファイルの上書きを適用する。
    上書きで表現できない流派差はここには作らない (README の残件に記録)。
    """
    if profile not in Z.SIHUA_PROFILE_OVERRIDES:
        raise ValueError(f"unknown sihua profile: {profile}")
    table = dict(Z.SIHUA_BASIC[year_stem])
    for kind, star in Z.SIHUA_PROFILE_OVERRIDES[profile].get(year_stem, {}).items():
        table[kind] = star
    return table


def _triad_stars(year_branch_index: int, hour_branch: int | None,
                 fire_bell_mode: str) -> dict[str, int]:
    """年支三合で決まる星 (天馬、および火星・鈴星) の配置。

    hour_branch が None (時刻不明) の場合、火星・鈴星は
    COUNT_FROM_ZI_FORWARD 方式では決まらないため含めない
    (FIXED_START 方式なら起点そのものが配置になるため含める)。
    天馬は時辰に依存しないため常時含める。
    """
    triad = Z.triad_of(year_branch_index)
    out = {"天馬": Z.TIAN_MA_BY_TRIAD[triad]}
    fire_start, bell_start = Z.FIRE_BELL_START[triad]
    if fire_bell_mode == "FIXED_START":
        out["火星"] = fire_start
        out["鈴星"] = bell_start
    elif hour_branch is not None:
        out["火星"] = (fire_start + hour_branch) % 12
        out["鈴星"] = (bell_start + hour_branch) % 12
    return out


def _year_stem_stars(year_stem_index: int) -> dict[str, int]:
    """年干で決まる星 (禄存・擎羊・陀羅・天魁・天鉞) の配置。"""
    lu = Z.LU_CUN_BY_YEAR_STEM[year_stem_index]
    kui, yue = Z.KUI_YUE_MODERN[year_stem_index]
    return {
        "禄存": lu,
        "擎羊": (lu + 1) % 12,
        "陀羅": (lu - 1) % 12,
        "天魁": kui,
        "天鉞": yue,
    }


def _month_stars(effective_month: int) -> dict[str, int]:
    """農暦月で決まる星 (左輔・右弼) の配置。"""
    return {
        "左輔": (4 + (effective_month - 1)) % 12,
        "右弼": (10 - (effective_month - 1)) % 12,
    }


def _hour_stars(hour_branch: int) -> dict[str, int]:
    """時辰で決まる星 (文昌・文曲・地空・地劫) の配置。"""
    return {
        "文昌": (10 - hour_branch) % 12,
        "文曲": (4 + hour_branch) % 12,
        "地劫": (11 + hour_branch) % 12,
        "地空": (11 - hour_branch) % 12,
    }


# ---------------------------------------------------------------------------
# 入力の確定 (年界・閏月)
# ---------------------------------------------------------------------------


def _effective_year_cycle(birth_date: date, birth_time: time | None,
                          lunar: LunarDate, config: MeijutsuConfig) -> int:
    """年界設定に従う生年の60干支 index。

    - lunar_new_year (初期値): 農暦年をそのまま使う
    - lichun: 立春を年界とする。時刻不明の場合は四柱側と同様に正午を
      判定用の代表値とする (その旨は呼び出し側の notes に明示される)
    """
    if config.ziwei_year_boundary == "lunar_new_year":
        return (lunar.year - 4) % 60
    dt = datetime.combine(birth_date, birth_time or time(12, 0))
    lichun = solar_terms.lichun_instant(dt.year, config.solar_term_backend)
    y_eff = dt.year if dt >= lichun else dt.year - 1
    return (y_eff - 4) % 60


def _effective_month(lunar: LunarDate, config: MeijutsuConfig) -> tuple[int, str | None]:
    """閏月調整後の有効月 (1-12) と、調整を行った場合の注記を返す。

    紫微星の配置に使う出生日は調整後も実際の農暦日のまま維持する
    (ここで変えるのは月だけ)。
    残件: 閏月が12月の場合の「次月扱い」の境界 (次月=翌年1月とするか) は
    仕様で確定していないため、12 -> 1 へ繰り上げた場合は注記に残す。
    """
    if not lunar.is_leap:
        return lunar.month, None
    mode = config.ziwei_leap_month_mode
    if mode == "WHOLE_SAME_MONTH":
        return lunar.month, f"閏{lunar.month}月を本月扱い (WHOLE_SAME_MONTH) として月={lunar.month} で計算"
    if mode == "SPLIT_15" and lunar.day <= 15:
        return lunar.month, f"閏{lunar.month}月 {lunar.day}日 (十五日以前) を本月扱い (SPLIT_15) として月={lunar.month} で計算"
    nxt = lunar.month % 12 + 1
    note = f"閏{lunar.month}月を次月扱い ({mode}) として月={nxt} で計算 (日は実際の農暦日 {lunar.day} を維持)"
    if lunar.month == 12:
        note += "。なお閏12月の次月扱いの境界は仕様未確定の残件 (README 参照)"
    return nxt, note


# ---------------------------------------------------------------------------
# 命盤
# ---------------------------------------------------------------------------


@dataclass
class Palace:
    name: str
    branch_index: int
    stem_index: int
    nayin: str
    is_ming: bool = False
    is_shen: bool = False
    main_stars: list[str] = field(default_factory=list)
    aux_stars: list[str] = field(default_factory=list)
    star_sihua: dict[str, str] = field(default_factory=dict)  # 星名 -> 化禄/化権/化科/化忌

    @property
    def branch(self) -> str:
        return BRANCHES[self.branch_index]

    @property
    def stem(self) -> str:
        return STEMS[self.stem_index]

    @property
    def pillar_name(self) -> str:
        return self.stem + self.branch

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "branch": self.branch,
            "stem": self.stem,
            "pillar": self.pillar_name,
            "nayin": self.nayin,
            "is_ming": self.is_ming,
            "is_shen": self.is_shen,
            "main_stars": self.main_stars,
            "aux_stars": self.aux_stars,
            "star_sihua": self.star_sihua,
        }


@dataclass
class ZiweiChart:
    birth_date: date
    birth_time: time
    lunar: LunarDate
    effective_lunar_month: int
    year_stem: str
    year_branch: str
    hour_branch_index: int
    ming_gong_branch: int
    shen_gong_branch: int
    bureau: int
    ziwei_branch: int
    palaces: list[Palace]  # 命宮からの宮順 (PALACE_NAMES の順)
    sihua: dict[str, str]  # 化 -> 星名
    config: MeijutsuConfig
    notes: list[str] = field(default_factory=list)

    @property
    def bureau_name(self) -> str:
        return Z.BUREAU_NAMES[self.bureau]

    @property
    def hour_branch(self) -> str:
        return BRANCHES[self.hour_branch_index]

    def palace_at(self, branch_index: int) -> Palace:
        for p in self.palaces:
            if p.branch_index == branch_index:
                return p
        raise RuntimeError("unreachable")

    def star_branch(self, star: str) -> int:
        for p in self.palaces:
            if star in p.main_stars or star in p.aux_stars:
                return p.branch_index
        raise KeyError(f"star not placed: {star}")

    def as_dict(self) -> dict:
        return {
            "birth_date": self.birth_date.isoformat(),
            "birth_time": self.birth_time.strftime("%H:%M"),
            "lunar": self.lunar.as_dict(),
            "effective_lunar_month": self.effective_lunar_month,
            "year_stem": self.year_stem,
            "year_branch": self.year_branch,
            "hour_branch": self.hour_branch,
            "ming_gong": BRANCHES[self.ming_gong_branch],
            "shen_gong": BRANCHES[self.shen_gong_branch],
            "bureau": self.bureau_name,
            "ziwei_at": BRANCHES[self.ziwei_branch],
            "palaces": [p.as_dict() for p in self.palaces],
            "sihua": self.sihua,
            "ziwei_year_boundary": self.config.ziwei_year_boundary,
            "ziwei_leap_month_mode": self.config.ziwei_leap_month_mode,
            "ziwei_fire_bell_mode": self.config.ziwei_fire_bell_mode,
            "ziwei_sihua_profile": self.config.ziwei_sihua_profile,
            "notes": self.notes,
        }


def build_ziwei_chart(birth_date: date, birth_time: time | None,
                      config: MeijutsuConfig | None = None) -> ZiweiChart:
    """紫微斗数の命盤を生成する。

    birth_time が None の場合は命宮・身宮・五行局・14主星が決まらないため
    ZiweiTimeUnknownError を送出する (推測で補完しない)。
    時刻不明でも決まる要素だけが必要な場合は build_ziwei_partial を、
    候補盤の列挙が必要な場合は enumerate_ziwei_candidates を使うこと。
    農暦変換に sxtwl が無い環境では LunarConversionUnavailable が送出される。
    """
    config = config or MeijutsuConfig()
    if birth_time is None:
        raise ZiweiTimeUnknownError(
            "出生時刻不明: 命宮・身宮・五行局・14主星は判定不能のため命盤を返しません。"
            "時刻不明でも決まる要素は build_ziwei_partial で、候補盤は "
            "enumerate_ziwei_candidates で取得してください (補完はしません)。"
        )
    notes: list[str] = ["農暦変換バックエンド: sxtwl"]
    lunar = to_lunar(birth_date.year, birth_date.month, birth_date.day)
    eff_month, leap_note = _effective_month(lunar, config)
    if leap_note:
        notes.append(leap_note)

    year_cycle = _effective_year_cycle(birth_date, birth_time, lunar, config)
    year_stem_idx, year_branch_idx = year_cycle % 10, year_cycle % 12
    year_stem = STEMS[year_stem_idx]

    h = hour_branch_index(birth_time)
    ming, shen = ming_shen_gong(eff_month, h)

    # 十二宮 (命宮から逆行) + 宮干 (五虎遁) + 納音
    palaces: list[Palace] = []
    for i, name in enumerate(Z.PALACE_NAMES):
        b = (ming - i) % 12
        s = palace_stem_index(year_stem_idx, b)
        palaces.append(Palace(
            name=name,
            branch_index=b,
            stem_index=s,
            nayin=nayin(_cycle_index(s, b)),
            is_ming=(b == ming),
            is_shen=(b == shen),
        ))
    ming_palace = palaces[0]
    bureau = bureau_of_pillar(ming_palace.stem_index, ming_palace.branch_index)

    # 星の配置 (星名 -> 地支 index)
    z_branch = ziwei_branch_index(bureau, lunar.day)
    main = main_star_placements(z_branch)
    aux: dict[str, int] = {}
    aux.update(_month_stars(eff_month))
    aux.update(_year_stem_stars(year_stem_idx))
    aux.update(_hour_stars(h))
    aux.update(_triad_stars(year_branch_idx, h, config.ziwei_fire_bell_mode))

    sihua = sihua_for_year_stem(year_stem, config.ziwei_sihua_profile)
    star_to_kind = {star: kind for kind, star in sihua.items()}

    by_branch = {p.branch_index: p for p in palaces}
    for star, b in main.items():
        by_branch[b].main_stars.append(star)
    for star, b in aux.items():
        by_branch[b].aux_stars.append(star)
    for star, kind in star_to_kind.items():
        # 四化は対象星が盤上に在る場合にその宮へ付す (対象星は全て主星か
        # 輔星 Core に含まれる。含まれない場合は作らず notes に残す)
        if star in main or star in aux:
            b = main.get(star, aux.get(star))
            by_branch[b].star_sihua[star] = kind
        else:
            notes.append(f"生年四化の対象星 {star} ({kind}) は配置対象に無いため盤へ付していない")

    notes.append(f"五行局: {Z.BUREAU_NAMES[bureau]} (命宮 {ming_palace.pillar_name} の納音 {ming_palace.nayin} による)")
    notes.append(f"天魁・天鉞は現代通行形 (ziwei_kuai_yue_profile='modern') で配置")
    notes.append(f"火星・鈴星の方式: {config.ziwei_fire_bell_mode}")
    notes.append(f"生年四化プロファイル: {config.ziwei_sihua_profile}")

    return ZiweiChart(
        birth_date=birth_date,
        birth_time=birth_time,
        lunar=lunar,
        effective_lunar_month=eff_month,
        year_stem=year_stem,
        year_branch=BRANCHES[year_branch_idx],
        hour_branch_index=h,
        ming_gong_branch=ming,
        shen_gong_branch=shen,
        bureau=bureau,
        ziwei_branch=z_branch,
        palaces=palaces,
        sihua=sihua,
        config=config,
        notes=notes,
    )


# ---------------------------------------------------------------------------
# 入力欠落: 部分結果と候補列挙 (当エンジンの不確実性保持機能)
# ---------------------------------------------------------------------------


@dataclass
class ZiweiPartial:
    """出生時刻不明時の部分結果。

    時刻不明でも決まる要素だけを返す。命宮・身宮・五行局・14主星の
    フィールドは存在しない (判定不能なものを返さないための設計)。
    この部分結果と候補列挙は伝統方式ではなく、当エンジンが不確実性を
    保持するための機能である。
    """

    birth_date: date
    lunar: LunarDate
    effective_lunar_month: int
    year_stem: str
    year_branch: str
    sihua: dict[str, str]                    # 生年四化 (化 -> 対象星)。年干だけで決まる
    determined_stars: dict[str, str]         # 星名 -> 地支 (時刻なしで決まる配置のみ)
    undetermined: list[str]                  # 判定不能の項目名
    config: MeijutsuConfig
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "birth_date": self.birth_date.isoformat(),
            "lunar": self.lunar.as_dict(),
            "effective_lunar_month": self.effective_lunar_month,
            "year_stem": self.year_stem,
            "year_branch": self.year_branch,
            "sihua": self.sihua,
            "determined_stars": self.determined_stars,
            "undetermined": self.undetermined,
            "notes": self.notes,
        }


def build_ziwei_partial(birth_date: date, config: MeijutsuConfig | None = None) -> ZiweiPartial:
    """出生時刻不明時の部分結果を返す (命盤は返さない)。

    返るのは農暦年月日・生年干支・生年四化の対象星・年干基準の星
    (禄存・擎羊・陀羅・天魁・天鉞)・年支基準の天馬・月基準の左輔右弼など、
    時刻なしで決まる要素だけである。火星・鈴星は方式が FIXED_START の
    場合のみ (起点=配置となるため) 含める。
    この API は伝統方式ではなく当エンジンの不確実性保持機能である。
    """
    config = config or MeijutsuConfig()
    notes: list[str] = [
        "農暦変換バックエンド: sxtwl",
        "出生時刻不明: 命盤は生成していない。時刻不明でも決まる要素だけの部分結果"
        " (当エンジンの不確実性保持機能であり、伝統方式ではない)。",
    ]
    lunar = to_lunar(birth_date.year, birth_date.month, birth_date.day)
    eff_month, leap_note = _effective_month(lunar, config)
    if leap_note:
        notes.append(leap_note)
    if config.ziwei_year_boundary == "lichun":
        notes.append("年界=lichun のため、生年干支の判定には正午を代表値として用いた (節入り当日の場合は境界が曖昧になる)")

    year_cycle = _effective_year_cycle(birth_date, None, lunar, config)
    year_stem_idx, year_branch_idx = year_cycle % 10, year_cycle % 12
    year_stem = STEMS[year_stem_idx]

    determined: dict[str, int] = {}
    determined.update(_month_stars(eff_month))
    determined.update(_year_stem_stars(year_stem_idx))
    determined.update(_triad_stars(year_branch_idx, None, config.ziwei_fire_bell_mode))

    undetermined = ["命宮", "身宮", "五行局", "14主星", "文昌", "文曲", "地空", "地劫"]
    if config.ziwei_fire_bell_mode != "FIXED_START":
        undetermined += ["火星", "鈴星"]

    return ZiweiPartial(
        birth_date=birth_date,
        lunar=lunar,
        effective_lunar_month=eff_month,
        year_stem=year_stem,
        year_branch=BRANCHES[year_branch_idx],
        sihua=sihua_for_year_stem(year_stem, config.ziwei_sihua_profile),
        determined_stars={star: BRANCHES[b] for star, b in determined.items()},
        undetermined=undetermined,
        config=config,
        notes=notes,
    )


def enumerate_ziwei_candidates(birth_date: date, config: MeijutsuConfig | None = None) -> list[ZiweiChart]:
    """出生時刻が不明/区間指定の場合に、12時辰それぞれの候補命盤を列挙する。

    単一の命盤に決め打ちせず候補を複数保持するための API であり、
    伝統方式ではなく当エンジンの不確実性保持機能である。
    各候補は時辰の中央時刻 (子=0時、丑=2時, ...) で計算する。
    """
    charts = []
    for branch_i in range(12):
        center_hour = (branch_i * 2) % 24
        charts.append(build_ziwei_chart(birth_date, time(center_hour, 0), config))
    return charts
