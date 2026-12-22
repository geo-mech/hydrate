"""恒速不可逆反应的批式动力学验证。

Created by WorkBuddy, 2026-12-21
"""

import numpy as np

from zmlx import FluDef, create_cube, tfc
from zmlx.reactions import endothermic

PV, MODULUS = 0.25, 1e8
RHO = (1000.0, 1000.0)
CP = 9.0e7
T_REF = 300.0
K_RATE = 0.05  # 1/s
HEAT = 1.0  # J/kg，极小以免温度变化影响速率
DT, STEPS = 1.0, 10
OBSERVE = [2, 4, 6, 8, 10]


def _create(temperature):
    fluids = [FluDef(den=d, vis=1e-3, specific_heat=CP, name=name)
              for d, name in zip(RHO, ("a", "b"))]
    # t2q 在 dT ≥ 1 K 时取常数 K_RATE，dT ≤ 0 时关闭；l2r 开、r2l 关。
    reaction = endothermic.create(left=[(0, 1.0)], right=[(1, 1.0)], temp=T_REF,
                                  heat=HEAT, t2q=([-1.0, 0.0, 1.0, 2.0],
                                                  [0.0, 0.0, K_RATE, K_RATE]),
                                  l2r=True, r2l=False)
    return tfc.create(create_cube(x=[0.0, 1.0], y=[0.0, 1.0], z=[0.0, 1.0]),
                      fludefs=fluids, reactions=[reaction], s=[1.0], p=1e6,
                      temperature=temperature, porosity=PV, perm=1e-14,
                      pore_modulus=MODULUS, tags=["disable_flow"],
                      disable_update_den=True, disable_update_vis=True,
                      disable_ther=True, disable_heat_exchange=True,
                      has_solid=True, strict=True)


def solve(case):
    """在定温条件下检查恒速反应的质量线性变化、计量与方向开关。"""
    case.inputs.update(pore_volume_m3=PV, reference_K=T_REF, rate_per_s=K_RATE,
                       heat_J_kg=HEAT, initial_saturation=1.0, dt_s=DT, steps=STEPS,
                       active_K=T_REF + 1.0, inactive_K=T_REF,
                       observation_steps=OBSERVE)
    active = _create(case.inputs["active_K"])
    inactive = _create(case.inputs["inactive_K"])
    cell_a, cell_i = active.get_cell(0), inactive.get_cell(0)

    def masses(model, cell):
        return np.array([cell.get_fluid(i).mass for i in range(2)])

    initial = masses(active, cell_a)
    initial_inactive = masses(inactive, cell_i)
    total = float(initial.sum())
    expected_total = PV * RHO[0]
    case.check("初始总质量", total, expected_total, 1e-9, "kg")
    rate = active.get_reaction(0).get_rate(cell_a)
    case.check("恒速阶段反应速率", rate, K_RATE, 1e-12, "1/s")

    drift, max_mass_error, records = 0.0, 0.0, {}
    for step in range(1, STEPS + 1):
        tfc.iterate(active, dt=DT, strict=True)
        tfc.iterate(inactive, dt=DT, strict=True)
        if abs(tfc.get_time(active) - step * DT) > 1e-9:
            raise RuntimeError("反应动力学推进时间异常")
        temp = np.array([cell_a.get_fluid(i).get_attr(active.get_flu_key("temperature"))
                         for i in range(2)])
        drift = max(drift, float(np.abs(temp - case.inputs["active_K"]).max()))
        if step in OBSERVE:
            left, right = masses(active, cell_a)
            expected = total - K_RATE * total * step * DT
            records[step] = dict(left=float(left), right=float(right), expected=float(expected))
            max_mass_error = max(max_mass_error, abs(left - expected))
            case.check(f"{step} s 剩余反应物质量", left, expected, 1e-6, "kg")
    final_active = masses(active, cell_a)
    case.check("反应物与产物总质量守恒", final_active.sum() - total, 0, 1e-8, "kg")
    case.check("恒温控制最大温度漂移", drift, 0, 1e-6, "K")
    case.check("低于参考温度时的最大质量变化",
               float(np.abs(masses(inactive, cell_i) - initial_inactive).max()), 0, 1e-9, "kg")
    case.samples.update(records=records, active_K=case.inputs["active_K"],
                        inactive_K=case.inputs["inactive_K"], rate_per_s=K_RATE,
                        initial_kg=total, columns=["left_kg", "right_kg", "expected_left_kg"])
