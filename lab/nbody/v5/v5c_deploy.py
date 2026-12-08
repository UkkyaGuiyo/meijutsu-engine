"""meijutsu-v5gen の再デプロイ (変種 C 用)。

stage/repo の v5_system.py に変種 C (ast24c) を追加したため、
Modal app を再デプロイしてイメージへ反映する。実行は moon_diag の
run_via_proxy.py 経由 (splice proxy):

  ~/workspace/tools/modal-venv/bin/python \
      ../moon_diag/modal_work/run_via_proxy.py v5c_deploy.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from v5_modal_app import app  # noqa: E402

if __name__ == "__main__":
    app.deploy()
    print("deployed meijutsu-v5gen")
