"""用独立有限体积法复算一维降压柱，物性直接取自算例条件，单位为 SI。

Created by DeepSeek, 2026-12-22
Modified by Codex, 2026-12-22: 分离解析对照，限定井口流向和相平衡压力范围。
"""

import numpy as np
from scipy.linalg import solve_banded

# 几何、物性与相变常数（SI）
L, A, PHI0 = 10.0, 1.0, 0.25
PW, P0, T0, TW, TREF = 3239780.0, 4567860.0, 278.728, 275.408, 273.15
SG0, SW0, SH0 = 0.2, 0.4, 0.4
RHOG, RHOW, RHOH = 50.0, 1000.0, 900.0
CPG, CPW, CPH = 2200.0, 4200.0, 2100.0
MU, KABS, KPHI = 1.0e-3, 1.0e-14, 1.0e8
AG, AW = 16.0 / 124.0, 108.0 / 124.0
LH = 54200.0 / 0.124
DV, DCP, BETA = AG / RHOG + AW / RHOW - 1.0 / RHOH, AG * CPG + AW * CPW - CPH, (T0 - TW) / (P0 - PW)
HEX, CRV, KROCK = 2.0 / 0.01**2, 2.0e6, 2.0


def _tri(lo, diag, up, rhs):
    """通用三对角求解（lo/up 为次/超对角，长度 n-1 或标量）。

    Created by DeepSeek, 2026-12-22
    Modified by Codex, 2026-12-22: 求解前检查矩阵和右端项的有限性。
    """
    n = diag.size
    ab = np.zeros((3, n))
    ab[0, 1:], ab[1, :], ab[2, :-1] = up, diag, lo
    return solve_banded((1, 1), ab, rhs, check_finite=True)


def _flow(p, gas, water, dt, conductance, well_cond):
    """总流量与真实流向两相上风输运，返回 (gas,water,井产气,井产水,flux,gas_flux,water_flux)。

    Created by DeepSeek, 2026-12-22
    Modified by Codex, 2026-12-22: 禁止反向井流，按面通量核算采出。
    """
    n = p.size
    gas_vol, water_vol = gas / RHOG, water / RHOW
    mov = gas_vol + water_vol
    if np.any(mov <= 0.0):
        raise RuntimeError("移动相体积非正")
    fg = gas_vol / mov
    flux = np.zeros(n + 1)
    flux[0] = -well_cond * (p[0] - PW)
    flux[1:n] = -conductance * (p[1:] - p[:-1])
    ff = np.zeros(n + 1)
    ff[0] = fg[0]
    if flux[0] > 0.0:
        raise RuntimeError("降压柱井端出现反向注入")
    q = flux[1:n]
    ff[1:n] = np.where(q >= 0.0, fg[:-1], fg[1:])  # 按真实 flux 取上风
    gas_flux = flux * ff
    water_flux = flux - gas_flux
    gas = gas + dt * RHOG * (gas_flux[:-1] - gas_flux[1:])
    water = water + dt * RHOW * (water_flux[:-1] - water_flux[1:])
    if np.any(gas < 0.0) or np.any(water < 0.0):
        raise RuntimeError("气水质量越界")
    return gas, water, -dt * RHOG * gas_flux[0], -dt * RHOW * water_flux[0], flux, gas_flux, water_flux


def reference(n=80, dt=0.5, duration=2400.0, *, reaction=True):
    """一维水合物柱参考有限体积求解器（标准 80 格、等步长，SI）。
    reaction=False 仅解隐式压力扩散与两相输运，解析产量由单元测试独立核对。
    返回 (累计井口气质量 kg, 累计井口水质量 kg, 累计净分解量 kg)。

    Created by DeepSeek, 2026-12-22
    Modified by Codex, 2026-12-22: 检查相平衡压力范围，将无反应解析检查移至单元测试。
    """
    if n < 2 or dt <= 0.0 or duration < 0.0:
        raise ValueError("需 n>=2, dt>0, duration>=0")
    if duration == 0.0:
        return 0.0, 0.0, 0.0
    steps = int(round(duration / dt))
    if steps <= 0 or not np.isclose(steps * dt, duration, rtol=1e-10, atol=1e-10):
        raise ValueError("dt 必须整除 duration")
    dx = L / n
    volume = A * dx
    conductance = A * KABS / (MU * dx)
    well_cond = 2.0 * conductance  # m3/(s Pa)
    storage = volume * PHI0 / KPHI  # m3/Pa
    gamma = BETA * KPHI * DV / (volume * PHI0)  # K/kg
    a = gamma * DCP
    exchange, rock_capacity, rock_cond = HEX * volume, CRV * volume, KROCK * A / dx
    deg = np.full(n, 2.0)
    deg[0] = deg[-1] = 1.0

    gas = np.full(n, RHOG * PHI0 * SG0 * volume)
    water = np.full(n, RHOW * PHI0 * SW0 * volume)
    hydrate = np.full(n, RHOH * PHI0 * SH0 * volume)
    initial_hydrate = float(hydrate.sum())
    initial_mass = float((gas + water + hydrate).sum())
    p = np.full(n, P0)
    if reaction:
        energy = (gas * CPG + water * CPW + hydrate * CPH) * (T0 - TREF)
        rock_t = np.full(n, T0)
        initial_energy = float(energy.sum() + rock_capacity * np.sum(rock_t - TREF) - LH * hydrate.sum())
    cumg = cumw = e_out = 0.0

    for _ in range(steps):
        if reaction:
            capacity = gas * CPG + water * CPW + hydrate * CPH
            fluid_t = TREF + energy / capacity
            weight = capacity / (capacity + exchange * dt)
            effective_exchange = exchange * weight
            rock_t = _tri(
                -dt * rock_cond,
                rock_capacity + dt * (rock_cond * deg + effective_exchange),
                -dt * rock_cond,
                rock_capacity * rock_t + dt * effective_exchange * fluid_t,
            )  # 岩石导热+换热
            fluid_t = weight * fluid_t + (1.0 - weight) * rock_t
            energy = capacity * (fluid_t - TREF)
            equilibrium_t = TW + BETA * (p - PW)
            heat = LH + DCP * (equilibrium_t - TREF)
            extent = capacity * (fluid_t - equilibrium_t) / heat
            # 分解量对压力的导数用于预测流量，输运后再按能量方程校正。
            sensitivity = -capacity * BETA * (LH + DCP * (fluid_t - TREF)) / heat**2
            effective_storage, src = storage - DV * sensitivity, DV * extent  # 平衡反应体积反馈
        else:
            effective_storage, src = np.full(n, storage), 0.0
        # 第一格左侧是半格定压边界，最后一格右侧封闭。
        diag = effective_storage + 2.0 * dt * conductance
        diag[0] += dt * conductance
        diag[-1] -= dt * conductance
        rhs = effective_storage * p + src
        rhs[0] += dt * well_cond * PW
        flow_pressure = _tri(-dt * conductance, diag, -dt * conductance, rhs)
        gas, water, dg, dw, flux, gas_flux, water_flux = _flow(flow_pressure, gas, water, dt, conductance, well_cond)
        cumg += dg
        cumw += dw
        if not reaction:
            p = flow_pressure
            continue
        heat_flux = np.zeros(n + 1)
        well_t = fluid_t[0]
        heat_flux[0] = (RHOG * CPG * gas_flux[0] + RHOW * CPW * water_flux[0]) * (well_t - TREF)
        q = flux[1:n]
        upwind_t = np.where(q >= 0.0, fluid_t[:-1], fluid_t[1:])
        heat_flux[1:n] = (RHOG * CPG * gas_flux[1:n] + RHOW * CPW * water_flux[1:n]) * (upwind_t - TREF)
        energy += dt * (heat_flux[:-1] - heat_flux[1:])
        e_out -= dt * heat_flux[0]
        # 平衡：a*delta^2+b*delta+c=0；稳定根，c>0 时为微量生成(负)
        capacity = gas * CPG + water * CPW + hydrate * CPH
        pore_volume = gas / RHOG + water / RHOW + hydrate / RHOH
        pressure_before = P0 + KPHI * (pore_volume / (volume * PHI0) - 1.0)
        temperature_offset = TW + BETA * (pressure_before - PW) - TREF
        c = temperature_offset * capacity - energy
        b = temperature_offset * DCP + gamma * capacity + LH
        disc = b * b - 4.0 * a * c
        if np.any(disc < 0.0):
            raise RuntimeError("平衡判别式越界")
        delta = -2.0 * c / (b + np.sqrt(disc))
        if np.any(delta >= hydrate) or np.any(gas + AG * delta < 0.0) or np.any(water + AW * delta < 0.0):
            raise RuntimeError("分解量超出质量边界")
        gas, water, hydrate, energy = gas + AG * delta, water + AW * delta, hydrate - delta, energy - LH * delta
        pore_volume = gas / RHOG + water / RHOW + hydrate / RHOH
        p = P0 + KPHI * (pore_volume / (volume * PHI0) - 1.0)
        if not np.all((p >= PW - 0.01) & (p <= P0 + 0.01)):
            raise RuntimeError("压力超出线性相平衡区间")
        capacity = gas * CPG + water * CPW + hydrate * CPH
        if np.any(np.abs(TREF + energy / capacity - (TW + BETA * (p - PW))) > 1e-6):
            raise RuntimeError("相平衡未闭合")

    if abs((gas + water + hydrate).sum() + cumg + cumw - initial_mass) > 1e-8 * initial_mass:
        raise RuntimeError("总质量不守恒")
    if not reaction:
        return float(cumg), float(cumw), 0.0
    final_energy = energy.sum() + rock_capacity * np.sum(rock_t - TREF) - LH * hydrate.sum()
    if abs(final_energy + e_out - initial_energy) > 1e-8 * max(1.0, abs(initial_energy)):
        raise RuntimeError("总能量不守恒")
    dec = initial_hydrate - float(hydrate.sum())
    if dec < -1e-9 * initial_hydrate:
        raise RuntimeError("净分解量越界为负")
    return float(cumg), float(cumw), float(dec)
