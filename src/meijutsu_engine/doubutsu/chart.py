"""動物占いの計算 (Phase 38)。

動物占いは四柱推命の十二運星を動物キャラクターへ置き換えた現代の
体系であり、本モジュールは計算規則 (事実としての手順) のみを
実装する。解釈文 (性格説明など) は収録しない (E.L.I.S. 調査 #15)。

確定済みとして実装する計算:
- 60 分類コード: 出生日の六十干支の通し番号 (甲子=1 〜 癸亥=60)。
  個性心理學研究所の公開換算表 (年・月の基準コード + 出生日) と
  同じ値になることが公開例で確認されている
- 基本動物: 日柱の十二運星 (日干 x 日支) に対応する。十二運の計算
  は四柱モジュール (constants.twelve_stage) を再利用する
- 4 グループ / 3 グループ (個性心理學側): 動物から決まる固定分類

推定規則 (高確度。公式の算出規則としては未確認であり、結果と
レポートにその旨を明示する):
- アニマルカラー: 日干に対応する
- 10 自然要素グループ: 60 分類コードの一の位に対応する

入力について:
- グレゴリオ暦の生年月日のみで決まる。出生時刻・性別は不要
  であり、要求しない
- 日付のみから計算し、出生時刻による前日・翌日への移動はしない
  (四柱推命の子初・子正などの日界設定は流用しない)
- 年界は西暦の年区切りであり、立春は使わない。そもそもこの計算
  では年柱を求めるのではなく、年月日から 60 日周期の番号を求める

未確定として型で返す部分 (推測で埋めない):
- 5 アニマル (算出規則が未確定)
- 相性の詳細計算・運勢 (年運・月運・日運) の計算式 (未確定)
- 60 分類の修飾語付きキャラクター名称は、編集著作物と認められた
  経緯があるため収録しない (対象外)

出典仕様: notes/elis_research_15_doubutsu.md (E.L.I.S. 調査 #15)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..chart import day_cycle_index
from ..constants import pillar_name, twelve_stage
from .constants import (
    COLOR_RULE_BASIS,
    NATURAL_ELEMENT_RULE_BASIS,
    STAGE_NAME_ALIASES,
    UNRESOLVED_ITEMS,
    animal_of_stage,
    color_of_stem,
    group3_of_animal,
    group4_of_animal,
    natural_element_of_code,
)

STATUS_DETERMINED = "確定"
STATUS_UNRESOLVED = "未確定"
STATUS_OUT_OF_SCOPE = "対象外"
STATUS_INFERRED = "推定（高確度）"


def twelve_stage_of(day_stem: str, day_branch: str) -> str:
    """日干 x 日支の十二運を、動物占い側の呼称で返す。

    四柱モジュールの twelve_stage を再利用する。本エンジンは
    同じ運を「臨官」と呼ぶため、動物占い側の「建禄」に正規化する。
    """
    stage = twelve_stage(day_stem, day_branch)
    return STAGE_NAME_ALIASES.get(stage, stage)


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
    """動物占いの未確定・対象外項目の一覧を返す。"""
    return tuple(
        UnresolvedEntry(item=e["item"], status=e["status"], reason=e["reason"])
        for e in UNRESOLVED_ITEMS
    )


@dataclass(frozen=True)
class DoubutsuChart:
    """動物占いの基本分類 (60 分類コード・動物・カラー・グループ)。

    生年月日のみで決まる。出生時刻・性別は使っていない。
    修飾語付きのキャラクター名称は保持しない (動物名のみ)。
    """

    birth_date: date
    code: int                        # 60 分類コード (1〜60)
    day_cycle_index: int             # 0〜59 (甲子=0)
    day_pillar: str                  # 出生日の六十干支 (例: 戊辰)
    day_stem: str                    # 日干
    day_branch: str                  # 日支
    twelve_stage: str                # 十二運星 (例: 冠帯)
    animal: str                      # 動物名 (例: 黒ひょう)
    color: str                       # アニマルカラー (推定規則)
    color_rule_basis: str            # カラー対応の根拠区分 (推定規則の明示)
    group4: str                      # 4 グループ (太陽/地球/満月/新月)
    group3: str                      # 3 グループ (MOON/EARTH/SUN)
    natural_element_group: str       # 10 自然要素グループ (推定規則・拡張)
    natural_element_rule_basis: str  # 自然要素対応の根拠区分


def build_doubutsu_chart(birth_date: date) -> DoubutsuChart:
    """グレゴリオ暦の生年月日から動物占いの基本分類を作る。

    出生時刻による日付の移動はしない。立春による年界変更も
    行わない (年柱ではなく 60 日周期の番号を求める計算である)。
    """
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")
    day_index = day_cycle_index(birth_date)
    pillar = pillar_name(day_index)
    stem, branch = pillar[0], pillar[1]
    stage = twelve_stage_of(stem, branch)
    animal = animal_of_stage(stage)
    code = day_index + 1
    return DoubutsuChart(
        birth_date=birth_date,
        code=code,
        day_cycle_index=day_index,
        day_pillar=pillar,
        day_stem=stem,
        day_branch=branch,
        twelve_stage=stage,
        animal=animal,
        color=color_of_stem(stem),
        color_rule_basis=COLOR_RULE_BASIS,
        group4=group4_of_animal(animal),
        group3=group3_of_animal(animal),
        natural_element_group=natural_element_of_code(code),
        natural_element_rule_basis=NATURAL_ELEMENT_RULE_BASIS,
    )


def animal_colors() -> dict[str, tuple[str, ...]]:
    """全 60 干支について、動物ごとに成立するカラーの一覧を返す。

    六十干支と十二運の組み合わせから導かれる。動物ごとに色数が
    異なる (4 色の動物と 6 色の動物がある) ことは、独立に組み
    合わせて作ったものではなく六十干支の成立組み合わせから生じる。
    """
    colors: dict[str, list[str]] = {}
    for idx in range(60):
        pillar = pillar_name(idx)
        animal = animal_of_stage(twelve_stage_of(pillar[0], pillar[1]))
        color = color_of_stem(pillar[0])
        colors.setdefault(animal, [])
        if color not in colors[animal]:
            colors[animal].append(color)
    return {animal: tuple(cs) for animal, cs in colors.items()}


__all__ = [
    "STATUS_DETERMINED",
    "STATUS_INFERRED",
    "STATUS_OUT_OF_SCOPE",
    "STATUS_UNRESOLVED",
    "DoubutsuChart",
    "UnresolvedEntry",
    "animal_colors",
    "build_doubutsu_chart",
    "twelve_stage_of",
    "unresolved_items",
]
