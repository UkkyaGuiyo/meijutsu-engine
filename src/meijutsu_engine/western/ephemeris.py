"""天文計算アダプタ層 (Phase 14): Swiss Ephemeris (pyswisseph) への委任。

責務分担 (E.L.I.S. 調査 #04 §1 / §8-1):
- 天体位置・黄道座標・歳差・章動・光行差・ΔT・ASC/MC・ハウスカスプは
  本アダプタが Swiss Ephemeris に委ねる。エンジン側で歳差等を独自に
  加算・減算しない。
- サイン割り当て・アスペクト・ディグニティ等の占星術規則は chart.py
  (Astrology Core) の責務で、本アダプタは扱わない。

正直な開示のための規則:
- pyswisseph が無い環境では明示エラー (EphemerisUnavailableError) にする。
  近似計算で誤魔化さない。
- エフェメリスファイル (.se1) が無い天体はライブラリ内蔵の Moshier 暦へ
  自動フォールバックする。その場合、使用された暦種別を戻り値フラグから
  検出して必ず結果に記録する (黙って混在させない)。

ライセンス注意: Swiss Ephemeris は AGPL-3.0 / Swiss Ephemeris
Professional License のデュアルライセンス。公開形態に応じたライセンスの
確定は本人の判断事項 (README の残件に記録)。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .constants import HOUSE_SYSTEM_CODES

# Swiss Ephemeris の天体 ID への対応 (アダプタ内部でのみ使う)
_BODY_IDS = {
    "sun": "SUN",
    "moon": "MOON",
    "mercury": "MERCURY",
    "venus": "VENUS",
    "mars": "MARS",
    "jupiter": "JUPITER",
    "saturn": "SATURN",
    "uranus": "URANUS",
    "neptune": "NEPTUNE",
    "pluto": "PLUTO",
}
_NODE_IDS = {"true": "TRUE_NODE", "mean": "MEAN_NODE"}
_APOGEE_IDS = {"mean": "MEAN_APOG", "osculating": "OSCU_APOG"}


class EphemerisUnavailableError(RuntimeError):
    """pyswisseph が利用できない (未インストール) 場合の明示エラー。"""


class HouseCalculationError(RuntimeError):
    """指定ハウスシステムでカスプが計算できない場合の明示エラー。"""


@dataclass(frozen=True)
class RawPosition:
    longitude: float        # 黄経 (度, 0..360)
    latitude: float         # 黄緯 (度)
    distance: float         # 距離 (AU)
    speed_longitude: float  # 黄経速度 (度/日)。負なら逆行
    ephemeris: str          # "swiss_ephemeris" / "jpl" / "moshier"


def _default_ephe_dir() -> Path:
    # プロジェクト同梱の ephe/ (western/ -> meijutsu_engine/ -> src/ -> ルート)
    return Path(__file__).resolve().parents[3] / "ephe"


def resolve_ephe_path(configured: str | None) -> str | None:
    """エフェメリスファイルのディレクトリを解決する。

    優先順: 明示設定 → 環境変数 MEIJUTSU_EPHE_PATH → プロジェクト同梱 ephe/。
    .se1 ファイルが 1 つも無いディレクトリは「指定なし」として扱い、
    ライブラリ内蔵 Moshier 暦に委ねる (その事実は計算結果に記録される)。
    明示設定されたパスが存在しない場合は誤指定として明示エラーにする。
    """
    if configured is not None:
        path = Path(configured)
        if not path.is_dir():
            raise EphemerisUnavailableError(
                f"western_ephe_path が存在しません: {configured}"
            )
        return str(path)
    env = os.environ.get("MEIJUTSU_EPHE_PATH")
    if env:
        path = Path(env)
        if path.is_dir() and any(path.glob("*.se1")):
            return str(path)
        return None
    default = _default_ephe_dir()
    if default.is_dir() and any(default.glob("*.se1")):
        return str(default)
    return None


class SwissEphemerisAdapter:
    """Swiss Ephemeris への薄いアダプタ。占星術規則は持たない。"""

    def __init__(self, ephe_path: str | None = None) -> None:
        try:
            import swisseph as swe
        except ImportError as exc:  # pragma: no cover - 環境依存
            raise EphemerisUnavailableError(
                "pyswisseph がインストールされていません。西洋占星術の天体位置は "
                "Swiss Ephemeris に委ねる仕様のため、近似計算では代用しません。"
                "venv に pyswisseph をインストールしてください "
                "(pip install pyswisseph / pyproject の western extra)。"
            ) from exc
        self._swe = swe
        self.ephe_path = resolve_ephe_path(ephe_path)
        if self.ephe_path is not None:
            swe.set_ephe_path(self.ephe_path)
        self.version = str(swe.version)

    # -- 時刻 ---------------------------------------------------------------
    def julian_day_ut(self, dt_utc: datetime) -> float:
        """UTC 日時 (aware) からユリウス日 (UT) を返す。"""
        if dt_utc.tzinfo is None:
            raise ValueError("dt_utc must be timezone-aware (UTC)")
        dt_utc = dt_utc.astimezone(timezone.utc)
        hour = (
            dt_utc.hour
            + dt_utc.minute / 60.0
            + dt_utc.second / 3600.0
            + dt_utc.microsecond / 3_600_000_000.0
        )
        return float(self._swe.julday(dt_utc.year, dt_utc.month, dt_utc.day, hour))

    # -- 天体位置 -----------------------------------------------------------
    def _ephemeris_kind(self, retflag: int) -> str:
        swe = self._swe
        if retflag & swe.FLG_SWIEPH:
            return "swiss_ephemeris"
        if retflag & swe.FLG_JPLEPH:
            return "jpl"
        if retflag & swe.FLG_MOSEPH:
            return "moshier"
        return "unknown"

    def _calc(self, jd_ut: float, body_id: int) -> RawPosition:
        swe = self._swe
        flags = swe.FLG_SWIEPH | swe.FLG_SPEED
        try:
            xx, retflag = swe.calc_ut(jd_ut, body_id, flags)
        except swe.Error as exc:
            raise EphemerisUnavailableError(
                f"Swiss Ephemeris で天体位置を計算できませんでした: {exc}"
            ) from exc
        return RawPosition(
            longitude=float(xx[0]) % 360.0,
            latitude=float(xx[1]),
            distance=float(xx[2]),
            speed_longitude=float(xx[3]),
            ephemeris=self._ephemeris_kind(int(retflag)),
        )

    def body_position(self, jd_ut: float, body: str) -> RawPosition:
        if body not in _BODY_IDS:
            raise ValueError(f"unknown body: {body}")
        return self._calc(jd_ut, getattr(self._swe, _BODY_IDS[body]))

    def node_position(self, jd_ut: float, node_type: str) -> RawPosition:
        """月ノード (昇交点) の位置。node_type は "true" / "mean"。"""
        if node_type not in _NODE_IDS:
            raise ValueError(f"unknown node_type: {node_type}")
        return self._calc(jd_ut, getattr(self._swe, _NODE_IDS[node_type]))

    def apogee_position(self, jd_ut: float, apogee_type: str) -> RawPosition:
        """月の遠地点 (月孛) の位置。apogee_type は "mean" / "osculating"。"""
        if apogee_type not in _APOGEE_IDS:
            raise ValueError(f"unknown apogee_type: {apogee_type}")
        return self._calc(jd_ut, getattr(self._swe, _APOGEE_IDS[apogee_type]))

    def fixed_star_position(
        self, jd_ut: float, star_name: str, ephe_path: str
    ) -> RawPosition:
        """恒星の位置。star_name は fixstar2 の検索キー (例: ",alVir")。

        恒星カタログ (sefstars.txt) は惑星の .se1 とは別のディレクトリに
        置かれることがあるため、そのディレクトリを ephe_path として
        受け取り、計算の前後で本アダプタのエフェメリスパスを復元する。
        """
        swe = self._swe
        swe.set_ephe_path(ephe_path)
        try:
            try:
                xx, _full_name, retflag = swe.fixstar2_ut(
                    star_name, jd_ut, swe.FLG_SWIEPH
                )
            except swe.Error as exc:
                raise EphemerisUnavailableError(
                    f"Swiss Ephemeris で恒星 {star_name} の位置を計算"
                    f"できませんでした: {exc}"
                ) from exc
            return RawPosition(
                longitude=float(xx[0]) % 360.0,
                latitude=float(xx[1]),
                distance=float(xx[2]),
                speed_longitude=float(xx[3]),
                ephemeris=self._ephemeris_kind(int(retflag)),
            )
        finally:
            if self.ephe_path is not None:
                swe.set_ephe_path(self.ephe_path)

    # -- ハウス ---------------------------------------------------------------
    def houses(self, jd_ut: float, latitude: float, longitude: float, system: str):
        """(cusps[12], ascendant, mc) を返す。計算不能なら HouseCalculationError。

        カスプ生成はライブラリに委ねる (E.L.I.S. 調査 #04 §2-3)。
        高緯度ではプラシーダス等が定義できずライブラリがエラーを返す。
        その場合に黙って別方式の結果を返すことはしない。
        """
        if system not in HOUSE_SYSTEM_CODES:
            raise ValueError(f"unknown house system: {system}")
        swe = self._swe
        try:
            cusps, ascmc = swe.houses_ex(
                jd_ut, latitude, longitude, HOUSE_SYSTEM_CODES[system]
            )
        except swe.Error as exc:
            raise HouseCalculationError(
                f"ハウスシステム {system} ではカスプを計算できません "
                f"(緯度 {latitude}): {exc}"
            ) from exc
        return (
            tuple(float(c) % 360.0 for c in cusps),
            float(ascmc[0]) % 360.0,
            float(ascmc[1]) % 360.0,
        )
