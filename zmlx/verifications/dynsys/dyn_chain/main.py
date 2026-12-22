"""DynSys 多自由度组装与动量守恒。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.dynsys._common import create, state


def solve(case):
    """对比逐项组装与合并同类项，独立追踪质心、总动量及内力。

    Created by Codex, 2026-12-21
    """
    mass = np.array([2., 3., 1.])
    x0 = np.array([0.3, -0.1, 0.2])
    v0 = np.array([0.15, 0.1, -0.25])
    springs = [(0, 1, 12.), (1, 2, 7.), (1, 2, 13.)]
    # 直接按两段等效刚度写出矩阵，与逐条弹簧叠加的实现独立。
    stiffness = np.array([[12., -12., 0.], [-12., 32., -20.], [0., -20., 20.]])
    dt, steps = 0.02, 150
    case.inputs.update(mass_kg=mass.tolist(), initial_m=x0.tolist(), initial_m_s=v0.tolist(),
                       springs_i_j_N_m=springs, dt_s=dt, steps=steps)
    models = [create(mass, x0, v0, [0.] * 3, springs) for _ in range(2)]
    for i in range(3):
        models[1].get_p2f(i).merge()
    d = 2 * mass / dt**2
    x, v = x0, v0
    momentum = mass @ v0
    total = mass.sum()
    history, errors = [], []
    for i in range(steps + 1):
        if i:
            for model in models:
                model.iterate(dt)
            x = np.linalg.solve(np.diag(d) + stiffness, d * (x + dt * v))
            v = v - dt * (stiffness @ x) / mass
        t = i * dt
        center = (mass @ x0 + momentum * t) / total
        raw, merged = (state(model) for model in models)
        for pos, vel, force in (raw, merged):
            errors.append([abs(pos - x).max(), abs(vel - v).max(), abs(force + stiffness @ pos).max(),
                           force.sum(), mass @ vel - momentum, mass @ pos / total - center,
                           abs(raw[0] - merged[0]).max(), abs(raw[1] - merged[1]).max()])
        if i % 2 == 0:
            history.append([t, *raw[0], *x, mass @ raw[0] / total, center, mass @ raw[1] - momentum])
    labels = ["稠密解位移", "稠密解速度", "组装受力", "内力合力", "总动量", "质心轨迹", "合并前后位移", "合并前后速度"]
    units = ["m", "m/s", "N", "N", "kg·m/s", "m", "m", "m/s"]
    for label, unit, error in zip(labels, units, np.max(np.abs(errors), axis=0)):
        case.check(label + "最大偏差", error, 0, 1e-10, unit)
    case.samples.update(history=history, columns=["time_s", "x0_m", "x1_m", "x2_m", "ref0_m", "ref1_m",
                                                 "ref2_m", "center_m", "ref_center_m", "momentum_error_kg_m_s"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("dyn_chain", solve))
