"""逆算構築レーン段階B の Modal 並列実行アプリ。

前方計算 (有限差分の各列・GN の試行・全期間評価) をコンテナ
並列で回す。ローカル VM は共有 1.5 CPU のため、直列では段階Bの
長弧 Jacobian だけで数時間かかる。推定器の反復制御はローカル
(stage_b.py) に残し、前方計算だけをここへ出す。

使い方: fit_deploy.py で deploy した後、stage_b.py が
modal.Function.from_name("meijutsu-fit", ...) で使う。
"""
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
STAGE_REPO = str(HERE / "stage" / "repo")

app = modal.App("meijutsu-fit")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("numpy==2.5.5", "scipy==1.18.1", "jplephem==2.24",
                 "numba==0.68.1")
    .add_local_dir(STAGE_REPO, "/repo")
)

WORKDIR = "/repo/lab/nbody/fit"


@app.function(image=image, cpu=2, memory=8192, timeout=3600,
              max_containers=40)
def forward_one(task):
    import sys
    sys.path.insert(0, WORKDIR)
    import fit_remote
    return fit_remote.forward_one(task)


@app.function(image=image, cpu=2, memory=8192, timeout=3600,
              max_containers=40)
def eval_one(task):
    import sys
    sys.path.insert(0, WORKDIR)
    import fit_remote
    return fit_remote.eval_one(task)
