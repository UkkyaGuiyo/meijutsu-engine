"""歳差 (Phase 0): IAU 2006 (P03) 歳差。

係数出典: Capitaine, Wallace & Chapront 2003 および Capitaine & Wallace
2006 の P03 多項式。IAU SOFA の iauP06e / iauPfw06 実装に掲載された
係数と同一であることを機械照合した (2026-12-06)。

歳差行列は Fukushima-Williams 角度 (γ̄, φ̄, ψ̄, ε_A) から
P = Rx(−ε_A) · Rz(−ψ̄) · Rx(φ̄) · Rz(γ̄)
で構成する。これは SOFA の iauPmat06 と数値的に一致する (検証テスト
参照)。FW 角度にはフレームバイアスの定数項 (γ̄ の −0.052928 秒角等) が
含まれており、したがって本行列は SOFA の定義する IAU 2006 歳差行列
そのものである。古典角 (ψ_A, ω_A, χ_A, ζ_A, θ_A, z_A, p_A) も
多項式関数として提供する。

E.L.I.S. 調査 #19 §5.4 の注意: 黄経へ歳差量を単純加算する方式は採らない。
座標変換は本行列で行う。
"""
from __future__ import annotations

from dataclasses import dataclass

from ._matrix import Matrix3, mat_mul, rx, rz
from .obliquity import DAS2R, EPS0_ARCSEC, mean_obliquity_arcsec

# 古典角の多項式係数 (秒角、T の昇冪)。出典: SOFA iauP06e / P03。
_PSIA_COEFFS = (0.0, 5038.481507, -1.0790069, -0.00114045, 0.000132851, -0.0000000951)
_OMA_OFFSET_COEFFS = (0.0, -0.025754, 0.0512623, -0.00772503, -0.000000467, 0.0000003337)
_CHIA_COEFFS = (0.0, 10.556403, -2.3814292, -0.00121197, 0.000170663, -0.0000000560)
_ZETA_A_COEFFS = (2.650545, 2306.083227, 0.2988499, 0.01801828, -0.000005971, -0.0000003173)
_Z_A_COEFFS = (-2.650545, 2306.077181, 1.0927348, 0.01826837, -0.000028596, -0.0000002904)
_THETA_A_COEFFS = (0.0, 2004.191903, -0.4294934, -0.04182264, -0.000007089, -0.0000001274)
_P_A_COEFFS = (0.0, 5028.796195, 1.1054348, 0.00007964, -0.000023857, -0.0000000383)

# Fukushima-Williams 角度 (バイアス込み) の多項式係数。出典: SOFA iauPfw06 / P03。
_FW_GAMMA_COEFFS = (-0.052928, 10.556378, 0.4932044, -0.00031238, -0.000002788, 0.0000000260)
_FW_PHI_COEFFS = (84381.412819, -46.811016, 0.0511268, 0.00053289, -0.000000440, -0.0000000176)
_FW_PSI_COEFFS = (-0.041775, 5038.481484, 1.5584175, -0.00018522, -0.000026452, -0.0000000148)


def _poly(coeffs: tuple[float, ...], t: float) -> float:
    v = 0.0
    for c in reversed(coeffs):
        v = v * t + c
    return v


@dataclass(frozen=True)
class PrecessionAngles:
    """IAU 2006 古典歳差角 (すべて秒角)。t は TT のユリウス世紀。"""

    psia_arcsec: float    # ψ_A: 黄道沿いの歳差
    oma_arcsec: float     # ω_A: J2000.0 黄道に対する平均赤道の傾き
    chia_arcsec: float    # χ_A: 黄道沿いの歳差 (当期黄道上)
    zeta_a_arcsec: float  # ζ_A
    theta_a_arcsec: float # θ_A
    z_a_arcsec: float     # z_A
    p_a_arcsec: float     # p_A: 一般歳差 (黄経)
    epsa_arcsec: float    # ε_A: 平均黄道傾斜角

    @property
    def psia_rad(self) -> float:
        return self.psia_arcsec * DAS2R

    @property
    def oma_rad(self) -> float:
        return self.oma_arcsec * DAS2R

    @property
    def chia_rad(self) -> float:
        return self.chia_arcsec * DAS2R

    @property
    def epsa_rad(self) -> float:
        return self.epsa_arcsec * DAS2R


def precession_angles(t: float) -> PrecessionAngles:
    """IAU 2006 古典歳差角を返す。"""
    return PrecessionAngles(
        psia_arcsec=_poly(_PSIA_COEFFS, t),
        oma_arcsec=EPS0_ARCSEC + _poly(_OMA_OFFSET_COEFFS, t),
        chia_arcsec=_poly(_CHIA_COEFFS, t),
        zeta_a_arcsec=_poly(_ZETA_A_COEFFS, t),
        theta_a_arcsec=_poly(_THETA_A_COEFFS, t),
        z_a_arcsec=_poly(_Z_A_COEFFS, t),
        p_a_arcsec=_poly(_P_A_COEFFS, t),
        epsa_arcsec=mean_obliquity_arcsec(t),
    )


@dataclass(frozen=True)
class FukushimaWilliamsAngles:
    """Fukushima-Williams 角度 (ラジアン、フレームバイアス込み)。"""

    gamma_rad: float  # γ̄
    phi_rad: float    # φ̄
    psi_rad: float    # ψ̄
    epsa_rad: float   # ε_A


def fukushima_williams_angles(t: float) -> FukushimaWilliamsAngles:
    """IAU 2006 Fukushima-Williams 角度を返す (SOFA iauPfw06 と同一)。"""
    return FukushimaWilliamsAngles(
        gamma_rad=_poly(_FW_GAMMA_COEFFS, t) * DAS2R,
        phi_rad=_poly(_FW_PHI_COEFFS, t) * DAS2R,
        psi_rad=_poly(_FW_PSI_COEFFS, t) * DAS2R,
        epsa_rad=mean_obliquity_arcsec(t) * DAS2R,
    )


def precession_matrix(t: float) -> Matrix3:
    """IAU 2006 歳差行列 (J2000.0 の平均赤道・分点 → 当期の平均赤道・分点)。

    P = Rx(−ε_A) · Rz(−ψ̄) · Rx(φ̄) · Rz(γ̄) (SOFA iauFw2m の構成)。
    列ベクトル v に対し v_date = P · v_j2000。
    """
    fw = fukushima_williams_angles(t)
    return mat_mul(
        rx(-fw.epsa_rad),
        mat_mul(rz(-fw.psi_rad), mat_mul(rx(fw.phi_rad), rz(fw.gamma_rad))),
    )
