"""二氧化碳水合物封闭单元的分解与生成。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 独立计算产物质量分数和分解热，共用封闭单元的状态检查。
"""

import numpy as np

from zmlx.reactions import co2_hydrate
from zmlx.verifications.hydrate._cell import CP, P0, PV, RHO, T_REF, create_co2, set_temperature, state, step

TEQ = float(co2_hydrate.get_t(P0))
NH = 5.75


def constants(nh=NH):
    """按模型约定的摩尔质量和每摩尔分解热独立折算。

    Modified by Codex, 2026-12-21: 不再调用被测工厂的产气比例和分解热函数。
    """
    molar_mass = 0.04401 + 0.018015 * nh
    return 0.04401 / molar_mass, 60000.0 / molar_mass


def solve(case):
    """分别检查气相限量生成、水相限量生成和固相限量分解的计量与恒温浴供热。

    Modified by Codex, 2026-12-21: 逐步核对推进时间及三相等温条件，以共同温度核算供热。
    """
    dt, steps = 1e-5, 128
    starts = [(0.001, 0.5, 0.499), (0.25, 0.001, 0.749), (0.25, 0.749, 0.001)]
    limiting = [0, 1, 2]
    baths = [TEQ - 2.0, TEQ - 2.0, TEQ + 2.0]
    case.inputs.update(initial_saturations=starts, limiting_names=["gas", "water", "hydrate"],
                       baths_K=baths, dt_s=dt, steps=steps, pressure_Pa=P0, equilibrium_K=TEQ)
    gas, latent = constants()
    change = np.array([gas, 1.0 - gas, -1.0])
    runs = []
    for limit, s, bath in zip(limiting, starts, baths):
        model = create_co2(case, bath, p=P0, s=s, nh=NH)
        initial = PV * RHO * np.array(s)
        extent = -initial[limit] / change[limit]
        target = initial + extent * change
        expected_heat = extent * (latent + (change @ CP) * (bath - T_REF))
        heat, drift, residual = 0.0, 0.0, 0.0
        for _ in range(steps):
            mass, _, temp = step(model, dt)
            drift = max(drift, abs(temp - bath))
            heat += float((mass @ CP) * (bath - temp))
            set_temperature(model, bath)
            dm = initial[2] - mass[2]
            inventory = mass[:2] - initial[:2] - dm * np.array([gas, 1.0 - gas])
            residual = max(residual, float(np.abs(inventory).max()))
        final = state(model)[0]
        runs.append(dict(limiting=limit, initial_kg=initial.tolist(), final_kg=final.tolist(),
                         actual_kg=(final - initial).tolist(),
                         expected_kg=(target - initial).tolist(),
                         expected_heat_J=float(expected_heat), bath_heat_J=heat,
                         max_drift_K=drift, max_inventory_error_kg=residual))
    actual = np.array([r["actual_kg"] for r in runs])
    expected = np.array([r["expected_kg"] for r in runs])
    for i, name in enumerate(["二氧化碳", "水", "水合物"]):
        case.check(name + " · 终态质量变化最大偏差", abs(actual[:, i] - expected[:, i]).max(),
                   0, 1e-8, "kg")
    case.check("限量物质最大剩余量", max(abs(r["final_kg"][r["limiting"]]) for r in runs),
               0, 1e-9, "kg")
    case.check("组分库存最大残差", max(r["max_inventory_error_kg"] for r in runs), 0, 1e-8, "kg")
    case.check("单步最大温度偏移", max(r["max_drift_K"] for r in runs), 0, 0.01, "K")
    case.check("恒温浴累计供热最大偏差",
               max(abs(r["bath_heat_J"] - r["expected_heat_J"]) for r in runs), 0, 1e-3, "J")
    case.samples.update(runs=runs, mg=gas, latent_J_kg=latent,
                        columns=["initial_kg", "final_kg", "actual_kg", "expected_kg"])
