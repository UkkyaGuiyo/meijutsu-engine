"""Modal 生成とローカル生成の重なり窓での突き合わせ。

両者は同一条件 (条件A、同一 RHS・初期条件・定式化) で独立に
積分した系列であり、環境差の浮動小数点ノイズでステップ列の
実現値が異なるため、月の符号付き黄経差系列は完全には一致
しない。突き合わせの許容は実測ノイズ級 (最大でも 0.001 秒角
オーダー) とし、それを超える系統差が無いことを確認する
(REPORT_MODAL_GEN.md の突き合わせ方式に倣う)。

比較対象:
- Modal: moon_series_v4_<dir>.npz (回収済み生成物)
- ローカル: ckpt_v4_<dir>.npz 内の moon_jd / moon_dlon
  (チェックポイント時点までの部分系列)

使い方: python crosscheck_modal.py
出力: crosscheck_modal.json
"""
import json
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent


def load_series(path):
    z = np.load(path)
    return np.asarray(z["jd"]), np.asarray(z["dlon"])


def load_local_series(path):
    z = np.load(path, allow_pickle=True)
    return np.asarray(z["moon_jd"]), np.asarray(z["moon_dlon"])


def compare(tag, modal_path, local_path):
    jm, dm = load_series(modal_path)
    jl, dl = load_local_series(local_path)
    # 共通時刻 (同一グリッドなので JD の完全一致で引く)
    common, im, il = np.intersect1d(jm, jl, return_indices=True)
    diff = dm[im] - dl[il]
    res = {
        "direction": tag,
        "modal_epochs": int(len(jm)),
        "local_epochs": int(len(jl)),
        "common_epochs": int(len(common)),
        "overlap_jd_range": [float(common.min()), float(common.max())]
        if len(common) else None,
        "max_abs_diff_arcsec": float(np.abs(diff).max())
        if len(common) else None,
        "rms_diff_arcsec": float(np.sqrt((diff ** 2).mean()))
        if len(common) else None,
        "mean_diff_arcsec": float(diff.mean()) if len(common) else None,
    }
    print(f"{tag}: common={res['common_epochs']} "
          f"max|diff|={res['max_abs_diff_arcsec']:.6f} arcsec "
          f"rms={res['rms_diff_arcsec']:.6f}", flush=True)
    return res


def main():
    out = {}
    for tag in ("fwd", "bwd"):
        out[tag] = compare(
            tag,
            OUT / f"moon_series_v4_{tag}.npz",
            OUT / f"ckpt_v4_{tag}.npz")
    out["tolerance_note"] = ("environment floating-point noise level; "
                             "max diff expected at 0.001 arcsec order "
                             "(REPORT_MODAL_GEN.md pilots: 0.00041 / "
                             "0.00032 arcsec)")
    (OUT / "crosscheck_modal.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1))
    print("wrote crosscheck_modal.json", flush=True)


if __name__ == "__main__":
    main()
