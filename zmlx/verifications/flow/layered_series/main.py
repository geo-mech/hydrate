"""层状介质串联：稳态渗流与稳态导热的界面调和平均。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 独立计算水黏度，从两端储热变化测量实际热流。
"""

import numpy as np

from zmlx import create_aqueous, create_cube, tfc
from zmlx.verifications.properties.water_hydrate.main import water_at_280

L = 10.0
M = 102                 # 100 个内部单元 + 两端大储量单元
DX = L / (M - 1)
INTERFACE = L / 2.0
PHI, AREA = 0.2, 1.0
PREF, DP = 1e6, 1e5
K1, K2 = 4e-12, 1e-12
KC1, KC2 = 4.0, 1.0
DEN_C = 2e6
T_HOT, T_COLD = 350.0, 300.0
STEP_DT, STEPS = 1000.0, 5
BVOL = 1e9
THERMAL_BVOL = 2e5


def _mesh(boundary_volume):
    """生成两端单元体积放大的 1D 网格。

    Modified by Codex, 2026-12-21: 分别设置渗流和导热的边界储量。
    """
    mesh = create_cube(x=np.arange(M + 1) * DX, y=[0.0, 1.0], z=[0.0, 1.0])
    for i in (0, M - 1):
        mesh.get_cell(i).vol = boundary_volume
    return mesh


def _layers(x):
    """把物理坐标换算为自上游边界单元中心起算的 xx（0~L）。"""
    return x - 0.5 * DX


def solve(case):
    """对比两层串联介质的稳态压力/温度剖面、通量及界面调和平均系数。

    Modified by Codex, 2026-12-21: 独立计算黏度，用首末单元能量变化检验导热是否实际发生。
    """
    _, mu = water_at_280(PREF)
    q = AREA * DP / (mu * (INTERFACE / K1 + (L - INTERFACE) / K2))
    qT = AREA * (T_HOT - T_COLD) / (INTERFACE / KC1 + (L - INTERFACE) / KC2)
    case.inputs.update(length_m=L, total_cells=M, interface_m=INTERFACE, porosity=PHI,
                       pressure_drop_Pa=DP, viscosity_Pa_s=mu, perm_layers_m2=[K1, K2],
                       darcy_flux_m3_s=q, thermal_conductivity_layers_W_mK=[KC1, KC2],
                       rock_capacity_J_m3K=DEN_C, hot_K=T_HOT, cold_K=T_COLD,
                       heat_flux_W=qT, dt_s=STEP_DT, steps=STEPS, boundary_volume_m3=BVOL,
                       thermal_boundary_volume_m3=THERMAL_BVOL)

    def perm(x, y, z):
        """返回所在层的渗透率。

        Created by Codex, 2026-12-21
        """
        return K1 if _layers(x) <= INTERFACE + 1e-9 else K2

    def pressure(x, y, z):
        xx = _layers(x)
        if xx <= 0.0:
            return PREF + DP
        if xx >= L:
            return PREF
        if xx <= INTERFACE:
            return PREF + DP - q * mu * xx / K1
        return PREF + DP - q * mu * (INTERFACE / K1 + (xx - INTERFACE) / K2)

    model = tfc.create(
        mesh=_mesh(BVOL), fludefs=[create_aqueous()], s=1.0, porosity=PHI, p=pressure,
        perm=perm, sample_dist=DX / 4.0, tags=["disable_ther"],
        disable_update_den=True, disable_update_vis=True, strict=True,
    )
    for step in range(1, STEPS + 1):
        tfc.iterate(model, dt=STEP_DT, strict=True)
        if abs(tfc.get_time(model) - step * STEP_DT) > 1e-9:
            raise RuntimeError("渗流推进时间异常")
    x = np.arange(M) * DX
    p_exact = np.array([pressure(x[i] + 0.5 * DX, 0.0, 0.0) for i in range(M)])
    p_actual = np.array([c.pre for c in model.cells])
    case.check("稳态压力剖面最大偏差", float(np.abs(p_actual - p_exact).max()), 0, 5.0, "Pa")
    fluxes = np.array([model.get_face(i).get_dv(0) / STEP_DT for i in range(M - 1)])
    case.check("各面流量最大相对偏差", float(np.abs(fluxes / q - 1.0).max()), 0, 2e-5)
    ch = 2.0 * K1 * K2 / (K1 + K2) / DX
    case.check("渗流界面导流系数相对偏差",
               abs(model.get_face(M // 2 - 1).cond / ch - 1.0), 0, 1e-10)

    def cond(x, y, z):
        """返回所在层的导热系数。

        Created by Codex, 2026-12-21
        """
        return KC1 if _layers(x) <= INTERFACE + 1e-9 else KC2

    def temperature(x, y, z):
        xx = _layers(x)
        if xx <= 0.0:
            return T_HOT
        if xx >= L:
            return T_COLD
        if xx <= INTERFACE:
            return T_HOT - qT * xx / KC1
        return T_HOT - qT * (INTERFACE / KC1 + (xx - INTERFACE) / KC2)

    model_t = tfc.create(
        mesh=_mesh(THERMAL_BVOL), fludefs=[create_aqueous()], s=1.0, porosity=PHI, p=PREF,
        temperature=temperature, heat_cond=cond, sample_dist=DX / 4.0, denc=DEN_C,
        tags=["disable_flow"], disable_update_den=True, disable_update_vis=True,
        disable_heat_exchange=True, strict=True,
    )
    ct = model_t.get_cell_key("temperature")
    boundaries = [model_t.get_cell(i) for i in (0, M - 1)]
    initial = np.array([c.get_attr(ct) for c in boundaries])
    for step in range(1, STEPS + 1):
        tfc.iterate(model_t, dt=STEP_DT, strict=True)
        if abs(tfc.get_time(model_t) - step * STEP_DT) > 1e-9:
            raise RuntimeError("导热推进时间异常")
    gh = model_t.get_face_key("g_heat")
    t_exact = np.array([temperature(x[i] + 0.5 * DX, 0.0, 0.0) for i in range(M)])
    t_actual = np.array([model_t.get_cell(i).get_attr(ct) for i in range(M)])
    # 按规定的边界热容核算实际流出与流入，避免只从初始温度梯度推断热流。
    delta = t_actual[[0, -1]] - initial
    measured = delta * [-1., 1.] * (DEN_C * THERMAL_BVOL) / (STEP_DT * STEPS)
    for label, value in zip(("热端放热功率", "冷端吸热功率"), measured):
        case.check(label, value, qT, 1e-5 * qT, "W")
    case.check("稳态温度剖面最大偏差", float(np.abs(t_actual - t_exact).max()), 0, 1e-6, "K")
    heat = np.array([model_t.get_face(i).get_attr(gh) * (t_actual[i] - t_actual[i + 1])
                     for i in range(M - 1)])
    case.check("各面热流量最大相对偏差", float(np.abs(heat / qT - 1.0).max()), 0, 1e-6)
    gh_harm = 2.0 * KC1 * KC2 / (KC1 + KC2) / DX
    case.check("导热界面热导相对偏差",
               abs(model_t.get_face(M // 2 - 1).get_attr(gh) / gh_harm - 1.0), 0, 1e-10)
    case.samples.update(x_m=x.tolist(), pressure_Pa=p_actual.tolist(), exact_Pa=p_exact.tolist(),
                        temperature_K=t_actual.tolist(), exact_K=t_exact.tolist(),
                        flux_m3_s=fluxes.tolist(), heat_flux_W=heat.tolist(),
                        boundary_heat_W=measured.tolist(), interface_m=INTERFACE)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("layered_series", solve))
