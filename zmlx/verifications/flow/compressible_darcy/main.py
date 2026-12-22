"""可压缩气体一维稳态渗流（p² 线性）。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 从非稳态初压推进，独立核对压力与两端质量流量。
"""

import numpy as np

from zmlx import FluDef, Interp2, create_cube, linspace, tfc

N, LENGTH, AREA, PHI, PERM = 80, 10.0, 1.0, 0.2, 1e-12
P1, P2, TEMP = 6.0e6, 5.0e6, 280.0
DT, STEPS, WINDOW = 0.25, 320, 40
PORE_MODULUS, BOUNDARY_VOLUME = 1e7, 1e6
MU = 1.0e-5
MOLAR_MASS = 0.01604


def _ideal_gas():
    """构造等温理想气体：ρ = M p/(R T)，黏度常数。"""
    def build(getter):
        table = Interp2()
        table.create(1.0e6, 0.2e6, 12.0e6, TEMP - 1.0, 1.0, TEMP + 1.0, getter)
        return table

    def den(p, t):
        return MOLAR_MASS * p / (8.314 * t)

    def vis(p, t):
        return MU

    return FluDef(den=build(den), vis=build(vis), specific_heat=2225.0, name="ideal_gas")


def solve(case):
    """检验从线性初压向稳态 p² 剖面演化的过程及两端质量通量。

    Modified by Codex, 2026-12-21: 对齐边界中心，检查推进时间、末段压力漂移与实测质量流量。
    """
    dx = LENGTH / N

    def pressure(x, y, z):
        """给定线性初压，使零流量无法维持解析稳态。

        Modified by Codex, 2026-12-21: 初始压力改为按距离线性分布。
        """
        return P1 - (P1 - P2) * x / LENGTH

    case.inputs.update(length_m=LENGTH, area_m2=AREA, cells=N + 1, porosity=PHI, perm_m2=PERM,
                       pore_modulus_Pa=PORE_MODULUS, boundary_volume_m3=BOUNDARY_VOLUME,
                       initial_profile="linear_pressure", window_steps=WINDOW,
                       pressure_left_Pa=P1, pressure_right_Pa=P2, temperature_K=TEMP,
                       molar_mass_kg_mol=MOLAR_MASS, viscosity_Pa_s=MU, dt_s=DT, steps=STEPS)
    # 80 个导流区间，两端大储量单元的中心恰好在 0 和 L。
    mesh = create_cube(x=linspace(-dx / 2, LENGTH + dx / 2, N + 2), y=[0, AREA], z=[0, 1])
    for cell in mesh.cells:
        if cell.pos[0] > LENGTH - dx / 2 or cell.pos[0] < dx / 2:
            cell.vol = BOUNDARY_VOLUME
    model = tfc.create(mesh, fludefs=[_ideal_gas()], p=pressure, porosity=PHI,
                       pore_modulus=PORE_MODULUS, temperature=TEMP, s=1.0, perm=PERM,
                       disable_ther=True, disable_heat_exchange=True, strict=True)
    cells = list(model.cells)
    left, right = cells[0].get_fluid(0), cells[-1].get_fluid(0)
    x = np.array([cell.pos[0] for cell in cells])
    exact = np.sqrt(P1 * P1 - (P1 * P1 - P2 * P2) * x / LENGTH)
    target = PERM * AREA * MOLAR_MASS * (P1**2 - P2**2) / (2 * MU * 8.314 * TEMP * LENGTH)
    p = np.array([c.pre for c in cells])
    initial = np.linspace(P1, P2, N + 1)
    case.check("初始压力剖面最大偏差", np.abs(p - initial).max(), 0, 1e-3, "Pa")
    history = []
    for start in range(0, STEPS, WINDOW):
        previous = p
        m_left, m_right = left.mass, right.mass
        stop = min(start + WINDOW, STEPS)
        for step in range(start + 1, stop + 1):
            tfc.iterate(model, dt=DT, strict=True)
            if abs(tfc.get_time(model) - step * DT) > 1e-9:
                raise RuntimeError(f"第 {step} 步未按固定步长推进")
        p = np.array([c.pre for c in cells])
        duration = (stop - start) * DT
        inlet = (m_left - left.mass) / duration
        outlet = (right.mass - m_right) / duration
        history.append([stop * DT, inlet, outlet])

    # 按压差衡量误差，末段还要满足低漂移和进出平衡。
    case.check("稳态压力剖面最大偏差", np.abs(p - exact).max(), 0, 1e-3 * (P1 - P2), "Pa")
    case.check("压力平方线性剖面最大相对偏差",
               np.abs(p * p - exact * exact).max() / (P1 * P1 - P2 * P2), 0, 1.2e-3)
    case.check("压力单调递减的最大反向增量", float(np.maximum(0.0, np.diff(p)).max()), 0, 0.0, "Pa")
    case.check("末段压力最大漂移", np.abs(p - previous).max(), 0, 50, "Pa")
    case.check("入口质量流量", inlet, target, 0.01 * target, "kg/s")
    case.check("出口质量流量", outlet, target, 0.01 * target, "kg/s")
    case.check("进出口质量流量相对差", abs(inlet - outlet) / target, 0, 1e-3)
    case.samples.update(x_m=x.tolist(), pressure_Pa=p.tolist(), exact_Pa=exact.tolist(),
                        initial_Pa=initial.tolist(), expected_kg_s=target,
                        history=history, history_columns=["time_s", "inlet_kg_s", "outlet_kg_s"],
                        pressure_squared_Pa2=(p * p).tolist(),
                        exact_squared_Pa2=(exact * exact).tolist())
