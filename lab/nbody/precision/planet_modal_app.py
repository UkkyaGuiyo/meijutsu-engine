"""フェーズ2 (惑星側) 積分の Modal 並列実行アプリ。

16 本 (8 バリアント × 2 方向) の独立積分をコンテナ並列で回す。
結果は Volume (meijutsu-gen-out) の /precision/<variant>_<dir>/ へ
置き、planet_spawn.py の collect で回収する。

使い方 (modal_work の run_via_proxy.py 経由):
  modal-venv/bin/python ../moon_diag/modal_work/run_via_proxy.py \
      planet_spawn.py spawn|status|collect
"""
import subprocess
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
STAGE_REPO = str(HERE / "stage" / "repo")

app = modal.App("meijutsu-precision")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.5.5", "scipy==1.18.1", "jplephem==2.24",
                 "numba==0.68.1")
    .add_local_dir(STAGE_REPO, "/repo")
)

gen_volume = modal.Volume.from_name("meijutsu-gen-out",
                                    create_if_missing=True)
REPO = "/repo"
WORKDIR = f"{REPO}/lab/nbody/precision"


@app.function(image=image, cpu=2, memory=4096, timeout=6 * 3600,
              max_containers=40, volumes={"/genout": gen_volume})
def run_one(variant: str, direction: str) -> dict:
    t0 = time.time()
    p = subprocess.run(
        [sys.executable, f"{WORKDIR}/planet_run.py", variant, direction],
        capture_output=True, text=True, cwd=WORKDIR)
    res = {"variant": variant, "direction": direction,
           "rc": p.returncode, "wall_s": time.time() - t0,
           "stdout_tail": p.stdout[-2000:], "stderr_tail": p.stderr[-2000:]}
    if p.returncode == 0:
        import shutil
        dest = Path("/genout") / "precision" / f"{variant}_{direction}"
        dest.mkdir(parents=True, exist_ok=True)
        for f in (f"planet_series_{variant}_{direction}.npz",
                  f"planet_result_{variant}_{direction}.json"):
            shutil.copy2(Path(WORKDIR) / f, dest / f)
        gen_volume.commit()
        res["volume_dir"] = str(dest)
    return res
