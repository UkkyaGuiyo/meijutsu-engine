"""Modal 結果とローカル結果の重なり窓での突き合わせ。

使い方: python3 compare_modal.py
modal_work/out/ の *_series.npz と、moon_diag/ のローカル系列
(*_series.npz 完了済み、無ければ *_series_partial.npz) を比べる。
"""
import json
from pathlib import Path

import numpy as np

DIAG = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent / "out"

PAIRS = [
    ("exp6B_bwd_ctrl", "exp6B_bwd_ctrl"),
    ("exp6A_bwd_55y", "exp6A_bwd_55y"),
    ("exp6A_bwd_55y_ctrl", "exp6A_bwd_55y_ctrl"),
]


def load_series(p: Path):
    z = np.load(p)
    return z["offsets"], z["dlon"]


for mtag, ltag in PAIRS:
    mp = OUT / f"{mtag}_series.npz"
    if not mp.exists():
        print(f"{mtag}: Modal 結果なし")
        continue
    mo, md = load_series(mp)
    lp = DIAG / f"{ltag}_series.npz"
    src = "final"
    if not lp.exists():
        lp = DIAG / f"{ltag}_series_partial.npz"
        src = "partial"
    if not lp.exists():
        print(f"{mtag}: ローカル比較対象なし")
        continue
    lo, ld = load_series(lp)
    n = min(len(mo), len(lo))
    same_off = np.array_equal(mo[:n], lo[:n])
    diff = ld[:n] - md[:n]
    rj = OUT / f"{mtag}_modal_result.json"
    wall = json.loads(rj.read_text())["wall_s"] if rj.exists() else None
    print(f"{mtag}: overlap n={n} ({lo[n-1]:.0f}d, local={src}) "
          f"offsets_equal={same_off} max|diff|={np.max(np.abs(diff)):.6f}\" "
          f"rms={np.sqrt(np.mean(diff**2)):.6f}\" modal_wall={wall:.0f}s")
