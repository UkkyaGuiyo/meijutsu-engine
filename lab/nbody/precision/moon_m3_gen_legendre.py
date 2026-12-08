"""次数 5・6 のルジャンドル関数明示式を漸化式から生成し、
scipy の独立計算と照合したうえで、moon_m3_jit.py へ貼る
コード片 (n=5, n=6 ブロック) を出力する。

規約は本家 _legendre_p_and_dpdu / rhs_jit._legendre と同一
(Condon–Shortley 位相なし、P_11 = +s)。
P_nm(u) = s^m * A_nm(u) (A は u の多項式) として漸化式を回す:
  A_mm     = (2m-1) * A_{m-1,m-1}
  A_{m+1,m} = (2m+1) * u * A_mm
  A_{n+1,m} = ((2n+1) u A_nm - (n+m) A_{n-1,m}) / (n-m+1)
微分:
  m=0:  dP/du = A'
  m=1:  dP/du = s A' - (u/s) A
  m>=2: dP/du = s^{m-2} * ((1-u^2) A' - m u A)
係数は Fraction で厳密に扱う (すべて二進有理数なので float 化は厳密)。
"""
from fractions import Fraction as F

import numpy as np
from scipy.special import lpmv

# 多項式は係数リスト (index = u の冪) で表す
def pmul(p, q):
    out = [F(0)] * (len(p) + len(q) - 1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            out[i + j] += a * b
    return out

def padd(p, q, sign=1):
    n = max(len(p), len(q))
    out = [F(0)] * n
    for i in range(len(p)):
        out[i] += p[i]
    for i in range(len(q)):
        out[i] += sign * q[i]
    return out

def pscale(p, c):
    return [c * a for a in p]

def pderiv(p):
    return [p[i] * i for i in range(1, len(p))] or [F(0)]

U = [F(0), F(1)]           # u
ONE_MINUS_U2 = [F(1), F(0), F(-1)]

A = {(0, 0): [F(1)], (1, 0): U, (1, 1): [F(1)]}
for m in range(1, 7):
    A[(m, m)] = pscale(A[(m - 1, m - 1)], F(2 * m - 1))
    A[(m + 1, m)] = pscale(pmul(U, A[(m, m)]), F(2 * m + 1))
for n in range(1, 6):
    for m in range(0, n):
        if (n + 1, m) in A:
            continue
        # P_{n+1,m} = ((2n+1) u P_nm - (n+m) P_{n-1,m}) / (n-m+1)
        t1 = pscale(pmul(U, A[(n, m)]), F(2 * n + 1))
        t2 = pscale(A[(n - 1, m)], F(n + m))
        A[(n + 1, m)] = pscale(padd(t1, t2, sign=-1), F(1, n - m + 1))

def peval(p, u):
    return sum(float(c) * u ** i for i, c in enumerate(p))

def p_code(n, m, u, s):
    return peval(A[(n, m)], u) * s ** m

def dp_code(n, m, u, s):
    a = A[(n, m)]
    ap = pderiv(a)
    if m == 0:
        return peval(ap, u)
    if m == 1:
        return s * peval(ap, u) - (u / s) * peval(a, u) if s > 0 else 0.0
    b = padd(pmul(ONE_MINUS_U2, ap), pscale(pmul(U, a), F(m)), sign=-1)
    return peval(b, u) * s ** (m - 2)

# --- scipy との照合 (scipy は CS 位相つき: P_scipy = (-1)^m P_code) ---
# P は lpmv 本体と、dP/du は lpmv の Richardson 外挿差分と照合する。
def ref_p(n, m, u):
    sign = -1.0 if m % 2 else 1.0
    return sign * lpmv(m, n, u)

def ref_dp(n, m, u):
    def cd(h):
        return (ref_p(n, m, u + h) - ref_p(n, m, u - h)) / (2.0 * h)
    d1, d2 = cd(2e-4), cd(1e-4)
    return d2 + (d2 - d1) / 3.0

rng = np.random.default_rng(20261207)
worst_p = worst_dp = 0.0
for _ in range(1500):
    u = rng.uniform(-0.999, 0.999)
    s = np.sqrt(1.0 - u * u)
    for n in (5, 6):
        for m in range(0, n + 1):
            rp = ref_p(n, m, u)
            got_p = p_code(n, m, u, s)
            scale = max(1.0, abs(rp))
            worst_p = max(worst_p, abs(got_p - rp) / scale)
for _ in range(120):
    u = rng.uniform(-0.99, 0.99)
    s = np.sqrt(1.0 - u * u)
    for n in (5, 6):
        for m in range(0, n + 1):
            rd = ref_dp(n, m, u)
            got_d = dp_code(n, m, u, s)
            scale = max(1.0, abs(rd))
            worst_dp = max(worst_dp, abs(got_d - rd) / scale)
print(f"legendre n=5,6 vs scipy: worst rel P = {worst_p:.3e}, "
      f"dP = {worst_dp:.3e}")

# --- コード片の生成 ---
def fmt_poly(p):
    """多項式を降冪順の式文字列にする (0 項は省略)。"""
    terms = []
    for i in range(len(p) - 1, -1, -1):
        c = p[i]
        if c == 0:
            continue
        cf = float(c)
        if i == 0:
            terms.append(f"{cf!r}")
        elif i == 1:
            terms.append(f"{cf!r} * u")
        elif i == 2:
            terms.append(f"{cf!r} * u * u")
        else:
            terms.append(f"{cf!r} * u ** {i}")
    if not terms:
        return "0.0"
    out = terms[0]
    for t in terms[1:]:
        if t.startswith("-"):
            out += " - " + t[1:]
        else:
            out += " + " + t
    return out

def idx(n, m):
    return n * (n + 1) // 2 + m

lines = []
for n in (5, 6):
    lines.append(f"    # n = {n}")
    for m in range(0, n + 1):
        a = A[(n, m)]
        ap = pderiv(a)
        pa = fmt_poly(a)
        if m == 0:
            pexpr = pa
        elif m == 1:
            pexpr = f"({pa}) * s"
        else:
            pexpr = f"({pa}) * s ** {m}"
        lines.append(f"    p[{idx(n, m)}] = {pexpr}")
        if m == 0:
            dexpr = fmt_poly(ap)
            lines.append(f"    dp[{idx(n, m)}] = {dexpr}")
        elif m == 1:
            lines.append(
                f"    dp[{idx(n, m)}] = ({fmt_poly(ap)}) * s"
                f" - ({pa}) * u / s if s > 0.0 else 0.0")
        else:
            b = padd(pmul(ONE_MINUS_U2, ap), pscale(pmul(U, a), F(m)),
                     sign=-1)
            pb = fmt_poly(b)
            if m == 2:
                lines.append(f"    dp[{idx(n, m)}] = {pb}")
            else:
                lines.append(f"    dp[{idx(n, m)}] = ({pb}) * s ** {m - 2}")
print("\n".join(lines))
