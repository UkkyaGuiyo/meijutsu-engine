"""planet_modal_app の detached 実行ドライバ (spawn / status / collect)。

ローカル driver を長時間ブロックするとセッションごと落とされるため、
spawn で call ID を planet_calls.json に記録して即終了し、status /
collect は短い呼び出しで繰り返す。
"""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import modal  # noqa: E402

CALLS = HERE / "planet_calls.json"
VARIANTS = ["base", "kbo_ind", "kbo_ring", "kbo_both",
            "j2", "lt", "j2lt", "all"]
JOBS = [(v, d) for v in VARIANTS for d in ("fwd", "bwd")]
MODAL_BIN = str(Path.home() / "workspace/tools/modal-venv/bin/modal")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def spawn():
    # 注意 (modal_work/detached.py の教訓): ephemeral app (app.run())
    # はクライアント終了で止まり spawn した呼び出しも道連れになる。
    # 必ず deploy 済み関数を from_name で使うこと。
    import os
    only = os.environ.get("PLANET_ONLY", "")
    jobs = [(v, d) for v, d in JOBS if not only or f"{v}_{d}" in only]
    calls = {}
    if CALLS.exists():
        calls = json.loads(CALLS.read_text())
    run_one = modal.Function.from_name("meijutsu-precision", "run_one")
    for v, d in jobs:
        call = run_one.spawn(v, d)
        calls[f"{v}_{d}"] = call.object_id
        log(f"spawned {v}_{d}: {call.object_id}")
    CALLS.write_text(json.dumps(calls, indent=1))
    log(f"spawned {len(jobs)} jobs; ids in planet_calls.json")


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
        except Exception as e:  # noqa: BLE001 - TimeoutError 以外は失敗
            out[tag] = (f"failed:{type(e).__name__}", None)
    return out


def status():
    for tag, (st, res) in _states().items():
        extra = ""
        if st == "done":
            extra = (f" rc={res['rc']} wall={res['wall_s']:.0f}s")
        log(f"{tag:16s} {st}{extra}")


def collect():
    states = _states()
    done = [t for t, (s, _) in states.items() if s == "done"]
    log(f"done {len(done)}/{len(states)}")
    for tag, (st, res) in states.items():
        if st == "done":
            (HERE / f"planet_modal_{tag}.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=1))
            if res["rc"] != 0:
                log(f"{tag}: RC!=0\n{res['stderr_tail']}")
    # Volume から系列を取得 (取得済みはスキップ)
    for tag in done:
        dest = HERE / f"planet_series_{tag}.npz"
        meta = HERE / f"planet_result_{tag}.json"
        if dest.exists() and meta.exists():
            continue
        for f in (f"planet_series_{tag}.npz", f"planet_result_{tag}.json"):
            p = subprocess.run(
                [MODAL_BIN, "volume", "get", "meijutsu-gen-out",
                 f"/precision/{tag}/{f}", str(HERE / f)],
                capture_output=True, text=True)
            if p.returncode != 0:
                log(f"volume get {tag}/{f} failed: {p.stderr[-300:]}")
        log(f"collected {tag}")


if __name__ == "__main__":
    {"spawn": spawn, "status": status, "collect": collect}[sys.argv[1]]()
