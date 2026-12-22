"""绝热封闭单元分解与温降。

Created by Codex, 2026-12-21
Modified by DeepSeek, 2026-12-22: 平衡参考解移到共享模块，绝热与循环算例共用同一组方程。
"""

import numpy as np

from zmlx.verifications.hydrate._cell import (
    P0,
    PV,
    RHO,
    SAT,
    TEQ,
    balances,
    create,
    state,
    step,
)
from zmlx.verifications.hydrate._equilibrium import P1, T1, _equilibrium


def solve(case):
    """比较不同过热度下的分解量、温降、升压和逐步能量残差。

    Created by Codex, 2026-12-21
    Modified by DeepSeek, 2026-12-22: 参考解改由共享模块提供，输入和计算结果不变。
    """
    dt, steps = 0.01, 16
    case.inputs.update(dt_s=dt, steps=steps, initial_excess_K=[0.5, 1., 2., 3.],
                       segment_Pa_K=[[P0, TEQ], [P1, T1]])
    runs = []
    initial = PV * RHO * SAT
    for delta in case.inputs["initial_excess_K"]:
        t = TEQ + delta
        model = create(case, t)
        ref = _equilibrium(initial, t)
        history = []
        for i in range(steps + 1):
            mass, p, temp = state(model) if i == 0 else step(model, dt)
            inventory, energy = balances(mass, temp, initial, t)
            history.append([i * dt, initial[2] - mass[2], p, temp, energy, abs(inventory).max()])
        if not (0 < history[-1][1] < initial[2] and P0 < p < P1 and TEQ < temp < t):
            raise ValueError("预期部分分解、降温并升压至所选相平衡区间内")
        runs.append(dict(initial_K=t, reference=ref, history=history))
    histories = np.array([r["history"] for r in runs])
    errors = histories[:, -1, 1:4] - np.array([r["reference"] for r in runs])
    for err, (label, limit, unit) in zip(abs(errors).max(axis=0), [
        ("分解量", 1e-8, "kg"), ("压力", 0.01, "Pa"), ("温度", 1e-8, "K"),
    ]):
        case.check("终态" + label + "最大偏差", err, 0, limit, unit)
    case.check("绝热能量最大残差", abs(histories[:, :, 4]).max(), 0, 1e-4, "J")
    case.check("组分库存最大残差", histories[:, :, 5].max(), 0, 1e-9, "kg")
    case.samples.update(columns=["time_s", "decomposed_kg", "pressure_Pa", "temperature_K",
                                 "energy_error_J", "inventory_error_kg"],
                        reference_columns=["decomposed_kg", "pressure_Pa", "temperature_K"], runs=runs)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_adiabatic", solve))
