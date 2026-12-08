"""推定器 v1: 中央有限差分 + 重み付き非線形最小二乗。

設計 (notes/inverse_construction_elis_2026-12-07.md の「推定器の設計」):
- 感度行列 H は中央有限差分で作る (変分方程式への移行は継続運用の
  段階。中央差分が物差し)。
- 解法は信頼領域つき Gauss–Newton: Levenberg–Marquardt 型の減衰を
  入れ、ステップは SVD で解く増強系 [W^1/2 H; sqrt(λ) D] に対する
  最小二乗で求める。D は列スケーリング (H の列ノルム)。
- パラメータは無次元化する: 物理値 = 基準値 + scale * x。有限差分も
  x の単位で行う。
- 残差は観測量の単位 (位置 3 成分、AU) で作り、重みは成分ごとの
  逆標準偏差 (白色化)。合成観測 (段階A) では重み 1。

パラメータの種類:
- "yb": 元期 b 状態ベクトルの 1 成分 (冥王星の SSB 状態、月の相対
  状態はいずれも b 状態のスロットとして直接パラメータ化できる)。
- "ring_scale": 残余リングの質量尺度 (リング点の gm を一括で
  掛ける。半径・面・位相は固定し、尺度一つだけを自由化する ―
  彼女の識別可能性の指示どおり)。
"""
import numpy as np

import fit_common as fc


class Parameter:
    def __init__(self, name, kind, ref, scale, fd_step, index=None):
        self.name = name
        self.kind = kind            # "yb" | "ring_scale"
        self.ref = float(ref)       # 基準の物理値 (x = 0 の位置)
        self.scale = float(scale)   # x の単位あたりの物理量
        self.fd_step = float(fd_step)  # 中央差分の刻み (x の単位)
        self.index = index          # kind == "yb" のときのベクトル添字

    def physical(self, x):
        return self.ref + self.scale * x

    def apply(self, yb, gm_work, gm_base, x):
        v = self.physical(x)
        if self.kind == "yb":
            yb[self.index] = v
        elif self.kind == "ring_scale":
            gm_work[fc.RING_I0:] = gm_base[fc.RING_I0:] * v
        else:
            raise ValueError(self.kind)


def yb_parameters(system, body_index, label, pos_scale, vel_scale,
                  fd_step=0.05):
    """1 天体の元期 6 状態 (b 状態スロット) のパラメータ列を作る。"""
    n = system.n
    params = []
    for c in range(3):
        i = 3 * body_index + c
        params.append(Parameter(f"{label}.pos[{c}]", "yb",
                                system.yb_base[i], pos_scale, fd_step,
                                index=i))
    for c in range(3):
        i = 3 * n + 3 * body_index + c
        params.append(Parameter(f"{label}.vel[{c}]", "yb",
                                system.yb_base[i], vel_scale, fd_step,
                                index=i))
    return params


def ring_parameter(fd_step=0.5):
    """残余リング質量尺度。基準 1.0、x の単位は 0.01 (1%)。"""
    return Parameter("ring_scale", "ring_scale", 1.0, 0.01, fd_step)


class Estimator:
    """前方モデル (積分 + 観測抽出) と最小二乗ソルバ。"""

    def __init__(self, system, params, offsets, spec, target, weights=None):
        self.system = system
        self.params = list(params)
        self.offsets = np.asarray(offsets, dtype=float)
        self.spec = list(spec)
        self.target = np.asarray(target, dtype=float)
        if weights is None:
            weights = np.ones_like(self.target)
        self.w = np.asarray(weights, dtype=float)
        self.n_eval = 0

    # -- 前方モデル -------------------------------------------------
    def forward(self, x):
        s = self.system
        yb = s.yb_base.copy()
        s.gm_work[:] = s.gm_base
        for p, xi in zip(self.params, x):
            p.apply(yb, s.gm_work, s.gm_base, float(xi))
        series = fc.integrate_series(s.rhs, yb, self.offsets)
        self.n_eval += 1
        return fc.extract_obs(series, s, self.spec)

    def residuals(self, x):
        return (self.forward(x) - self.target) * self.w

    def jacobian(self, x):
        """中央差分による感度行列 (重み付き)。列がパラメータ。"""
        x = np.asarray(x, dtype=float)
        cols = []
        for j, p in enumerate(self.params):
            xp = x.copy(); xp[j] += p.fd_step
            xm = x.copy(); xm[j] -= p.fd_step
            fp = self.forward(xp)
            fm = self.forward(xm)
            cols.append((fp - fm) * self.w / (2.0 * p.fd_step))
        return np.stack(cols, axis=1)

    # -- 信頼領域 Gauss–Newton ---------------------------------------
    def solve(self, x0, max_iter=12, tol_step=1e-11, tol_cost=1e-13,
              rms_floor=1e-12, verbose=True):
        """信頼領域 Gauss–Newton で解く。

        rms_floor: 残差 RMS (AU) がこの値以下になったら停止する。
        合成観測 (雑音なし) では、積分器の再現性水準 (条件Aで
        1e-13〜1e-14 AU 級) が床になり、それ以下を追う反復は
        数値雑音への適合でしかないため、床で止めるのが正しい。
        """
        x = np.asarray(x0, dtype=float).copy()
        r = self.residuals(x)
        cost = 0.5 * float(r @ r)
        lam = 1e-3
        history = [{"iter": 0, "cost": cost, "rms_au": float(
            np.sqrt(np.mean((r / self.w) ** 2))), "lambda": lam,
            "step_inf": None}]
        if verbose:
            print(f"    iter 0: cost={cost:.6e} rms={history[0]['rms_au']:.3e} AU",
                  flush=True)
        for it in range(1, max_iter + 1):
            H = self.jacobian(x)
            g = H.T @ r
            # 列スケーリングつき増強系を SVD (lstsq) で解く
            d = np.sqrt(np.maximum((H ** 2).sum(axis=0), 1e-300))
            accepted = False
            for _ in range(30):
                a_aug = np.vstack([H, np.sqrt(lam) * np.diag(d)])
                b_aug = np.concatenate([-r, np.zeros(len(x))])
                step, *_ = np.linalg.lstsq(a_aug, b_aug, rcond=None)
                x_new = x + step
                r_new = self.residuals(x_new)
                cost_new = 0.5 * float(r_new @ r_new)
                # 予測減少量 (線形モデル + 減衰項)
                pred = -(g @ step + 0.5 * step @ (H.T @ H) @ step
                         + lam * float((d * step) @ (d * step)))
                rho = (cost - cost_new) / pred if pred > 0 else -1.0
                if rho > 0.0 and cost_new < cost:
                    accepted = True
                    lam = max(lam * (0.3 if rho > 0.75 else 1.0), 1e-12)
                    break
                lam = min(lam * 5.0, 1e12)
            if not accepted:
                if verbose:
                    print(f"    iter {it}: ステップ不受理 (λ={lam:.1e}) で停止",
                          flush=True)
                break
            rel_drop = (cost - cost_new) / max(cost, 1e-300)
            x, r, cost = x_new, r_new, cost_new
            step_inf = float(np.max(np.abs(step)))
            history.append({"iter": it, "cost": cost, "rms_au": float(
                np.sqrt(np.mean((r / self.w) ** 2))), "lambda": lam,
                "step_inf": step_inf})
            if verbose:
                print(f"    iter {it}: cost={cost:.6e} "
                      f"rms={history[-1]['rms_au']:.3e} AU "
                      f"|step|inf={step_inf:.3e}", flush=True)
            if step_inf < tol_step or rel_drop < tol_cost:
                break
            if history[-1]["rms_au"] <= rms_floor:
                if verbose:
                    print(f"    iter {it}: RMS が床 {rms_floor:.0e} AU "
                          "に達したため停止", flush=True)
                break
        return x, history


def linear_ceiling(estimator, x_start):
    """一次近似の天井評価: 真値 (x=0) における H で開始点の残差 r を
    どこまで消せるか。戻り値: (線形解 dx, 残存ベクトル r - H dx
    (重みなし物理単位), H)。

    r − HΔp の残存が一次近似で届かない部分 (非線形性 + 列空間外)。
    """
    H = estimator.jacobian(np.zeros(len(estimator.params)))
    r = estimator.forward(x_start) - estimator.target
    Hw = H * estimator.w[:, None]
    rw = r * estimator.w
    dx, *_ = np.linalg.lstsq(Hw, rw, rcond=None)
    leftover = r - H @ dx
    return dx, leftover, H
