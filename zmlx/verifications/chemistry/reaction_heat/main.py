"""绝热吸热反应的温降与能量守恒。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 直接按规定反应速率和时刻求温降，分开核算实际能量。
"""

import numpy as np

from zmlx import FluDef, create_cube, tfc
from zmlx.reactions import endothermic

PV, MODULUS = 0.25, 1e8
RHO = (1000.0, 1000.0)
CP = 2000.0
T_REF, T0 = 300.0, 400.0
K_RATE = 0.05
HEAT = 5000.0
DT, STEPS = 1.0, 10
OBSERVE = (2, 4, 6, 8, 10)


def _create():
    """建立封闭批式单元：A 在 400 K 吸热转化为 B，关闭流动和岩体换热。"""
    fluids = [FluDef(den=d, vis=1e-3, specific_heat=CP, name=name)
              for d, name in zip(RHO, ("a", "b"))]
    reaction = endothermic.create(left=[(0, 1.0)], right=[(1, 1.0)], temp=T_REF,
                                  heat=HEAT, t2q=([-1.0, 0.0, 1.0, 2.0],
                                                  [0.0, 0.0, K_RATE, K_RATE]),
                                  l2r=True, r2l=False)
    return tfc.create(create_cube(x=[0.0, 1.0], y=[0.0, 1.0], z=[0.0, 1.0]),
                      fludefs=fluids, reactions=[reaction], s=[1.0], p=1e6,
                      temperature=T0, porosity=PV, perm=1e-14, pore_modulus=MODULUS,
                      tags=["disable_flow"], disable_update_den=True,
                      disable_update_vis=True, disable_heat_exchange=True,
                      has_solid=True, strict=True)


def solve(case):
    """比较绝热吸热反应的线性失重、流体温降和显热-反应热守恒。

    Modified by Codex, 2026-12-21: 质量和温度参考值均由输入推得，能量残差使用各相实际显热。
    """
    case.inputs.update(pore_volume_m3=PV, reference_K=T_REF, initial_K=T0,
                       specific_heat_J_kgK=CP, rate_per_s=K_RATE,
                       heat_J_kg=HEAT, dt_s=DT, steps=STEPS, observation_steps=list(OBSERVE))
    model = _create()
    cell = model.get_cell(0)
    ft = model.get_flu_key("temperature")
    initial = np.array([cell.get_fluid(i).mass for i in range(2)])
    total = float(initial.sum())
    expected_total = PV * RHO[0]
    case.check("初始总质量", total, expected_total, 1e-9, "kg")
    rate = model.get_reaction(0).get_rate(cell)
    case.check("恒速阶段反应速率", rate, K_RATE, 1e-12, "1/s")

    max_phase_gap, max_energy = 0.0, 0.0
    records = {}
    for step in range(1, STEPS + 1):
        tfc.iterate(model, dt=DT, strict=True)
        if abs(tfc.get_time(model) - step * DT) > 1e-9:
            raise RuntimeError("绝热反应推进时间异常")
        masses = np.array([cell.get_fluid(i).mass for i in range(2)])
        temps = np.array([cell.get_fluid(i).get_attr(ft) for i in range(2)])
        extent = K_RATE * step * DT
        expected_left = expected_total * (1 - extent)
        expected_temp = T0 - HEAT * extent / CP
        reacted = initial[0] - masses[0]
        energy = CP * (masses @ (temps - T0)) + HEAT * reacted
        max_phase_gap = max(max_phase_gap, float(np.abs(temps[0] - temps[1])))
        max_energy = max(max_energy, abs(float(energy)))
        if step in OBSERVE:
            records[step] = dict(left=float(masses[0]), right=float(masses[1]),
                                 expected_left=float(expected_left),
                                 temperature_K=float(temps.mean()),
                                 expected_K=float(expected_temp), energy_J=float(energy))
            case.check(f"{step} s 剩余反应物质量", masses[0], expected_left, 1e-6, "kg")
            case.check(f"{step} s 流体温度", temps.mean(), expected_temp, 1e-6, "K")

    final = np.array([cell.get_fluid(i).mass for i in range(2)])
    case.check("反应物与产物总质量守恒", float(final.sum() - total), 0, 1e-8, "kg")
    case.check("两相流体温度最大差", max_phase_gap, 0, 1e-9, "K")
    case.check("绝热能量最大残差", max_energy, 0, 1e-3, "J")
    case.samples.update(records=records, initial_kg=total, initial_K=T0,
                        heat_J_kg=HEAT, specific_heat_J_kgK=CP,
                        columns=["left_kg", "right_kg", "expected_left_kg",
                                 "temperature_K", "expected_K"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("reaction_heat", solve))
