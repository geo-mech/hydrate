"""无输运的三相封闭单元，按气体、水、水合物的顺序记录状态。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 两种水合物共用定物性三相单元和时间步检查，分别创建反应。
"""

import numpy as np

from zmlx import FluDef, create_cube, tfc
from zmlx.reactions import ch4_hydrate, co2_hydrate

P0, TEQ = 4567860., 278.728
T_REF = 273.15
RHO = np.array([50., 1000., 900.])
CP = np.array([2200., 4200., 2100.])
PV, MODULUS = 0.25, 1e8
SAT = (0.2, 0.4, 0.4)
NAMES = ("gas", "water", "hydrate")


def constants(nh=6):
    """按整数摩尔质量和每摩尔吸热量独立计算产物质量分数与单位分解热。

    Created by Codex, 2026-12-21
    """
    molar_mass = 0.016 + 0.018 * nh
    return 0.016 / molar_mass, 54200. / molar_mass


def create(case, temperature, *, p=P0, s=SAT, nh=6, **directions):
    """仅开启反应，使用实际甲烷水合物反应工厂和定物性介质。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 把公共网格与物性设置提取到 _build。
    """
    case.inputs.update(molar_heat_J_mol=54200., default_pressure_Pa=P0, default_saturation=SAT,
                       default_hydration_number=6)
    reaction = ch4_hydrate.create(*NAMES, nh=nh, **directions)
    return _build(case, temperature, p, s, reaction)


def create_co2(case, temperature, *, p, s=SAT, nh=5.75):
    """按指定压力、温度和饱和度创建二氧化碳水合物封闭单元。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(hydration_number=nh, molar_heat_J_mol=60000.)
    return _build(case, temperature, p, s, co2_hydrate.create(*NAMES, nh=nh))


def _build(case, temperature, p, s, reaction):
    """创建只允许局部相变的定物性单元。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(phases=NAMES, density_kg_m3=RHO.tolist(), specific_heat_J_kg_K=CP.tolist(),
                       pore_volume_m3=PV, pore_modulus_Pa=MODULUS, reference_K=T_REF)
    fluids = [FluDef(den=d, vis=0.001, specific_heat=c, name=name)
              for name, d, c in zip(NAMES, RHO, CP)]
    return tfc.create(
        create_cube(x=[0., 1.], y=[0., 1.], z=[0., 1.]), fludefs=fluids, reactions=[reaction],
        s=s, p=p, temperature=temperature, porosity=PV, perm=1e-14, pore_modulus=MODULUS,
        tags=["disable_flow"], disable_update_den=True, disable_update_vis=True,
        disable_ther=True, disable_heat_exchange=True, has_solid=True, strict=True)


def state(model):
    """读取各相质量、孔隙弹性压力与共同温度，拒绝非法值及未达到热平衡的状态。

    Created by Codex, 2026-12-21
    """
    cell = model.get_cell(0)
    fluids = [cell.get_fluid(i) for i in range(3)]
    key = model.get_flu_key("temperature")
    mass = np.array([f.mass for f in fluids])
    temp = np.array([f.get_attr(key) for f in fluids])
    p = cell.pre
    if not (np.all(np.isfinite(mass) & (mass >= -1e-12)) and np.isfinite(p) and p > 0
            and np.all(np.isfinite(temp) & (temp > 0)) and np.ptp(temp) < 1e-9):
        raise ValueError(f"单元状态异常 {mass=}, {p=}, {temp=}")
    return mass, p, temp[0]


def step(model, dt):
    """推进一个固定步长并检查实际时间。

    Created by Codex, 2026-12-21
    """
    end = tfc.get_time(model) + dt
    tfc.iterate(model, dt=dt, strict=True)
    if abs(tfc.get_time(model) - end) > 1e-12:
        raise RuntimeError("反应没有推进到指定时刻")
    return state(model)


def set_temperature(model, t):
    """对所有反应组分施加相同温度，无质量交换。

    Created by Codex, 2026-12-21
    """
    key = model.get_flu_key("temperature")
    for i in range(3):
        model.get_cell(0).get_fluid(i).set_attr(key, t)


def balances(mass, t, initial, initial_t, nh=6):
    """返回甲烷和水的总库存变化（含结合态）及显热与分解吸热之和。

    Created by Codex, 2026-12-21
    """
    gas, latent = constants(nh)
    dm = initial[2] - mass[2]
    inventory = mass[:2] - initial[:2] - dm * np.array([gas, 1 - gas])
    energy = (mass @ CP) * (t - T_REF) - (initial @ CP) * (initial_t - T_REF) + dm * latent
    return inventory, energy
