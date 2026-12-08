"""名前の数 (Expression / Soul Urge / Personality) と文字変換。

出典仕様: notes/elis_research_08_numerology.md (E.L.I.S. 調査 #08 §2・§3)。

設計原則:
- 文字ごとの値・母音/子音の振り分け・パーツ (名・姓) ごとの合計を
  すべて保持する。名前を単なる数値に変換して捨てない (調査 #08 §10)。
- 日本語の名前は漢字・かなから自動でローマ字化しない (統一規則が
  無いため)。入力はローマ字表記文字列とし、元の名前・読み・採用した
  表記方式を記録する。表記が違えば結果が変わる (SATO=1 / SATOU=4 /
  SATOH=9) ことを隠さない (調査 #08 §2-6)。
- 出生名を正 (canonical) とし、現在名・改名・芸名・通称は役割を
  付けて別々に計算する。出生名の数と混ぜない (調査 #08 §5-3)。
- 名前が無い、または値のある文字が無い場合は、名前由来の数を
  判定不能 (None + 理由) とする。0 や 1 を代入しない (調査 #08 §5-1)。
- 母音が一つも無い名前では Soul Urge は 0 ではなく判定不能になる
  (調査 #08 §1-4)。
"""
from __future__ import annotations

from dataclasses import dataclass

from ..config import (
    NUMEROLOGY_NAME_ROLES,
    NUMEROLOGY_ROMANIZATION_SYSTEMS,
    MeijutsuConfig,
)
from .constants import KARMIC_DEBT_NUMBERS, NAME_CHART_TABLES, STATUS_CONFIRMED, STATUS_UNDETERMINED, VOWELS
from .core import ReducedNumber, reduce_number

# Y の判定保留を主結果でどう扱うか: Decoz 方式でも機械判定できない
# 位置については、本実装では主結果では子音として扱い、母音として
# 扱った代替結果を候補として併記する (全組み合わせの列挙はしない)。
_AMBIGUOUS_Y_DEFAULT_VOWEL = False


@dataclass(frozen=True)
class NameInput:
    """名前の入力。計算対象は romanized (ローマ字表記) のみ。

    - role: "birth" (出生名・正) / "current" / "renamed" / "stage" /
      "nickname"。出生名以外の名前で計算した数は出生名の数と区別する。
    - original: 元の名前 (漢字表記など)。記録用で計算には使わない。
    - reading: 読み (かな)。記録用で計算には使わない。
    - romanization_system: 採用したローマ字表記方式
      ("hepburn" / "kunrei" / "passport" / "user_supplied")。記録用。
    """

    role: str
    romanized: str
    original: str | None = None
    reading: str | None = None
    romanization_system: str | None = None

    def __post_init__(self) -> None:
        if self.role not in NUMEROLOGY_NAME_ROLES:
            raise ValueError(f"unknown name role: {self.role}")
        if self.romanization_system is not None and (
            self.romanization_system not in NUMEROLOGY_ROMANIZATION_SYSTEMS
        ):
            raise ValueError(
                f"unknown romanization_system: {self.romanization_system}"
            )


@dataclass(frozen=True)
class LetterEntry:
    """名前の 1 文字分の変換記録。"""

    letter: str                # 大文字化した文字
    value: int | None          # 変換表の値。表に無い文字は None
    is_vowel: bool | None      # 母音か。Y の判定保留は None
    part_index: int            # パーツ (空白区切り) の番号
    position: int              # パーツ内の位置


@dataclass(frozen=True)
class NamePartResult:
    """パーツ (名・姓など空白区切りの 1 語) ごとの集計。"""

    text: str
    total: int                 # 全文字の値の合計
    vowel_total: int           # 母音の値の合計 (保留の Y は主結果の扱い)
    consonant_total: int       # 子音の値の合計 (同上)
    reduced: ReducedNumber     # パーツ合計の還元


@dataclass(frozen=True)
class NameNumbers:
    """1 つの名前に対する名前の数の計算結果。"""

    name: NameInput
    chart_name: str                          # 使用した変換表
    letters: tuple[LetterEntry, ...]
    parts: tuple[NamePartResult, ...]
    expression: ReducedNumber | None         # 全文字 (ディスティニー)
    soul_urge: ReducedNumber | None          # 母音のみ
    personality: ReducedNumber | None        # 子音のみ
    # Y の判定保留がある場合の代替結果 (保留位置をすべて母音として
    # 扱った計算)。保留が無ければ空。
    soul_urge_candidates: tuple[ReducedNumber, ...]
    personality_candidates: tuple[ReducedNumber, ...]
    ambiguous_y: tuple[tuple[int, int], ...]  # (part_index, position)
    status: str                              # confirmed / undetermined
    undetermined_reasons: tuple[str, ...]
    notes: tuple[str, ...]


def classify_y(word: str, index: int, policy: str) -> bool | None:
    """単語内の Y (位置 index) が母音かどうかを判定する。

    戻り値は True=母音 / False=子音 / None=判定保留 (phonetic のみ)。
    phonetic の決定的規則 (Decoz 方式の代表例を固定したもの):
    1. 直後が母音 (A・E・I・O・U) なら子音 (YOLANDA の Y)。
    2. 前後を母音に挟まれている場合は子音 (MAYA の Y は母音間の
       わたり音)。
    3. 直前が母音で語末の場合は、直前の母音と二重母音を成すものとして
       母音 (SYDNEY の末尾の Y)。
    4. 後方に母音が無ければ母音 (LYNN の Y)。
    5. 後方の最初の母音まで子音が 1 つだけなら、その母音が同じ音節の
       核とみなして子音 (KYLE の Y)。
    6. 後方の最初の母音まで子音が 2 つ以上ある場合は、音節境界を
       機械判定できないため保留とする (SYDNEY の最初の Y)。
    発音そのものは入力に無いため、これ以上の精密化はしない。
    """
    if policy == "strict":
        return False
    if policy == "always_vowel":
        return True
    if policy != "phonetic":
        raise ValueError(f"unknown y vowel policy: {policy}")
    letters = word.upper()
    if letters[index] != "Y":
        raise ValueError(f"位置 {index} は Y ではありません: {word}")
    prev = letters[index - 1] if index > 0 else None
    nxt = letters[index + 1] if index + 1 < len(letters) else None
    if nxt in VOWELS:
        return False
    if prev in VOWELS:
        if nxt is None:
            return True
        return False
    rest = letters[index + 1:]
    for i, ch in enumerate(rest):
        if ch in VOWELS:
            if i == 0:
                return False
            if i == 1:
                return False
            return None
    return True


def _reduce_for_name(
    raw: int,
    cfg: MeijutsuConfig,
    *,
    component: bool,
) -> ReducedNumber:
    """名前計算用の還元。マスター保持の段階とカルミック検出範囲を
    設定から決める。名前については "components" と "all_stages" は
    同じ扱いになる (合成の途中段階に当たるパーツ還元を components で
    既に保持するため)。"""
    scope = cfg.numerology_master_retention_scope
    retain = True if not component else scope in ("components", "all_stages")
    karmic_scope = cfg.numerology_karmic_debt_scope
    if karmic_scope == "all":
        detect_trace = True
        numbers: tuple[int, ...] = KARMIC_DEBT_NUMBERS
    elif component:
        numbers = ()
        detect_trace = False
    else:
        numbers = KARMIC_DEBT_NUMBERS
        detect_trace = False
    return reduce_number(
        raw,
        master_numbers=cfg.numerology_master_numbers if retain else (),
        retain_master=retain,
        karmic_numbers=numbers,
        detect_karmic_in_trace=detect_trace,
    )


def compute_name_numbers(
    name: NameInput,
    config: MeijutsuConfig | None = None,
) -> NameNumbers:
    """1 つの名前について Expression / Soul Urge / Personality を計算する。"""
    cfg = config or MeijutsuConfig()
    table = NAME_CHART_TABLES[cfg.numerology_name_chart]
    policy = cfg.numerology_y_vowel_policy

    words = name.romanized.upper().split()
    letters: list[LetterEntry] = []
    ambiguous: list[tuple[int, int]] = []
    notes: list[str] = []
    excluded: list[str] = []
    for part_index, word in enumerate(words):
        for position, ch in enumerate(word):
            value = table.get(ch)
            if value is None:
                excluded.append(ch)
            if ch in VOWELS:
                is_vowel: bool | None = True
            elif ch == "Y":
                is_vowel = classify_y(word, position, policy)
                if is_vowel is None:
                    ambiguous.append((part_index, position))
            elif ch.isalpha():
                is_vowel = False
            else:
                is_vowel = False
            letters.append(
                LetterEntry(
                    letter=ch,
                    value=value,
                    is_vowel=is_vowel,
                    part_index=part_index,
                    position=position,
                )
            )
    if excluded:
        notes.append(
            "変換表に無い文字は値を持たないものとして除外しました: "
            + "・".join(sorted(set(excluded)))
        )
    if ambiguous:
        notes.append(
            "Y の母音判定が保留の位置があります (主結果では子音として扱い、"
            "母音として扱った代替結果を候補として併記します)"
        )

    def _totals(y_as_vowel: bool) -> tuple[int, int, int, list[int]]:
        """(全体, 母音, 子音, パーツ別全体) の合計を返す。
        y_as_vowel は判定保留の Y の扱いを決める。"""
        vowel_total = 0
        consonant_total = 0
        part_totals: list[int] = []
        for entry in letters:
            if entry.value is None:
                continue
            while len(part_totals) <= entry.part_index:
                part_totals.append(0)
            part_totals[entry.part_index] += entry.value
            vowel = entry.is_vowel
            if vowel is None:
                vowel = y_as_vowel
            if vowel:
                vowel_total += entry.value
            else:
                consonant_total += entry.value
        return vowel_total + consonant_total, vowel_total, consonant_total, part_totals

    def _expression(y_as_vowel: bool) -> ReducedNumber | None:
        total, _, _, part_totals = _totals(y_as_vowel)
        if total == 0:
            return None
        if cfg.numerology_name_reduction_method == "per_part":
            summed = sum(
                _reduce_for_name(part_total, cfg, component=True).value
                for part_total in part_totals
                if part_total > 0
            )
            return _reduce_for_name(summed, cfg, component=False)
        return _reduce_for_name(total, cfg, component=False)

    def _subset(y_as_vowel: bool, *, vowel: bool) -> ReducedNumber | None:
        _, vowel_total, consonant_total, _ = _totals(y_as_vowel)
        raw = vowel_total if vowel else consonant_total
        if raw == 0:
            return None
        return _reduce_for_name(raw, cfg, component=False)

    expression = _expression(_AMBIGUOUS_Y_DEFAULT_VOWEL)
    soul_urge = _subset(_AMBIGUOUS_Y_DEFAULT_VOWEL, vowel=True)
    personality = _subset(_AMBIGUOUS_Y_DEFAULT_VOWEL, vowel=False)

    soul_candidates: tuple[ReducedNumber, ...] = ()
    personality_candidates: tuple[ReducedNumber, ...] = ()
    if ambiguous:
        alt_soul = _subset(True, vowel=True)
        alt_personality = _subset(True, vowel=False)
        if alt_soul is not None:
            soul_candidates = (alt_soul,)
        if alt_personality is not None:
            personality_candidates = (alt_personality,)

    parts: list[NamePartResult] = []
    _, vowel_total_all, consonant_total_all, part_totals = _totals(
        _AMBIGUOUS_Y_DEFAULT_VOWEL
    )
    # パーツ別の母音・子音の内訳も保持する
    for part_index, word in enumerate(words):
        part_entries = [e for e in letters if e.part_index == part_index]
        p_total = 0
        p_vowel = 0
        p_consonant = 0
        for entry in part_entries:
            if entry.value is None:
                continue
            p_total += entry.value
            vowel = entry.is_vowel
            if vowel is None:
                vowel = _AMBIGUOUS_Y_DEFAULT_VOWEL
            if vowel:
                p_vowel += entry.value
            else:
                p_consonant += entry.value
        parts.append(
            NamePartResult(
                text=word,
                total=p_total,
                vowel_total=p_vowel,
                consonant_total=p_consonant,
                reduced=_reduce_for_name(p_total, cfg, component=True),
            )
        )

    reasons: list[str] = []
    if expression is None:
        reasons.append(
            "expression: 値のある文字が無いため判定不能 (0 や 1 は代入しない)"
        )
    if soul_urge is None:
        reasons.append(
            "soul_urge: 母音が無いため判定不能 (0 にはしない)"
        )
    if personality is None:
        reasons.append(
            "personality: 子音が無いため判定不能 (0 にはしない)"
        )
    status = STATUS_UNDETERMINED if expression is None else STATUS_CONFIRMED
    if name.romanization_system is not None or name.original is not None:
        notes.append(
            "ローマ字表記は採用した表記方式に依存します。表記が変われば"
            "結果も変わります (例: SATO=1 / SATOU=4 / SATOH=9)"
        )
    return NameNumbers(
        name=name,
        chart_name=cfg.numerology_name_chart,
        letters=tuple(letters),
        parts=tuple(parts),
        expression=expression,
        soul_urge=soul_urge,
        personality=personality,
        soul_urge_candidates=soul_candidates,
        personality_candidates=personality_candidates,
        ambiguous_y=tuple(ambiguous),
        status=status,
        undetermined_reasons=tuple(reasons),
        notes=tuple(notes),
    )
