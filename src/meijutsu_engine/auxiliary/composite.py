"""Birthday Composite: 既存モジュールの計算結果の集約 (Phase 41)。

「誕生日占い」の複合型は、数秘術・西洋占星術など既存体系の
計算結果を 1 つの画面に集約した提供形式であり、独立した
新しい占術体系ではない (E.L.I.S. 調査 #18)。本モジュールは
新規の計算規則を持たず、既存モジュールの結果を束ねて返す
アダプターである:

- 数秘術のライフパス: numerology モジュールの life_path を
  そのまま使う (計算方式は MeijutsuConfig の数秘術設定に従う)
- 西洋占星術の太陽サイン: western モジュールの
  build_western_day_range を使う。出生時刻が無いため、その日
  (現地) の太陽黄経の範囲からサインを導く。1 日のうちに
  サインが変わる境界日は、どちらか一方に決めず候補を併記し
  determined=False とする (欠落を推測で埋めない。調査 #18
  でも、月日だけで星座を固定すると境界付近で誤分類が発生
  することが指摘されている)

太陽サインの判定にはタイムゾーンと場所が要るため、引数で
受け取り、結果に使用値を記録する。初期値は Asia/Tokyo・
東京 (太陽がサインを変える境界日以外では、タイムゾーンの
選択は結果に影響しない)。

pyswisseph が無い環境では太陽サインは計算できない。その
場合は例外で落とさず、sun=None とし判定不能の理由を notes
に保持する (数秘術の結果は返す)。

出典仕様: notes/elis_research_18_birthday_blood.md (E.L.I.S. 調査 #18)
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..config import MeijutsuConfig
from ..numerology.chart import LifePathResult, life_path

# 太陽サイン判定の初期値 (現地日の基準)。結果に使用値を記録する。
DEFAULT_TZ_NAME = "Asia/Tokyo"
DEFAULT_LATITUDE = 35.6762    # 東京
DEFAULT_LONGITUDE = 139.6503  # 東京

SOURCE_MODULES: tuple[str, ...] = ("numerology", "western")

COMPOSITE_NOTE = (
    "Birthday Composite は新しい占術体系ではなく、既存モジュール"
    " (数秘術・西洋占星術) の計算結果の集約である (調査 #18)"
)


@dataclass(frozen=True)
class SunSignResult:
    """その日 (現地) の太陽サインの判定結果。

    出生時刻が無いため、その日の太陽黄経の範囲 (min/max) から
    導く。1 日を通して同じサインなら determined=True で sign が
    定まる。境界日は possible_signs に候補を併記し、sign=None・
    determined=False とする (一方に決めない)。
    """

    sign: str | None                    # 確定したサイン (英語キー)
    sign_name_ja: str | None            # 確定したサイン (日本語名)
    possible_signs: tuple[str, ...]     # 候補サイン (英語キー)
    determined: bool
    longitude_min: float                # その日の太陽黄経の最小値
    longitude_max: float                # その日の太陽黄経の最大値
    tz_name: str
    latitude: float
    longitude: float
    note: str


@dataclass(frozen=True)
class BirthdayComposite:
    """生年月日に対する既存計算の集約結果。"""

    birth_date: date
    life_path: LifePathResult           # numerology.life_path の結果そのもの
    sun: SunSignResult | None           # 計算できない環境では None
    source_modules: tuple[str, ...] = SOURCE_MODULES
    notes: tuple[str, ...] = ()


def build_birthday_composite(
    birth_date: date,
    config: MeijutsuConfig | None = None,
    *,
    tz_name: str = DEFAULT_TZ_NAME,
    latitude: float = DEFAULT_LATITUDE,
    longitude: float = DEFAULT_LONGITUDE,
) -> BirthdayComposite:
    """生年月日から数秘術ライフパスと西洋占星術の太陽サインを集約する。

    新規の計算規則は持たない。数秘術は numerology.life_path、
    太陽サインは western.build_western_day_range の結果を
    そのまま束ねる。
    """
    if not isinstance(birth_date, date):
        raise ValueError(f"birth_date は date です: {birth_date!r}")
    cfg = config or MeijutsuConfig()
    lp = life_path(birth_date, cfg)
    notes: list[str] = [COMPOSITE_NOTE]
    sun = _sun_sign(birth_date, cfg, tz_name, latitude, longitude, notes)
    return BirthdayComposite(
        birth_date=birth_date,
        life_path=lp,
        sun=sun,
        notes=tuple(notes),
    )


def _sun_sign(
    birth_date: date,
    cfg: MeijutsuConfig,
    tz_name: str,
    latitude: float,
    longitude: float,
    notes: list[str],
) -> SunSignResult | None:
    # western は pyswisseph (任意依存) を使うため、ここで初めて
    # import する。無い環境では EphemerisUnavailableError が出る。
    from ..western.chart import build_western_day_range
    from ..western.constants import SIGN_NAMES_JA
    from ..western.ephemeris import EphemerisUnavailableError

    try:
        day_range = build_western_day_range(
            birth_date, tz_name, latitude, longitude, cfg
        )
    except EphemerisUnavailableError as e:
        notes.append(
            "太陽サインは判定不能: 西洋占星術の天体計算に必要な "
            f"pyswisseph が利用できない ({str(e).rstrip('。')})。"
            "近似では代用しない"
        )
        return None
    sun_range = day_range.bodies["sun"]
    if sun_range.sign_certain:
        sign = sun_range.possible_signs[0]
        notes.append(
            "太陽サインはその日 (現地) を通して同じサインのため確定"
        )
        return SunSignResult(
            sign=sign,
            sign_name_ja=SIGN_NAMES_JA[sign],
            possible_signs=sun_range.possible_signs,
            determined=True,
            longitude_min=sun_range.longitude_min,
            longitude_max=sun_range.longitude_max,
            tz_name=tz_name,
            latitude=latitude,
            longitude=longitude,
            note="その日の太陽黄経の範囲が 1 つのサインに収まる",
        )
    names = "・".join(SIGN_NAMES_JA[s] for s in sun_range.possible_signs)
    notes.append(
        f"太陽サインは境界日のため確定しない: その日のうちに太陽が"
        f"サインを移動する (候補: {names})。出生時刻が分かれば"
        "確定できる。候補を併記し、一方には決めない"
    )
    return SunSignResult(
        sign=None,
        sign_name_ja=None,
        possible_signs=sun_range.possible_signs,
        determined=False,
        longitude_min=sun_range.longitude_min,
        longitude_max=sun_range.longitude_max,
        tz_name=tz_name,
        latitude=latitude,
        longitude=longitude,
        note="境界日: その日のうちに太陽がサインを移動する",
    )


__all__ = [
    "COMPOSITE_NOTE",
    "DEFAULT_LATITUDE",
    "DEFAULT_LONGITUDE",
    "DEFAULT_TZ_NAME",
    "SOURCE_MODULES",
    "BirthdayComposite",
    "SunSignResult",
    "build_birthday_composite",
]
