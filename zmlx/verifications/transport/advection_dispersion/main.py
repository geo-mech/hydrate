"""一维对流-弥散（Ogata–Banks 解析解）。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 用独立水物性参考表计算流速与弥散系数。
"""

import math

import numpy as np
from scipy.optimize import brentq
from scipy.special import erfc

from zmlx import create_aqueous, create_cube, diffusion, tfc
from zmlx.verifications.properties.water_hydrate.main import water_at_280

L = 10.0
M = 202                 # 200 个内柱单元 + 两端定浓度大储量单元
DX = L / (M - 1)
PHI, PERM, AREA, DP = 0.2, 1e-12, 1.0, 1e5
D = 1e-5
CL, CR = 0.06, 0.01
DT, STEPS = 200.0, 500
OBSERVE = (250, 500)
PREF, BVOL = 1e6, 1e9
MID = 0.5 * (CL + CR)


def _build():
    """建立两端大储量定压的一维柱，上游初始为 CL、其余为 CR。"""
    mesh = create_cube(x=np.arange(M + 1) * DX, y=[0.0, 1.0], z=[0.0, 1.0])
    for i in (0, M - 1):
        mesh.get_cell(i).vol = BVOL
    fludefs = [create_aqueous(co2=[0.1, 1.0, 1.0])]

    def get_s(x, y, z):
        value = CL if x <= 0.5 * DX + 1e-9 else CR
        return dict(h2o=1.0 - value, co2=value)

    def pressure(x, y, z):
        xx = x - 0.5 * DX
        return PREF + DP * max(0.0, 1.0 - xx / L)

    return tfc.create(
        mesh=mesh, fludefs=fludefs, s=get_s, use_mass=True, porosity=PHI,
        p=pressure, perm=PERM, tags=["disable_ther"], disable_update_den=True,
        disable_update_vis=True, disable_heat_exchange=True, strict=True,
    )


def _concentration(model):
    """直接读取所有单元的质量分数，避免 numpy 快照缓存。"""
    return np.array([float(c.get_fluid(0).get_component(1).mass / c.get_fluid(0).mass)
                     for c in model.cells])


def _total_masses(model):
    """返回载流体（组分 0）与示踪剂（组分 1）的总质量。"""
    carrier = math.fsum(float(c.get_fluid(0).get_component(0).mass) for c in model.cells)
    tracer = math.fsum(float(c.get_fluid(0).get_component(1).mass) for c in model.cells)
    return carrier, tracer


def _exact(x, time_s, v):
    """半无限介质定浓度边界的对流-弥散解（Ogata–Banks）。"""
    root = 2.0 * math.sqrt(D * time_s)
    return CR + 0.5 * (CL - CR) * (
        erfc((x - v * time_s) / root)
        + np.exp(v * x / D) * erfc((x + v * time_s) / root)
    )


def solve(case):
    """用定压一维柱对比对流-弥散解析解，检查流体速度、剖面、前缘与组分守恒。

    Modified by Codex, 2026-12-21: 由首个内部中心的给定压力独立计算水物性，对照模型初值。
    """
    model = _build()
    rho, mu = water_at_280(PREF + DP * (1 - DX / L))
    fluid = model.get_cell(1).get_fluid(0)
    case.check("首个内单元初始密度相对偏差", abs(fluid.den / rho - 1), 0, 1e-8)
    case.check("首个内单元初始黏度相对偏差", abs(fluid.vis / mu - 1), 0, 1e-8)
    d_setting = D * rho * PHI
    diffusion.add_setting(model, "co2", "liq", d=d_setting, cfl=0.5)
    q = PERM * AREA * DP / (L * mu)
    v = q / (PHI * AREA)
    case.inputs.update(length_m=L, total_cells=M, porosity=PHI, perm_m2=PERM,
                       pressure_drop_Pa=DP, diffusivity_m2_s=D, density_kg_m3=rho,
                       viscosity_Pa_s=mu, solver_d_kg_m_s=d_setting,
                       left_mass_fraction=CL, right_mass_fraction=CR,
                       darcy_flux_m3_s=q, pore_velocity_m_s=v, peclet=v * L / D,
                       boundary_volume_m3=BVOL, dt_s=DT, steps=STEPS,
                       observation_steps=list(OBSERVE))

    x = np.arange(M) * DX
    inner = slice(1, M - 1)
    x_inner = x[inner]
    c0 = _concentration(model)
    m0 = _total_masses(model)
    case.check("初始内柱平均质量分数", float(c0[inner].mean()), CR, 1e-12)

    profiles, final_c = [], c0[inner]
    for step in range(1, STEPS + 1):
        tfc.iterate(model, dt=DT)
        if abs(tfc.get_time(model) - step * DT) > 1e-9:
            raise RuntimeError("对流-弥散推进时间异常")
        if step in OBSERVE:
            time_s = tfc.get_time(model)
            final_c = _concentration(model)[inner]
            exact = _exact(x[inner], time_s, v)
            error = float(np.abs(final_c - exact).max())
            if not np.isfinite(final_c).all():
                raise ValueError("浓度剖面含非有限值")
            case.check(f"{time_s:.0f} s 剖面最大绝对偏差", error, 0, 2e-3)
            profiles.append(dict(time_s=time_s, concentration=final_c.tolist(),
                                 exact=exact.tolist(), max_error=error))

    time_s = tfc.get_time(model)
    crossings = np.flatnonzero((final_c[:-1] >= MID) & (final_c[1:] < MID))
    if not len(crossings):
        raise ValueError("内柱剖面中未找到示踪剂前缘")
    i = int(crossings[0])
    front = float(np.interp(MID, [final_c[i + 1], final_c[i]], [x_inner[i + 1], x_inner[i]]))
    exact_front = brentq(lambda z: _exact(z, time_s, v) - MID, 0.0, L)
    case.check("终态前缘位置相对误差", abs(front - exact_front) / exact_front, 0, 0.01)

    m1 = _total_masses(model)
    case.check("载流体总质量相对残差", abs(m1[0] - m0[0]) / m0[0], 0, 1e-12)
    case.check("示踪剂总质量相对残差", abs(m1[1] - m0[1]) / m0[1], 0, 1e-12)
    c_all = _concentration(model)
    case.check("边界单元浓度最大漂移", max(abs(c_all[0] - CL), abs(c_all[-1] - CR)), 0, 1e-7)
    case.samples.update(x_m=x_inner.tolist(), profiles=profiles,
                        front_m=front, exact_front_m=float(exact_front),
                        max_error=max(p["max_error"] for p in profiles))


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("advection_dispersion", solve))
