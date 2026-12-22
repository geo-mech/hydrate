"""静水柱与撤去重力对照。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications._checks import verify_step
from zmlx.verifications.flow._column import MU, P_REF, RHO, STORAGE, _column, _mass


def solve(case):
    """检查静水压力与重力的平衡，再解除重力确认同一压差会驱动流动。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 保留撤去重力前后的压力剖面和独立解。
    """
    dz, g, dt, steps, cond = 1.0, -9.81, 1e5, 10, 1e-15
    initial = P_REF - RHO * g * dz * np.arange(10, -1, -1)
    case.inputs.update(top_Pa=P_REF, nodes=len(initial), dt_s=dt, steps=steps, control_g=0.0)
    model = _column(case, initial, dz, cond, gravity=g)
    before = _mass(model)
    errors = []
    for _ in range(steps):
        verify_step(model.iterate(dt=dt), dt)
        errors.append(abs(np.array([c.pre for c in model.cells]) - initial))
    case.check("全时段最大压力漂移", np.max(errors), 0, 1e-4, "Pa")
    case.check("最大单元质量漂移", abs(_mass(model) - before).max(), 0, 1e-8, "kg")
    equilibrium = [c.pre for c in model.cells]
    model.gravity = (0.0, 0.0, 0.0)
    verify_step(model.iterate(dt=dt), dt)
    # 独立组装无重力时的后向欧拉方程。两端各只有一个相邻单元。
    n = len(initial)
    gradient = np.diff(np.eye(n), axis=0)
    matrix = np.eye(n) + (dt * cond / (MU * STORAGE)) * (gradient.T @ gradient)
    reference = np.linalg.solve(matrix, initial)
    actual = np.array([c.pre for c in model.cells])
    case.samples.update(z_m=(np.arange(n) * dz).tolist(), initial_Pa=initial.tolist(),
                        equilibrium_Pa=equilibrium, reference_Pa=reference.tolist(), actual_Pa=actual.tolist())
    case.check("撤去重力后底部压降", initial[0] - actual[0], initial[0] - reference[0], 1e-3, "Pa")
    case.check("撤去重力后最大压力误差", abs(actual - reference).max(), 0, 1e-3, "Pa")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrostatic", solve))
