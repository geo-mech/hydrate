"""相对渗透率与分流量。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications._checks import verify_step
from zmlx.verifications.multiphase._column import BETA, column


def solve(case):
    """用相同初始饱和度的双单元核对两相的绝对输运量与含水率。

    Created by Codex, 2026-12-21
    """
    grid = np.linspace(0., 1., 21)
    cond, dt, oil_mu = 1e-12, 0.1, 0.004
    pressures, volume = [1.1e6, 1e6], 1.
    case.inputs.update(p0_Pa=pressures, volume_m3=volume, cond_m3=cond, dt_s=dt)
    actual, exact = [], []
    for s in grid:
        m = column(case, [s, s], pressures, [volume]*2, cond, oil_mu=oil_mu)
        mobility = np.array([s**2 / 0.001, (1 - s)**2 / oil_mu])
        dp = (pressures[0] - pressures[1]) / (1 + 2 * dt * cond * mobility.sum() / (BETA * volume))
        dv = dt * cond * dp * mobility
        exact.append([dv[0], dv[1], mobility[0] / mobility.sum()])
        verify_step(m.iterate(dt=dt), dt)
        face = m.get_face(0)
        water, oil = face.get_dv(0), face.get_dv(1)
        if water + oil <= 0:
            raise ValueError("正向压差下没有正向输运")
        actual.append([water, oil, water / (water + oil)])
    actual, exact = np.array(actual), np.array(exact)
    diff = np.max(abs(actual - exact), axis=0)
    case.check("水相最大输运偏差", diff[0], 0, 1e-11, "m³")
    case.check("油相最大输运偏差", diff[1], 0, 1e-11, "m³")
    case.check("分流量最大偏差", diff[2], 0, 1e-6)
    case.check("无水端含水率", actual[0, 2], 0, 1e-12)
    case.check("纯水端含水率", actual[-1, 2], 1, 1e-12)
    case.check("等饱和度含水率", actual[10, 2], 0.8, 1e-6)
    case.samples.update(sw=grid.tolist(), columns=["water_m3", "oil_m3", "water_cut"],
                        actual=actual.tolist(), exact=exact.tolist())


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("fractional_flow", solve))
