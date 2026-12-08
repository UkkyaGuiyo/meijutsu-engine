"""フェーズ3 (小惑星選定) 感度積分の Modal 並列実行アプリ。

候補プール71天体 × 2方向 + 対照2種 × 2方向 = 146本の独立積分を
コンテナ並列で回す。結果は Volume (meijutsu-gen-out) の
/asteroid/<tag>_<dir>/ へ置き、asteroid_spawn.py の collect で
回収する。planet_modal_app.py (フェーズ2惑星側) と同型の運用。
"""
import subprocess
import sys
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
STAGE_REPO = str(HERE / "stage_ast" / "repo")

app = modal.App("meijutsu-asteroid")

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
def run_one(tag: str, direction: str) -> dict:
    t0 = time.time()
    p = subprocess.run(
        [sys.executable, f"{WORKDIR}/asteroid_run.py", tag, direction],
        capture_output=True, text=True, cwd=WORKDIR)
    res = {"tag": tag, "direction": direction,
           "rc": p.returncode, "wall_s": time.time() - t0,
           "stdout_tail": p.stdout[-2000:],
           "stderr_tail": p.stderr[-2000:]}
    if p.returncode == 0:
        import shutil
        dest = Path("/genout") / "asteroid" / f"{tag}_{direction}"
        dest.mkdir(parents=True, exist_ok=True)
        for f in (f"asteroid_series_{tag}_{direction}.npz",
                  f"asteroid_result_{tag}_{direction}.json"):
            shutil.copy2(Path(WORKDIR) / f, dest / f)
        gen_volume.commit()
        res["volume_dir"] = str(dest)
    return res
