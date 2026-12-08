"""実験6 残りランの Modal 並列実行。

ローカル exp6_run.py をそのまま Modal の CPU コンテナで走らせる。
レイアウトはローカルと同一 (/repo/lab/nbody/..., /repo/src/...) を
イメージ内に再現し、exp6_run.py の相対パス解決をそのまま使う。

使い方 (modal_via_proxy.py 経由):
  python modal_via_proxy.py run modal_app.py -- pilot
  python modal_via_proxy.py run modal_app.py -- full
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
STAGE_REPO = str(HERE / "stage" / "repo")
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

app = modal.App("meijutsu-exp6")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.5.5", "scipy==1.18.1", "jplephem==2.24")
    .add_local_dir(STAGE_REPO, "/repo")
)

DIAG = "/repo/lab/nbody/moon_diag"


@app.function(image=image, cpu=2, memory=4096, timeout=4 * 3600,
              max_containers=4)
def run_exp6(model: str, scale: float, direction: str, span: float,
             max_step: float, tag: str) -> dict:
    cmd = [sys.executable, f"{DIAG}/exp6_run.py",
           "--model", model, "--scale", repr(scale),
           "--dir", direction, "--span", repr(span), "--tag", tag]
    if max_step:
        cmd += ["--max-step", repr(max_step)]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=DIAG)
    wall = time.time() - t0
    res = {"tag": tag, "rc": p.returncode, "wall_s": wall,
           "stdout_tail": p.stdout[-3000:], "stderr_tail": p.stderr[-3000:]}
    pj = Path(DIAG) / f"{tag}_partial.json"
    if pj.exists():
        res["result"] = json.loads(pj.read_text())
    sf = Path(DIAG) / f"{tag}_series.npz"
    if sf.exists():
        res["series"] = sf.read_bytes()
    return res


def _save(res: dict):
    tag = res["tag"]
    (OUT / f"{tag}_modal_result.json").write_text(json.dumps(
        {k: v for k, v in res.items() if k != "series"},
        ensure_ascii=False, indent=1))
    if "series" in res:
        (OUT / f"{tag}_series.npz").write_bytes(res["series"])
    r = res.get("result", {})
    print(f"== {tag}: rc={res['rc']} wall={res['wall_s']:.0f}s "
          f"steps={r.get('steps')} moon_max="
          f"{r.get('moon_6h', {}).get('max_arcsec')}")


@app.local_entrypoint()
def main(mode: str = "pilot"):
    if mode == "pilot":
        # ローカル exp6B_bwd (完了済み) の先頭 2000 日を同一条件で再現し、
        # ローカル系列との一致と Modal 側の速度を実測する。
        res = run_exp6.remote("freq", 0.9891886755127064, "bwd", 2000.0,
                              0.0, "modal_pilot_B_bwd_2000d")
        _save(res)
    elif mode == "full":
        jobs = [
            # (model, scale, dir, span, max_step, tag)
            ("freq", 0.9891904250411845, "bwd", 73048.0, 0.4,
             "exp6B_bwd_ctrl"),
            ("base", 1.0, "bwd", 20000.0, 0.0, "exp6A_bwd_55y"),
            ("base", 1.0, "bwd", 20000.0, 0.4, "exp6A_bwd_55y_ctrl"),
        ]
        calls = [run_exp6.spawn(*j) for j in jobs]
        for c in calls:
            _save(c.get())
    else:
        raise SystemExit(f"unknown mode {mode}")
