"""自前天文暦プロバイダ (N 体積分 + Chebyshev 係数データ)。

モデル nbody-cheb/4.0 (EIH 1PN + 地球・月の重力場・潮汐 +
小惑星 24 天体の摂動を含む。積分変数は地球‐月重心 + 相対状態
を使う相対座標版の定式化で、力モデルは nbody-cheb/2.0 と同一。
生成積分の許容誤差は条件A (rtol=3e-14 / atol=1e-15)。
仕様は MODEL_SPEC.md、データ来歴は PROVENANCE.md、600 年検証は
lab/nbody/v4/validation_v4.json (積分) と
lab/nbody/v4/validation_product_v4.json (製品係数の直接評価) を
参照。惑星は 600 年全域で DE440 との差が最大 0.2415 秒角以下、
月は 6 時間格子 876,609 時刻で最大 15.83 秒角 (ゲート 60 秒角。
日次格子では 15.41 秒角) 以下である (いずれも製品係数を公開
経路で評価した実測)。生成積分のエネルギー相対ドリフトは
順方向 1.2e-9 未満だった。

返す位置は幾何学的位置 (光行差・章動等は適用しない):
- 原点: 地心、座標: J2000.0 平均黄道座標 (回転は IAU 2006 の
  ε_A(J2000) = 84381.406 秒角)。
- 時刻引数 jd_tt は TT として受けるが、内部データは TDB。
  |TT - TDB| ≦ 約 1.7 ms で、惑星の黄経への影響は 0.001 秒角未満
  のため同一視する (MODEL_SPEC.md §4)。
- 火星・外惑星・冥王星は系重心の位置を返す (惑星本体中心とは
  衛星の分だけ異なる。結果の notes に明示する)。
- 月は 600 年ゲート (最大 60 秒角以下) を条件Aの生成積分で
  合格したため、v4 から製品データに含める (実験5・実験6)。
  v3 まではゲート未達のため CALCULATION_UNAVAILABLE を返して
  いた。

データセット互換性 (監査 #24 是正再監査の条件、v0.45.2・方式B):
- 本プロバイダは v3 (planets_v3.zip、月を含まない) と v4
  (planets_v4.zip、月を含む) の両データセットをサポートする。
- 結果に申告する model_id は固定値ではなく、読み込んだ
  データセット自身の meta.json の model_id から取る (v3 なら
  nbody-cheb/3.0、v4 なら nbody-cheb/4.0)。是正再監査で彼女が
  独立実行により確認した不具合 (v3 使用時に金星の結果へ
  nbody-cheb/4.0 と誤表示される) への対応。
- データセットに未収録の天体 (例: v3 での月) は、例外
  (KeyError) ではなく CALCULATION_UNAVAILABLE を状態付き結果
  で返す。v0.44.0 のプロバイダにあった明示処理が v4 化の際に
  落ちていたものを復旧した。

誤差予算 (error_budget) の意味 (監査 #23 の REVISE 条件で修正):
- total_arcsec は、成分ごとの実測最大値 (積分軌道と DE440 の差の
  600 年最大値 + Chebyshev 補間誤差の最大値) を合算した
  「経験的な上限推定値」 (kind="empirical_upper_estimate") で
  ある。実測最大値は数学的な保証値ではないため、決定論的な上限
  (deterministic_bound) とは呼ばない。
- 対象は黄経の誤差のみである。黄緯・距離・速度の誤差は含まない。
- 成分の値は、読み込んだデータセット自身の meta.json に埋め込ま
  れた検証サマリ (interpolation_max_arcsec /
  validation_max_abs_dlon_arcsec) から取る (監査 #24 フォロー
  アップの是正、v0.45.1)。かつては data/planets_v4.validation.json
  という外部ファイルを参照していたが、このファイルは配布物
  (ZIP・wheel) に含まれないため、配布条件では DE440 差成分が
  欠落して予算が過少申告になっていた (彼女の実測: v4 の月で
  成分欠落時 0.78 秒角 / 完備時 15.80 秒角)。外部 validation
  JSON は開発・来歴用の記録として残すが、プロバイダは参照
  しない (meta 埋め込みを正とする)。
"""
from __future__ import annotations

import math
from pathlib import Path

from ..models import CalculationStatus, ErrorBudget, PositionResult
from ..provider import EphemerisProvider
from .datafile import EphemerisData
from .model import MODEL_ID, OBLIQUITY_J2000_ARCSEC

_DATA_PATH = Path(__file__).parent / "data" / "planets_v4.zip"

# API の天体名 -> データ内のキー
_BODY_KEYS = {
    "sun": "sun",
    "mercury": "mercury",
    "venus": "venus",
    "moon": "moon",
    "mars": "mars_barycenter",
    "jupiter": "jupiter_barycenter",
    "saturn": "saturn_barycenter",
    "uranus": "uranus_barycenter",
    "neptune": "neptune_barycenter",
    "pluto": "pluto_barycenter",
}
_BARYCENTER_KEYS = {
    "mars_barycenter",
    "jupiter_barycenter",
    "saturn_barycenter",
    "uranus_barycenter",
    "neptune_barycenter",
    "pluto_barycenter",
}

_EPS_RAD = math.radians(OBLIQUITY_J2000_ARCSEC / 3600.0)
_COS_EPS = math.cos(_EPS_RAD)
_SIN_EPS = math.sin(_EPS_RAD)

_FRAME = "j2000_mean_ecliptic"


def _to_ecliptic(vec):
    x, y, z = vec
    return (x, _COS_EPS * y + _SIN_EPS * z, -_SIN_EPS * y + _COS_EPS * z)


class NBodyEphemerisProvider(EphemerisProvider):
    """自前 N 体積分暦の EphemerisProvider 実装。

    クラス属性 model_id は現行製品データ (v4) の ID であり、
    データ未読込時のフォールバック値。body_position が結果に
    申告する model_id は、読み込んだデータセットの meta から
    取得する (_effective_model_id、方式B)。
    """

    model_id = MODEL_ID

    def __init__(self, data_path: Path | None = None):
        self._data_path = Path(data_path) if data_path else _DATA_PATH
        self._data: EphemerisData | None = None

    # -- データ読み込み -------------------------------------------------
    def _load(self) -> EphemerisData | None:
        if self._data is None and self._data_path.exists():
            self._data = EphemerisData(self._data_path)
        return self._data

    @staticmethod
    def _effective_model_id(data: EphemerisData | None) -> str:
        """結果に申告する model_id (方式B、v0.45.2)。

        読み込んだデータセットの meta.json の model_id を正とする。
        データが読み込めていない場合 (ファイルが無い等) は、
        クラス既定の MODEL_ID (現行製品データの ID) に
        フォールバックする。
        """
        if data is not None:
            mid = data.meta.get("model_id")
            if isinstance(mid, str) and mid:
                return mid
        return MODEL_ID

    def state_ssb(self, body_key: str, jd_tdb: float):
        """太陽系重心・ICRF の (位置 AU, 速度 AU/day)。検証・内部用。"""
        data = self._load()
        if data is None:
            raise FileNotFoundError(self._data_path)
        return data.state_ssb(body_key, jd_tdb)

    # -- EphemerisProvider ----------------------------------------------
    def body_position(self, jd_tt: float, body: str) -> PositionResult:
        data = self._load()
        # model_id はデータセットの meta から取る (方式B、v0.45.2)。
        model_id = self._effective_model_id(data)
        if body == "earth":
            return PositionResult.unavailable(
                model_id,
                "地球は地心座標の原点です",
                frame=_FRAME,
                status=CalculationStatus.UNDEFINED,
            )
        key = _BODY_KEYS.get(body)
        if key is None:
            return PositionResult.unavailable(
                model_id,
                f"未対応の天体です (body={body})",
                frame=_FRAME,
            )
        if data is None:
            return PositionResult.unavailable(
                model_id,
                f"暦データファイルがありません ({self._data_path.name})",
                frame=_FRAME,
            )
        if key not in data.bodies:
            # データセットに未収録の天体 (例: v3 での月) は例外に
            # せず CALCULATION_UNAVAILABLE を返す (方式B、v0.45.2)。
            return PositionResult.unavailable(
                model_id,
                f"データセット {model_id} には未収録の天体です "
                f"(body={body})",
                frame=_FRAME,
            )
        if not data.contains(jd_tt):
            return PositionResult.unavailable(
                model_id,
                "収録範囲 (1800〜2399 年) の外です",
                frame=_FRAME,
                status=CalculationStatus.OUT_OF_RANGE,
            )

        pos_b, vel_b = data.state_ssb(key, jd_tt)
        pos_e, vel_e = data.state_ssb("earth", jd_tt)
        g = tuple(pos_b[i] - pos_e[i] for i in range(3))
        gv = tuple(vel_b[i] - vel_e[i] for i in range(3))
        ex, ey, ez = _to_ecliptic(g)
        evx, evy, evz = _to_ecliptic(gv)

        r = math.sqrt(ex * ex + ey * ey + ez * ez)
        lon = math.degrees(math.atan2(ey, ex)) % 360.0
        lat = math.degrees(math.asin(ez / r))
        rho2 = ex * ex + ey * ey
        lon_speed = math.degrees((ex * evy - ey * evx) / rho2)
        lat_speed = math.degrees(
            (evz * rho2 - ez * (ex * evx + ey * evy)) / (r * r * math.sqrt(rho2))
        )

        notes = ["幾何学的位置 (光行差・章動は未適用)", "時刻は TT を TDB と同一視"]
        if key in _BARYCENTER_KEYS:
            notes.append("系重心の位置 (惑星本体中心とは衛星の分だけ異なる)")

        components = {}
        interp = data.meta.get("interpolation_max_arcsec", {})
        if body in interp:
            components["chebyshev_interpolation"] = float(interp[body])
        # DE440 差成分はデータセットの meta.json 埋め込みを正とする
        # (監査 #24 フォローアップ是正、v0.45.1)。外部 validation
        # JSON は参照しないため、ZIP 単体で誤差予算が完結する。
        validation = data.meta.get("validation_max_abs_dlon_arcsec", {})
        if body in validation:
            components["model_vs_de440_600y_max"] = float(validation[body])
        # 誤差予算: 成分ごとの実測最大値を合算した経験的な上限推定値
        # (監査 #23)。実測最大値は数学的保証値ではないので
        # deterministic_bound とはしない。対象は黄経誤差のみで、
        # 黄緯・距離・速度の誤差は含まない。
        total = sum(components.values()) if components else None
        budget = ErrorBudget(
            total_arcsec=total,
            components=components,
            kind="empirical_upper_estimate",
            note="黄経誤差のみが対象 (黄緯・距離・速度は含まない)。"
                 "積分軌道と DE440 の差の実測最大値と Chebyshev "
                 "補間誤差の実測最大値の合算による経験的な上限推定値で、"
                 "数学的な保証値ではない (検証報告書参照)",
        ) if components else None

        return PositionResult(
            longitude=lon,
            latitude=lat,
            distance=r,
            speed_longitude=lon_speed,
            speed_latitude=lat_speed,
            frame=_FRAME,
            origin="geocenter",
            apparent=False,
            model_id=model_id,
            error_budget=budget,
            status=CalculationStatus.CALCULATED,
            notes=tuple(notes),
        )
