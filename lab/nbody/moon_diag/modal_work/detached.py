"""gen_app の detached 実行ランナー。

ローカル driver を長時間ブロックすると実行セッションごと SIGTERM
される (実測 ~30 分) ため、生成のような時間級ジョブは:
  1) spawn: call ID を JSON に記録して即終了
  2) collect: 短いポーリングを繰り返し、完了分から結果を表示
の 2 段に分ける。回収は Modal Volume (meijutsu-gen-out) 経由:
  modal volume get meijutsu-gen-out /<script-stem>/ <dest>

Usage:
  run_via_proxy.py detached.py spawn <script>   # fwd/bwd を spawn
  run_via_proxy.py detached.py status           # 1 回だけ状態確認
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import modal  # noqa: E402

CALLS = HERE / "gen_calls.json"
APP_NAME = "meijutsu-gen"


def spawn(script: str):
    # 注意: ephemeral app (app.run()) はクライアント終了で止まり、
    # spawn した呼び出しも道連れになる。必ず deploy 済み関数を使う。
    run_cmd = modal.Function.from_name(APP_NAME, "run_cmd")
    sdir = str(Path(script).parent)
    calls = {}
    for d in ("fwd", "bwd"):
        call = run_cmd.spawn(
            [script, d], [], sdir,
            [f"{sdir}/samples_*_{d}.npz",
             f"{sdir}/moon_series_*_{d}.npz",
             f"{sdir}/validation_*_partial_{d}.json",
             f"{sdir}/generation_*.json"])
        calls[d] = call.object_id
        print(f"spawned {d}: {call.object_id}", flush=True)
    CALLS.write_text(json.dumps(
        {"script": script, "calls": calls}, indent=1))


def status():
    data = json.loads(CALLS.read_text())
    done = {}
    for d, cid in data["calls"].items():
        fc = modal.FunctionCall.from_id(cid)
        try:
            res = fc.get(timeout=0)
        except Exception as e:
            if type(e).__name__ == "TimeoutError":
                print(f"{d}: running")
                continue
            print(f"{d}: FAILED {type(e).__name__} {str(e)[:200]}")
            done[d] = False
            continue
        print(f"{d}: done rc={res['rc']} wall={res['wall_s']:.0f}s "
              f"volume={res.get('volume_files')}")
        if res["rc"] != 0:
            print(res["stderr_tail"])
        done[d] = True
    return done


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "spawn":
        spawn(sys.argv[2])
    elif cmd == "status":
        status()
    else:
        raise SystemExit(f"unknown command {cmd}")
