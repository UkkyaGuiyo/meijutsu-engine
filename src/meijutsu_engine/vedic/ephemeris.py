"""天文計算アダプタ層 (Phase 17): Swiss Ephemeris のサイデリアル計算への委任。

責務分担 (E.L.I.S. 調査 #05 §1-1 / §1-4):
- サイデリアル天体位置は Swiss Ephemeris のサイデリアル計算
  (SEFLG_SIDEREAL) で直接取得する。エンジン側でトロピカル黄経から
  アヤナムシャを独自に差し引くことはしない。
- アヤナムシャは日時依存の値として計算時点ごとにライブラリから取得する。
  固定値の近似はしない (同 §1-3)。

プロセス共有状態への注意:
- サイデリアルモード (swe.set_sid_mode) はプロセス全体で共有される
  グローバル状態である。本アダプタはサイデリアル計算の入口で必ず
  モードを設定してから計算する (設定し忘れると前回の計算のモードが
  残るため)。西洋占星術のトロピカル計算は SEFLG_SIDEREAL フラグを
  付けないため、この設定の影響は受けない。

アヤナムシャ値の取得について (実測に基づく正直な開示):
- swe.get_ayanamsa_ut() の返す値は、SEFLG_SIDEREAL で計算した
  サイデリアル位置に実際に適用されるアヤナムシャと最大で数秒角
  ずれることがある (1990-03-24 01:30 UTC・Lahiri の実測で約 12 秒角)。
- 本アダプタは位置と整合する swe.get_ayanamsa_ex_ut() (暦フラグ指定版)
  を使い、報告するアヤナムシャ値と天体位置の食い違いを作らない。

pyswisseph が無い環境では western と同じく明示エラー
(EphemerisUnavailableError) にする。近似計算で誤魔化さない。
エフェメリスファイルが無い天体は Moshier 暦へフォールバックし、
使用された暦種別は戻り値フラグから検出して結果に記録する (western 側
アダプタと同じ作法)。
"""
from __future__ import annotations

from datetime import datetime, timezone

from ..western.ephemeris import (
    EphemerisUnavailableError,
    RawPosition,
    resolve_ephe_path,
)
from .constants import AYANAMSHA_SWE_IDS

# Swiss Ephemeris の天体 ID への対応 (アダプタ内部でのみ使う)
_BODY_IDS = {
    "sun": "SUN",
    "moon": "MOON",
    "mars": "MARS",
    "mercury": "MERCURY",
    "jupiter": "JUPITER",
    "venus": "VENUS",
    "saturn": "SATURN",
}
_NODE_IDS = {"true": "TRUE_NODE", "mean": "MEAN_NODE"}


class SiderealEphemerisAdapter:
    """Swiss Ephemeris のサイデリアル計算への薄いアダプタ。占星術規則は持たない。"""

    def __init__(self, ephe_path: str | None = None, ayanamsha: str = "lahiri") -> None:
        try:
            import swisseph as swe
        except ImportError as exc:  # pragma: no cover - 環境依存
            raise EphemerisUnavailableError(
                "pyswisseph がインストールされていません。インド占星術の天体位置は "
                "Swiss Ephemeris に委ねる仕様のため、近似計算では代用しません。"
                "venv に pyswisseph をインストールしてください "
                "(pip install pyswisseph / pyproject の western extra)。"
            ) from exc
        if ayanamsha not in AYANAMSHA_SWE_IDS:
            raise ValueError(f"unknown ayanamsha: {ayanamsha}")
        self._swe = swe
        self.ayanamsha_mode = ayanamsha
        self._sid_mode_id = AYANAMSHA_SWE_IDS[ayanamsha]
        self.ephe_path = resolve_ephe_path(ephe_path)
        if self.ephe_path is not None:
            swe.set_ephe_path(self.ephe_path)
        self.version = str(swe.version)

    # -- 内部 ---------------------------------------------------------------
    def _apply_sid_mode(self) -> None:
        """サイデリアルモードを現在の設定に合わせる (計算の入口で必ず呼ぶ)。"""
        self._swe.set_sid_mode(self._sid_mode_id)

    def _ephemeris_kind(self, retflag: int) -> str:
        swe = self._swe
        if retflag & swe.FLG_SWIEPH:
            return "swiss_ephemeris"
        if retflag & swe.FLG_JPLEPH:
            return "jpl"
        if retflag & swe.FLG_MOSEPH:
            return "moshier"
        return "unknown"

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

    # -- アヤナムシャ ---------------------------------------------------------
    def ayanamsha(self, jd_ut: float) -> float:
        """指定時刻のアヤナムシャ (度) を、サイデリアル位置と整合する形で返す。

        get_ayanamsa_ex_ut (暦フラグ指定版) を使う。モジュール docstring の
        開示のとおり、get_ayanamsa_ut とは最大で数秒角ずれる場合がある。
        """
        self._apply_sid_mode()
        swe = self._swe
        _retflag, value = swe.get_ayanamsa_ex_ut(jd_ut, swe.FLG_SWIEPH)
        return float(value)

    # -- 天体位置 (サイデリアル) ---------------------------------------------
    def _calc_sidereal(self, jd_ut: float, body_id: int) -> RawPosition:
        self._apply_sid_mode()
        swe = self._swe
        flags = swe.FLG_SWIEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL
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
        """7 惑星のサイデリアル位置。"""
        if body not in _BODY_IDS:
            raise ValueError(f"unknown body: {body}")
        return self._calc_sidereal(jd_ut, getattr(self._swe, _BODY_IDS[body]))

    def node_position(self, jd_ut: float, node_type: str) -> RawPosition:
        """月ノード (昇交点 = ラーフ) のサイデリアル位置。node_type は "true" / "mean"。"""
        if node_type not in _NODE_IDS:
            raise ValueError(f"unknown node_type: {node_type}")
        return self._calc_sidereal(jd_ut, getattr(self._swe, _NODE_IDS[node_type]))

    # -- ラグナ ---------------------------------------------------------------
    def ascendant(self, jd_ut: float, latitude: float, longitude: float) -> tuple[float, float]:
        """(サイデリアル ASC, サイデリアル MC) を返す。

        ASC の算出自体はライブラリに委ね、サイデリアル設定を適用した
        ASC を取得する (E.L.I.S. 調査 #05 §2-3)。ホールサインの各ハウスは
        ライブラリのカスプではなく、ASC のサインからエンジン側で割り当てる
        (同 §1-4 / §2-4) ため、ここでは ASC / MC の黄経だけを返す。
        """
        self._apply_sid_mode()
        swe = self._swe
        try:
            _cusps, ascmc = swe.houses_ex(
                jd_ut, latitude, longitude, b"W", swe.FLG_SIDEREAL
            )
        except swe.Error as exc:
            raise EphemerisUnavailableError(
                f"Swiss Ephemeris で ASC を計算できませんでした: {exc}"
            ) from exc
        return float(ascmc[0]) % 360.0, float(ascmc[1]) % 360.0
