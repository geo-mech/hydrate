"""液态水与甲烷水合物物性。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 提供输运算例所用水物性的独立参考值。
"""

import numpy as np

from zmlx.fluids import ch4_hydrate, h2o
from zmlx.verifications.properties._reference import compare, reference_table


def _formula(p, t):
    """按液态水默认经验式分别计算密度和黏度。

    Created by Codex, 2026-12-21
    """
    return np.array([999.8 * (1 + p / 2e9) * (1 - (t - 277.)**2 / 156800.),
                     2e-6 * np.exp(1808.5 / t)])


def water_at_280(pressure):
    """返回给定压力下 280 K 水的参考密度和黏度。

    Created by Codex, 2026-12-21
    """
    return reference_table(_formula, 272., 300.)((pressure, 280.))


def solve(case):
    """核对水物性与水合物固相约定，再与文献中的晶体密度和比热拟合比较。

    Created by Codex, 2026-12-21
    """
    compare(case, "h2o", h2o.create(), _formula, [272., 300.], 4200.)
    solid = ch4_hydrate.create()
    celsius = np.array([1., 5., 10., 15.])
    p = 31.5e6
    case.inputs.update(hydrate_pressure_Pa=p, hydrate_temperature_C=celsius.tolist(),
                       hydrate_source="Waite et al. (2007), Eq. 7 and Table 1, doi:10.1111/j.1365-246X.2007.03382.x")
    density = np.array([solid.den(p, t + 273.15) for t in celsius])
    viscosity = np.array([solid.vis(p, t + 273.15) for t in celsius])
    case.check("水合物密度常数最大偏差", abs(density - 919.7).max(), 0, 1e-9, "kg/m³")
    case.check("水合物不可流动标记最大相对误差", abs(viscosity / 1e30 - 1).max(), 0, 1e-12)
    case.check("水合物比热容", solid.specific_heat, 2100., 1e-9, "J/(kg·K)")
    ref_density = 926.45 - 0.239 * celsius - 3.73e-4 * celsius**2
    ref_cp = 2160 + 6.1 * celsius
    den_bias = density / ref_density - 1
    cp_bias = solid.specific_heat / ref_cp - 1
    case.samples.update(hydrate_density_ref_kg_m3=ref_density.tolist(), hydrate_cp_ref_J_kgK=ref_cp.tolist(),
                        hydrate_density_relative=den_bias.tolist(), hydrate_cp_relative=cp_bias.tolist())
    case.samples["observations"].append(
        f"水合物常数相对 Waite 等拟合的最大绝对偏差为密度 {abs(den_bias).max():.2%}、"
        f"比热 {abs(cp_bias).max():.2%}。")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("water_hydrate", solve))
