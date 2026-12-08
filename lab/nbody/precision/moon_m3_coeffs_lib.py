"""M3 用の拡張係数 dict (次数 5・6 をマージ済み) を返す共有ヘルパ。

次数 2〜4 は dynamics2 の正本 dict、次数 5・6 は moon_m3_coeffs.json
(moon_m3_extract.py が GMAT .cof から抽出し次数 2〜4 で照合済み)。
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from meijutsu_engine.astronomy.ephemeris import dynamics2 as d2  # noqa: E402


def _load_extra():
    data = json.loads((HERE / "moon_m3_coeffs.json").read_text())
    out = {}
    for name, d in data["coefficients"].items():
        dd = {}
        for key, (c, s) in d.items():
            n, m = (int(x) for x in key.split(","))
            dd[(n, m)] = (c, s)
        out[name] = dd
    return out


_EXTRA = _load_extra()
EARTH_COEFFS_EXT = {**d2.EARTH_COEFFS_UNNORM, **_EXTRA["earth_egm96"]}
MOON_COEFFS_EXT = {**d2.MOON_COEFFS_UNNORM, **_EXTRA["moon_grgm900c"]}
