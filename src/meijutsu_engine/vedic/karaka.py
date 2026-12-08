"""ジャイミニのチャラカラカ (Phase 18)。

E.L.I.S. 調査 #05 §6-13 に基づく。チャラカラカは固定カラカ
(ナイサルギカカラカ) とは別データであり、出生図ごとに惑星の
サイン内度数の順位で役割を割り当てる (パラシャラの固定カラカと
同じアルゴリズムではないため、独立モジュールとして分ける)。

- 7 カラカ制: 太陽〜土星の 7 惑星をサイン内度数の降順に並べ、
  Atmakaraka から Darakaraka までを割り当てる。
- 8 カラカ制: ラーフを加え、Pitrikaraka を独立させる。ラーフの
  度数は逆方向に計算する (有効度数 = 30 度 − サイン内度数)。
  ケートゥは含めない。

同値の扱い: 分・秒 (秒角) まで比較し、完全に同値の場合は順位が
確定しないためタイとして記録する。タイになった順位のカラカは
割り当てず、無理に惑星 ID 順などで順位を決めない (同 §6-13)。
タイの前後の順位は、タイの人数分だけ繰り下げて割り当てる
(標準的な同順位の扱い)。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from .chart import VedicChart
from .constants import CLASSICAL_GRAHAS
from .varga import SIGN_ARCSEC

KARAKA_NAMES_7 = (
    "atmakaraka",
    "amatyakaraka",
    "bhratrikaraka",
    "matrikaraka",
    "putrakaraka",
    "gnatakaraka",
    "darakaraka",
)
KARAKA_NAMES_8 = (
    "atmakaraka",
    "amatyakaraka",
    "bhratrikaraka",
    "matrikaraka",
    "pitrikaraka",
    "putrakaraka",
    "gnatakaraka",
    "darakaraka",
)

KARAKA_NAMES_JA = {
    "atmakaraka": "アートマカラカ",
    "amatyakaraka": "アマティヤカラカ",
    "bhratrikaraka": "ブラートリカラカ",
    "matrikaraka": "マートリカラカ",
    "pitrikaraka": "ピトリカラカ",
    "putrakaraka": "プトラカラカ",
    "gnatakaraka": "グナーティカラカ",
    "darakaraka": "ダーラカラカ",
}


@dataclass(frozen=True)
class KarakaGroup:
    """同じ有効度数を持つ惑星のグループ (2 つ以上ならタイ)。"""

    effective_degree: float      # 順位付けに使った度数 (ラーフは 30 − サイン内度数)
    planets: tuple[str, ...]

    @property
    def is_tie(self) -> bool:
        return len(self.planets) > 1

    def as_dict(self) -> dict:
        return {
            "effective_degree": self.effective_degree,
            "planets": list(self.planets),
            "is_tie": self.is_tie,
        }


@dataclass
class CharaKarakaResult:
    scheme: int                              # 7 / 8
    assignments: dict[str, str]              # カラカ名 -> 惑星 (確定分のみ)
    groups: tuple[KarakaGroup, ...]          # 有効度数の降順グループ
    ties: tuple[tuple[str, ...], ...]        # タイになった惑星群
    notes: tuple[str, ...] = ()
    metadata: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "scheme": self.scheme,
            "assignments": dict(self.assignments),
            "groups": [g.as_dict() for g in self.groups],
            "ties": [list(t) for t in self.ties],
            "notes": list(self.notes),
            "metadata": dict(self.metadata),
        }


def _effective_arcsec(planet: str, degree_in_sign: float) -> int:
    """順位付けに使う有効度数を秒角 (整数) で返す。ラーフは逆算する。"""
    arcsec = int(round(degree_in_sign * 3600.0))
    if not 0 <= arcsec <= SIGN_ARCSEC:
        raise ValueError(
            f"degree_in_sign は 0..30 の範囲で指定してください: {planet}={degree_in_sign}"
        )
    if planet == "rahu":
        return SIGN_ARCSEC - arcsec
    return arcsec


def chara_karakas_from_degrees(
    degrees: Mapping[str, float], scheme: int = 7
) -> CharaKarakaResult:
    """サイン内度数の対応表からチャラカラカを決める純粋関数。

    degrees は惑星名 -> サイン内度数 (0..30)。ラーフは生のサイン内
    度数を渡し、8 カラカ制の場合のみ内部で 30 度から引いた有効度数
    に変換する。7 カラカ制ではラーフは対象外 (渡されても使わない)。
    """
    if scheme not in (7, 8):
        raise ValueError(f"scheme は 7 または 8 で指定してください: {scheme}")
    names = KARAKA_NAMES_7 if scheme == 7 else KARAKA_NAMES_8
    planets = list(CLASSICAL_GRAHAS)
    if scheme == 8:
        if "rahu" not in degrees:
            raise ValueError("8 カラカ制にはラーフのサイン内度数が必要です")
        planets.append("rahu")
    missing = [p for p in planets if p not in degrees]
    if missing:
        raise ValueError(f"サイン内度数が不足しています: {missing}")

    effective = {p: _effective_arcsec(p, degrees[p]) for p in planets}
    ordered = sorted(planets, key=lambda p: -effective[p])
    groups: list[KarakaGroup] = []
    for planet in ordered:
        deg = effective[planet] / 3600.0
        if groups and groups[-1].effective_degree == deg:
            prev = groups[-1]
            groups[-1] = KarakaGroup(
                effective_degree=deg, planets=prev.planets + (planet,)
            )
        else:
            groups.append(KarakaGroup(effective_degree=deg, planets=(planet,)))

    assignments: dict[str, str] = {}
    ties: list[tuple[str, ...]] = []
    rank = 0
    for group in groups:
        if group.is_tie:
            ties.append(group.planets)
        else:
            assignments[names[rank]] = group.planets[0]
        rank += len(group.planets)

    notes = [
        "チャラカラカはジャイミニ体系の可変カラカであり、パラシャラの"
        "固定カラカ (ナイサルギカカラカ) とは別データとして保持する",
    ]
    if scheme == 8:
        notes.append("ラーフの有効度数は 30 度 − サイン内度数で評価した (逆算)")
    if ties:
        notes.append(
            "完全に同値の惑星があるため、該当順位のカラカは割り当てず"
            "タイとして記録した (順位を推測で決めない)"
        )
    return CharaKarakaResult(
        scheme=scheme,
        assignments=assignments,
        groups=tuple(groups),
        ties=tuple(ties),
        notes=tuple(notes),
        metadata={"karaka_names": list(names)},
    )


def chara_karakas(chart: VedicChart, scheme: int = 7) -> CharaKarakaResult:
    """出生チャートからチャラカラカを決める。"""
    degrees = {
        body: pos.degree_in_sign for body, pos in chart.grahas.items()
    }
    return chara_karakas_from_degrees(degrees, scheme=scheme)
