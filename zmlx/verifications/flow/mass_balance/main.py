"""封闭双单元压力弛豫。

Created by Codex, 2026-12-21
"""

import math

import numpy as np

from zmlx.verifications._checks import verify_step
from zmlx.verifications.flow._column import MU, STORAGE, _column, _mass


def solve(case):
    """封闭两单元压力弛豫，分别对照连续解与后向欧拉离散解。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 记录两端压力和连续解的时间序列。
    """
    initial, dt, steps, cond = [2e6, 1e6], 1000.0, 100, 1e-15
    case.inputs.update(p0_Pa=initial, dt_s=dt, steps=steps)
    model = _column(case, initial, 1.0, cond)
    before = _mass(model)
    rate = 2 * cond / (MU * STORAGE * 1.0)
    mean = np.mean(initial)
    offsets = np.array(initial) - mean
    errors = []
    case.samples.update(time_s=[0.0], pressure_Pa=[initial], exact_Pa=[initial])
    for i in range(1, steps + 1):
        verify_step(model.iterate(dt=dt), dt)
        p = np.array([c.pre for c in model.cells])
        exact = mean + offsets * math.exp(-rate * i * dt)
        implicit = mean + offsets * (1 + rate * dt) ** (-i)
        case.samples["time_s"].append(i * dt)
        case.samples["pressure_Pa"].append(p.tolist())
        case.samples["exact_Pa"].append(exact.tolist())
        errors.append([abs(math.fsum(_mass(model) - before)),
                       abs(p - exact).max(), abs(p - implicit).max()])
    mass, continuous, discrete = np.max(errors, axis=0)
    case.check("全时段最大质量残差", mass, 0, 1e-8, "kg")
    # 时间离散误差实测约 1824 Pa，取 4000 Pa 留约一倍裕度。
    case.check("相对连续解的最大绝对误差", continuous, 0, 4000, "Pa")
    case.check("相对后向欧拉解的最大绝对误差", discrete, 0, 1e-3, "Pa")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("mass_balance", solve))
