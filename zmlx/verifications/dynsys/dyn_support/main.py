"""DynSys 大质量约束与准静力平衡。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.exts import ConjugateGradientSolver
from zmlx.verifications.dynsys._common import create, state

LOAD = 10.
STIFFNESS = (100., 50.)
SPRINGS = [(0, 1, STIFFNESS[0]), (1, 2, STIFFNESS[1])]


def _run(m0, dt):
    """从静止、零位移起步，用两段串联柔量消元计算有限步长的独立解。

    Created by Codex, 2026-12-21
    """
    mass = [m0, 2., 1.]
    model = create(mass, [0.] * 3, [0.] * 3, [0., 0., LOAD], SPRINGS)
    model.iterate(dt, ConjugateGradientSolver(tolerance=1e-20))
    x, v, force = state(model)
    d0, d1, d2 = 2 * np.array(mass) / dt**2
    k1, k2 = STIFFNESS
    # 将惯性项视作对地弹簧，逐级串并联，再由端部反算各节点位移。
    left = d1 + 1 / (1 / k1 + 1 / d0)
    end = LOAD / (d2 + 1 / (1 / k2 + 1 / left))
    middle = end * k2 / (k2 + left)
    ref = np.array([middle * k1 / (k1 + d0), middle, end])
    return dict(mass_kg=m0, dt_s=dt, x_m=x.tolist(), reference_m=ref.tolist(),
                reaction_N=force[0], step_error_m=abs(x - ref).max(),
                velocity_error_m_s=abs(v - 2 * ref / dt).max(),
                residual_N=abs(force - 2 * np.array(mass) * x / dt**2).max())


def solve(case):
    """分开检查有限质量的离散解与理想固定支座的静力解。

    Created by Codex, 2026-12-21
    """
    masses = [1e8, 1e20]
    steps = [1., 10., 100., 1000., 10000.]
    case.inputs.update(support_mass_kg=masses, free_mass_kg=[2., 1.], stiffness_N_m=STIFFNESS,
                       load_N=LOAD, dt_s=steps, solver="ConjugateGradientSolver", tolerance=1e-20)
    runs = [_run(m, dt) for m in masses for dt in steps]
    for key, name, unit in [("step_error_m", "位移", "m"), ("velocity_error_m_s", "速度", "m/s"),
                            ("residual_N", "惯性力平衡", "N")]:
        case.check("有限步长最大" + name + "误差", max(r[key] for r in runs), 0, 1e-8, unit)
    static = np.cumsum([0., LOAD / STIFFNESS[0], LOAD / STIFFNESS[1]])
    fixed = next(r for r in runs if r["mass_kg"] == 1e20 and r["dt_s"] == 1000.)
    case.check("大质量支座位移", fixed["x_m"][0], 0, 1e-10, "m")
    case.check("自由端与中间点的静力位移最大误差", abs(fixed["x_m"][1:] - static[1:]).max(), 0, 1e-7, "m")
    case.check("弹簧传给支座的力", fixed["reaction_N"], LOAD, 2e-6, "N")
    weak = next(r for r in runs if r["mass_kg"] == 1e8 and r["dt_s"] == 1000.)
    case.check("较小支座质量下的支座漂移", weak["x_m"][0], 0.05, 1e-7, "m")
    case.samples.update(runs=runs, static_m=static.tolist())


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("dyn_support", solve))
