"""DynSys 单自由度振动与数值耗散。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.dynsys._common import create, state

MASS, K, AMPLITUDE = 2., 8., 1.
OMEGA = np.sqrt(K / MASS)


def _run(n):
    """在一个物理周期内逐步核算位移、速度、能量损失和离散方程残差。

    Created by Codex, 2026-12-21
    """
    model = create([MASS], [AMPLITUDE], [0.], [0.])
    model.get_p2f(0).add(0, -K)
    dt = 2 * np.pi / (OMEGA * n)
    history = [[0., AMPLITUDE, 0.]]
    for i in range(1, n + 1):
        model.iterate(dt)
        x, v, _ = state(model)[:, 0]
        history.append([i * dt, x, v])
    t, x, v = np.array(history).T
    exact_x = AMPLITUDE * np.cos(OMEGA * t)
    exact_v = -AMPLITUDE * OMEGA * np.sin(OMEGA * t)
    energy = (MASS * v**2 + K * x**2) / 2
    dx = np.diff(x)
    return dict(steps=n, dt_s=dt, max_x_m=abs(x - exact_x).max(), max_v_m_s=abs(v - exact_v).max(),
                loss_fraction=1 - energy[-1] / energy[0], energy_growth_J=max(0., np.diff(energy).max()),
                balance_J=abs(np.diff(energy) + K * dx**2 / 2).max(),
                kinematic_m=abs(dx - dt * (v[1:] + v[:-1]) / 2).max(),
                impulse_N_s=abs(MASS * np.diff(v) + dt * K * x[1:]).max(),
                history=np.column_stack([t, x, v, exact_x, exact_v, energy])[::n // 40].tolist())


def solve(case):
    """区分积分格式的数值耗散和程序求解该格式的误差。

    Created by Codex, 2026-12-21
    """
    counts = [40, 80, 160, 320, 640]
    case.inputs.update(mass_kg=MASS, stiffness_N_m=K, amplitude_m=AMPLITUDE, initial_m_s=0.,
                       steps_per_period=counts)
    runs = [_run(n) for n in counts]
    for key, label, unit in [("kinematic_m", "位移更新", "m"), ("impulse_N_s", "冲量", "N·s"),
                             ("energy_growth_J", "单步能量增量正部", "J"), ("balance_J", "离散能量收支", "J")]:
        case.check(label + "最大残差", max(r[key] for r in runs), 0, 1e-10, unit)
    for key, label in [("max_x_m", "位移"), ("max_v_m_s", "速度"), ("loss_fraction", "周期能量损失")]:
        values = np.array([r[key] for r in runs])
        orders = np.log2(values[:-1] / values[1:])
        case.check(label + "后三次加密的最大阶数偏差", abs(orders[-3:] - 1).max(), 0, 0.12)
    case.check("最细步长位移最大误差", runs[-1]["max_x_m"], 0, 0.02 * AMPLITUDE, "m")
    case.check("最细步长速度最大误差", runs[-1]["max_v_m_s"], 0, 0.02 * AMPLITUDE * OMEGA, "m/s")
    case.samples.update(runs=runs, columns=["time_s", "position_m", "velocity_m_s", "exact_m",
                                            "exact_m_s", "energy_J"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("dyn_oscillator", solve))
