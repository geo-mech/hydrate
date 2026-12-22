"""冰-水封闭单元：绝热条件下的部分融化、部分冻结与平衡对照。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-21: 逐相计算显热，检查冰水温差和各相终温。
"""

import numpy as np

from zmlx import FluDef, create_cube, tfc
from zmlx.reactions import freeze

PV, MODULUS = 0.25, 1e8
RHO = (1000.0, 917.0)
CP = (4200.0, 2100.0)
TEQ, HEAT = 273.15, 336000.0
SAT = (0.5, 0.5)
P0 = 1.5e6
DT, STEPS = 0.002, 500
RECORD_EVERY = 5
INITIAL_TEMPS = (268.0, 278.0)
NAMES = ("water", "ice")


def _create(temperature):
    """创建液态水/冰两相封闭单元，只开启可逆的液-固相变反应。"""
    fluids = [FluDef(den=d, vis=0.001, specific_heat=c, name=name)
              for d, c, name in zip(RHO, CP, NAMES)]
    reaction = freeze.create(flu=0, sol=1, vp=[1e4, 1e7], vt=[TEQ, TEQ],
                             temp=TEQ, heat=HEAT)
    return tfc.create(create_cube(x=[0.0, 1.0], y=[0.0, 1.0], z=[0.0, 1.0]),
                      fludefs=fluids, reactions=[reaction], s=SAT, p=P0,
                      temperature=temperature, porosity=PV, perm=1e-14,
                      pore_modulus=MODULUS, tags=["disable_flow"],
                      disable_update_den=True, disable_update_vis=True,
                      disable_ther=True, disable_heat_exchange=True,
                      has_solid=True, strict=True)


def _state(model):
    """读取两相质量、两相温度与压力，拒绝非有限值。"""
    cell = model.get_cell(0)
    ft = model.get_flu_key("temperature")
    mass = np.array([cell.get_fluid(i).mass for i in range(2)])
    temp = np.array([cell.get_fluid(i).get_attr(ft) for i in range(2)])
    p = cell.pre
    if not (np.isfinite(mass).all() and (mass >= -1e-12).all() and np.isfinite(temp).all()):
        raise ValueError("冰水单元出现非有限值")
    return mass, temp, p


def _enthalpy(mass, temperature):
    """以熔点处的冰为零焓基准。

    Modified by Codex, 2026-12-21: 两相按各自温度计算显热，液态水另计熔化潜热。
    """
    return float(np.sum(mass * CP * (temperature - TEQ)) + mass[0] * HEAT)


def solve(case):
    """比较冷/热初态绝热趋近冰点的部分冻结/融化量与能量守恒，并设冰点对照。

    Modified by Codex, 2026-12-21: 逐步核对总焓与相间温差，分别核对水和冰的终温。
    """
    m0 = PV * np.array(RHO) * np.array(SAT)
    expected_changes = {}
    for T0 in INITIAL_TEMPS:
        dm = -(m0 @ np.array(CP)) * (T0 - TEQ) / HEAT
        expected_changes[T0] = dm
    case.inputs.update(pore_volume_m3=PV, density_kg_m3=list(RHO), specific_heat_J_kgK=list(CP),
                       initial_saturation=SAT, melting_K=TEQ, latent_heat_J_kg=HEAT,
                       initial_pressure_Pa=P0, initial_K=list(INITIAL_TEMPS),
                       dt_s=DT, steps=STEPS, record_interval=RECORD_EVERY)
    runs = []
    for T0 in INITIAL_TEMPS:
        model = _create(T0)
        initial_mass, initial_temp, _ = _state(model)
        initial_energy = _enthalpy(initial_mass, initial_temp)
        history = []
        max_energy = 0.0
        max_gap = abs(initial_temp[0] - initial_temp[1])
        for step in range(1, STEPS + 1):
            tfc.iterate(model, dt=DT, strict=True)
            if abs(tfc.get_time(model) - step * DT) > 1e-9:
                raise RuntimeError("冰水相变推进时间异常")
            mass, temp, p = _state(model)
            max_energy = max(max_energy, abs(_enthalpy(mass, temp) - initial_energy))
            max_gap = max(max_gap, abs(temp[0] - temp[1]))
            if step % RECORD_EVERY == 0:
                history.append(dict(time_s=step * DT, water_kg=float(mass[0]),
                                    ice_kg=float(mass[1]), temperature_K=float(temp[0]),
                                    ice_temperature_K=float(temp[1]),
                                    pressure_Pa=float(p)))
        final_mass, final_temp, final_p = mass, temp, p
        dm = expected_changes[T0]
        expected = np.array([initial_mass[0] - dm, initial_mass[1] + dm])
        label = f"{T0:.0f} K"
        case.check(label + " 初态 · 终态水温", final_temp[0], TEQ, 1e-6, "K")
        case.check(label + " 初态 · 终态冰温", final_temp[1], TEQ, 1e-6, "K")
        case.check(label + " 初态 · 最大冰水温差", max_gap, 0, 1e-6, "K")
        case.check(label + " 初态 · 终态水质量", final_mass[0], expected[0], 1e-6, "kg")
        case.check(label + " 初态 · 终态冰质量", final_mass[1], expected[1], 1e-6, "kg")
        runs.append(dict(initial_K=T0, expected_K=TEQ, expected_kg=expected.tolist(),
                         final_kg=final_mass.tolist(), final_pressure_Pa=float(final_p),
                         max_energy_error_J=max_energy, history=history))

    case.check("两工况总质量最大残差",
               max(abs((np.array(r["final_kg"]) - m0).sum()) for r in runs), 0, 1e-9, "kg")
    case.check("绝热能量最大残差", max(r["max_energy_error_J"] for r in runs), 0, 1e-3, "J")

    control = _create(TEQ)
    c0, t0, _ = _state(control)
    for _ in range(STEPS):
        tfc.iterate(control, dt=DT, strict=True)
    c1, t1, _ = _state(control)
    case.check("平衡温度初态 · 质量最大变化", float(np.abs(c1 - c0).max()), 0, 1e-9, "kg")
    case.check("平衡温度初态 · 温度最大漂移", float(np.abs(t1 - t0).max()), 0, 1e-9, "K")
    case.samples.update(runs=runs, initial_kg=m0.tolist(), melting_K=TEQ)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("ice_water_phase", solve))
