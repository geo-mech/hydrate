"""二维径向非稳态流（Theis 解）。

Created by WorkBuddy, 2026-12-21
"""

import math

import numpy as np
from scipy.special import exp1

from zmlx import Seepage
from zmlx.verifications._checks import verify_step

RHO, MU = 1000.0, 1e-3
PERM, PHI, CT = 1e-14, 0.2, 1e-9
RW, RMAX, N, HEIGHT = 0.1, 60.0, 120, 1.0
PREF = 1e6
Q = 0.001  # 定产量注入 m³/s
DT, STEPS = 10.0, 50


def _build():
    """建立对数等距的同心环空网格，壳间传导按径向热阻串联计算。"""
    edges = np.geomspace(RW, RMAX, N + 1)
    centers = np.sqrt(edges[:-1] * edges[1:])
    model = Seepage()
    for i in range(N):
        r1, r2 = edges[i], edges[i + 1]
        volume = PHI * math.pi * (r2 * r2 - r1 * r1) * HEIGHT
        cell = model.add_cell()
        cell.pos = [float(centers[i]), 0.0, 0.0]
        cell.set_pore(p=PREF, v=volume, dp=PREF, dv=volume * CT * PREF)
        cell.fluid_number = 1
        fluid = cell.get_fluid(0)
        fluid.den, fluid.vis = RHO, MU
        fluid.vol = cell.p2v(PREF)
        if i:
            cond = PERM * 2.0 * math.pi * HEIGHT / math.log(centers[i] / centers[i - 1])
            model.add_face(i - 1, i).cond = cond
    model.add_injector(cell=0, fluid_id=0, value=Q)
    return model, centers


def _theis(r, t, eta):
    """线源定产量注入的压力升幅（Theis 解）。"""
    return PREF + Q * MU / (4.0 * math.pi * PERM * HEIGHT) * exp1(r * r / (4.0 * eta * t))


def solve(case):
    """检查径向压力升幅、对数分布形态及远场响应与 Theis 解一致。"""
    case.inputs.update(inner_radius_m=RW, outer_radius_m=RMAX, cells=N, height_m=HEIGHT,
                       porosity=PHI, perm_m2=PERM, viscosity_Pa_s=MU,
                       compressibility_per_Pa=CT, rate_m3_s=Q, dt_s=DT, steps=STEPS)
    model, centers = _build()
    eta = PERM / (PHI * MU * CT)
    scale = Q * MU / (4.0 * math.pi * PERM * HEIGHT)
    t = 0.0
    snapshots = {}
    for step in range(1, STEPS + 1):
        model.apply_injectors(time=t, dt=DT)
        verify_step(model.iterate(dt=DT), DT)
        t += DT
        if step in (STEPS // 2, STEPS):
            p = np.array([c.pre for c in model.cells])
            exact = _theis(centers, t, eta)
            snapshots[step] = dict(time_s=t, pressure_Pa=p.tolist(), exact_Pa=exact.tolist(),
                                   error_Pa=(p - exact).tolist(),
                                   max_error_Pa=float(np.abs(p - exact).max()))
            # 经验验收：线源解在近井有限网格下的误差约 1–2% 井底尺度，取 4% 上限。
            case.check(f"t={t:.0f} s 全域压力最大绝对偏差", float(np.abs(p - exact).max()),
                       0, 0.04 * scale, "Pa")
            case.check(f"t={t:.0f} s 压力径向反向增量",
                       float(np.maximum(0.0, np.diff(p)).max()), 0, 1e-3, "Pa")
    final = snapshots[STEPS]
    p = np.array(final["pressure_Pa"])
    exact = np.array(final["exact_Pa"])
    case.check("t=500 s 远场压力最大绝对偏差", float(np.abs(p[-1] - exact[-1])), 0, 1.0, "Pa")
    case.samples.update(radius_m=centers.tolist(), final=final,
                        mid=snapshots[STEPS // 2], scale_Pa=scale, eta_m2_s=eta)
