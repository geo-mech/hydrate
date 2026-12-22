"""固相占位与导流能力。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx import Interp1
from zmlx.verifications.storage._common import P0, PERM, PHI, RHO, TEMP, advance, create

STEPS, RELAX = 40, 0.3
KNOTS = [0., 0.25, 0.5, 0.75, 1.]
VALUES = [0., 0.0625, 0.25, 0.5625, 1.]


def _run(solid, enabled):
    """等压两单元保持相含量不变，单独观察逐步导流更新。

    Created by Codex, 2026-12-21
    """
    gr = Interp1(x=KNOTS, y=VALUES) if enabled else None
    model = create([0., 1., 2.], 1e8, solid=solid, gr=gr)
    face = model.get_face(0)
    target = np.interp(1 - solid, KNOTS, VALUES) if enabled else 1.
    reference = target + (1 - target) * (1 - RELAX)**np.arange(STEPS + 1)
    ratios, errors = [], []
    for i in range(STEPS + 1):
        if i:
            advance(model, 1., i)
        ratios.append(face.cond / PERM)
        for cell in model.cells:
            errors.append([cell.pre - P0, cell.get_fluid(0).mass - RHO * PHI * (1 - solid),
                           cell.get_fluid(1).mass - 900. * PHI * solid])
    return dict(solid=solid, enabled=enabled, target=target, ratios=ratios, reference=reference.tolist(),
                max_errors=np.max(np.abs(errors), axis=0).tolist())


def solve(case):
    """同时检验曲线节点、区间插值和省略 gr 时的恒导流对照。

    Created by Codex, 2026-12-21
    """
    fractions = [0., 0.25, 0.5, 0.625, 0.75]
    case.inputs.update(pressure_Pa=P0, temperature_K=TEMP, porosity=PHI, modulus_Pa=1e8,
                       perm_m2=PERM, cell_side_m=1., density_kg_m3=[RHO, 900.], solid_saturation=fractions,
                       gr_x=KNOTS, gr_y=VALUES, relaxation=RELAX, steps=STEPS, dt_s=1.)
    runs = [_run(s, True) for s in fractions]
    control = _run(0.75, False)
    pressure, water, solid = np.max([r["max_errors"] for r in runs + [control]], axis=0)
    ratios = np.array([r["ratios"] for r in runs])
    case.check("逐步导流比最大误差", abs(ratios - [r["reference"] for r in runs]).max(), 0, 1e-12)
    case.check("末步距目标导流比最大偏差", abs(ratios[:, -1] - [r["target"] for r in runs]).max(), 0, 1e-6)
    case.check("关闭 gr 的导流比最大漂移", abs(np.array(control["ratios"]) - 1).max(), 0, 1e-12)
    case.check("等压对照最大压力漂移", pressure, 0, 1e-5, "Pa")
    case.check("液相质量最大残差", water, 0, 1e-10, "kg")
    case.check("固相质量最大残差", solid, 0, 1e-10, "kg")
    case.samples.update(runs=runs, control=control, error_columns=["pressure_Pa", "water_kg", "solid_kg"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("conductance", solve))
