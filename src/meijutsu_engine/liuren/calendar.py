"""大六壬の月将暦: 中気の瞬間から月将を決める。

月将は節ではなく中気で交代する (四柱推命の月柱が節で交代するのとは
異なるため、月柱計算をそのまま流用してはいけない。E.L.I.S. 調査 #12)。
中気の瞬間は奇門遁甲モジュールの 24 節気暦 (qimen.calendar) を再利用し、
solar_terms と同じバックエンド解決 (sxtwl があれば sxtwl、無ければ
Meeus 近似) で求める。定気を初期値とし、使用したバックエンドは結果に
必ず明示する。平気方式は未実装 (残件)。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .. import solar_terms
from ..constants import BRANCHES
from ..qimen import calendar as qimen_calendar
from .constants import YUEJIANG_NAMES, ZHONGQI_TO_YUEJIANG


@dataclass(frozen=True)
class YuejiangInfo:
    """月将の決定結果 (月将名・地支・根拠となった中気)。"""

    name: str                    # 月将名 (例 "登明")
    branch: str                  # 月将の地支 (例 "亥")
    branch_index: int            # 地支インデックス (子=0)
    zhongqi: str                 # 直近に過ぎた中気の名前 (例 "雨水")
    zhongqi_instant: datetime    # その中気の瞬間 (JST naive)
    solar_term_backend: str      # 実際に使った節気バックエンド

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "branch": self.branch,
            "branch_index": self.branch_index,
            "zhongqi": self.zhongqi,
            "zhongqi_instant": self.zhongqi_instant.isoformat(),
            "solar_term_backend": self.solar_term_backend,
        }


def current_zhongqi(
    dt: datetime, backend: str = "auto"
) -> tuple[datetime, str]:
    """dt 以前で最も新しい中気の (瞬間, 中気名) を返す。

    24 節気のうち中気 (雨水・春分・穀雨・小満・夏至・大暑・処暑・
    秋分・霜降・小雪・冬至・大寒) だけを対象にする。dt が中気の瞬間と
    一致する場合はその中気側に入る (instant <= dt を採用)。
    """
    result = None
    for instant, name in qimen_calendar.term_instants_around(dt, backend):
        if name not in ZHONGQI_TO_YUEJIANG:
            continue
        if instant <= dt:
            result = (instant, name)
        else:
            break
    if result is None:  # 理論上到達しない
        raise RuntimeError("no zhongqi term found before datetime")
    return result


def yuejiang_for_datetime(
    dt: datetime, backend: str = "auto"
) -> YuejiangInfo:
    """日時 (JST naive・絶対時刻) から月将を決める。

    月将は直近に過ぎた中気で決まる。真太陽時補正前の絶対時刻を渡す
    こと (節気判定は絶対時刻で行うという既存モジュールの作法に従う)。
    """
    instant, zhongqi = current_zhongqi(dt, backend)
    idx = ZHONGQI_TO_YUEJIANG[zhongqi]
    return YuejiangInfo(
        name=YUEJIANG_NAMES[idx],
        branch=BRANCHES[idx],
        branch_index=idx,
        zhongqi=zhongqi,
        zhongqi_instant=instant,
        solar_term_backend=solar_terms.active_backend(backend),
    )
