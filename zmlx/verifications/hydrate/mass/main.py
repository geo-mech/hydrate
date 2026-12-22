"""恒温浴下的水合物分解与生成。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.hydrate._cell import (
    CP,
    PV,
    RHO,
    TEQ,
    balances,
    constants,
    create,
    set_temperature,
    state,
    step,
)


def solve(case):
    """用两个水合数和三种限量物质，验证双向相变计量及恒温浴供热。

    Created by Codex, 2026-12-21
    """
    starts = [(0.001, 0.5, 0.499), (0.25, 0.001, 0.749), (0.25, 0.749, 0.001)]
    dt, steps = 1e-5, 128
    case.inputs.update(initial_saturations=starts, hydration_numbers=[5, 6], dt_s=dt, steps=steps,
                       bath_K=[TEQ - 2, TEQ - 2, TEQ + 2])
    runs = []
    for nh in case.inputs["hydration_numbers"]:
        gas, latent = constants(nh)
        change = np.array([gas, 1 - gas, -1.])
        for limit, s in enumerate(starts):
            bath = case.inputs["bath_K"][limit]
            model = create(case, bath, s=s, nh=nh)
            initial = PV * RHO * s
            extent = -initial[limit] / change[limit]
            target = initial + extent * change
            expected_heat = extent * (latent + (change @ CP) * (bath - case.inputs["reference_K"]))
            heat, drift, residual = 0., 0., 0.
            for _ in range(steps):
                mass, _, temp = step(model, dt)
                drift = max(drift, abs(temp - bath))
                heat += (mass @ CP) * (bath - temp)
                set_temperature(model, bath)
                inventory, _ = balances(mass, temp, initial, bath, nh)
                residual = max(residual, abs(inventory).max())
            final = state(model)[0]
            runs.append(dict(nh=nh, limiting=limit, initial_kg=initial.tolist(), final_kg=final.tolist(),
                             actual_kg=(final - initial).tolist(), expected_kg=(target - initial).tolist(),
                             expected_heat_J=expected_heat, bath_heat_J=heat, max_drift_K=drift,
                             max_inventory_error_kg=residual))
    actual = np.array([r["actual_kg"] for r in runs])
    expected = np.array([r["expected_kg"] for r in runs])
    for name, err in zip(["甲烷", "水", "水合物"], abs(actual - expected).max(axis=0)):
        case.check(name + " · 终态质量变化最大偏差", err, 0, 1e-8, "kg")
    case.check("限量物质最大剩余量", max(abs(r["final_kg"][r["limiting"]]) for r in runs), 0, 1e-9, "kg")
    case.check("组分库存最大残差", max(r["max_inventory_error_kg"] for r in runs), 0, 1e-8, "kg")
    # 实测最大温度漂移 0.004885 K，取 0.01 K 留约一倍裕度。
    case.check("单步最大温度偏移", max(r["max_drift_K"] for r in runs), 0, 0.01, "K")
    case.check("恒温浴累计供热最大偏差", max(abs(r["bath_heat_J"] - r["expected_heat_J"]) for r in runs),
               0, 1e-3, "J")
    case.samples.update(runs=runs)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_mass", solve))
