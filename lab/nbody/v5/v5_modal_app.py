"""フェーズ4 製品候補生成の Modal 並列実行アプリ。

変種 (ast30 / ast64) × 方向 (fwd / bwd) の 4 本の独立積分を
コンテナ並列で回す。結果は Volume (meijutsu-gen-out) の
/v5/<variant>_<dir>/ へ置き、v5_spawn.py の collect で回収する。

使い方 (modal_work の run_via_proxy.py 経由で deploy):
  modal-venv/bin/python ../moon_diag/modal_work/run_via_proxy.py \
      v5_deploy.py
"""
import subprocess
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
STAGE_REPO = str(HERE / "stage" / "repo")

app = modal.App("meijutsu-v5gen")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.5.5", "scipy==1.18.1", "jplephem==2.24",
                 "numba==0.68.1")
    .add_local_dir(STAGE_REPO, "/repo")
)

gen_volume = modal.Volume.from_name("meijutsu-gen-out",
                                    create_if_missing=True)
REPO = "/repo"
WORKDIR = f"{REPO}/lab/nbody/v5"


@app.function(image=image, cpu=2, memory=8192, timeout=6 * 3600,
              max_containers=40, volumes={"/genout": gen_volume})
def run_one(variant: str, direction: str) -> dict:
    t0 = time.time()
    p = subprocess.run(
        [sys.executable, f"{WORKDIR}/v5_run.py", variant, direction],
        capture_output=True, text=True, cwd=WORKDIR)
    res = {"variant": variant, "direction": direction,
           "rc": p.returncode, "wall_s": time.time() - t0,
           "stdout_tail": p.stdout[-3000:], "stderr_tail": p.stderr[-3000:]}
    if p.returncode == 0:
        import shutil
        dest = Path("/genout") / "v5" / f"{variant}_{direction}"
        dest.mkdir(parents=True, exist_ok=True)
        copied = []
        for f in (f"samples_v5{variant}_{direction}.npz",
                  f"moon_series_v5{variant}_{direction}.npz",
                  f"validation_v5{variant}_partial_{direction}.json"):
            src = Path(WORKDIR) / f
            if src.exists():
                shutil.copy2(src, dest / f)
                copied.append(f)
        gen_volume.commit()
        res["volume_dir"] = str(dest)
        res["volume_files"] = copied
    return res
