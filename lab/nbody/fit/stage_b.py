"""逆算構築レーン 段階B ドライバ: DE440 での最小実験 B1〜B4。

彼女の段階Bの設計 (notes/inverse_construction_elis_2026-12-07.md):
- B1 冥王星: 元期6状態のみ / B2: + 残余リング質量尺度
- B3 月: 地球相対6状態のみ / B4: + 実効散逸パラメータ一つ (τ_E)
- 各実験とも短弧 (現代中心の学習弧 + 両側に保留期間) と
  長弧 (600年の大半を学習弧、両端に保留期間) で実施する。
- 学習弧で推定し、保留期間ではパラメータを固定して再積分し、
  対 DE440 の地心黄経差 (最大・RMS、年代別) を測る。

実験ごとに stage_b_parts/<tag>.json へチェックポイントを書き、
既存のものは読み直してスキップする (再開可能)。黄経差の系列は
<tag>_series.npz に保存する。全結果は stage_b_results.json に集約。
"""
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fit_common as fc  # noqa: E402
import stage_b_common as sb  # noqa: E402
from meijutsu_engine.astronomy.ephemeris.model import (  # noqa: E402
    AU_KM, EPOCH_JD_TDB as EPOCH)


class ModalRunner:
    """Modal (app meijutsu-fit) への前方計算の委譲。

    ローカル VM は共有 1.5 CPU のため、長弧の有限差分 Jacobian を
    直列で回すと数時間かかる。推定器の反復制御はローカルに残し、
    前方計算だけをコンテナ並列へ出す。
    """

    def __init__(self):
        import modal
        self._fwd = modal.Function.from_name("meijutsu-fit",
                                              "forward_one")
        self._ev = modal.Function.from_name("meijutsu-fit", "eval_one")

    def map_forward(self, tasks):
        return [np.asarray(r) for r in self._fwd.map(tasks)]

    def map_eval(self, tasks):
        return [np.asarray(r) for r in self._ev.map(tasks)]

    def single_forward(self, task):
        return np.asarray(self._fwd.remote(task))

YEAR = sb.YEAR
PARTS = HERE / "stage_b_parts"
PARTS.mkdir(exist_ok=True)
SPAN = (2378497.0, 2597650.0)     # 1800-01-01 〜 2400-01-08

ARCS = {
    # arc: (train_lo_y, train_hi_y, step_days)
    "pluto_short": (-40.0, 40.0, 30.0),
    "pluto_long": (-175.0, 225.0, 30.0),
    "moon_short": (-20.0, 20.0, 2.0),
    "moon_long": (-175.0, 225.0, 5.0),
}

EXPS = [
    dict(tag="B1_short", body="pluto", arc="short", extra=None,
         max_iter=6),
    dict(tag="B2_short", body="pluto", arc="short", extra="ring",
         max_iter=6),
    dict(tag="B3_short", body="moon", arc="short", extra=None,
         max_iter=10),
    dict(tag="B4_short", body="moon", arc="short", extra="tau",
         max_iter=10),
    dict(tag="B1_long", body="pluto", arc="long", extra=None,
         max_iter=2),
    dict(tag="B2_long", body="pluto", arc="long", extra="ring",
         max_iter=2),
    dict(tag="B3_long", body="moon", arc="long", extra=None,
         max_iter=3),
    dict(tag="B4_long", body="moon", arc="long", extra="tau",
         max_iter=3),
]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------------------------------------------------------
# 全期間評価 (日次格子、対 DE440 地心黄経差)
# ---------------------------------------------------------------------------
def eval_offsets():
    """製品検証と同一の日次格子 (JD 2378497.0〜2597649.0、
    1800-01-01〜2400-01-08) の元期からのオフセット (日)。
    年数換算ではなく JD で定義する (元期は 2000 年なので
    +300 年では 2300 年までしか届かない)。"""
    jd = np.arange(SPAN[0], SPAN[1] + 0.5, 1.0)
    return jd - EPOCH


def evaluate_full(runner, refs, defs, x, tag):
    """モデルの全期間黄経差系列を返す/読み直す。refs は
    (jd, ref_e, ref_m, ref_p)。"""
    npz_path = PARTS / f"{tag}_series.npz"
    if npz_path.exists():
        z = np.load(npz_path)
        return z["dlon_moon"], z["dlon_pluto"]
    offsets = eval_offsets()
    fwd = offsets[offsets >= 0.0]
    bwd = offsets[offsets < 0.0]
    outs = runner.map_eval([(defs, list(x), fwd),
                            (defs, list(x), bwd)])
    pos = np.vstack([outs[1], outs[0]])       # bwd は昇順のまま
    jd, ref_e, ref_m, ref_p = refs
    assert len(jd) == len(offsets)
    dlon_moon, dlon_pluto = sb.dlon_series(
        pos[:, 0], pos[:, 1], pos[:, 2], ref_e, ref_m, ref_p)
    np.savez_compressed(npz_path, offsets=offsets, dlon_moon=dlon_moon,
                        dlon_pluto=dlon_pluto)
    return dlon_moon, dlon_pluto


def arc_regions(arc_key):
    lo_y, hi_y, _step = ARCS[arc_key]
    lo_jd, hi_jd = EPOCH + lo_y * YEAR, EPOCH + hi_y * YEAR
    return {
        "train": (lo_jd, hi_jd + 1.0),
        "holdout_past": (SPAN[0], lo_jd),
        "holdout_future": (hi_jd + 1.0, SPAN[1]),
        "all": SPAN,
    }


def stats_block(jd, dlon, arc_key):
    out = {"centuries": sb.region_stats(jd, dlon, sb.CENTURY_REGIONS),
           "arcs": sb.region_stats(jd, dlon, arc_regions(arc_key))}
    out["all"] = out["arcs"]["all"]
    return out


# ---------------------------------------------------------------------------
# 個別実験
# ---------------------------------------------------------------------------
def run_experiment(system, runner, eph, refs, cfg, base_series):
    tag = cfg["tag"]
    part_path = PARTS / f"{tag}.json"
    if part_path.exists():
        log(f"{tag}: 既存結果を読み直す")
        return json.loads(part_path.read_text())
    body = cfg["body"]
    arc_key = f"{body}_{cfg['arc']}"
    lo_y, hi_y, step = ARCS[arc_key]
    offsets_tr = np.arange(lo_y * YEAR, hi_y * YEAR + 0.5 * step, step)
    jd_tr = EPOCH + offsets_tr
    if body == "pluto":
        defs = sb.yb_param_defs(system, sb.PLUTO_I, "pluto",
                                pos_scale=1e-7, vel_scale=1e-10)
        spec = [(sb.PLUTO_I, "ssb")]
        target = sb.de440_target(eph, "pluto_ssb", jd_tr)
    else:
        defs = sb.yb_param_defs(system, sb.MOON_I, "moon_rel",
                                pos_scale=1e-8, vel_scale=1e-9)
        spec = [(sb.MOON_I, "rel")]
        target = sb.de440_target(eph, "moon_rel", jd_tr)
    if cfg["extra"] == "ring":
        defs = defs + [sb.ring_param_def()]
    elif cfg["extra"] == "tau":
        defs = defs + [sb.tau_param_def()]

    est = sb.EstimatorB(system, defs, offsets_tr, spec, target,
                        runner=runner)
    r0 = est.residuals(np.zeros(len(defs)))
    rms0_km = float(np.sqrt(np.mean(r0 ** 2)) * AU_KM)
    log(f"{tag}: 学習弧 {len(offsets_tr)} 時刻、初期 RMS {rms0_km:.3f} km、"
        f"推定開始 (max_iter={cfg['max_iter']})")
    t0 = time.time()
    x, hist = est.solve(np.zeros(len(defs)), max_iter=cfg["max_iter"],
                        verbose=True)
    fit_seconds = time.time() - t0
    r1 = est.residuals(x)
    rms1_km = float(np.sqrt(np.mean(r1 ** 2)) * AU_KM)
    fitted = {d["name"]: d["ref"] + d["scale"] * float(xi)
              for d, xi in zip(defs, x)}
    log(f"{tag}: 推定完了 {fit_seconds:.0f} s、RMS {rms0_km:.3f} -> "
        f"{rms1_km:.3f} km、全期間評価へ")
    dlon_moon, dlon_pluto = evaluate_full(runner, refs, defs, x, tag)
    jd = refs[0]
    series = dlon_pluto if body == "pluto" else dlon_moon
    base = base_series[body]
    st_fit = stats_block(jd, series, arc_key)
    st_base = stats_block(jd, base, arc_key)
    removed = {}
    for grp in ("arcs", "centuries"):
        removed[grp] = {}
        for name, v in st_fit[grp].items():
            b = st_base[grp][name]
            removed[grp][name] = {
                "max_removed_arcsec":
                    b["max_abs_arcsec"] - v["max_abs_arcsec"],
                "rms_removed_arcsec":
                    b["rms_arcsec"] - v["rms_arcsec"],
            }
    result = {
        "tag": tag, "body": body, "arc": cfg["arc"], "extra": cfg["extra"],
        "train_offsets_years": [lo_y, hi_y],
        "train_step_days": step, "train_epochs": int(len(offsets_tr)),
        "fit_seconds": fit_seconds, "n_forward_evals": est.n_eval,
        "history": hist,
        "train_rms_km_before": rms0_km, "train_rms_km_after": rms1_km,
        "fitted_x": [float(v) for v in x],
        "fitted_physical": fitted,
        "stats_fitted": st_fit, "stats_base": st_base,
        "removed": removed,
    }
    part_path.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    log(f"{tag}: 保存完了")
    return result


def main():
    t_start = time.time()
    system = sb.V5CSystem()
    log(f"系の構築完了 (n={system.n})、self_check: {system.self_check()}")
    eph = sb.load_eph()
    offsets = eval_offsets()
    jd = EPOCH + offsets
    ref_path = PARTS / "de440_ref_eval.npz"
    if ref_path.exists():
        z = np.load(ref_path)
        refs = (z["jd"], z["ref_e"], z["ref_m"], z["ref_p"])
        log("DE440 評価参照を読み直した")
    else:
        log("DE440 評価参照を計算する (日次・全期間)")
        ref_e = mc_de440(eph, "earth", jd)
        ref_m = mc_de440(eph, "moon", jd)
        ref_p = mc_de440(eph, "pluto_barycenter", jd)
        np.savez_compressed(ref_path, jd=jd, ref_e=ref_e, ref_m=ref_m,
                            ref_p=ref_p)
        refs = (jd, ref_e, ref_m, ref_p)
        log("DE440 評価参照を保存した")

    if os.environ.get("STAGE_B_RUNNER", "modal") == "local":
        runner = sb.LocalRunner(system, max_workers=2)
        log("runner: ローカルプール")
    else:
        runner = ModalRunner()
        log("runner: Modal (meijutsu-fit)")
    # ベース (無推定) の全期間系列
    log("ベース (変種Cそのまま) の全期間評価")
    base_moon, base_pluto = evaluate_full(runner, refs, [], [], "base")
    base_series = {"moon": base_moon, "pluto": base_pluto}
    base_stats = {
        b: stats_block(jd, s, f"{b}_long")
        for b, s in base_series.items()}
    log(f"ベース: 月 max {base_stats['moon']['all']['max_abs_arcsec']:.3f}\" "
        f"冥王星 max {base_stats['pluto']['all']['max_abs_arcsec']:.3f}\"")

    results = {"base": {"stats": base_stats}}
    for cfg in EXPS:
        results[cfg["tag"]] = run_experiment(
            system, runner, eph, refs, cfg, base_series)
        (HERE / "stage_b_results.json").write_text(json.dumps(
            results, ensure_ascii=False, indent=1))
        log(f"集約を更新した ({cfg['tag']} まで)")

    # 月の残差分解 (ベース + B3/B4 の各弧)
    log("月の残差分解")
    years = offsets / YEAR
    decomp = {}
    for tag in ("base", "B3_short", "B4_short", "B3_long", "B4_long"):
        z = np.load(PARTS / f"{tag}_series.npz")
        d = z["dlon_moon"]
        arc_key = "moon_long" if tag.endswith("long") else "moon_short"
        regs = arc_regions(arc_key)
        entry = {"full": sb.decompose_moon(years, d)}
        for name in ("train", "holdout_past", "holdout_future"):
            lo, hi = regs[name]
            sel = (jd >= lo) & (jd < hi)
            entry[name] = sb.decompose_moon(years[sel], d[sel])
        decomp[tag] = entry
    results["moon_decomposition"] = decomp
    (HERE / "stage_b_results.json").write_text(json.dumps(
        results, ensure_ascii=False, indent=1))
    if hasattr(runner, "shutdown"):
        runner.shutdown()
    log(f"全実験完了 ({time.time() - t_start:.0f} s)")


def mc_de440(eph, key, jd):
    return sb.mc.de440_ssb(eph, key, jd)


if __name__ == "__main__":
    main()
