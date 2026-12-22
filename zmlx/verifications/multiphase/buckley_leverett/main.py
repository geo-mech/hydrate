"""一维 Buckley–Leverett 水驱油。

Created by Codex, 2026-12-21
Modified by WorkBuddy, 2026-12-21: 推进到 1.5 PVI，增加突破后 Welge 出口含水率与平均饱和度判据。
"""

import math

import numpy as np
from scipy.optimize import brentq

from zmlx import tfc
from zmlx.verifications._checks import verify_step
from zmlx.verifications.multiphase._column import column, saturation

SHOCK = 1 / math.sqrt(2)
SPEED = (1 + math.sqrt(2)) / 2
BREAKTHROUGH = 1 / SPEED
SNAPSHOT = 0.4
POST_TAU = (1.2, 1.5)


def _fractional(s):
    """二次相对渗透率、等黏度下的含水率 f_w(S)。"""
    return s * s / (s * s + (1 - s) ** 2)


def _fractional_derivative(s):
    """含水率对饱和度的导数 f'_w(S)。"""
    return 2 * s * (1 - s) / (s * s + (1 - s) ** 2) ** 2


def _welge(tau):
    """按 Welge 切线构造求突破后出口饱和度、含水率与全柱平均饱和度。"""
    se = brentq(lambda s: _fractional_derivative(s) - 1.0 / tau, SHOCK, 1.0 - 1e-12)
    fw = _fractional(se)
    avg = se + (1.0 - fw) / _fractional_derivative(se)
    return se, fw, avg


def _exact_averages(n, tau):
    """在稀疏波高饱和度支求 f'(S)=x/τ，再按单元边界积分，保留间断处的部分体积。

    Created by Codex, 2026-12-21
    """
    x = np.arange(n + 1) / n
    low, high = np.full_like(x, SHOCK), np.ones_like(x)
    for _ in range(50):
        mid = (low + high) / 2
        derivative = 2 * mid * (1 - mid) / (mid**2 + (1 - mid)**2)**2
        low = np.where(derivative > x / tau, mid, low)
        high = np.where(derivative > x / tau, high, mid)
    s = np.where(x > SPEED * tau, 0., (low + high) / 2)
    # 原函数 xS - τf(S) 的导数为 S，且在激波两侧连续。
    primitive = x * s - tau * s**2 / (s**2 + (1 - s)**2)
    return n * np.diff(primitive)


def _simulate(case, n):
    """定体积流率从首单元加水，出口为大储量单元，在相同注入孔隙体积倍数取样。

    Created by Codex, 2026-12-21
    Modified by WorkBuddy, 2026-12-21: 记录突破后 1.2、1.5 PVI 的出口含水率与平均饱和度。
    """
    length, volume, k, rate = 100., 20., 1e-11, 1e-5
    dx, pv, outlet = length / n, volume / n, 2e6
    dt = 0.1 * pv / rate
    case.inputs.update(length_m=length, area_m2=1., pore_volume_m3=volume, outlet_m3=outlet,
                       perm_m2=k, rate_m3_s=rate, initial_Pa=1e6, initial_sw=0., fraction_per_step=0.1)
    model = column(case, [0.]*(n + 1), [1e6]*(n + 1), [pv]*n + [outlet], k / dx, dz=dx)
    inlet = model.get_cell(0).get_fluid(0)
    face = model.get_face(n - 1)
    previous_cut, previous_time = 0., 0.
    threshold = SHOCK * SPEED / 2
    bt = None
    post = []
    water_residual = oil_residual = None
    for i in range(1, 15 * n + 1):
        inlet.vol += rate * dt
        verify_step(model.iterate(dt=dt), dt)
        if i == 4 * n:
            profile = saturation(model)[:n]
        if i == 10 * n:
            water_residual = math.fsum(tfc.get_v(model, 0)) - volume
            oil_residual = math.fsum(tfc.get_v(model, 1)) - outlet - volume
        qw, qo = face.get_dv(0), face.get_dv(1)
        if not (math.isfinite(qw + qo) and qw + qo > 0 and min(qw, qo) >= -1e-12):
            raise ValueError("出口两相通量异常")
        cut = qw / (qw + qo)
        # 面输运体积是本步积分，以区间中点计时。
        time = (i - 0.5) / (10 * n)
        if bt is None and previous_cut < threshold <= cut:
            bt = float(np.interp(threshold, [previous_cut, cut], [previous_time, time]))
        previous_cut, previous_time = cut, time
        if i in (int(POST_TAU[0] * 10 * n), int(POST_TAU[1] * 10 * n)):
            tau = i / (10 * n)
            se, fw, avg_exact = _welge(tau)
            avg = float(np.mean(saturation(model)[:n]))
            post.append(dict(tau=tau, water_cut=cut, avg_sw=avg, exact_cut=fw,
                             exact_avg=avg_exact, exact_outlet_sw=se))
    if bt is None:
        raise ValueError("注入 1.5 倍孔隙体积内仍未发生突破")
    x = (np.arange(n) + 0.5) / n
    crossings = np.flatnonzero(profile < SHOCK / 2)
    if not len(crossings) or crossings[0] == 0:
        raise ValueError("剖面内未找到驱替前缘")
    j = crossings[0]
    front = float(np.interp(SHOCK / 2, [profile[j], profile[j-1]], [x[j], x[j-1]]))
    exact = _exact_averages(n, SNAPSHOT)
    err = np.mean(abs(profile - exact))
    return dict(n=n, dt_s=dt, x=x.tolist(), water=profile.tolist(), exact=exact.tolist(),
                mean_error=err, front=front, breakthrough=bt, breakthrough_s=bt * volume / rate,
                water_residual=water_residual, oil_residual=oil_residual, post=post)


def solve(case):
    """在三个网格上比较单元平均水饱和度、归一化前缘位置、突破时刻与突破后 Welge 指标。

    Created by Codex, 2026-12-21
    Modified by WorkBuddy, 2026-12-21: 增加 1.2、1.5 PVI 的出口含水率和平均饱和度核对。
    """
    case.inputs.update(cells=[40, 80, 160], snapshot_pvi=SNAPSHOT, shock_sw=SHOCK,
                       breakthrough_cut=SHOCK*SPEED/2, end_pvi=1.5, post_pvi=list(POST_TAU))
    rows = []
    for n, limit in zip(case.inputs["cells"], (0.05, 0.032, 0.022)):
        row = _simulate(case, n)
        case.check(f"{n} 单元 · 水量残差", row["water_residual"], 0, 1e-8, "m³")
        case.check(f"{n} 单元 · 油量残差", row["oil_residual"], 0, 1e-6, "m³")
        case.check(f"{n} 单元 · 饱和度平均绝对误差", row["mean_error"], 0, limit)
        case.check(f"{n} 单元 · 前缘位置", row["front"], SPEED * SNAPSHOT, limit, "x/L")
        case.check(f"{n} 单元 · 突破时刻", row["breakthrough"], BREAKTHROUGH, limit, "PVI")
        for rec in row["post"]:
            tau = rec["tau"]
            case.check(f"{n} 单元 · {tau:.1f} PVI 出口含水率", rec["water_cut"],
                       rec["exact_cut"], 0.03 * rec["exact_cut"])
            case.check(f"{n} 单元 · {tau:.1f} PVI 平均饱和度", rec["avg_sw"],
                       rec["exact_avg"], 0.045 * rec["exact_avg"])
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for key, ref in [("mean_error", 0.), ("front", SPEED * SNAPSHOT), ("breakthrough", BREAKTHROUGH)]:
            if abs(b[key] - ref) >= abs(a[key] - ref):
                raise ValueError(f"加密后 {key} 误差未减小")
    case.samples.update(profiles=rows, front=SPEED*SNAPSHOT, breakthrough=BREAKTHROUGH)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("buckley_leverett", solve))
