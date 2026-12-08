"""河洛命理 (河洛理数) の基本命盤と判断材料 (Phase 30)。

四柱は既存の四柱推命モジュール (shichu) を再利用し、干支計算は
重複実装しない。計算手順 (原典系プロファイル shiyingxuan_1632):

1. 四柱 8 字を数に変換する (天干は洛書の数、地支は河図の生数・成数の
   ペアを両方使う)。
2. 全数値を奇数と偶数に分け、奇数の合計を天数、偶数の合計を地数とする。
3. 天数は 25、地数は 30 を基準に還元し、一の位 (0 なら十の位) を取る。
4. 還元した数を洛書の対応で八卦に変換する (5 は五数寄宮)。
5. 陽男・陰女は天数側を上卦・地数側を下卦とし、陰男・陽女は逆にして
   先天卦を作る。性別不明の場合は両方を候補として返す。
6. 元堂は出生時辰と卦の爻の本数で決める (六爻の世爻とは別物)。
7. 後天卦は元堂爻の反転と上下卦の入れ替えで作る。

欠けた情報を推測で埋めない:
- 出生時刻が不明な場合、天数・地数は確定できず、先天卦・元堂・後天卦は
  判定不能とする。年月日の三柱分の部分集計と、時刻に依存しない項目
  (五命・元気・化工) だけを返す。
- 純乾・純坤の元堂は特別規則の詳細が未確定のため判定不能とする。
- 三至尊卦 (坎為水・水雷屯・水山蹇) で元堂が第 5 爻または上爻の場合、
  後天卦の変換対応が未確定のため判定不能とする (通常変換で代用しない)。
- 元気の辛に対応する部分は未確認として明示する。

出典仕様: notes/elis_research_11_karaku.md (E.L.I.S. 調査 #11)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time

from .. import solar_terms
from ..chart import Chart as BaziChart
from ..chart import build_chart
from ..config import MeijutsuConfig
from ..constants import BRANCHES, STEMS
from .constants import (
    BRANCH_HETU_NUMBERS,
    DI_SHU_BASE,
    FIVE_LIFE_BY_BRANCH,
    FIVE_LIFE_BY_STEM,
    GENKI_BY_CHAR,
    GENKI_UNCONFIRMED_CHARS,
    GOSU_KIGU,
    HEXAGRAM_NAMES,
    HEXAGRAM_NUMBER,
    KAKO_SEASONS,
    LINE_POSITION_NAMES,
    LINES_TO_TRIGRAM,
    LUOSHU_CENTER_NUMBER,
    LUOSHU_TRIGRAM,
    SANGEN_CYCLE,
    SANGEN_EPOCH_YEAR,
    SANZHIZUN_HEXAGRAMS,
    STEM_LUOSHU_NUMBER,
    TIAN_SHU_BASE,
    TRIGRAM_ELEMENT,
    TRIGRAM_LINES,
    YANG_HOUR_BRANCHES,
    element_relation,
)

STATUS_DETERMINED = "確定"
STATUS_INDETERMINATE = "判定不能"
STATUS_UNRESOLVED = "未確定"
STATUS_UNCONFIRMED = "未確認"
STATUS_CANDIDATES = "候補"
STATUS_NOT_RECORDED = "未収録"

GENDERS = ("male", "female")


# ---------------------------------------------------------------------------
# 数の変換と集計
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class StemNumberEntry:
    pillar: str  # 年柱 / 月柱 / 日柱 / 時柱
    stem: str
    number: int


@dataclass(frozen=True)
class BranchNumberEntry:
    pillar: str
    branch: str
    numbers: tuple[int, int]  # 河図の (生数, 成数)


@dataclass(frozen=True)
class NumberBreakdown:
    """四柱から得た数値の内訳と天数・地数。

    partial が True の場合 (時刻不明で三柱分のみ)、tian_shu / di_shu は
    部分集計であり、確定した天数・地数ではない。
    """

    stem_entries: tuple[StemNumberEntry, ...]
    branch_entries: tuple[BranchNumberEntry, ...]
    all_numbers: tuple[int, ...]
    tian_shu: int  # 奇数の合計
    di_shu: int  # 偶数の合計
    partial: bool


def compute_breakdown(bazi: BaziChart) -> NumberBreakdown:
    """四柱の干支を数に変換し、天数 (奇数合計) と地数 (偶数合計) を出す。"""
    pillars = [
        ("年柱", bazi.year_pillar),
        ("月柱", bazi.month_pillar),
        ("日柱", bazi.day_pillar),
    ]
    partial = bazi.hour_pillar is None
    if not partial:
        pillars.append(("時柱", bazi.hour_pillar))

    stem_entries = tuple(
        StemNumberEntry(label, p.stem, STEM_LUOSHU_NUMBER[p.stem])
        for label, p in pillars
    )
    branch_entries = tuple(
        BranchNumberEntry(label, p.branch, BRANCH_HETU_NUMBERS[p.branch])
        for label, p in pillars
    )
    all_numbers: list[int] = [e.number for e in stem_entries]
    for e in branch_entries:
        all_numbers.extend(e.numbers)
    tian = sum(n for n in all_numbers if n % 2 == 1)
    di = sum(n for n in all_numbers if n % 2 == 0)
    return NumberBreakdown(
        stem_entries=stem_entries,
        branch_entries=branch_entries,
        all_numbers=tuple(all_numbers),
        tian_shu=tian,
        di_shu=di,
        partial=partial,
    )


# ---------------------------------------------------------------------------
# 数の還元
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ReductionResult:
    original: int
    base: int  # 基準値 (天数 25 / 地数 30)
    remainder: int  # 基準以下にした残り
    digit: int  # 残りの一の位 (0 なら十の位)
    trace: tuple[int, ...]  # 減算の過程 (original から remainder まで)


def reduce_number(value: int, base: int) -> ReductionResult:
    """基準値 (またはその倍数) を引いて基準以下にし、一の位を取る。

    一の位が 0 なら十の位を使う。例 (天数・基準 25): 31 -> 6、
    35 -> 10 -> 1。例 (地数・基準 30): 34 -> 4、40 -> 10 -> 1、
    60 -> 30 -> 3。
    なお 21 などの境界例は原典の電子テキストに誤読の疑いがあるが、
    当実装はこの手続きどおりに計算する (疑いは README に注記)。
    """
    if value < 0:
        raise ValueError(f"value は 0 以上: {value}")
    if base <= 0:
        raise ValueError(f"base は正: {base}")
    trace = [value]
    r = value
    while r > base:
        r -= base
        trace.append(r)
    digit = r % 10 if r % 10 != 0 else r // 10
    return ReductionResult(
        original=value, base=base, remainder=r, digit=digit,
        trace=tuple(trace),
    )


# ---------------------------------------------------------------------------
# 三元と五数寄宮
# ---------------------------------------------------------------------------
def sangen_for_year(effective_year: int) -> str:
    """三元 (180 年周期) を返す。1624 年 (甲子) のブロックが下元。

    1624 = 下元、1684 = 上元、1744 = 中元、1804 = 下元、1864 = 上元、
    1924 = 中元、1984 = 下元 (60 年ごとに 下 -> 上 -> 中 と循環)。
    """
    block = (effective_year - SANGEN_EPOCH_YEAR) // 60
    return SANGEN_CYCLE[block % 3]


@dataclass(frozen=True)
class TrigramResolution:
    """還元した数から八卦への変換結果。"""

    digit: int
    trigram: str | None  # 候補が複数ある場合は None
    candidates: tuple[str, ...]
    via_kigu: bool  # 五数寄宮を経由したか
    status: str  # 確定 / 候補


def resolve_trigram(
    digit: int,
    sangen: str,
    stem_is_yang: bool,
    gender: str | None,
) -> TrigramResolution:
    """還元した数 (1〜9) を八卦に変換する。5 は五数寄宮で処理する。

    五数寄宮は三元と年干の陰陽・性別で決まる。性別不明の場合は
    男女両方の寄宮先を候補として返す。
    """
    if digit != LUOSHU_CENTER_NUMBER:
        trigram = LUOSHU_TRIGRAM[digit]
        return TrigramResolution(
            digit=digit, trigram=trigram, candidates=(trigram,),
            via_kigu=False, status=STATUS_DETERMINED,
        )
    if gender is not None:
        trigram = GOSU_KIGU[(sangen, stem_is_yang, gender)]
        return TrigramResolution(
            digit=digit, trigram=trigram, candidates=(trigram,),
            via_kigu=True, status=STATUS_DETERMINED,
        )
    candidates: list[str] = []
    for g in GENDERS:
        t = GOSU_KIGU[(sangen, stem_is_yang, g)]
        if t not in candidates:
            candidates.append(t)
    return TrigramResolution(
        digit=digit, trigram=None, candidates=tuple(candidates),
        via_kigu=True, status=STATUS_CANDIDATES,
    )


# ---------------------------------------------------------------------------
# 卦
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Hexagram:
    upper: str
    lower: str
    lines: tuple[int, int, int, int, int, int]  # 初爻 -> 上爻 (1=陽, 0=陰)
    number: int  # 周易の卦番号
    name: str

    @property
    def upper_element(self) -> str:
        return TRIGRAM_ELEMENT[self.upper]

    @property
    def lower_element(self) -> str:
        return TRIGRAM_ELEMENT[self.lower]


def make_hexagram(upper: str, lower: str) -> Hexagram:
    lines = TRIGRAM_LINES[lower] + TRIGRAM_LINES[upper]
    number = HEXAGRAM_NUMBER[(upper, lower)]
    return Hexagram(
        upper=upper, lower=lower, lines=lines,
        number=number, name=HEXAGRAM_NAMES[number],
    )


def hexagram_from_lines(lines: tuple[int, ...]) -> Hexagram:
    if len(lines) != 6 or any(v not in (0, 1) for v in lines):
        raise ValueError(f"lines は 0/1 の 6 爻: {lines}")
    lower = LINES_TO_TRIGRAM[tuple(lines[:3])]
    upper = LINES_TO_TRIGRAM[tuple(lines[3:])]
    return make_hexagram(upper, lower)


def line_name(position: int, is_yang: bool) -> str:
    """爻の名称 (例: 初九・九二・上六)。position は 1 (初爻) 〜 6 (上爻)。"""
    mark = "九" if is_yang else "六"
    pos = LINE_POSITION_NAMES[position - 1]
    if position == 1:
        return f"初{mark}"
    if position == 6:
        return f"上{mark}"
    return f"{mark}{pos}"


# ---------------------------------------------------------------------------
# 元堂
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GendoResult:
    """元堂の決定結果。"""

    status: str  # 確定 / 判定不能 (未確定)
    position: int | None  # 1 (初爻) 〜 6 (上爻)
    name: str | None  # 例: 上九
    hour_branch: str | None
    hour_is_yang: bool | None
    target_is_yang: bool | None  # 数える対象の爻の極性
    target_positions: tuple[int, ...]
    sequence: tuple[int, ...]  # 数え順 (爻の位置の列)
    note: str | None = None


def gendo_sequence(lines: tuple[int, ...], target_is_yang: bool) -> tuple[int, ...] | None:
    """元堂の数え順を作る。純卦 (対象爻が 0 本または 6 本) は None。

    対象爻の本数による数え方:
    - 1 本: その爻を 2 回数えた後、反対極性の爻を初爻側から数える
    - 2 本: 対象 2 爻を 2 巡 (各 2 回) 数えた後、反対極性へ
    - 3 本: 対象 3 爻を 2 巡数えて終わり (反対へ移らない)
    - 4 本: 対象 4 爻を数えた後、反対極性へ
    - 5 本: 対象 5 爻を数えた後、残り 1 爻へ
    - 6 本 (純乾・純坤): 特別規則の詳細が未確定のため None (判定不能)
    """
    target = tuple(i + 1 for i, v in enumerate(lines) if (v == 1) == target_is_yang)
    other = tuple(i + 1 for i, v in enumerate(lines) if (v == 1) != target_is_yang)
    n = len(target)
    if n == 0 or n == 6:
        return None
    if n == 1:
        return (target[0], target[0]) + other
    if n == 2:
        return target + target + other
    if n == 3:
        return target + target
    return target + other  # 4 本・5 本


def find_gendo(hexagram: Hexagram, hour_branch_index: int) -> GendoResult:
    """出生時辰から元堂を決める。

    陽時 (子〜巳) は陽爻を対象に子時から、陰時 (午〜亥) は陰爻を対象に
    午時から、初爻 -> 上爻の順に数える。
    検証例: 地水師 (陽爻 1 本) で陽時なら 子・丑 = 二爻、寅 = 初爻、
    卯 = 三爻、辰 = 四爻、巳 = 五爻。
    """
    if not (0 <= hour_branch_index <= 11):
        raise ValueError(f"hour_branch_index は 0 (子) 〜 11 (亥): {hour_branch_index}")
    hour_branch = BRANCHES[hour_branch_index]
    hour_is_yang = hour_branch_index in YANG_HOUR_BRANCHES
    target_is_yang = hour_is_yang
    offset = hour_branch_index if hour_is_yang else hour_branch_index - 6
    target_positions = tuple(
        i + 1 for i, v in enumerate(hexagram.lines) if (v == 1) == target_is_yang
    )
    sequence = gendo_sequence(hexagram.lines, target_is_yang)
    if sequence is None:
        return GendoResult(
            status=STATUS_UNRESOLVED, position=None, name=None,
            hour_branch=hour_branch, hour_is_yang=hour_is_yang,
            target_is_yang=target_is_yang,
            target_positions=target_positions, sequence=(),
            note=(
                "純乾・純坤 (対象爻が 6 本または 0 本) の元堂は、男女と"
                "冬至・夏至前後で変わる特別規則が必要だが詳細が未確定の"
                "ため判定不能とする (推測で数えない)"
            ),
        )
    position = sequence[offset]
    return GendoResult(
        status=STATUS_DETERMINED, position=position,
        name=line_name(position, hexagram.lines[position - 1] == 1),
        hour_branch=hour_branch, hour_is_yang=hour_is_yang,
        target_is_yang=target_is_yang,
        target_positions=target_positions, sequence=sequence,
    )


# ---------------------------------------------------------------------------
# 後天卦
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KoutenResult:
    """後天卦への変換結果。"""

    status: str  # 確定 / 判定不能 (要原本照合)
    hexagram: Hexagram | None
    gendo_position: int | None  # 後天卦における元堂の位置
    gendo_name: str | None
    note: str | None = None


def derive_kouten(senten: Hexagram, gendo: GendoResult) -> KoutenResult:
    """後天卦を作る: 元堂爻を反転し、上下卦を入れ替える。

    元堂の位置は 3 つ移動する (初爻〜三爻なら 3 つ上、四爻〜上爻なら
    3 つ下)。これは反転した爻が入れ替えに伴って移る位置そのものである。
    例外: 三至尊卦 (坎為水・水雷屯・水山蹇) で元堂が第 5 爻または上爻の
    場合、出生月の陰陽で変換が変わる規則があるが、どちらの月にどちらの
    変換か対応が未確定のため、後天卦を判定不能とする (通常変換で
    代用しない)。
    """
    if gendo.position is None:
        return KoutenResult(
            status=STATUS_UNRESOLVED, hexagram=None,
            gendo_position=None, gendo_name=None,
            note="先天卦の元堂が判定不能のため、後天卦も判定不能",
        )
    p = gendo.position
    if senten.number in SANZHIZUN_HEXAGRAMS and p in (5, 6):
        return KoutenResult(
            status=STATUS_UNRESOLVED, hexagram=None,
            gendo_position=None, gendo_name=None,
            note=(
                f"{senten.name} は三至尊卦であり、元堂が第 {p} 爻の場合の"
                "後天卦変換は出生月の陰陽で変わる規則があるが、対応が"
                "未確定のため判定不能とする (要原本照合。通常変換で"
                "代用しない)"
            ),
        )
    lines = list(senten.lines)
    lines[p - 1] = 1 - lines[p - 1]  # 元堂爻を反転
    swapped = tuple(lines[3:]) + tuple(lines[:3])  # 上下卦を入れ替え
    kouten = hexagram_from_lines(swapped)
    new_position = p + 3 if p <= 3 else p - 3
    return KoutenResult(
        status=STATUS_DETERMINED, hexagram=kouten,
        gendo_position=new_position,
        gendo_name=line_name(new_position, kouten.lines[new_position - 1] == 1),
    )


# ---------------------------------------------------------------------------
# 判断材料: 五命・元気・化工・五行関係
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FiveLifeResult:
    """五命 (出生年の干支による五行分類)。

    仕様の対応表は年干と年支の両方を含む。年干と年支で五行が異なる
    場合 (例: 甲子は干が木・支が水) はどちらか一方に決め打ちせず、
    両方を保持して element を None とする。
    """

    year_stem: str
    year_branch: str
    by_stem: str
    by_branch: str
    element: str | None
    status: str  # 確定 / 判定不能
    note: str | None = None


def five_life(year_stem: str, year_branch: str) -> FiveLifeResult:
    by_stem = FIVE_LIFE_BY_STEM[year_stem]
    by_branch = FIVE_LIFE_BY_BRANCH[year_branch]
    if by_stem == by_branch:
        return FiveLifeResult(
            year_stem=year_stem, year_branch=year_branch,
            by_stem=by_stem, by_branch=by_branch,
            element=by_stem, status=STATUS_DETERMINED,
        )
    return FiveLifeResult(
        year_stem=year_stem, year_branch=year_branch,
        by_stem=by_stem, by_branch=by_branch,
        element=None, status=STATUS_INDETERMINATE,
        note=(
            f"年干 {year_stem} の五行 ({by_stem}) と年支 {year_branch} の"
            f"五行 ({by_branch}) が異なるため、五命を一意に決めない "
            "(両方を保持する)"
        ),
    )


@dataclass(frozen=True)
class GenkiResult:
    """元気 1 件 (年干由来 = 天元気 / 年支由来 = 地元気)。"""

    kind: str  # "天元気" / "地元気"
    char: str
    trigram: str | None
    status: str  # 確定 / 未確認 / 未収録
    present_in: tuple[str, ...]  # その卦が現れる位置 (例: "先天卦の上卦")
    note: str | None = None


@dataclass(frozen=True)
class KakoResult:
    """化工 (出生時期の節気区分)。"""

    trigram: str | None
    season_term: str | None  # 区間の起点の節気名 (冬至 / 春分 / 夏至 / 秋分)
    status: str  # 確定 / 判定不能
    note: str | None = None


_KAKO_TERM_NAMES = {270.0: "冬至", 0.0: "春分", 90.0: "夏至", 180.0: "秋分"}
# 冬至・春分・夏至・秋分は中気であり、solar_terms.term_instant (12 節専用)
# の対象外。kyusei.calendar と同じく、sxtwl の節気表 (jqIndex) を直接引く。
_KAKO_JQ_INDEX = {270.0: 0, 0.0: 6, 90.0: 12, 180.0: 18}


def _zhongqi_instant(
    year: int, lon: float, approx_month: int, approx_day: int, backend: str
) -> datetime:
    """中気 (冬至・春分・夏至・秋分) の瞬間 (JST, naive) を返す。

    バックエンドは solar_terms と同じ解決規則 (auto/sxtwl/approx)。
    sxtwl の場合は節気表の jqIndex を直接引き、無ければ Meeus 近似で解く
    (kyusei.calendar.solstice_instant と同じ方式)。
    """
    if solar_terms.active_backend(backend) == "sxtwl":
        jq = _KAKO_JQ_INDEX[lon]
        sxtwl = solar_terms._load_sxtwl()
        # getJieQiByYear(y) は立春(y) 〜 立春(y+1) の節気列を返すため、
        # 暦年 year 内の中気は y-1 / y の両方を走査して拾う。
        for y in (year - 1, year):
            for info in sxtwl.getJieQiByYear(y):
                if int(info.jqIndex) != jq:
                    continue
                instant = solar_terms._sxtwl_jd_to_jst(float(info.jd))
                if instant.year == year:
                    return instant
        raise RuntimeError(f"sxtwl zhongqi not found: year={year} lon={lon}")
    return solar_terms._approx_term_instant(year, lon, approx_month, approx_day)


def kako_for_datetime(
    dt: datetime, time_known: bool, backend: str = "auto"
) -> KakoResult:
    """化工を判定する: 冬至後〜春分前 = 坎、春分後〜夏至前 = 震、
    夏至後〜秋分前 = 離、秋分後〜冬至前 = 兌。

    既存の節気計算 (solar_terms) を使う。時刻不明で出生日がちょうど
    境界の節気日に当たる場合は、どちらの区間か決められないため
    判定不能とする。季月 18 日の補足規則は境界詳細が未確定のため
    未実装 (残件として明示する)。
    """
    boundaries: list[tuple[datetime, str, str]] = []
    for year in (dt.year - 1, dt.year, dt.year + 1):
        for lon, m, d, trigram in KAKO_SEASONS:
            instant = _zhongqi_instant(year, lon, m, d, backend)
            boundaries.append((instant, _KAKO_TERM_NAMES[lon], trigram))
    boundaries.sort(key=lambda x: x[0])

    if not time_known:
        same_day = [b for b in boundaries if b[0].date() == dt.date()]
        if same_day:
            return KakoResult(
                trigram=None, season_term=same_day[0][1],
                status=STATUS_INDETERMINATE,
                note=(
                    "出生時刻が不明で、出生日が節気 ("
                    f"{same_day[0][1]}) の当日であるため、化工の区間を"
                    "確定しない"
                ),
            )
    current: tuple[datetime, str, str] | None = None
    for b in boundaries:
        if b[0] <= dt:
            current = b
        else:
            break
    if current is None:  # pragma: no cover - 境界は前年分を含むため到達しない
        return KakoResult(
            trigram=None, season_term=None, status=STATUS_INDETERMINATE,
            note="節気の境界を求められなかった",
        )
    return KakoResult(
        trigram=current[2], season_term=current[1],
        status=STATUS_DETERMINED,
        note="季月 18 日の補足規則は境界詳細が未確定のため未実装",
    )


@dataclass(frozen=True)
class ElementRelationRecord:
    """五命と卦の五行関係 1 件 (機械抽出のみ)。"""

    target: str  # 例: "先天卦の上卦 (乾)"
    five_life_element: str | None
    target_element: str
    relation: str | None  # 生 / 被生 / 剋 / 被剋 / 比和。五命未確定なら None
    status: str


# ---------------------------------------------------------------------------
# 入力と結果
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KarakuChartInput:
    """河洛命理の入力。

    hour が None の場合は出生時刻不明として扱う (時柱なし)。
    gender は "male" / "female" / None (不明)。性別は先天卦の上下の
    決定と五数寄宮に必要であり、不明の場合は候補を返す。
    """

    year: int
    month: int
    day: int
    hour: int | None = None
    minute: int = 0
    second: int = 0
    gender: str | None = None
    config: MeijutsuConfig = field(default_factory=MeijutsuConfig)


@dataclass(frozen=True)
class KarakuChart:
    # 入力のエコー
    year: int
    month: int
    day: int
    hour: int | None
    minute: int
    second: int
    gender: str | None
    time_known: bool
    profile: str
    # 四柱 (shichu モジュールの再利用)
    bazi_chart: BaziChart
    # 数
    breakdown: NumberBreakdown
    tian_reduction: ReductionResult | None  # 部分集計時は None
    di_reduction: ReductionResult | None
    sangen: str
    year_stem_is_yang: bool
    # 先天卦
    tian_resolution: TrigramResolution | None
    di_resolution: TrigramResolution | None
    senten: Hexagram | None  # 候補が複数ある場合は None
    senten_candidates: tuple[Hexagram, ...]
    senten_status: str  # 確定 / 候補 / 判定不能
    # 元堂・後天卦
    gendo: GendoResult | None
    kouten: KoutenResult | None
    # 判断材料
    five_life_result: FiveLifeResult
    genki: tuple[GenkiResult, ...]
    kako: KakoResult
    relations: tuple[ElementRelationRecord, ...]
    unresolved: tuple[str, ...]
    notes: tuple[str, ...] = ()


def _effective_year(dt: datetime, backend: str) -> int:
    """立春を年界とする実効年 (三元の判定に使う)。"""
    lichun = solar_terms.lichun_instant(dt.year, backend)
    return dt.year if dt >= lichun else dt.year - 1


def _genki_result(
    kind: str, char: str, senten: Hexagram | None, kouten: KoutenResult | None
) -> GenkiResult:
    if char in GENKI_UNCONFIRMED_CHARS:
        return GenkiResult(
            kind=kind, char=char, trigram=None, status=STATUS_UNCONFIRMED,
            present_in=(),
            note=(
                f"{char} に対応する元気は原典の電子テキストに曖昧さが"
                "あるため未確認とする (推測で対応付けない)"
            ),
        )
    trigram = GENKI_BY_CHAR.get(char)
    if trigram is None:
        return GenkiResult(
            kind=kind, char=char, trigram=None, status=STATUS_NOT_RECORDED,
            present_in=(),
            note=f"{char} の元気は今回の仕様の対応表に挙がっていない (未収録)",
        )
    present: list[str] = []
    if senten is not None:
        if senten.upper == trigram:
            present.append("先天卦の上卦")
        if senten.lower == trigram:
            present.append("先天卦の下卦")
    if kouten is not None and kouten.hexagram is not None:
        if kouten.hexagram.upper == trigram:
            present.append("後天卦の上卦")
        if kouten.hexagram.lower == trigram:
            present.append("後天卦の下卦")
    note = None
    if senten is None:
        note = "先天卦が確定しないため、卦の中の有無は照合していない"
    return GenkiResult(
        kind=kind, char=char, trigram=trigram, status=STATUS_DETERMINED,
        present_in=tuple(present), note=note,
    )


def compute_karaku_chart(inp: KarakuChartInput) -> KarakuChart:
    """河洛命理の基本命盤と判断材料を計算する。"""
    cfg = inp.config
    if inp.gender is not None and inp.gender not in GENDERS:
        raise ValueError(f"gender は 'male' / 'female' / None: {inp.gender}")
    profile = cfg.karaku_profile
    time_known = inp.hour is not None
    birth_date = date(inp.year, inp.month, inp.day)
    birth_time = (
        time(inp.hour, inp.minute, inp.second) if time_known else None
    )
    bazi = build_chart(birth_date, birth_time, cfg)
    if time_known:
        ref_dt = datetime(inp.year, inp.month, inp.day, inp.hour, inp.minute, inp.second)
    else:
        ref_dt = datetime(inp.year, inp.month, inp.day, 12, 0)

    breakdown = compute_breakdown(bazi)
    year_stem = bazi.year_pillar.stem
    year_branch = bazi.year_pillar.branch
    year_stem_is_yang = STEMS.index(year_stem) % 2 == 0
    sangen = sangen_for_year(_effective_year(ref_dt, cfg.solar_term_backend))

    notes: list[str] = [
        "『河洛理数』は伝・陳摶撰／邵雍述と表示されるが、宋代成立は"
        "文献学的に確定していない (現存する早い版本は 1632 年序刊)。"
        "伝統的帰属と文献学的な成立は分けて扱う",
    ]
    unresolved: list[str] = []

    # ---- 判断材料 (時刻に依存しない項目は常に出す) ----
    fl = five_life(year_stem, year_branch)
    kako = kako_for_datetime(ref_dt, time_known, cfg.solar_term_backend)

    if breakdown.partial:
        # 時刻不明: 天数・地数は確定できず、先天卦・元堂・後天卦は判定不能。
        # 三柱分の部分集計だけを返す。
        unresolved.append(
            "出生時刻が不明なため天数・地数を確定できず、先天卦・元堂・"
            "後天卦は判定不能 (三柱分の部分集計のみ返す)"
        )
        genki = (
            _genki_result("天元気", year_stem, None, None),
            _genki_result("地元気", year_branch, None, None),
        )
        return KarakuChart(
            year=inp.year, month=inp.month, day=inp.day, hour=inp.hour,
            minute=inp.minute, second=inp.second, gender=inp.gender,
            time_known=False, profile=profile, bazi_chart=bazi,
            breakdown=breakdown, tian_reduction=None, di_reduction=None,
            sangen=sangen, year_stem_is_yang=year_stem_is_yang,
            tian_resolution=None, di_resolution=None,
            senten=None, senten_candidates=(), senten_status=STATUS_INDETERMINATE,
            gendo=None, kouten=None,
            five_life_result=fl, genki=genki, kako=kako,
            relations=(), unresolved=tuple(unresolved), notes=tuple(notes),
        )

    # ---- 天数・地数の還元 ----
    tian_reduction = reduce_number(breakdown.tian_shu, TIAN_SHU_BASE)
    di_reduction = reduce_number(breakdown.di_shu, DI_SHU_BASE)
    tian_res = resolve_trigram(
        tian_reduction.digit, sangen, year_stem_is_yang, inp.gender
    )
    di_res = resolve_trigram(
        di_reduction.digit, sangen, year_stem_is_yang, inp.gender
    )

    # ---- 先天卦 ----
    # 陽男・陰女は天数側を上卦・地数側を下卦とし、陰男・陽女は逆にする。
    if inp.gender is None:
        orientation_options: tuple[bool, ...] = (True, False)
    else:
        positive = (year_stem_is_yang and inp.gender == "male") or (
            not year_stem_is_yang and inp.gender == "female"
        )
        orientation_options = (positive,)
    candidates: list[Hexagram] = []
    for t_tri in tian_res.candidates:
        for d_tri in di_res.candidates:
            for positive in orientation_options:
                upper, lower = (t_tri, d_tri) if positive else (d_tri, t_tri)
                hexa = make_hexagram(upper, lower)
                if hexa not in candidates:
                    candidates.append(hexa)
    if len(candidates) == 1:
        senten: Hexagram | None = candidates[0]
        senten_candidates: tuple[Hexagram, ...] = ()
        senten_status = STATUS_DETERMINED
    else:
        senten = None
        senten_candidates = tuple(candidates)
        senten_status = STATUS_CANDIDATES
        unresolved.append(
            "性別が不明なため先天卦を一意に決められず、候補を併記する"
        )

    # ---- 元堂・後天卦 ----
    gendo: GendoResult | None = None
    kouten: KoutenResult | None = None
    if senten is not None:
        hour_branch_index = BRANCHES.index(bazi.hour_pillar.branch)
        gendo = find_gendo(senten, hour_branch_index)
        if gendo.status != STATUS_DETERMINED:
            unresolved.append(f"元堂: {gendo.note}")
        kouten = derive_kouten(senten, gendo)
        if kouten.status != STATUS_DETERMINED:
            unresolved.append(f"後天卦: {kouten.note}")
    else:
        unresolved.append("先天卦が候補のため、元堂・後天卦は判定しない")

    # ---- 元気 ----
    genki = (
        _genki_result("天元気", year_stem, senten, kouten),
        _genki_result("地元気", year_branch, senten, kouten),
    )
    for g in genki:
        if g.status == STATUS_UNCONFIRMED:
            unresolved.append(f"元気 ({g.kind}・{g.char}): {g.note}")

    # ---- 五命と卦の五行関係 ----
    relations: list[ElementRelationRecord] = []
    targets: list[tuple[str, str]] = []
    if senten is not None:
        targets.append((f"先天卦の上卦 ({senten.upper})", senten.upper_element))
        targets.append((f"先天卦の下卦 ({senten.lower})", senten.lower_element))
    if kouten is not None and kouten.hexagram is not None:
        targets.append((f"後天卦の上卦 ({kouten.hexagram.upper})", kouten.hexagram.upper_element))
        targets.append((f"後天卦の下卦 ({kouten.hexagram.lower})", kouten.hexagram.lower_element))
    for label, elem in targets:
        if fl.element is None:
            relations.append(ElementRelationRecord(
                target=label, five_life_element=None, target_element=elem,
                relation=None, status=STATUS_INDETERMINATE,
            ))
        else:
            relations.append(ElementRelationRecord(
                target=label, five_life_element=fl.element,
                target_element=elem,
                relation=element_relation(fl.element, elem),
                status=STATUS_DETERMINED,
            ))

    return KarakuChart(
        year=inp.year, month=inp.month, day=inp.day, hour=inp.hour,
        minute=inp.minute, second=inp.second, gender=inp.gender,
        time_known=True, profile=profile, bazi_chart=bazi,
        breakdown=breakdown, tian_reduction=tian_reduction,
        di_reduction=di_reduction, sangen=sangen,
        year_stem_is_yang=year_stem_is_yang,
        tian_resolution=tian_res, di_resolution=di_res,
        senten=senten, senten_candidates=senten_candidates,
        senten_status=senten_status,
        gendo=gendo, kouten=kouten,
        five_life_result=fl, genki=genki, kako=kako,
        relations=tuple(relations), unresolved=tuple(unresolved),
        notes=tuple(notes),
    )


def enumerate_karaku_candidates(
    birth_date: date,
    gender: str | None = None,
    config: MeijutsuConfig | None = None,
) -> list[tuple[str, KarakuChart]]:
    """時辰 12 通りの候補を列挙する「候補分析」。

    出生時刻が不明な場合の候補分析であり、標準方式 (時刻が確定した
    命盤) とは分離する。各候補は時辰の中央時刻で計算する。
    戻り値は (時支, その時辰を仮定した命盤) のリスト。
    """
    cfg = config or MeijutsuConfig()
    out: list[tuple[str, KarakuChart]] = []
    for branch_i in range(12):
        center_hour = (branch_i * 2) % 24  # 子の中央=0時、丑の中央=2時, ...
        chart = compute_karaku_chart(KarakuChartInput(
            year=birth_date.year, month=birth_date.month, day=birth_date.day,
            hour=center_hour, minute=0, gender=gender, config=cfg,
        ))
        out.append((BRANCHES[branch_i], chart))
    return out


__all__ = [
    "BranchNumberEntry",
    "ElementRelationRecord",
    "FiveLifeResult",
    "GendoResult",
    "GenkiResult",
    "Hexagram",
    "KakoResult",
    "KarakuChart",
    "KarakuChartInput",
    "KoutenResult",
    "NumberBreakdown",
    "ReductionResult",
    "StemNumberEntry",
    "TrigramResolution",
    "compute_breakdown",
    "compute_karaku_chart",
    "derive_kouten",
    "enumerate_karaku_candidates",
    "find_gendo",
    "five_life",
    "gendo_sequence",
    "hexagram_from_lines",
    "kako_for_datetime",
    "line_name",
    "make_hexagram",
    "reduce_number",
    "resolve_trigram",
    "sangen_for_year",
]
