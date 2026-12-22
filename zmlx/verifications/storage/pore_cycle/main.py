"""封闭孔隙的压缩与回弹。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.storage._common import MODULI, P0, PHI, RHO, TEMP, advance, create


def solve(case):
    """施加零压孔隙体积偏移，按固定储量独立预测每次松弛后的压力。

    Created by Codex, 2026-12-21
    """
    targets = [-0.005, 0., 0.005, 0.]
    weights = [0., 0.25, 0.5, 1.]
    probes = np.linspace(3e6, 7e6, 9)
    case.inputs.update(moduli_Pa=MODULI, initial_Pa=P0, reference_volume_m3=PHI, temperature_K=TEMP,
                       density_kg_m3=RHO, target_offsets=targets, relaxation=weights, dt_s=1.)
    runs = []
    for modulus in MODULI:
        model = create([0., 1.], modulus)
        cell = model.get_cell(0)
        fluid = cell.get_fluid(0)
        a, b = (model.reg_cell_key(key) for key in ("target_v0", "target_k"))
        slope = PHI / modulus
        base = PHI - slope * P0
        volumes = [cell.p2v(p) for p in probes]
        offset = 0.
        rows = []
        for target in targets:
            cell.set_attr(a, base + target * PHI)
            cell.set_attr(b, slope)
            for weight in weights:
                model.update_pore(a, b, relax_factor=weight)
                offset += weight * (target - offset)
                ref = P0 - modulus * offset
                p = cell.pre
                advance(model, 1., len(rows) + 1)
                rows.append([ref, p, cell.pre, cell.v0 - (base + PHI * offset),
                             cell.k / slope - 1, fluid.mass - PHI * RHO, cell.p2v(cell.pre) - PHI])
        runs.append(dict(modulus_Pa=modulus, volumes_m3=volumes, history=rows))
    expected = PHI * (1 + (probes - P0) / np.array(MODULI)[:, None])
    hist = np.array([r["history"] for r in runs])
    case.check("初始压力体积关系最大误差",
               abs(np.array([r["volumes_m3"] for r in runs]) - expected).max(), 0, 1e-12, "m³")
    case.check("更新前后孔隙柔量最大相对误差", abs(hist[:, :, 4]).max(), 0, 1e-12)
    case.check("零压孔隙体积最大误差", abs(hist[:, :, 3]).max(), 0, 1e-12, "m³")
    case.check("更新后及推进后最大压力误差", abs(hist[:, :, 1:3] - hist[:, :, :1]).max(), 0, 1e-5, "Pa")
    case.check("循环结束压力偏移", abs(hist[:, -1, 2] - P0).max(), 0, 1e-5, "Pa")
    case.check("最大质量残差", abs(hist[:, :, 5]).max(), 0, 1e-10, "kg")
    case.check("最大充填体积残差", abs(hist[:, :, 6]).max(), 0, 1e-12, "m³")
    case.samples.update(probes_Pa=probes.tolist(), runs=runs,
                        columns=["reference_Pa", "after_update_Pa", "after_step_Pa", "v0_error_m3",
                                 "compliance_relative_error", "mass_error_kg", "volume_error_m3"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("pore_cycle", solve))
