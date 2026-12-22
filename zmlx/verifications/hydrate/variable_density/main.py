"""变密度甲烷与水合物相变的封闭单元平衡。

Created by DeepSeek, 2026-12-22
"""

import numpy as np
from scipy.optimize import brentq

from zmlx import FluDef, create_cube, tfc
from zmlx.fluids import ch4
from zmlx.reactions import ch4_hydrate
from zmlx.verifications.hydrate._cell import (
    CP,
    MODULUS,
    NAMES,
    P0,
    PV,
    RHO,
    SAT,
    T_REF,
    TEQ,
    balances,
    constants,
    set_temperature,
    state,
    step,
)
from zmlx.verifications.properties.methane.main import methane_reference

P1, T1 = 6112320., 281.494
HEATS = (0., 0.5e6, 1e6)
DT, REFINED_DT = 1., 0.5
DURATION, TAIL = 200., 20.
COLUMNS = ["time_s", "decomposed_kg", "gas_kg", "water_kg", "hydrate_kg",
           "pressure_Pa", "temperature_K", "gas_density_kg_m3",
           "inventory_error_kg", "energy_error_J"]
REFERENCE_COLUMNS = ["decomposed_kg", "pressure_Pa", "temperature_K", "gas_density_kg_m3"]


def _initial_mass(table):
    """按独立甲烷密度表计算给定初态的三相质量。

    Args:
        table: methane_reference() 返回的独立密度、黏度插值表。

    Returns:
        tuple: 初始三相质量 (kg) 和初始甲烷密度 (kg/m³)。

    Created by DeepSeek, 2026-12-22
    """
    density = float(table((P0, TEQ))[0])
    initial = np.array([PV * SAT[0] * density, PV * SAT[1] * RHO[1], PV * SAT[2] * RHO[2]])
    return initial, density


def _equilibrium(table, initial, q):
    """在给定相平衡压力段内对体积平衡方程求根，得到独立平衡态。

    Args:
        table: 独立重建的甲烷密度、黏度插值表。
        initial: 三相初始质量向量，单位 kg。
        q: 相对初态的单次外界供热，单位 J。

    Returns:
        dict: 分解量 (kg)、压力 (Pa)、温度 (K)、甲烷密度 (kg/m³) 及
        体积、能量方程残差。

    Created by DeepSeek, 2026-12-22
    """
    gas, latent = constants()
    change = np.array([gas, 1 - gas, -1.])
    capacity = initial @ CP
    slope = (T1 - TEQ) / (P1 - P0)

    def state_at(p):
        """由相平衡段温度求给定压力下的分解量、质量、密度和体积残差。

        Created by DeepSeek, 2026-12-22
        """
        temperature = TEQ + (p - P0) * slope
        extent = (q - capacity * (temperature - TEQ)) / (
            latent + (change @ CP) * (temperature - T_REF))
        mass = initial + change * extent
        density = float(table((p, temperature))[0])
        residual = (mass[0] / density + mass[1] / RHO[1] + mass[2] / RHO[2]
                    - PV * (1 + (p - P0) / MODULUS))
        return residual, extent, mass, density, temperature

    if q < 0:
        raise ValueError("单次外界供热不能为负")
    if q == 0.:
        pressure = P0
    else:
        upper = min(P1, P0 + q / (capacity * slope))
        low, high = state_at(P0)[0], state_at(upper)[0]
        if not (low > 0 >= high):
            raise ValueError(f"相平衡段内未找到体积平衡根 {low=}, {high=}")
        pressure = brentq(lambda p: state_at(p)[0], P0, upper)
    residual, extent, mass, density, temperature = state_at(pressure)
    energy = (mass @ CP) * (temperature - T_REF) - capacity * (TEQ - T_REF) + latent * extent - q
    if not (0 <= extent <= initial[2] and np.all(mass >= 0)):
        raise ValueError("参考解的三相质量不在物理可行范围")
    if not (P0 <= pressure <= P1 and 270. <= temperature <= 290.):
        raise ValueError("参考压力或温度超出相平衡段或物性表范围")
    if abs(residual) > 1e-9 or abs(energy) > 1e-6:
        raise ValueError(f"参考方程残差过大 {residual=}, {energy=}")
    return dict(extent=float(extent), pressure=float(pressure), temperature=float(temperature),
                density=density, volume_residual=float(residual), energy_residual=float(energy))


def _build():
    """创建只保留甲烷密度更新的封闭三相反应单元。

    Returns:
        tuple: tfc 模型与保持强引用的流体定义列表。

    Created by DeepSeek, 2026-12-22
    """
    gas = ch4.create(name="gas")
    gas.specific_heat = 2200.
    fluids = [gas,
              FluDef(den=float(RHO[1]), vis=0.001, specific_heat=float(CP[1]), name="water"),
              FluDef(den=float(RHO[2]), vis=0.001, specific_heat=float(CP[2]), name="hydrate")]
    model = tfc.create(
        create_cube(x=[0., 1.], y=[0., 1.], z=[0., 1.]), fludefs=fluids,
        reactions=[ch4_hydrate.create(*NAMES)], s=SAT, p=P0, temperature=TEQ,
        porosity=PV, perm=1e-14, pore_modulus=MODULUS, tags=["disable_flow"],
        disable_update_vis=True, disable_ther=True, disable_heat_exchange=True,
        has_solid=True, strict=True)
    return model, fluids


def solve(case):
    """比较三个热脉冲和 1 MJ 加密步长的末段平衡误差及逐步收支。

    Created by DeepSeek, 2026-12-22
    """
    table = methane_reference()
    initial, rho0 = _initial_mass(table)
    references = {q: _equilibrium(table, initial, q) for q in HEATS}
    case.inputs.update(
        heat_pulses_J=list(HEATS), dt_s=DT, refined_dt_s=REFINED_DT,
        duration_s=DURATION, tail_s=TAIL, phases=list(NAMES),
        initial_pressure_Pa=P0, initial_K=TEQ, initial_saturation=list(SAT),
        segment_Pa_K=[[P0, TEQ], [P1, T1]],
        water_density_kg_m3=float(RHO[1]), hydrate_density_kg_m3=float(RHO[2]),
        specific_heat_J_kg_K=CP.tolist(), pore_volume_m3=PV,
        pore_modulus_Pa=MODULUS, reference_K=T_REF, molar_heat_J_mol=54200.,
        default_hydration_number=6, gas_specific_heat_J_kg_K=2200.)
    runs = []
    initial_density_error = initial_mass_error = 0.
    inventory_error = energy_error = 0.
    measured_initial = None
    for q, dt in [(0., DT), (0.5e6, DT), (1e6, DT), (1e6, REFINED_DT)]:
        model, fluids = _build()
        mass, p_initial, temp_initial = state(model)
        cell = model.get_cell(0)
        density_initial = cell.get_fluid(0).den
        initial_density_error = max(initial_density_error, abs(density_initial - rho0))
        initial_mass_error = max(initial_mass_error, abs(mass[0] - initial[0]))
        if measured_initial is None:
            measured_initial = dict(density_kg_m3=float(density_initial),
                                    gas_kg=float(mass[0]), pressure_Pa=float(p_initial),
                                    temperature_K=float(temp_initial))
        set_temperature(model, TEQ + q / (mass @ CP))
        n = int(round(DURATION / dt))
        history = []
        for _ in range(n):
            mass, p, temp = step(model, dt)
            density = cell.get_fluid(0).den
            if not (np.isfinite(density) and density > 0
                    and np.all(np.isfinite(mass)) and np.all(mass >= -1e-12)):
                raise ValueError("单元状态非有限、质量非法或气体密度非正")
            if not (1e6 <= p <= 40e6 and 270. <= temp <= 290.):
                raise ValueError("压力或温度超出验证的甲烷物性表范围")
            inventory, energy = balances(mass, temp, initial, TEQ)
            inventory_error = max(inventory_error, float(abs(inventory).max()))
            energy_error = max(energy_error, float(abs(energy - q)))
            history.append([tfc.get_time(model), initial[2] - mass[2], *mass, p, temp, density,
                            abs(inventory).max(), energy - q])
        history = np.array(history)
        tail = history[-int(round(TAIL / dt)):]
        ref = references[q]
        density_table = np.array([float(table((p, t))[0])
                                  for p, t in zip(tail[:, 5], tail[:, 6])])
        tail_error = [abs(tail[:, 1] - ref["extent"]).max(),
                      abs(tail[:, 5] - ref["pressure"]).max(),
                      abs(tail[:, 6] - ref["temperature"]).max(),
                      abs(tail[:, 7] - ref["density"]).max(),
                      abs(tail[:, 7] / density_table - 1).max()]
        tail_range = [np.ptp(tail[:, 1]), np.ptp(tail[:, 5]),
                      np.ptp(tail[:, 6]), np.ptp(tail[:, 7])]
        runs.append(dict(
            heat_J=float(q), dt_s=float(dt), steps=n,
            reference=[ref["extent"], ref["pressure"], ref["temperature"], ref["density"]],
            reference_volume_residual_m3=ref["volume_residual"],
            reference_energy_residual_J=ref["energy_residual"],
            tail_max_abs_error=dict(zip(
                REFERENCE_COLUMNS + ["density_self_relative"], map(float, tail_error))),
            tail_range=dict(zip(REFERENCE_COLUMNS, map(float, tail_range))),
            history=history.tolist()))
    base = np.array(runs[2]["history"])
    refined = np.array(runs[3]["history"])[1::2]
    if not np.allclose(base[:, 0], refined[:, 0], rtol=0, atol=1e-12):
        raise ValueError("两步长计算未落在相同物理时刻")
    columns = [1, 5, 6, 7]
    diff_all = np.abs(base[:, columns] - refined[:, columns]).max(axis=0)
    diff_tail = np.abs(base[-int(TAIL / DT):, columns]
                       - refined[-int(TAIL / DT):, columns]).max(axis=0)
    tail_max = np.max([list(r["tail_max_abs_error"].values()) for r in runs], axis=0)
    case.check("初始气体密度最大偏差", initial_density_error, 0, 1e-8, "kg/m³")
    case.check("初始气体质量最大偏差", initial_mass_error, 0, 1e-8, "kg")
    case.check("逐步组分库存最大残差", inventory_error, 0, 1e-9, "kg")
    case.check("逐步能量最大残差", energy_error, 0, 1e-4, "J")
    case.check("末段分解量最大偏差", tail_max[0], 0, 6e-5, "kg")
    case.check("末段压力最大偏差", tail_max[1], 0, 25., "Pa")
    case.check("末段温度最大偏差", tail_max[2], 0, 5e-5, "K")
    case.check("末段气体密度最大偏差", tail_max[3], 0, 6e-5, "kg/m³")
    case.check("末段密度自洽最大相对残差", tail_max[4], 0, 1e-5)
    for label, limit, unit, i in [("分解量", 6e-5, "kg", 0), ("压力", 25., "Pa", 1),
                                  ("温度", 5e-5, "K", 2), ("气体密度", 6e-5, "kg/m³", 3)]:
        case.check("1 MJ 两步长末段" + label + "最大差异", diff_tail[i], 0, limit, unit)
    case.check("参考体积方程最大残差", max(abs(r["reference_volume_residual_m3"]) for r in runs),
               0, 1e-12, "m³")
    case.check("参考能量方程最大残差", max(abs(r["reference_energy_residual_J"]) for r in runs),
               0, 1e-6, "J")
    case.samples.update(
        columns=COLUMNS, initial_kg=initial.tolist(),
        initial_measured=measured_initial,
        reference_initial=dict(density_kg_m3=rho0, gas_kg=float(initial[0])),
        reference_columns=REFERENCE_COLUMNS, tail_s=TAIL, runs=runs,
        step_difference_columns=REFERENCE_COLUMNS,
        step_difference=dict(all_max_abs=[float(v) for v in diff_all],
                             tail_max_abs=[float(v) for v in diff_tail]))


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_variable_density", solve))
