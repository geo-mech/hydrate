"""封闭单元流固换热。

Created by Codex, 2026-12-21
"""

import math

import numpy as np

from zmlx import Seepage

TEMP, CAPACITY, EXCHANGE = 0, 1, 2
FLUID_TEMP, SPECIFIC_HEAT = 0, 1


def solve(case):
    """绝热单元内两种热容交换热量，检验温差衰减、热量收支及零换热对照。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 记录流固温度序列与解析解的衰减率。
    """
    mass, cp, solid, g = 2.0, 4000.0, 4000.0, 20.0
    fluid = mass * cp
    ts, tf, dt, steps = 280.0, 340.0, 20.0, 10
    case.inputs.update(mass_kg=mass, cp_J_kgK=cp, solid_J_K=solid, g_W_K=g,
                       solid_K=ts, fluid_K=tf, dt_s=dt, steps=steps, control_g_W_K=0.0)
    model = Seepage()
    c = model.add_cell()
    c.fluid_number = 1
    f = c.get_fluid(0)
    f.mass = mass
    f.set_attr(SPECIFIC_HEAT, cp)
    f.set_attr(FLUID_TEMP, tf)
    c.set_attr(CAPACITY, solid)
    c.set_attr(TEMP, ts)
    rate = g * (1 / solid + 1 / fluid)
    equilibrium = (solid * ts + fluid * tf) / (solid + fluid)
    errors = []
    case.samples.update(time_s=[], solid_K=[], fluid_K=[], decay_per_s=rate, equilibrium_K=equilibrium)
    for i in range(steps + 1):
        # 首次调用仅做零换热对照，随后才开始计时。
        c.set_attr(EXCHANGE, g if i else 0.0)
        model.exchange_heat(dt=dt, ca_t=TEMP, ca_mc=CAPACITY, ca_g=EXCHANGE,
                            fa_t=FLUID_TEMP, fa_c=SPECIFIC_HEAT)
        s, t = c.get_attr(TEMP), f.get_attr(FLUID_TEMP)
        case.samples["time_s"].append(i * dt)
        case.samples["solid_K"].append(s)
        case.samples["fluid_K"].append(t)
        if not i:
            case.check("零换热 · 最大温度变化", np.max(np.abs([s - ts, t - tf])), 0, 1e-10, "K")
        decay = math.exp(-rate * dt * i)
        errors.append([abs(s - (equilibrium + (ts - equilibrium) * decay)),
                       abs(t - (equilibrium + (tf - equilibrium) * decay)),
                       abs(solid * (s - ts) + fluid * (t - tf))])
    solid_err, fluid_err, residual = np.max(errors, axis=0)
    case.check("固体最大温差", solid_err, 0, 1e-4, "K")
    case.check("流体最大温差", fluid_err, 0, 1e-4, "K")
    case.check("全时段最大能量残差", residual, 0, 1e-6, "J")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("heat_exchange", solve))
