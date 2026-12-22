"""一维溶质分子扩散（Fick 第二定律）。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 从给定温压独立折算扩散参数。
"""

import math

import numpy as np
from scipy.special import erfc

from zmlx import create_aqueous, create_cube, diffusion, linspace, tfc
from zmlx.verifications.properties.water_hydrate.main import water_at_280

D, L, N, PHI = 1e-9, 0.4, 160, 0.2
CL, CR = 0.06, 0.01
DT, STEPS = 1000.0, 300
OBSERVE = (100, 300)
PROFILE_TOL = 0.0015


def _concentration(model):
    """直接读取各单元的质量分数，避免 numpy 快照缓存掩盖更新。"""
    values = []
    for cell in model.cells:
        fluid = cell.get_fluid(0)
        values.append(float(fluid.get_component(1).mass / fluid.mass))
    return np.array(values)


def _solute_mass(model):
    """统计模型中组分 1（溶质）的总质量。"""
    return float(math.fsum(float(cell.get_fluid(0).get_component(1).mass)
                           for cell in model.cells))


def _profile(x, time_s, d_concentration):
    """半无限介质阶跃初值的误差函数解（本算例在边界影响到达前取样）。"""
    return CR + 0.5 * (CL - CR) * erfc((x - 0.5 * L) / (2.0 * math.sqrt(d_concentration * time_s)))


def solve(case):
    """在封闭一维柱中对比 Fick 扩散的误差函数解，核对通量、守恒与浓度界限。

    Modified by Codex, 2026-12-21: 用独立水密度换算扩散系数并核对全柱初始密度。
    """
    case.inputs.update(length_m=L, cells=N, porosity=PHI, diffusivity_m2_s=D,
                       left_mass_fraction=CL, right_mass_fraction=CR,
                       dt_s=DT, steps=STEPS, observation_steps=list(OBSERVE),
                       mass_fraction_conversion="d = rho * porosity * D")
    mesh = create_cube(x=linspace(0.0, L, N + 1), y=[0.0, 1.0], z=[0.0, 1.0])
    fludefs = [create_aqueous(co2=[0.1, 1.0, 1.0])]

    def get_s(x, y, z):
        value = CL if x < 0.5 * L else CR
        return dict(h2o=1.0 - value, co2=value)

    model = tfc.create(
        mesh=mesh, fludefs=fludefs, s=get_s, use_mass=True, porosity=PHI,
        p=1e6, perm=1e-14, tags=["disable_flow", "disable_ther"],
        disable_update_den=True, disable_update_vis=True,
        disable_heat_exchange=True, strict=True,
    )
    rho, _ = water_at_280(1e6)
    density = np.array([c.get_fluid(0).den for c in model.cells])
    case.check("初始密度最大相对偏差", abs(density / rho - 1).max(), 0, 1e-8)
    d_setting = D * rho * PHI
    case.inputs.update(density_kg_m3=rho, solver_d_kg_m_s=d_setting)
    diffusion.add_setting(model, "co2", "liq", d=d_setting, cfl=0.5)

    x = (np.arange(N) + 0.5) * L / N
    initial_c = _concentration(model)
    initial_mass = _solute_mass(model)
    case.check("初始平均质量分数", float(initial_c.mean()), 0.5 * (CL + CR), 1e-12)

    profiles, final_c = [], initial_c
    for step in range(1, STEPS + 1):
        tfc.iterate(model, dt=DT)
        if abs(tfc.get_time(model) - step * DT) > 1e-9:
            raise RuntimeError("扩散推进时间异常")
        if step in OBSERVE:
            time_s = tfc.get_time(model)
            final_c = _concentration(model)
            exact = _profile(x, time_s, D)
            error = float(np.abs(final_c - exact).max())
            if not np.isfinite(final_c).all():
                raise ValueError("浓度剖面含非有限值")
            case.check(f"{time_s:.0f} s 剖面最大绝对偏差", error, 0, PROFILE_TOL)
            profiles.append(dict(time_s=time_s, concentration=final_c.tolist(),
                                 exact=exact.tolist(), max_error=error))

    u = 0.5 * (final_c[N // 2 - 1] + final_c[N // 2])
    case.check("界面中点浓度偏差", abs(u - 0.5 * (CL + CR)), 0, 5e-4)
    case.check("溶质总质量残差", abs(_solute_mass(model) - initial_mass), 0, 1e-10, "kg")
    case.check("浓度越界最大幅度", max(0.0, float(final_c.max() - CL), float(CR - final_c.min())),
               0, 1e-12)
    case.samples.update(x_m=x.tolist(), times_s=[p["time_s"] for p in profiles],
                        profiles=profiles, max_error=max(p["max_error"] for p in profiles),
                        interface_fraction=float(u), initial_kg=initial_mass)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("solute_diffusion", solve))
