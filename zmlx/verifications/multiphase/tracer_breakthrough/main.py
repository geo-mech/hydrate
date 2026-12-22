"""一维被动示踪剂突破。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 按实际面间距建柱，按入口累计输运量采样。
"""

import math

import numpy as np

from zmlx import Seepage
from zmlx.verifications._checks import verify_step

RHO, MU, BETA, PREF = 1000.0, 1e-3, 1e-8, 1e6
N, LENGTH, PHI, PERM, DP, AREA = 80, 10.0, 0.2, 1e-12, 1e5, 1.0
DT = 200.0
STAGES = [0.25, 0.50, 0.75, 1.00]


def _build():
    """建立两端大储量定压的一维单相柱，上游含示踪剂 A，其余为载流体 B。

    Modified by Codex, 2026-12-21: 两个边界放在柱端，按相邻中心距离计算导流系数。
    """
    model = Seepage()
    dx = LENGTH / N
    x = np.r_[0.0, (np.arange(N) + 0.5) * dx, LENGTH]
    vols = [1e6] + [PHI * AREA * dx] * N + [1e6]
    pressures = PREF + DP * (1 - x / LENGTH)
    for i, (p, v) in enumerate(zip(pressures, vols)):
        cell = model.add_cell()
        cell.pos = [x[i], 0.0, 0.0]
        cell.set_pore(p=PREF, v=v, dp=PREF, dv=v * BETA * PREF)
        cell.fluid_number = 1
        fluid = cell.get_fluid(0)
        fluid.den, fluid.vis = RHO, MU
        volume = cell.p2v(float(p))
        fluid.vol = volume
        fluid.component_number = 2
        fraction = 1.0 if i == 0 else 0.0
        for k, fr in enumerate((fraction, 1 - fraction)):
            part = fluid.get_component(k)
            part.den, part.vis = RHO, MU
            part.vol = volume * fr
        if i:
            model.add_face(i - 1, i).cond = PERM * AREA / (x[i] - x[i - 1])
    return model


def _front(x, values, mid=0.5):
    """线性插值求浓度由上游向下游降到中点的位置。"""
    idx = np.where((values[:-1] >= mid) & (values[1:] < mid))[0]
    if not len(idx):
        raise ValueError("剖面中未找到示踪剂前缘")
    i = idx[0]
    return float(np.interp(mid, [values[i + 1], values[i]], [x[i + 1], x[i]]))


def solve(case):
    """比较实际注入量下的示踪剂前缘、注入用时和组分质量守恒。

    Modified by Codex, 2026-12-21: 对入口面逐步积分，按实测 PVI 插值，突破时核对末单元浓度。
    """
    case.inputs.update(cells=N, length_m=LENGTH, porosity=PHI, perm_m2=PERM, pressure_drop_Pa=DP,
                       area_m2=AREA, dt_s=DT, observation_pvi=STAGES)
    model = _build()
    cells = list(model.cells)
    inner = cells[1:-1]
    x = np.array([c.pos[0] for c in inner])
    face = model.get_face(0)
    fluids = [c.get_fluid(0) for c in inner]
    tracer = [f.get_component(0) for f in fluids]
    flux = PERM * AREA * DP / (LENGTH * MU)
    pore_volume = PHI * AREA * LENGTH

    def component_mass(k):
        """累计两端储量和柱内质量。

        Modified by Codex, 2026-12-21: 用精确求和减小大储量单元带来的舍入误差。
        """
        return math.fsum(c.get_fluid(0).get_component(k).mass for c in cells)

    initial = [component_mass(0), component_mass(1)]
    inlet = cells[0].get_fluid(0)
    initial_inlet = inlet.mass
    t = injected = 0.0
    rows = []
    frac = np.zeros(N)
    max_time_error = 0.0
    for target in STAGES:
        volume = target * pore_volume
        expected_time = volume / flux
        while injected < volume:
            if t > 1.1 * expected_time:
                raise RuntimeError(f"注入过慢，未达到 {target} PVI")
            previous = frac
            verify_step(model.iterate(dt=DT), DT)
            dv = face.get_dv(0)
            if not math.isfinite(dv) or dv <= 0:
                raise ValueError("入口输运量必须为有限正数")
            injected += dv
            t += DT
            frac = np.array([a.vol / f.vol for a, f in zip(tracer, fluids)])
        # 在包围目标累计体积的两个时间层间插值，模拟状态本身不回退。
        excess = (injected - volume) / dv
        profile = frac + excess * (previous - frac)
        time = t - excess * DT
        max_time_error = max(max_time_error, abs(time / expected_time - 1))
        if target < 1:
            front = _front(x, profile)
            expected = target * LENGTH
            error = abs(front - expected) / expected
            rows.append(dict(time_s=time, pvi=target, front_m=front, expected_m=expected,
                             relative_error=error))
            case.check(f"前缘相对误差 · {target:.2f} PVI", error, 0, 0.02)
    final = [component_mass(0), component_mass(1)]
    case.check("注入用时最大相对误差", max_time_error, 0, 0.005)
    case.check("累计入口体积与上游失质量折算体积之差", injected - (initial_inlet - inlet.mass) / RHO,
               0, 1e-8, "m³")
    case.check("1 PVI 末单元示踪剂体积分数", float(profile[-1]), 0.5, 0.05)
    case.check("示踪剂 A 总质量残差", abs(final[0] - initial[0]), 0, 1e-5, "kg")
    case.check("载流体 B 总质量残差", abs(final[1] - initial[1]), 0, 1e-5, "kg")
    case.samples.update(x_m=x.tolist(), fraction=profile.tolist(), rows=rows,
                        time_at_1_pvi_s=time, final_step_time_s=t, injected_m3=injected,
                        pore_volume_m3=pore_volume, flux_m3_s=flux)
