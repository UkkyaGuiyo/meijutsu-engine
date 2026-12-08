"""段階A: 推定器の検証 (合成観測からの回収試験)。

設計 (notes/inverse_construction_elis_2026-12-07.md の実施順序 A):
自作暦から合成観測 (真値 = 現行解そのもの、雑音なし) を作り、
  (1) 故意にずらした冥王星の元期 6 状態
  (2) 故意にずらした月の地球相対 6 状態
  (3) 故意に誤らせた残余リング質量尺度 (真値 1.00 に対し 1.30)
を推定器 v1 で回収できるか試験する。

併せて、冥王星と月について感度行列 H による一次近似の天井評価
(r − HΔp の時刻別残存) を出す。一次で消し切れる分と残る分の
切り分けが、段階B (DE440 での最小実験) の予行になる。

出力: stage_a_results.json。製品コード・データは変更しない。
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit_common as fc  # noqa: E402
from estimator import (  # noqa: E402
    Estimator, linear_ceiling, ring_parameter, yb_parameters)
from meijutsu_engine.astronomy.ephemeris.model import AU_KM  # noqa: E402

ARCSEC = 206264.80624709636


def physical_errors(params, x_hat):
    """回収誤差を物理単位で返す (真値は x = 0)。"""
    out = []
    for p, xi in zip(params, x_hat):
        err = p.scale * float(xi)
        out.append({"name": p.name, "error_physical": err,
                    "error_km": err * AU_KM if "pos" in p.name else None,
                    "error_km_per_day": err * AU_KM if "vel" in p.name
                    else None})
    return out


def run_fit(system, label, params, offsets, spec, x_start):
    print(f"[{label}] target 生成 (真値 = 現行解)", flush=True)
    n_res = len(offsets) * 3 * len(spec)
    est = Estimator(system, params, offsets, spec, target=np.zeros(n_res))
    est.target = est.forward(np.zeros(len(params)))
    t0 = time.time()
    x_hat, history = est.solve(np.array(x_start, dtype=float))
    dt = time.time() - t0
    errs = physical_errors(params, x_hat)
    max_pos_err_km = max(
        (abs(e["error_km"]) for e in errs if e["error_km"] is not None),
        default=None)
    result = {
        "label": label,
        "n_obs_epochs": len(offsets),
        "n_residuals": len(est.target),
        "x_start": [float(v) for v in x_start],
        "x_hat": [float(v) for v in x_hat],
        "injected_physical": [
            {"name": p.name, "value": p.scale * float(xs)}
            for p, xs in zip(params, x_start)],
        "recovery_errors": errs,
        "max_pos_error_km": max_pos_err_km,
        "history": history,
        "final_rms_km": history[-1]["rms_au"] * AU_KM,
        "n_forward_evals": est.n_eval,
        "seconds": dt,
    }
    print(f"[{label}] 完了: 最終 RMS = {result['final_rms_km']:.3e} km, "
          f"反復 {len(history) - 1} 回, {dt:.0f} 秒", flush=True)
    for e in errs:
        print(f"    {e['name']}: 回収誤差 {e['error_physical']:+.3e}",
              flush=True)
    return est, x_hat, result


def ceiling_stats(est, x_start, directions, distances):
    """一次近似の天井: 残存 r − HΔp の時刻別統計。

    directions: (S, 3) 観測方向の単位ベクトル (角度換算の基準)、
    distances: (S,) 観測者からの距離 (AU)。
    """
    dx, leftover, _H = linear_ceiling(est, np.array(x_start, dtype=float))
    S = len(est.offsets)
    lo = leftover.reshape(S, 3)
    norms_km = np.linalg.norm(lo, axis=1) * AU_KM
    along = np.einsum("ij,ij->i", lo, directions)
    perp = lo - along[:, None] * directions
    perp_arcsec = np.linalg.norm(perp, axis=1) / distances * ARCSEC
    k = int(np.argmax(norms_km))
    return {
        "linear_step_x": [float(v) for v in dx],
        "leftover_max_km": float(norms_km.max()),
        "leftover_rms_km": float(np.sqrt((norms_km ** 2).mean())),
        "leftover_perp_max_arcsec": float(perp_arcsec.max()),
        "leftover_perp_rms_arcsec": float(np.sqrt((perp_arcsec ** 2).mean())),
        "worst_epoch_offset_days": float(est.offsets[k]),
        "start_residual_max_km": None,  # 後で埋める
    }


def save(results):
    (HERE / "stage_a_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1))


def main():
    system = fc.FitSystem()
    print("self_check:", system.self_check(), flush=True)
    results = {"self_check": system.self_check()}
    save(results)

    # ---- (1) 冥王星の元期 6 状態 ----------------------------------
    params_p = yb_parameters(system, fc.PLUTO_I, "pluto",
                             pos_scale=1e-7, vel_scale=1e-10)
    off_p = fc.make_offsets(8, 25.0)
    spec_p = [(fc.PLUTO_I, "ssb")]
    x_p = [1.0, -2.0, 0.5, 2.0, 1.0, -1.0]
    est_p, _xh, res_p = run_fit(system, "pluto_state", params_p, off_p,
                                spec_p, x_p)
    results["pluto_state"] = res_p
    save(results)

    # 天井評価 (冥王星): 方向・距離は真値の地心ベクトルから
    series = fc.integrate_series(system.rhs, system.yb_base, off_p)
    pos_s = fc.ssb_positions(series, system)
    geo = pos_s[:, fc.PLUTO_I] - pos_s[:, fc.EARTH_I]
    dist = np.linalg.norm(geo, axis=1)
    ceil_p = ceiling_stats(est_p, x_p, geo / dist[:, None], dist)
    r_start = est_p.forward(np.array(x_p)) - est_p.target
    ceil_p["start_residual_max_km"] = float(
        np.linalg.norm(r_start.reshape(-1, 3), axis=1).max() * AU_KM)
    results["pluto_ceiling"] = ceil_p
    save(results)
    print(f"[pluto ceiling] 一次残存 max = {ceil_p['leftover_max_km']:.3e} km "
          f"({ceil_p['leftover_perp_max_arcsec']:.3e} arcsec), "
          f"開始残差 max = {ceil_p['start_residual_max_km']:.1f} km",
          flush=True)

    # ---- (2) 月の地球相対 6 状態 ------------------------------------
    params_m = yb_parameters(system, fc.MOON_I, "moon_rel",
                             pos_scale=1e-8, vel_scale=1e-9)
    off_m = fc.make_offsets(2, 1.0)
    spec_m = [(fc.MOON_I, "rel")]
    x_m = [1.0, -0.7, 0.4, 0.6, 1.0, -0.3]
    est_m, _xh, res_m = run_fit(system, "moon_state", params_m, off_m,
                                spec_m, x_m)
    results["moon_state"] = res_m
    save(results)

    series = fc.integrate_series(system.rhs, system.yb_base, off_m)
    rel = fc.b_positions(series, system)[:, fc.MOON_I]
    dist = np.linalg.norm(rel, axis=1)
    ceil_m = ceiling_stats(est_m, x_m, rel / dist[:, None], dist)
    r_start = est_m.forward(np.array(x_m)) - est_m.target
    ceil_m["start_residual_max_km"] = float(
        np.linalg.norm(r_start.reshape(-1, 3), axis=1).max() * AU_KM)
    results["moon_ceiling"] = ceil_m
    save(results)
    print(f"[moon ceiling] 一次残存 max = {ceil_m['leftover_max_km']:.3e} km "
          f"({ceil_m['leftover_perp_max_arcsec']:.3e} arcsec), "
          f"開始残差 max = {ceil_m['start_residual_max_km']:.1f} km",
          flush=True)

    # ---- (3) 残余リング質量尺度 ------------------------------------
    params_r = [ring_parameter(fd_step=2.0)]
    off_r = fc.make_offsets(40, 90.0)
    spec_r = [(fc.PLUTO_I, "ssb"), (fc.NEPTUNE_I, "ssb")]
    _est, x_hat_r, res_r = run_fit(system, "ring_scale", params_r, off_r,
                                   spec_r, [30.0])
    res_r["recovered_scale"] = 1.0 + 0.01 * float(x_hat_r[0])
    results["ring_scale"] = res_r
    save(results)
    print(f"[ring] 回収した尺度 = {res_r['recovered_scale']:.8f} "
          f"(真値 1.0、開始 1.30)", flush=True)
    print("stage_a_results.json を書きました", flush=True)


if __name__ == "__main__":
    main()
