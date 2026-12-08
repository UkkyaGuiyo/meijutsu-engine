"""黄経交差イベントの探索 (Phase 3 先行実装): Brent 法と汎用探索。

新月 (月と太陽の黄経差 0) や中気 (太陽黄経が 15° 刻みの目標値を通過)
のような「黄経差が目標値になる時刻」を、位置関数を受け取る形で
求める汎用基盤。位置関数そのものは呼び出し側が与える (自作理論が
無い現段階では、既存モジュールの位置関数や解析関数を渡す)。
E.L.I.S. 調査 #19 §1-C の設計 (新月 = 月太陽の黄経差 0 の求根、
中気 = 太陽黄経の所定値通過の求根、求根は Brent 法) に基づく。

使い方の前提:
- 位置関数は JD (呼び出し側の時刻系で一貫させること) を受け取り、
  黄経 (度) を返す callable。
- 探索は位相関数 (黄経差を (−180, 180] 度に畳んだもの) が負から
  正へ横切る点を拾う。1 ステップの間に位相が 180° 以上変化する
  ような粗いステップでは横切りを取りこぼすため、対象の運動に
  応じた step_days を選ぶこと (太陽なら 0.5 日で十分、月が絡む
  位相でも 0.5 日で約 6.6° しか進まない)。
- 見つからなければ None を返す (近似で誤魔化さない)。
"""
from __future__ import annotations

import math
from typing import Callable

LongitudeFn = Callable[[float], float]
PhaseFn = Callable[[float], float]


def wrap180(deg: float) -> float:
    """角度差を (−180, 180] 度に畳む。"""
    return 180.0 - ((180.0 - deg) % 360.0)


def brent_root(f: PhaseFn, a: float, b: float, *,
               xtol: float = 1e-10, max_iter: int = 100) -> float:
    """Brent 法で f の根を [a, b] 内に求める。

    f(a) と f(b) が異符号であることが前提 (同符号なら ValueError)。
    xtol は x (JD) の絶対許容誤差 (日)。JD ≈ 2.46e6 における
    float64 の分解能は約 5e-10 日のため、xtol はそれ以下にしない。
    """
    fa = f(a)
    fb = f(b)
    if fa == 0.0:
        return a
    if fb == 0.0:
        return b
    if (fa > 0.0) == (fb > 0.0):
        raise ValueError("f(a) and f(b) must have opposite signs")
    c, fc = a, fa
    d = e = b - a
    for _ in range(max_iter):
        if (fb > 0.0) == (fc > 0.0):
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol1 = 2.0 * 1e-16 * abs(b) + 0.5 * xtol
        xm = 0.5 * (c - b)
        if abs(xm) <= tol1 or fb == 0.0:
            return b
        if abs(e) >= tol1 and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p = 2.0 * xm * s
                q = 1.0 - s
            else:
                q = fa / fc
                r = fb / fc
                p = s * (2.0 * xm * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0.0:
                q = -q
            p = abs(p)
            min1 = 3.0 * xm * q - abs(tol1 * q)
            min2 = abs(e * q)
            if 2.0 * p < (min1 if min1 < min2 else min2):
                e, d = d, p / q
            else:
                d = e = xm
        else:
            d = e = xm
        a, fa = b, fb
        b += d if abs(d) > tol1 else (tol1 if xm > 0.0 else -tol1)
        fb = f(b)
    raise ArithmeticError("brent_root: 収束しませんでした")


def find_phase_crossing(phase: PhaseFn, jd_start: float, *,
                        max_days: float = 40.0,
                        step_days: float = 0.5) -> float | None:
    """phase が負→正へ横切る最初の時刻を jd_start 以降で探す。

    phase は (−180, 180] に畳んだ黄経差を返す関数。対点 (満月等) の
    横切りは正→負への跳びとして現れるため、差が 180° 未満の横切り
    だけを対象の交差として拾う (宿曜モジュールの朔探索と同じ作法)。
    見つからなければ None。
    """
    if step_days <= 0:
        raise ValueError("step_days must be positive")
    t0 = jd_start
    f0 = phase(t0)
    if f0 == 0.0:
        return t0
    steps = int(math.ceil(max_days / step_days))
    for _ in range(steps):
        t1 = t0 + step_days
        f1 = phase(t1)
        if f0 < 0.0 <= f1 and (f1 - f0) < 180.0:
            return brent_root(phase, t0, t1)
        t0, f0 = t1, f1
    return None


def next_new_moon(moon_longitude: LongitudeFn, sun_longitude: LongitudeFn,
                  jd_start: float, *, max_days: float = 40.0,
                  step_days: float = 0.5) -> float | None:
    """jd_start 以降で最初の朔 (月と太陽の合) の JD を返す。"""
    def phase(t: float) -> float:
        return wrap180(moon_longitude(t) - sun_longitude(t))

    return find_phase_crossing(phase, jd_start,
                               max_days=max_days, step_days=step_days)


def next_longitude_crossing(longitude: LongitudeFn, target_deg: float,
                            jd_start: float, *, max_days: float = 40.0,
                            step_days: float = 0.5) -> float | None:
    """jd_start 以降で黄経が target_deg を通過する最初の JD を返す。

    中気 (太陽黄経が 30° の倍数を通過) や節気一般の探索に使う。
    target_deg は任意の実数でよく、360 で割った剰余として扱う。
    """
    target = target_deg % 360.0

    def phase(t: float) -> float:
        return wrap180(longitude(t) - target)

    return find_phase_crossing(phase, jd_start,
                               max_days=max_days, step_days=step_days)
