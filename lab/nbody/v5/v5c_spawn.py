"""変種 C (ast24c) 生成の detached 実行ドライバ (spawn / status /
collect)。v5_spawn.py の C 専用版。

call ID は v5c_calls.json に記録し、結果ファイルは
v5c_modal_ast24c_<dir>.json に書く (A/B の記録とは分離する)。
Volume 上の置き場は /v5/ast24c_<dir>/ (run_one の作法どおり)。
"""
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import modal  # noqa: E402

CALLS = HERE / "v5c_calls.json"
JOBS = [("ast24c", d) for d in ("fwd", "bwd")]
MODAL_BIN = str(Path.home() / "workspace/tools/modal-venv/bin/modal")


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def spawn():
    # ephemeral app は spawn した呼び出しも道連れになる。
    # 必ず deploy 済み関数を from_name で使うこと。
    calls = {}
    if CALLS.exists():
        calls = json.loads(CALLS.read_text())
    run_one = modal.Function.from_name("meijutsu-v5gen", "run_one")
    for v, d in JOBS:
        call = run_one.spawn(v, d)
        calls[f"{v}_{d}"] = call.object_id
        log(f"spawned {v}_{d}: {call.object_id}")
    CALLS.write_text(json.dumps(calls, indent=1))
    log(f"spawned {len(JOBS)} jobs; ids in v5c_calls.json")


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
    for tag, (st, res) in _states().items():
        extra = ""
        if st == "done":
            extra = f" rc={res['rc']} wall={res['wall_s']:.0f}s"
        log(f"{tag:16s} {st}{extra}")


def collect():
    states = _states()
    done = [t for t, (s, _) in states.items() if s == "done"]
    log(f"done {len(done)}/{len(states)}")
    for tag, (st, res) in states.items():
        if st != "done":
            continue
        (HERE / f"v5c_modal_{tag}.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=1))
        if res["rc"] != 0:
            log(f"{tag}: RC!=0\n{res['stderr_tail']}")
    for tag in done:
        variant, direction = tag.rsplit("_", 1)
        files = (f"samples_v5{variant}_{direction}.npz",
                 f"moon_series_v5{variant}_{direction}.npz",
                 f"validation_v5{variant}_partial_{direction}.json")
        if all((HERE / f).exists() for f in files):
            continue
        for f in files:
            p = subprocess.run(
                [MODAL_BIN, "volume", "get", "meijutsu-gen-out",
                 f"/v5/{tag}/{f}", str(HERE / f)],
                capture_output=True, text=True)
            if p.returncode != 0:
                log(f"volume get {tag}/{f} failed: {p.stderr[-300:]}")
        log(f"collected {tag}")


if __name__ == "__main__":
    {"spawn": spawn, "status": status, "collect": collect}[sys.argv[1]]()
