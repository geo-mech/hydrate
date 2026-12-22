"""水油柱的恒物性与线性孔隙模型，水相编号 0，油相编号 1。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx import Seepage, tfc

RHO = (1000., 800.)
BETA = 1e-9
P_REF = 1e6


def column(case, sw, pressures, volumes, cond, *, dz=1., gravity=0., power=2, oil_mu=1e-3):
    """建立相邻单元以面相连的封闭柱，cond 是面传导系数 kA/Δz。

    Created by Codex, 2026-12-21
    """
    if not len(sw) == len(pressures) == len(volumes):
        raise ValueError("饱和度、压力与体积数组必须等长")
    model = Seepage()
    model.gravity = (0., 0., gravity)
    mu = (1e-3, oil_mu)
    knots = np.linspace(0., 1., 1001)
    case.inputs.update(density_kg_m3=RHO, viscosity_Pa_s=mu, beta_per_Pa=BETA,
                       reference_Pa=P_REF, kr_power=power, kr_knots=len(knots))
    for phase in range(2):
        model.set_kr(phase, knots.tolist(), (knots**power).tolist())
    for i, (s, p, v) in enumerate(zip(sw, pressures, volumes)):
        c = model.add_cell()
        c.pos = [0., 0., i * dz]
        c.set_pore(p=P_REF, v=v, dp=P_REF, dv=v * BETA * P_REF)
        c.fluid_number = 2
        for phase, fraction in enumerate((s, 1 - s)):
            f = c.get_fluid(phase)
            f.den = RHO[phase]
            f.vis = mu[phase]
            f.vol = c.p2v(float(p)) * fraction
        if i:
            model.add_face(i - 1, i).cond = cond
    return model


def saturation(model):
    """按各单元实际流体总体积计算第 0 相饱和度，拒绝非法数值。

    Created by Codex, 2026-12-21
    """
    total = tfc.get_v(model)
    sw = tfc.get_v(model, 0) / total
    if (not np.all(np.isfinite(total) & (total > 0)) or
            not np.all(np.isfinite(sw) & (sw >= -1e-12) & (sw <= 1 + 1e-12))):
        raise ValueError("单元流体体积或饱和度不合法")
    return sw
