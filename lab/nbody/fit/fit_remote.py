"""Modal コンテナ側の前方計算 (逆算構築レーン段階B)。

コンテナ内では stage/repo が /repo に置かれる。V5CSystem は
プロセス内で一度だけ構築し、numba のコンパイルも済ませておく。
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import stage_b_common as sb  # noqa: E402

_SYS = None


def _sys():
    global _SYS
    if _SYS is None:
        _SYS = sb.V5CSystem()
        _SYS.rhs(0.0, _SYS.yb_base)
        _SYS.rhs_for(_SYS.tau_base + 5.0)(0.0, _SYS.yb_base)
        sb._WSYS = _SYS
    return _SYS


def forward_one(task):
    defs, x, offsets, spec = task
    spec = [(int(i), str(m)) for i, m in spec]
    return sb.forward_obs(_sys(), defs, np.asarray(x, dtype=float),
                          np.asarray(offsets, dtype=float), spec)


def eval_one(task):
    defs, x, offsets = task
    _sys()
    return sb._worker_eval((defs, np.asarray(x, dtype=float),
                            np.asarray(offsets, dtype=float)))
