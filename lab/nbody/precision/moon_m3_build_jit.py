"""moon_m3_jit.py を rhs_jit/rhs_jit.py から機械的に生成する。

変更点は以下の 5 点のみ (それ以外はバイト単位で同一):
  1. 係数列挙 _NM を n=2..6 (25 要素) へ拡張
  2. _legendre に n=5, n=6 の明示式ブロックを追加
     (moon_m3_gen_legendre.py で漸化式から生成し scipy と照合済み)
  3. _harmonic_acceleration の作業配列を 15 -> 28 要素へ
  4. ビルダに earth_coeffs / moon_coeffs 引数を追加
     (None なら dynamics2 の正本 dict を使う = 従来動作)
  5. 冒頭 docstring に M3 拡張である旨を追記
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "rhs_jit" / "rhs_jit.py"

LEGENDRE_56 = '''    # n = 5 (M3 拡張: moon_m3_gen_legendre.py で生成・照合済み)
    p[15] = 7.875 * u ** 5 - 8.75 * u ** 3 + 1.875 * u
    dp[15] = 39.375 * u ** 4 - 26.25 * u * u + 1.875
    p[16] = (39.375 * u ** 4 - 26.25 * u * u + 1.875) * s
    dp[16] = (157.5 * u ** 3 - 52.5 * u) * s \\
        - (39.375 * u ** 4 - 26.25 * u * u + 1.875) * u / s \\
        if s > 0.0 else 0.0
    p[17] = (157.5 * u ** 3 - 52.5 * u) * s ** 2
    dp[17] = -787.5 * u ** 4 + 630.0 * u * u - 52.5
    p[18] = (472.5 * u * u - 52.5) * s ** 3
    dp[18] = (-2362.5 * u ** 3 + 1102.5 * u) * s
    p[19] = (945.0 * u) * s ** 4
    dp[19] = (-4725.0 * u * u + 945.0) * s ** 2
    p[20] = 945.0 * s ** 5
    dp[20] = (-4725.0 * u) * s ** 3
    # n = 6 (M3 拡張)
    p[21] = 14.4375 * u ** 6 - 19.6875 * u ** 4 + 6.5625 * u * u - 0.3125
    dp[21] = 86.625 * u ** 5 - 78.75 * u ** 3 + 13.125 * u
    p[22] = (86.625 * u ** 5 - 78.75 * u ** 3 + 13.125 * u) * s
    dp[22] = (433.125 * u ** 4 - 236.25 * u * u + 13.125) * s \\
        - (86.625 * u ** 5 - 78.75 * u ** 3 + 13.125 * u) * u / s \\
        if s > 0.0 else 0.0
    p[23] = (433.125 * u ** 4 - 236.25 * u * u + 13.125) * s ** 2
    dp[23] = -2598.75 * u ** 5 + 2677.5 * u ** 3 - 498.75 * u
    p[24] = (1732.5 * u ** 3 - 472.5 * u) * s ** 3
    dp[24] = (-10395.0 * u ** 4 + 7087.5 * u * u - 472.5) * s
    p[25] = (5197.5 * u * u - 472.5) * s ** 4
    dp[25] = (-31185.0 * u ** 3 + 12285.0 * u) * s ** 2
    p[26] = (10395.0 * u) * s ** 5
    dp[26] = (-62370.0 * u * u + 10395.0) * s ** 3
    p[27] = 10395.0 * s ** 6
    dp[27] = (-62370.0 * u) * s ** 4
'''


def sub(text, old, new, count=1):
    assert text.count(old) == count, (old[:60], text.count(old))
    return text.replace(old, new)


def main():
    t = SRC.read_text()

    t = sub(t, '"""生成 RHS (dynamics2 + 相対座標ラッパ) の Numba コンパイル版。',
            '"""M3 拡張版 JIT 右辺 (次数 6 対応)。生成元は rhs_jit/rhs_jit.py で、\n'
            '変更点は moon_m3_build_jit.py に列挙した 5 点のみ。\n\n'
            '生成 RHS (dynamics2 + 相対座標ラッパ) の Numba コンパイル版。')

    t = sub(t, "_NM = [(n, m) for n in range(2, 5) for m in range(0, n + 1)]\n"
               "_NCOEF = len(_NM)  # 12",
            "_NM = [(n, m) for n in range(2, 7) for m in range(0, n + 1)]\n"
            "_NCOEF = len(_NM)  # 25 (n=2..6)")

    t = sub(t, "# 添字: idx(n, m) = n(n+1)/2 + m  (n = 0..4)",
            "# 添字: idx(n, m) = n(n+1)/2 + m  (n = 0..6)")

    anchor = "    p[14] = 105.0 * s ** 4\n    dp[14] = -420.0 * u * s * s\n"
    t = sub(t, anchor, anchor + LEGENDRE_56)

    t = sub(t, "    p = np.empty(15)\n    dp = np.empty(15)",
            "    p = np.empty(28)\n    dp = np.empty(28)")

    # ビルダ: 係数 dict を差し替え可能にする (2 つのビルダ共通の置換)
    t = sub(t, "def build_rhs_b_jit(gm, cfg):",
            "def build_rhs_b_jit(gm, cfg, earth_coeffs=None, moon_coeffs=None):")
    t = sub(t, "def build_accelerations2_jit(gm, cfg):",
            "def build_accelerations2_jit(gm, cfg, earth_coeffs=None,\n"
            "                             moon_coeffs=None):")
    old_calls = ("    earth_c, earth_s = _coef_arrays(d2.EARTH_COEFFS_UNNORM,\n"
                 "                                    cfg.earth_zonal_only)\n"
                 "    moon_c, moon_s = _coef_arrays(d2.MOON_COEFFS_UNNORM,\n"
                 "                                  cfg.moon_zonal_only)")
    new_calls = ("    earth_c, earth_s = _coef_arrays(\n"
                 "        d2.EARTH_COEFFS_UNNORM if earth_coeffs is None\n"
                 "        else earth_coeffs, cfg.earth_zonal_only)\n"
                 "    moon_c, moon_s = _coef_arrays(\n"
                 "        d2.MOON_COEFFS_UNNORM if moon_coeffs is None\n"
                 "        else moon_coeffs, cfg.moon_zonal_only)")
    assert t.count(old_calls) == 2, t.count(old_calls)
    t = t.replace(old_calls, new_calls)

    out = HERE / "moon_m3_jit.py"
    out.write_text(t)
    print("wrote", out, len(t), "bytes")


if __name__ == "__main__":
    main()
