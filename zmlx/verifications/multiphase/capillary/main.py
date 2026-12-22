"""异质单元的毛管压力平衡。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx import FluDef, capillary, create_cube, tfc
from zmlx.verifications.multiphase._column import saturation


def _create(left, slopes):
    """以两条不同斜率的线性毛管压力曲线构成等孔隙体积的水平双单元。

    Created by Codex, 2026-12-21
    """
    m = tfc.create(
        create_cube(x=[0., 1., 2.], y=[0., 1.], z=[0., 1.]),
        fludefs=[FluDef(den=800., vis=0.001, name="oil"), FluDef(den=1000., vis=0.001, name="water")],
        s=lambda x, y, z: [left, 1 - left] if x < 1 else [1 - left, left],
        p=1e6, temperature=290., porosity=0.25, perm=1e-12, pore_modulus=1e9,
        tags=["disable_flow"], disable_update_den=True, disable_update_vis=True,
        disable_ther=True, disable_heat_exchange=True, strict=True)
    for phase in (0, 1):
        m.set_kr(phase, [0., 1.], [0., 1.])
    capillary.add_setting(m, fid0="oil", fid1="water", get_idx=lambda x, y, z: int(x > 1),
                          data=[([0., 1.], [0., k]) for k in slopes])
    return m


def solve(case):
    """从平衡两侧及平衡点启动，检查毛管压力、单元体积和各相质量。

    Created by Codex, 2026-12-21
    """
    slopes, dt, steps = [1e5, 2e5], 5000., 40
    equilibrium = np.array(slopes[::-1]) / sum(slopes)
    starts = [0.2, 0.9, float(equilibrium[0])]
    case.inputs.update(slopes_Pa=slopes, dt_s=dt, steps=steps, left_initial_oil=starts,
                       volume_m3=0.25, perm_m2=1e-12, pressure_Pa=1e6, temperature_K=290.,
                       density_kg_m3=[800., 1000.], viscosity_Pa_s=0.001)
    histories, changes, dv = [], [], []
    for left in starts:
        m = _create(left, slopes)
        initial = np.array([m.get_fluid_mass(i) for i in (0, 1)])
        history = [saturation(m)]
        for _ in range(steps):
            tfc.iterate(m, dt=dt, strict=True)
            history.append(saturation(m))
            changes.append(np.array([m.get_fluid_mass(i) for i in (0, 1)]) - initial)
            dv.append(tfc.get_v(m) - 0.25)
        if tfc.get_time(m) != steps * dt:
            raise RuntimeError("毛管力算例未推进到指定时刻")
        histories.append(history)
    curves = np.array(histories)
    end = curves[:, -1]
    case.check("终态油饱和度最大偏差", abs(end - equilibrium).max(), 0, 1e-6)
    case.check("终态最大毛管压差", abs(end[:, 0]*slopes[0] - end[:, 1]*slopes[1]).max(), 0, 0.1, "Pa")
    case.check("平衡初态最大漂移", abs(curves[-1] - equilibrium).max(), 0, 1e-9)
    case.check("单元总体积最大变化", np.max(np.abs(dv)), 0, 1e-10, "m³")
    for label, err in zip(["油", "水"], np.max(np.abs(changes), axis=0)):
        case.check(label + " · 最大质量残差", err, 0, 1e-8, "kg")
    case.samples.update(time_s=(dt * np.arange(steps + 1)).tolist(), saturation=curves.tolist(),
                        equilibrium=equilibrium.tolist())


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("capillary", solve))
