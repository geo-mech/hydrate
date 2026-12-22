"""单相等温渗流的独立验证，直接调用 Seepage 的流动求解器。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx import Seepage

RHO = 1000.0
MU = 1e-3
P_REF = 1e6
STORAGE = 1e-7  # 单位参考体积的孔隙压缩系数，Pa⁻¹


def _column(case, pressures, dz, cond, boundary_volume=1.0, gravity=0.0):
    """创建沿 z 排列的单相柱，给定面传导系数 kA/L，不含黏度。

    Created by Codex, 2026-12-21
    """
    model = Seepage()
    model.gravity = (0.0, 0.0, gravity)
    case.inputs.update(rho_kg_m3=RHO, mu_Pa_s=MU, p_ref_Pa=P_REF, storage_per_Pa=STORAGE,
                       dz_m=dz, gravity_z_m_s2=gravity, face_cond_m3=cond,
                       inner_volume_m3=1.0, end_volume_m3=boundary_volume)
    for i, p in enumerate(pressures):
        cell = model.add_cell()
        cell.pos = [0.0, 0.0, dz * i]
        volume = boundary_volume if i in (0, len(pressures) - 1) else 1.0
        cell.set_pore(p=P_REF, v=volume, dp=P_REF, dv=volume * STORAGE * P_REF)
        cell.fluid_number = 1
        fluid = cell.get_fluid(0)
        fluid.den = RHO
        fluid.vis = MU
        fluid.vol = cell.p2v(float(p))
        if i:
            model.add_face(i - 1, i).cond = cond
    return model


def _mass(model):
    """取每个单元的流体质量，单位 kg。

    Created by Codex, 2026-12-21
    """
    return np.array([c.get_fluid(0).mass for c in model.cells])
