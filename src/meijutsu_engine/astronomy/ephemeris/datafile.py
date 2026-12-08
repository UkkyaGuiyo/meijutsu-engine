"""自前天文暦データファイル (zip 形式) の読み書き。

形式 (形式バージョン 1):
- zip アーカイブ。`meta.json` と天体ごとの配列を含む。
- `<body>_starts.npy`: float64 (nseg,) ― 各区間の開始 JD (TDB)。
- `<body>_coeffs.npy`: float64 (nseg, 3, degree+1) ― 区間内の位置
  (太陽系重心・ICRF・AU) の Chebyshev 係数。区間変数
  τ = 2 (t - t_mid) / seg_len ∈ [-1, 1]。
- 速度は位置多項式の解析微分から得る (係数は保持しない)。

読み込みは標準ライブラリのみ (numpy 非依存) で、.npy v1.0 ヘッダを
自前で解析する。書き込み (生成時) は numpy を使う。
"""
from __future__ import annotations

import ast
import json
import math
import struct
import zipfile
from bisect import bisect_right
from pathlib import Path

FORMAT_VERSION = 1


def _parse_npy(buf: bytes):
    """float64 C-order の .npy バイト列を (shape, flat list) に読む。"""
    if buf[:6] != b"\x93NUMPY":
        raise ValueError("not a .npy payload")
    major = buf[6]
    if major == 1:
        (hlen,) = struct.unpack("<H", buf[8:10])
        header = ast.literal_eval(buf[10:10 + hlen].decode("latin1"))
        offset = 10 + hlen
    else:
        (hlen,) = struct.unpack("<I", buf[8:12])
        header = ast.literal_eval(buf[12:12 + hlen].decode("latin1"))
        offset = 12 + hlen
    if header["descr"] != "<f8" or header["fortran_order"]:
        raise ValueError(f"unsupported .npy layout: {header}")
    shape = tuple(header["shape"])
    count = 1
    for s in shape:
        count *= s
    values = list(struct.unpack(f"<{count}d", buf[offset:offset + 8 * count]))
    return shape, values


def _clenshaw(coeffs, x):
    """Chebyshev 級数 Σ c_k T_k(x) の Clenshaw 評価。"""
    b1 = 0.0
    b2 = 0.0
    x2 = 2.0 * x
    for c in reversed(coeffs[1:]):
        b0 = x2 * b1 - b2 + c
        b2 = b1
        b1 = b0
    return x * b1 - b2 + coeffs[0]


def _derivative_coeffs(coeffs):
    """Chebyshev 係数列の微分 (τ に対する) の係数列を返す。"""
    n = len(coeffs) - 1
    d = [0.0] * (n + 1)
    if n == 0:
        return d[:1]
    d[n - 1] = 2.0 * n * coeffs[n]
    for k in range(n - 1, 0, -1):
        d[k - 1] = d[k + 1] + 2.0 * k * coeffs[k]
    d[0] *= 0.5
    return d[:n]


class BodySeries:
    """1 天体分の区間 Chebyshev 係数列。"""

    def __init__(self, starts, coeffs, degree):
        self.starts = starts            # list[float], 長さ nseg
        self.coeffs = coeffs            # list[(3, degree+1) の list]
        self.degree = degree

    def evaluate(self, jd, seg_len_hint=None):
        idx = bisect_right(self.starts, jd) - 1
        if idx < 0:
            raise ValueError("before first segment")
        start = self.starts[idx]
        if idx + 1 < len(self.starts):
            seg_len = self.starts[idx + 1] - start
        elif seg_len_hint is not None:
            seg_len = seg_len_hint
        else:
            raise ValueError("segment length unknown for final segment")
        tau = 2.0 * (jd - start) / seg_len - 1.0
        pos = []
        vel = []
        for axis in range(3):
            c = self.coeffs[idx][axis]
            pos.append(_clenshaw(c, tau))
            dc = _derivative_coeffs(c)
            vel.append(_clenshaw(dc, tau) * (2.0 / seg_len))
        return tuple(pos), tuple(vel)


class EphemerisData:
    """データファイル全体。遅延読み込みして保持する。"""

    def __init__(self, path):
        self.path = Path(path)
        with zipfile.ZipFile(self.path) as zf:
            self.meta = json.loads(zf.read("meta.json").decode("utf-8"))
            self.bodies: dict[str, BodySeries] = {}
            for key in self.meta["bodies"]:
                _s, starts = _parse_npy(zf.read(f"{key}_starts.npy"))
                shape, flat = _parse_npy(zf.read(f"{key}_coeffs.npy"))
                nseg, _three, deg1 = shape
                coeffs = []
                for s in range(nseg):
                    seg = []
                    for axis in range(3):
                        base = (s * 3 + axis) * deg1
                        seg.append(flat[base:base + deg1])
                    coeffs.append(seg)
                self.bodies[key] = BodySeries(starts, coeffs, deg1 - 1)
        self.range_start = float(self.meta["range_start_jd_tdb"])
        self.range_end = float(self.meta["range_end_jd_tdb"])
        # 最終区間の長さは範囲終端から決まる (最終区間だけ短い天体がある)
        self._last_seg_len = {
            key: self.range_end - self.bodies[key].starts[-1]
            for key in self.meta["bodies"]
        }

    def contains(self, jd):
        return self.range_start <= jd <= self.range_end

    def state_ssb(self, body_key, jd):
        """(位置 AU, 速度 AU/day) を太陽系重心・ICRF で返す。"""
        series = self.bodies[body_key]
        return series.evaluate(jd, seg_len_hint=self._last_seg_len[body_key])


def write_data_file(path, meta, series):
    """生成時用ライタ。series: {body_key: (starts ndarray, coeffs ndarray)}。

    numpy が必要 (生成環境でのみ使う)。
    """
    import io

    import numpy as np

    def npy_bytes(arr):
        buf = io.BytesIO()
        np.save(buf, np.asarray(arr, dtype="<f8"))
        return buf.getvalue()

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("meta.json", json.dumps(meta, ensure_ascii=False, indent=1))
        for key, (starts, coeffs) in series.items():
            zf.writestr(f"{key}_starts.npy", npy_bytes(starts))
            zf.writestr(f"{key}_coeffs.npy", npy_bytes(coeffs))
