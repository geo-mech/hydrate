"""一维降压柱，井端单元只收集产物，逐步重置并单独计量产出显热。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx import FluDef, create_cube, tfc
from zmlx.reactions import ch4_hydrate
from zmlx.verifications.hydrate._cell import CP, MODULUS, NAMES, P0, PV, RHO, SAT, T_REF, TEQ, constants

LENGTH, END = 10., 2400.
PERM, MU = 1e-14, 0.001
WELL_P, WELL_PV = 3239780., 500.
ROCK_CP, CONDUCTIVITY, DIST = 2e6, 2., 0.01
FRONT = 0.01


def _create(n, pressure, reaction, thermal):
    """在左侧添加一个隔热、不反应的收集单元，首面按半个储层单元的距离导流。

    Created by Codex, 2026-12-21
    """
    dx = LENGTH / n
    mesh = create_cube(x=np.arange(-1, n + 1) * dx, y=[0., 1.], z=[0., 1.])
    mesh.get_cell(0).vol = WELL_PV / PV
    fluids = [FluDef(den=d, vis=MU, specific_heat=c, name=name)
              for d, c, name in zip(RHO, CP, NAMES)]
    model = tfc.create(
        mesh, fludefs=fluids, reactions=[ch4_hydrate.create(*NAMES)] if reaction else [],
        s=lambda x, y, z: SAT if x > 0 else (1/3, 2/3, 0.),
        p=lambda x, y, z: P0 if x > 0 else pressure,
        temperature=TEQ, porosity=PV, perm=PERM, pore_modulus=MODULUS,
        heat_cond=CONDUCTIVITY, dist=DIST, denc=ROCK_CP,
        disable_update_den=True, disable_update_vis=True, has_solid=True,
        disable_ther=not thermal, disable_heat_exchange=not thermal, strict=True)
    if reaction:
        key = model.reg_cell_key("reaction_factor")
        model.get_reaction(0).irate = key
        for i, cell in enumerate(model.cells):
            cell.set_attr(key, 1. if i else 0.)
    for phase in range(2):
        model.set_kr(phase, [0., 1.], [0., 1.])
    face = model.get_face(0)
    face.cond = 2 * PERM / dx
    face.set_attr(model.get_face_key("g_heat"), 0.)
    model.get_cell(0).set_attr(model.get_cell_key("g_heat"), 0.)
    return model


def _snapshot(model):
    """读取全柱和井端质量、流体温度、岩石温度和按孔隙储量计算的压力。

    Created by Codex, 2026-12-21
    """
    data = tfc.as_numpy(model)
    mass = np.column_stack([data.fluids(i).mass for i in range(3)])
    ft = model.get_flu_key("temperature")
    temp = np.column_stack([tfc.get_fa(model, i, ft) for i in range(3)])
    rock = tfc.get_ca(model, model.get_cell_key("temperature"))
    p = data.cells.pre
    if (any(not np.isfinite(v).all() for v in (mass, temp, rock, p))
            or mass.min() < -1e-10 or min(temp.min(), rock.min(), p.min()) <= 0):
        raise ValueError("降压柱出现非有限值或负质量")
    return p, mass, temp, rock


def simulate(case, n, dt, *, pressure=WELL_P, reaction=True, thermal=True):
    """按面通量核算采出量，用井端库存交叉检查，并逐步核算储层物质和能量。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(length_m=LENGTH, area_m2=1., duration_s=END, perm_m2=PERM, porosity=PV,
                       modulus_Pa=MODULUS, phases=NAMES, density_kg_m3=RHO.tolist(), viscosity_Pa_s=MU,
                       specific_heat_J_kgK=CP.tolist(), rock_capacity_J_m3K=ROCK_CP, exchange_distance_m=DIST,
                       conductivity_W_mK=CONDUCTIVITY, initial_saturation=SAT, initial_Pa=P0, initial_K=TEQ,
                       well_pv_m3=WELL_PV, front_fraction=FRONT, hydration_number=6, reference_K=T_REF)
    dx = LENGTH / n
    x = (np.arange(n) + 0.5) * dx
    model = _create(n, pressure, reaction, thermal)
    face = model.get_face(0)
    well = [model.get_cell(0).get_fluid(i) for i in range(2)]
    ft = model.get_flu_key("temperature")
    _, initial, _, _ = _snapshot(model)
    gas, latent = constants()
    out, received = np.zeros(2), np.zeros(2)
    heat = 0.
    errors, history = [], []
    steps = round(END / dt)
    if abs(steps * dt - END) > 1e-9:
        raise ValueError("时间步应整除降压时长")
    for i in range(1, steps + 1):
        tfc.iterate(model, dt=dt, strict=True)
        if abs(tfc.get_time(model) - i * dt) > 1e-9:
            raise RuntimeError("未按指定步长推进")
        p, mass, temp, rock = _snapshot(model)
        # 首面从井指向储层，负值对应采出。井的流体复位前先核算收支。
        gain = -np.array([face.get_dv(0), face.get_dv(1)]) * RHO[:2]
        if gain.min() < -1e-9:
            raise ValueError("井端出现反向注入")
        out += gain
        received += mass[0, :2] - initial[0, :2]
        heat += (mass[0] * (temp[0] - T_REF) - initial[0] * (TEQ - T_REF)) @ CP
        change = mass[1:] - initial[1:]
        consumed = -change[:, 2]
        inventory = change[:, :2].sum(axis=0) + out - consumed.sum() * np.array([gas, 1 - gas])
        sensible = (mass[1:] * (temp[1:] - T_REF) - initial[1:] * (TEQ - T_REF)).sum(axis=0) @ CP
        rock_heat = ROCK_CP * dx * (rock[1:] - TEQ).sum()
        energy = heat + sensible + rock_heat + consumed.sum() * latent
        errors.append([*inventory, *(out - received), energy, p[0] - pressure])
        if i == 1 or i % max(1, steps // 20) == 0 or i == steps:
            history.append([i * dt, *out, consumed.sum(), p[1], temp[1, 0], rock[1], heat, energy])
        for j, fluid in enumerate(well):
            fluid.mass = initial[0, j]
            fluid.set_attr(ft, TEQ)
    fraction = consumed / initial[1:, 2]
    front = None
    if reaction and pressure < P0:
        below = np.flatnonzero(fraction < FRONT)
        if not len(below) or below[0] == 0 or np.any(np.diff(fraction) > 1e-7):
            raise ValueError("未找到从井端向远端递减的分解带")
        j = below[0]
        front = float(np.interp(FRONT, fraction[j-1:j+1][::-1], x[j-1:j+1][::-1]))
    return dict(cells=n, dt_s=dt, well_Pa=pressure, reaction=reaction, thermal=thermal,
                x_m=x.tolist(), pressure_Pa=p[1:].tolist(), temperature_K=temp[1:, 0].tolist(),
                rock_K=rock[1:].tolist(), decomposed_fraction=fraction.tolist(), front_m=front,
                gas_kg=out[0], water_kg=out[1], decomposed_kg=consumed.sum(),
                free_gas_change_kg=change[:, 0].sum(), rock_energy_J=rock_heat,
                max_errors=np.max(np.abs(errors), axis=0).tolist(), history=history)


def check_balance(case, runs):
    """汇总各组所有步的最大绝对残差，压力容差针对井单元有限储量。

    Created by Codex, 2026-12-21
    """
    case.samples.update(history_columns=["time_s", "gas_kg", "water_kg", "decomposed_kg",
                                         "near_Pa", "near_K", "near_rock_K", "exported_heat_J", "energy_error_J"],
                        error_columns=["methane_kg", "water_kg", "gas_meter_kg", "water_meter_kg",
                                       "energy_J", "well_Pa"])
    maxima = np.max([r["max_errors"] for r in runs], axis=0)
    for name, value in zip(["甲烷收支", "水收支", "井端甲烷计量", "井端水计量"], maxima[:4]):
        case.check(name + "最大残差", value, 0, 1e-7, "kg")
    case.check("含采出显热的最大能量残差", maxima[4], 0, 0.05, "J")
    case.check("单步井压最大偏移", maxima[5], 0, 250., "Pa")
