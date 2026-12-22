"""DynSys 自由运动与分段恒力。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.dynsys._common import create, state


def solve(case):
    """检验无力平移、非零初速、恒力、卸载和反向加载的解析轨迹。

    Created by Codex, 2026-12-21
    """
    masses = [2., 3.]
    x0, v0 = [0.25, 1.], [0.5, -0.75]
    loads = [6., 0., -6.]
    dt, count = 0.025, 40
    case.inputs.update(mass_kg=masses, initial_m=x0, initial_m_s=v0, loads_N=loads,
                       dt_s=dt, steps_per_segment=count)
    model = create(masses, x0, v0, [0., 0.])
    history, errors = [], []
    for segment, load in enumerate(loads):
        model.get_p2f(1).c = load
        for i in range(1, count + 1):
            model.iterate(dt)
            x, v, f = state(model)
            t = (segment * count + i) * dt
            # 将外力拆成从各切换时刻开始的阶跃，直接积分到任意观测时刻。
            elapsed = np.maximum(0., t - np.arange(segment + 1) * count * dt)
            jumps = np.diff([0., *loads[:segment + 1]])
            exact_x = x0[1] + v0[1] * t + 0.5 * jumps @ (elapsed**2) / masses[1]
            exact_v = v0[1] + jumps @ elapsed / masses[1]
            errors.append([x[0] - x0[0] - v0[0] * t, v[0] - v0[0], x[1] - exact_x,
                           v[1] - exact_v, max(abs(f[0]), abs(f[1] - load))])
            history.append([t, *x, *v, exact_x, exact_v])
    for name, unit, error in zip(["自由运动位置", "自由运动速度", "变载位置", "变载速度", "受力"],
                                 ["m", "m/s", "m", "m/s", "N"], np.max(np.abs(errors), axis=0)):
        case.check(name + "最大误差", error, 0, 1e-10, unit)
    case.samples.update(history=history, columns=["time_s", "free_m", "loaded_m", "free_m_s",
                                                 "loaded_m_s", "exact_m", "exact_m_s"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("dyn_free", solve))
