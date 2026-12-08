"""meijutsu-fit のデプロイ。

実行は moon_diag の run_via_proxy.py 経由 (splice proxy):
  ~/workspace/meijutsu-engine/.venv/bin/python \
      ../moon_diag/modal_work/run_via_proxy.py fit_deploy.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from fit_modal_app import app  # noqa: E402

if __name__ == "__main__":
    app.deploy()
    print("deployed meijutsu-fit")
