"""v0.45.0 製品生成の Modal 並列ハーネス。

構成:
- run_cmd: ステージ済みリポジトリ (/repo) 内の任意の Python スクリプトを
  1 コンテナで実行し、指定した出力ファイルのバイト列を返す。
  生成積分は方向ごとに独立なので fwd / bwd を 2 コンテナ並列にする。
- run_shard: 製品検証 (219,153 時刻) を N シャードに分散する。

使い方 (modal_via_proxy.py 経由):
  python modal_via_proxy.py run gen_app.py --mode bench
  python modal_via_proxy.py run gen_app.py --mode gen --script lab/nbody/v4/v4_run.py
  python modal_via_proxy.py run gen_app.py --mode val --shards 16
"""
import subprocess
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
STAGE_REPO = str(HERE / "stage" / "repo")
OUT = HERE / "out_gen"
OUT.mkdir(exist_ok=True)

app = modal.App("meijutsu-gen")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.5.5", "scipy==1.18.1", "jplephem==2.24")
    .add_local_dir(STAGE_REPO, "/repo")
)

REPO = "/repo"

# 生成サンプル (~70MB 級) は関数の戻り値では返さず Volume 経由で回収する
gen_volume = modal.Volume.from_name("meijutsu-gen-out", create_if_missing=True)


@app.function(image=image, cpu=2, memory=4096, timeout=6 * 3600,
              max_containers=40,
              volumes={"/genout": gen_volume})
def run_cmd(argv: list, fetch: list, cwd: str = REPO,
            vol_copy: list = None) -> dict:
    if argv and not argv[0].startswith("/"):
        argv = [str(Path(REPO) / argv[0])] + list(argv[1:])
    workdir = cwd if cwd.startswith("/") else str(Path(REPO) / cwd)
    t0 = time.time()
    p = subprocess.run([sys.executable] + argv, capture_output=True,
                       text=True, cwd=workdir)
    res = {"rc": p.returncode, "wall_s": time.time() - t0,
           "stdout_tail": p.stdout[-4000:], "stderr_tail": p.stderr[-4000:],
           "files": {}}
    for f in fetch:
        fp = Path(f) if f.startswith("/") else Path(REPO) / f
        if fp.exists():
            res["files"][f] = fp.read_bytes()
    if vol_copy:
        import glob as glob_mod
        import shutil
        dest = Path("/genout") / Path(argv[0]).stem
        dest.mkdir(parents=True, exist_ok=True)
        copied = []
        for pat in vol_copy:
            for src in glob_mod.glob(
                    str(Path(REPO) / pat) if not pat.startswith("/")
                    else pat):
                shutil.copy2(src, dest / Path(src).name)
                copied.append(str(dest / Path(src).name))
        gen_volume.commit()
        res["volume_files"] = copied
    return res


@app.function(image=image, cpu=2, memory=4096, timeout=3600,
              max_containers=40)
def run_shard(shards: int, index: int) -> dict:
    out = f"/tmp/shard_{index}.json"
    argv = ["lab/nbody/v3/validate_shard.py", "--shards", str(shards),
            "--index", str(index),
            "--data", "src/meijutsu_engine/astronomy/ephemeris/data/"
                      "planets_v3.zip",
            "--out", out]
    t0 = time.time()
    p = subprocess.run([sys.executable] + argv, capture_output=True,
                       text=True, cwd=REPO)
    res = {"index": index, "rc": p.returncode, "wall_s": time.time() - t0,
           "stdout_tail": p.stdout[-2000:], "stderr_tail": p.stderr[-2000:]}
    fp = Path(out)
    if fp.exists():
        res["shard"] = fp.read_text()
    return res


def _save_cmd(name: str, res: dict):
    import json
    meta = {k: v for k, v in res.items() if k != "files"}
    (OUT / f"{name}.json").write_text(
        __import__("json").dumps(meta, ensure_ascii=False, indent=1))
    for f, b in res.get("files", {}).items():
        dest = OUT / name / Path(f).name
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(b)
    print(f"== {name}: rc={res['rc']} wall={res['wall_s']:.0f}s")


@app.local_entrypoint()
def main(mode: str = "bench", script: str = "", shards: int = 16):
    if mode == "bench":
        # Bench A: 生成 RHS (exp1_relative.make_rhs_b, dynamics2) の
        # 条件A (rtol=3e-14) 積分速度。exp6_run base は v3_run と
        # 同一 RHS・同一 6h サンプリングを行う代理測定。
        a = run_cmd.spawn(
            ["lab/nbody/moon_diag/exp6_run.py", "--model", "base",
             "--scale", "1.0", "--dir", "fwd", "--span", "7305",
             "--tag", "modal_benchA_gen"],
            ["lab/nbody/moon_diag/modal_benchA_gen_partial.json",
             "lab/nbody/moon_diag/modal_benchA_gen_series.npz"])
        # Bench B: 検証シャード 1 個 (16 分割の 1 つ)
        b = run_shard.spawn(shards, 0)
        ra = a.get()
        _save_cmd("benchA_gen_fwd20y", ra)
        rb = b.get()
        (OUT / "benchB_shard0.json").write_text(rb.get("shard", "{}"))
        print(f"== benchB shard0: rc={rb['rc']} wall={rb['wall_s']:.0f}s")
        if rb["rc"] != 0:
            print(rb["stderr_tail"])
    elif mode == "gen":
        # 生成積分: fwd / bwd を 2 コンテナ並列。出力は Volume へ。
        # 回収: modal volume get meijutsu-gen-out /<script-stem>/ .
        assert script, "--script が必要"
        sdir = str(Path(script).parent)
        calls = []
        for d in ("fwd", "bwd"):
            calls.append(run_cmd.spawn(
                [script, d], [], sdir,
                [f"{sdir}/samples_*_{d}.npz",
                 f"{sdir}/validation_*_partial_{d}.json",
                 f"{sdir}/generation_*.json"]))
        for c in calls:
            r = c.get()
            print(f"rc={r['rc']} wall={r['wall_s']:.0f}s "
                  f"volume={r.get('volume_files')}")
            print(r["stdout_tail"])
            if r["rc"] != 0:
                print(r["stderr_tail"])
    elif mode == "val":
        calls = [run_shard.spawn(shards, i) for i in range(shards)]
        import json
        merged = {}
        for c in calls:
            r = c.get()
            assert r["rc"] == 0, r["stderr_tail"]
            s = json.loads(r["shard"])
            for body, st in s["bodies"].items():
                m = merged.setdefault(body, {
                    "n": 0, "max_abs_dlon_arcsec": 0.0, "sum_dlon": 0.0,
                    "sumsq_dlon": 0.0, "max_abs_dlat_arcsec": 0.0})
                m["n"] += st["n"]
                m["sum_dlon"] += st["sum_dlon"]
                m["sumsq_dlon"] += st["sumsq_dlon"]
                m["max_abs_dlon_arcsec"] = max(
                    m["max_abs_dlon_arcsec"], st["max_abs_dlon_arcsec"])
                m["max_abs_dlat_arcsec"] = max(
                    m["max_abs_dlat_arcsec"], st["max_abs_dlat_arcsec"])
        for body, m in merged.items():
            m["mean_arcsec"] = m["sum_dlon"] / m["n"]
            m["rms_arcsec"] = (m["sumsq_dlon"] / m["n"]) ** 0.5
            print(f"{body:8s} max {m['max_abs_dlon_arcsec']:9.4f}\" "
                  f"rms {m['rms_arcsec']:.4f}\"")
        (OUT / "validation_merged.json").write_text(
            json.dumps(merged, indent=1))
    else:
        raise SystemExit(f"unknown mode {mode}")
