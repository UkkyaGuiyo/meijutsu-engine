"""ハウスカスプの自作計算 (Phase 3 先行実装)。

対応方式は既存 western モジュールと同じ 7 方式:
whole_sign / equal / porphyry / placidus / koch / regiomontanus /
campanus。いずれも Phase 0 の恒星時・真黄道傾斜角から求めた
ASC / MC を基礎に幾何学的に計算する。検証は Swiss Ephemeris の
結果をテスト専用オラクルとして比較し、現代の日時・中低緯度では
全方式とも 1 秒角程度以内で一致する (tests/test_astronomy_houses.py)。

定義不能の扱い (E.L.I.S. 調査 #19 §10.2 / §11 Phase 3):
- 要求された方式が定義できない場合は、黙って別方式へフォール
  バックせず、cusps = None + 状態 UNDEFINED で返す。既存 western
  側の HOUSE_FALLBACK_SYSTEM (porphyry) への自動フォールバックは
  引き継がない。
- placidus: カスプ点が周極 (その点の日周半弧が存在しない) 場合は
  その方式の分割自体が定義できないため UNDEFINED。
- placidus / koch: 極圏以高 (|φ| ≥ 90° − ε) では方式として定義
  不能とする。個別のカスプ点が周極でない日時に数学的な解が存在
  することもあるが、この領域では参照実装 (Swiss Ephemeris) も
  一律に計算不能を返すため、その境界に合わせて一律 UNDEFINED と
  する (境界付近で解の有無が日時に依存して揺れる扱いはしない)。
- 極点 (|φ| = 90°) では ASC が定義できないため全方式 UNDEFINED。

各方式の幾何:
- whole_sign: ASC のサイン全体を第 1 ハウスとする。
- equal: ASC から 30° 等分。
- porphyry: MC→ASC / ASC→IC の象限弧を三等分。
- placidus: カスプ点の日周・夜半弧を三等分する時間分割。各カスプの
  赤経オフセットは、カスプ 11 = +SA/3、12 = +2SA/3、2 = +(SA +
  NSA/3)、3 = +(SA + 2NSA/3) (SA はその点自身の日周半弧で、赤緯に
  依存するため反復で解く)。
- koch: MC 点の日周半弧 SA_MC を斜交黄経 (oblique ascension) 上で
  三等分する。OA(MC) = θ − AD_MC、OA(ASC) = θ + 90° で、象限弧は
  両象限とも SA_MC になる (OA(IC) − OA(ASC) = SA_MC の恒等式)。
- regiomontanus: 赤道を 30° 等分し、地平の南北点を通る大円と黄道の
  交点。
- campanus: 子午線圏 (prime vertical) を 30° 等分し、地平の南北点
  を通る大円と黄道の交点。
regiomontanus / campanus の解は 180° 離れた対点も同式を満たすため、
カスプが属すべき象限弧 (MC→ASC 等) に入る側を選ぶ。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..models import CalculationStatus
from .ascendant import chart_angles
from .midheaven import longitude_from_right_ascension

MODEL_ID = "inhouse_houses_v1"

HOUSE_SYSTEMS = (
    "whole_sign",
    "equal",
    "porphyry",
    "placidus",
    "koch",
    "regiomontanus",
    "campanus",
)


@dataclass(frozen=True)
class HouseResult:
    """ハウス計算の結果。定義できない場合は cusps = None + UNDEFINED。"""

    system: str
    cusps: tuple[float, ...] | None   # 12 カスプ (第 1 ハウスから、黄経・度)
    ascendant_deg: float | None
    mc_deg: float | None
    status: CalculationStatus
    model_id: str = MODEL_ID
    notes: tuple[str, ...] = ()


def _norm(deg: float) -> float:
    return deg % 360.0


def _angdiff(a: float, b: float) -> float:
    return ((a - b + 180.0) % 360.0) - 180.0


def _declination_deg(longitude_deg: float, obliquity_rad: float) -> float:
    """黄道点 (黄緯 0) の赤緯 (度)。"""
    return math.degrees(
        math.asin(math.sin(obliquity_rad) * math.sin(math.radians(longitude_deg)))
    )


def _semi_arc_deg(latitude_rad: float, declination_deg: float) -> float | None:
    """日周半弧 (度)。点が周極 (出没しない) なら None。"""
    x = -math.tan(latitude_rad) * math.tan(math.radians(declination_deg))
    if abs(x) > 1.0:
        return None
    return math.degrees(math.acos(x))


def _assemble(asc: float, mc: float, c11: float, c12: float,
              c2: float, c3: float) -> tuple[float, ...]:
    """ASC / IC / DSC / MC と中間カスプ 4 点から 12 カスプを組む。"""
    ic = _norm(mc + 180.0)
    dsc = _norm(asc + 180.0)
    return (
        asc, c2, c3, ic,
        _norm(c11 + 180.0), _norm(c12 + 180.0),
        dsc, _norm(c2 + 180.0), _norm(c3 + 180.0),
        mc, c11, c12,
    )


def _whole_sign(asc: float) -> tuple[float, ...]:
    sign = int(asc // 30.0)
    return tuple(30.0 * ((sign + i) % 12) for i in range(12))


def _equal(asc: float) -> tuple[float, ...]:
    return tuple(_norm(asc + 30.0 * i) for i in range(12))


def _porphyry(asc: float, mc: float) -> tuple[float, ...]:
    third1 = _norm(asc - mc) / 3.0
    third2 = _norm(_norm(mc + 180.0) - asc) / 3.0
    return _assemble(
        asc, mc,
        _norm(mc + third1), _norm(mc + 2.0 * third1),
        _norm(asc + third2), _norm(asc + 2.0 * third2),
    )


def _placidus(theta_deg: float, latitude_deg: float,
              eps_rad: float) -> tuple[float, ...] | None:
    phi = math.radians(latitude_deg)

    def solve(offset_fn) -> float | None:
        lam: float | None = None
        for _ in range(100):
            if lam is None:
                sa = 90.0
            else:
                sa = _semi_arc_deg(phi, _declination_deg(lam, eps_rad))
                if sa is None:
                    return None
            new = longitude_from_right_ascension(theta_deg + offset_fn(sa), eps_rad)
            if lam is not None and abs(_angdiff(new, lam)) < 1e-12:
                return new
            lam = new
        return None

    c11 = solve(lambda sa: sa / 3.0)
    c12 = solve(lambda sa: 2.0 * sa / 3.0)
    c2 = solve(lambda sa: sa + (180.0 - sa) / 3.0)
    c3 = solve(lambda sa: sa + 2.0 * (180.0 - sa) / 3.0)
    if c11 is None or c12 is None or c2 is None or c3 is None:
        return None
    return c11, c12, c2, c3


def _koch(theta_deg: float, latitude_deg: float, mc: float,
          eps_rad: float) -> tuple[float, ...] | None:
    phi = math.radians(latitude_deg)
    decl_mc = _declination_deg(mc, eps_rad)
    x = math.tan(phi) * math.tan(math.radians(decl_mc))
    if abs(x) > 1.0:
        return None  # MC 点が周極では斜交黄経の象限弧が定義できない
    ad_mc = math.degrees(math.asin(x))
    sa_mc = 90.0 + ad_mc
    oa_mc = theta_deg - ad_mc
    oa_asc = theta_deg + 90.0

    def longitude_from_oa(oa_deg: float) -> float | None:
        # 固定点反復。収束は線形で、高緯度では縮小率が 1 に近づく
        # (緯度 64° で約 0.77/回) ため、反復上限と許容誤差は余裕を
        # 持たせる。許容誤差 1e-9 度は約 0.0000036 秒角に相当する。
        lam = _norm(oa_deg)
        for _ in range(300):
            ra = math.degrees(math.atan2(
                math.cos(eps_rad) * math.sin(math.radians(lam)),
                math.cos(math.radians(lam)),
            )) % 360.0
            decl = _declination_deg(lam, eps_rad)
            xx = math.tan(phi) * math.tan(math.radians(decl))
            if abs(xx) > 1.0:
                return None
            g = ra - math.degrees(math.asin(xx))
            diff = _angdiff(oa_deg, g)
            lam = _norm(lam + diff)
            if abs(diff) < 1e-9:
                return lam
        return None

    c11 = longitude_from_oa(oa_mc + sa_mc / 3.0)
    c12 = longitude_from_oa(oa_mc + 2.0 * sa_mc / 3.0)
    c2 = longitude_from_oa(oa_asc + sa_mc / 3.0)
    c3 = longitude_from_oa(oa_asc + 2.0 * sa_mc / 3.0)
    if c11 is None or c12 is None or c2 is None or c3 is None:
        return None
    return c11, c12, c2, c3


def _pick_in_arc(candidates: tuple[float, float], start: float, end: float) -> float:
    """順方向弧 [start, end] に入る候補を選ぶ。どちらも入らなければ先頭。"""
    span = _norm(end - start)
    for cand in candidates:
        if _norm(cand - start) <= span + 1e-9:
            return cand
    return candidates[0]


def _regiomontanus(theta_deg: float, latitude_deg: float, asc: float,
                   mc: float, eps_rad: float) -> tuple[float, ...]:
    phi = math.radians(latitude_deg)
    ic = _norm(mc + 180.0)

    def cusp(r_deg: float, start: float, end: float) -> float:
        r = math.radians(r_deg)
        num = math.cos(phi) * math.sin(r)
        den = (
            math.cos(phi) * math.cos(r) * math.cos(eps_rad)
            - math.sin(phi) * math.sin(eps_rad) * math.sin(math.radians(r_deg - theta_deg))
        )
        lam0 = _norm(math.degrees(math.atan2(num, den)))
        return _pick_in_arc((lam0, _norm(lam0 + 180.0)), start, end)

    c11 = cusp(theta_deg + 30.0, mc, asc)
    c12 = cusp(theta_deg + 60.0, mc, asc)
    c2 = cusp(theta_deg + 120.0, asc, ic)
    c3 = cusp(theta_deg + 150.0, asc, ic)
    return c11, c12, c2, c3


def _campanus(theta_deg: float, latitude_deg: float, asc: float,
              mc: float, eps_rad: float) -> tuple[float, ...]:
    phi = math.radians(latitude_deg)
    theta = math.radians(theta_deg)
    ic = _norm(mc + 180.0)

    def cusp(m_deg: float, start: float, end: float) -> float:
        m = math.radians(m_deg)
        c1 = (
            -math.cos(phi) * math.sin(m) * math.cos(theta)
            - math.cos(m) * math.sin(theta)
        )
        c2 = (
            -math.cos(phi) * math.sin(m) * math.sin(theta) * math.cos(eps_rad)
            + math.cos(m) * math.cos(theta) * math.cos(eps_rad)
            - math.sin(phi) * math.sin(m) * math.sin(eps_rad)
        )
        lam0 = _norm(math.degrees(math.atan2(-c1, c2)))
        return _pick_in_arc((lam0, _norm(lam0 + 180.0)), start, end)

    c11 = cusp(30.0, mc, asc)
    c12 = cusp(60.0, mc, asc)
    c2 = cusp(120.0, asc, ic)
    c3 = cusp(150.0, asc, ic)
    return c11, c12, c2, c3


def house_cusps(jd_ut1: float, jd_tt: float, latitude_deg: float,
                longitude_east_deg: float, system: str) -> HouseResult:
    """指定方式の 12 カスプを自作計算で返す。

    定義できない場合は例外ではなく cusps = None + 状態 UNDEFINED の
    結果を返す。別方式への自動フォールバックはしない。
    """
    if system not in HOUSE_SYSTEMS:
        raise ValueError(f"unknown house system: {system}")
    angles = chart_angles(jd_ut1, jd_tt, latitude_deg, longitude_east_deg)
    asc, mc = angles.ascendant_deg, angles.mc_deg
    if asc is None or mc is None:
        return HouseResult(
            system=system, cusps=None, ascendant_deg=asc, mc_deg=mc,
            status=CalculationStatus.UNDEFINED,
            notes=angles.notes + ("ASC が定義できないためカスプを計算できません",),
        )
    theta = angles.ramc_deg
    eps_rad = math.radians(angles.true_obliquity_deg)

    if system == "whole_sign":
        cusps = _whole_sign(asc)
    elif system == "equal":
        cusps = _equal(asc)
    elif system == "porphyry":
        cusps = _porphyry(asc, mc)
    elif system in ("placidus", "koch"):
        polar_limit = 90.0 - angles.true_obliquity_deg
        if abs(latitude_deg) >= polar_limit:
            return HouseResult(
                system=system, cusps=None, ascendant_deg=asc, mc_deg=mc,
                status=CalculationStatus.UNDEFINED,
                notes=(
                    f"極圏以高 (|緯度| >= 90° − ε = {polar_limit:.4f}°) では "
                    f"{system} は方式として定義不能です",
                ),
            )
        if system == "placidus":
            mid = _placidus(theta, latitude_deg, eps_rad)
        else:
            mid = _koch(theta, latitude_deg, mc, eps_rad)
        if mid is None:
            return HouseResult(
                system=system, cusps=None, ascendant_deg=asc, mc_deg=mc,
                status=CalculationStatus.UNDEFINED,
                notes=(f"{system}: カスプ点が周極のため半弧分割が定義できません",),
            )
        cusps = _assemble(asc, mc, *mid)
    elif system == "regiomontanus":
        cusps = _assemble(asc, mc, *_regiomontanus(theta, latitude_deg, asc, mc, eps_rad))
    elif system == "campanus":
        cusps = _assemble(asc, mc, *_campanus(theta, latitude_deg, asc, mc, eps_rad))
    else:  # pragma: no cover - HOUSE_SYSTEMS で検証済み
        raise AssertionError(system)
    return HouseResult(
        system=system, cusps=cusps, ascendant_deg=asc, mc_deg=mc,
        status=CalculationStatus.CALCULATED,
    )
