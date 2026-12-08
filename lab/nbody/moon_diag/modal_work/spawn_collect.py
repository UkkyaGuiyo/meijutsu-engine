"""実験6 3ランを Modal へ spawn し、call ID を記録してから回収する。

前回の教訓: ローカル driver が長時間ブロックすると実行セッションごと
SIGTERM で落とされるため、本スクリプトは nohup で自律動作させる。
call ID は spawn 直後に calls.json へ書き出す (回収不能の再発防止)。
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import modal_app  # noqa: E402

JOBS = [
    ("freq", 0.9891904250411845, "bwd", 73048.0, 0.4, "exp6B_bwd_ctrl"),
    ("base", 1.0, "bwd", 20000.0, 0.0, "exp6A_bwd_55y"),
    ("base", 1.0, "bwd", 20000.0, 0.4, "exp6A_bwd_55y_ctrl"),
]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def main():
    with modal_app.app.run():
        calls = {}
        for job in JOBS:
            call = modal_app.run_exp6.spawn(*job)
            calls[job[5]] = call.object_id
            log(f"spawned {job[5]} call_id={call.object_id}")
        (HERE / "calls.json").write_text(json.dumps(calls, indent=1))
        pending = dict(calls)
        while pending:
            for tag in list(pending):
                fc = modal.FunctionCall.from_id(pending[tag])
                try:
                    res = fc.get(timeout=0)
                except Exception as e:
                    if type(e).__name__ == "TimeoutError":
                        continue
                    log(f"FAILED {tag}: {type(e).__name__} {str(e)[:200]}")
                    del pending[tag]
                    continue
                modal_app._save(res)
                log(f"collected {tag}")
                del pending[tag]
            if pending:
                time.sleep(30)
    log("ALL DONE")


if __name__ == "__main__":
    main()
