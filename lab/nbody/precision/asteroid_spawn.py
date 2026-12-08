"""asteroid_modal_app の detached 実行ドライバ (spawn/status/collect)。

planet_spawn.py と同型。spawn で call ID を asteroid_calls.json に
記録して即終了する。ASTEROID_ONLY 環境変数 (カンマ区切りの
"<tag>_<dir>" 部分一致) で対象を絞れる (パイロット用)。

使い方 (run_via_proxy.py 経由):
  modal-venv/bin/python ../moon_diag/modal_work/run_via_proxy.py \
      asteroid_spawn.py spawn|status|collect
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import modal  # noqa: E402

CALLS = HERE / "asteroid_calls.json"
POOL = json.loads((HERE / "asteroid_pool.json").read_text())["pool"]
TAGS = [f"cand_{p['number']}" for p in POOL] + ["camilla_alt", "phantom"]
JOBS = [(t, d) for t in TAGS for d in ("fwd", "bwd")]
MODAL_BIN = str(Path.home() / "workspace/tools/modal-venv/bin/modal")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def spawn():
    only = os.environ.get("ASTEROID_ONLY", "")
    jobs = [(t, d) for t, d in JOBS
            if not only or f"{t}_{d}" in only.split(",")]
    calls = {}
    if CALLS.exists():
        calls = json.loads(CALLS.read_text())
    run_one = modal.Function.from_name("meijutsu-asteroid", "run_one")
    for t, d in jobs:
        key = f"{t}_{d}"
        if key in calls:
            log(f"skip (already spawned) {key}")
            continue
        call = run_one.spawn(t, d)
        calls[key] = call.object_id
        log(f"spawned {key}: {call.object_id}")
    CALLS.write_text(json.dumps(calls, indent=1))
    log(f"total tracked calls: {len(calls)}")


def _states():
    calls = json.loads(CALLS.read_text())
    out = {}
    for tag, cid in calls.items():
        fc = modal.FunctionCall.from_id(cid)
        try:
            res = fc.get(timeout=0)
            out[tag] = ("done", res)
        except TimeoutError:
            out[tag] = ("running", None)
        except Exception as e:  # noqa: BLE001
            out[tag] = (f"failed:{type(e).__name__}", None)
    return out


def status():
    states = _states()
    n_done = sum(1 for s, _ in states.values() if s == "done")
    n_run = sum(1 for s, _ in states.values() if s == "running")
    log(f"done {n_done}, running {n_run}, total {len(states)}")
    for tag, (st, res) in states.items():
        if st == "done" and res.get("rc") != 0:
            log(f"{tag}: RC!=0\n{res['stderr_tail']}")
        elif st not in ("done", "running"):
            log(f"{tag}: {st}")


def collect():
    states = _states()
    done = [t for t, (s, _) in states.items() if s == "done"]
    log(f"done {len(done)}/{len(states)}")
    for tag, (st, res) in states.items():
        if st == "done":
            (HERE / f"asteroid_modal_{tag}.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=1))
            if res["rc"] != 0:
                log(f"{tag}: RC!=0\n{res['stderr_tail']}")
    for tag in done:
        dest = HERE / f"asteroid_series_{tag}.npz"
        meta = HERE / f"asteroid_result_{tag}.json"
        if dest.exists() and meta.exists():
            continue
        for f in (f"asteroid_series_{tag}.npz",
                  f"asteroid_result_{tag}.json"):
            p = subprocess.run(
                [MODAL_BIN, "volume", "get", "meijutsu-gen-out",
                 f"/asteroid/{tag}/{f}", str(HERE / f)],
                capture_output=True, text=True)
            if p.returncode != 0:
                log(f"volume get {tag}/{f} failed: {p.stderr[-300:]}")
        log(f"collected {tag}")


if __name__ == "__main__":
    {"spawn": spawn, "status": status, "collect": collect}[sys.argv[1]]()
