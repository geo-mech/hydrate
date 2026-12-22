"""一维降压开采与井端收支。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.hydrate._cell import MODULUS, P0, PV, RHO, SAT, TEQ
from zmlx.verifications.hydrate._column import END, LENGTH, MU, PERM, WELL_P, check_balance, simulate


def _diffusion(x):
    """对无反应、等黏度、线性相渗柱求左端定压右端封闭的压力与累计产量。

    Created by Codex, 2026-12-21
    """
    d = PERM * MODULUS / (MU * PV)
    k = (np.arange(40) + 0.5) * np.pi / LENGTH
    decay = np.exp(-d * k**2 * END)
    profile = (2 * decay / (k * LENGTH)) @ np.sin(np.outer(k, x))
    mean = np.sum(2 * decay / (k * LENGTH)**2)
    volume = PV * LENGTH / MODULUS * (P0 - WELL_P) * (1 - mean)
    produced = volume * RHO[:2] * SAT[:2] / sum(SAT[:2])
    return WELL_P + (P0 - WELL_P) * profile, produced


def solve(case):
    """以等压、关闭反应、关闭岩石换热为对照，检验压力扩散和相变增产。

    Created by Codex, 2026-12-21
    """
    n, dt = 40, 10.
    case.inputs.update(cells=n, dt_s=dt, well_Pa=WELL_P, diffusion_modes=40)
    zero = simulate(case, n, dt, pressure=P0)
    frozen = simulate(case, n, dt, reaction=False)
    isolated = simulate(case, n, dt, thermal=False)
    full = simulate(case, n, dt)
    check_balance(case, [zero, frozen, isolated, full])
    case.check("等压对照 · 最大终态压差", abs(np.array(zero["pressure_Pa"]) - P0).max(), 0, 0.01, "Pa")
    case.check("等压对照 · 采气采水和分解量最大绝对值",
               max(abs(zero[k]) for k in ("gas_kg", "water_kg", "decomposed_kg")), 0, 1e-8, "kg")
    exact, produced = _diffusion(frozen["x_m"])
    case.check("关闭反应 · 最大压力误差", abs(np.array(frozen["pressure_Pa"]) - exact).max(), 0, 2000., "Pa")
    for i, key in enumerate(["gas_kg", "water_kg"]):
        case.check("关闭反应 · " + ["采气量", "采水量"][i], frozen[key], produced[i], 0.002 * produced[i], "kg")
    case.check("关闭反应 · 分解量", frozen["decomposed_kg"], 0, 1e-9, "kg")
    case.check("关闭换热 · 岩石显热变化", isolated["rock_energy_J"], 0, 1e-4, "J")
    if not (full["rock_energy_J"] < 0 and full["decomposed_kg"] > isolated["decomposed_kg"] > 0
            and full["gas_kg"] > isolated["gas_kg"] > frozen["gas_kg"]):
        raise ValueError("缺少岩石供热、分解增量或甲烷增产响应")
    p = np.array(full["pressure_Pa"])
    t = np.array(full["temperature_K"])
    if not (WELL_P < p[0] < p[-1] and t[0] < t[-1] <= TEQ + 1e-7):
        raise ValueError("未出现近井降温和降压")
    case.check("耦合 · 逆向压差最大值", np.maximum(0., -np.diff(p)).max(), 0, 0.01, "Pa")
    if p.min() < WELL_P - 0.01 or p.max() > P0 + 0.01:
        raise ValueError("终态压力超出参考相平衡曲线区间")
    slope = (TEQ - 275.408) / (P0 - WELL_P)
    case.check("耦合 · 偏离局部平衡温度最大值", abs(t - TEQ - (p - P0) * slope).max(), 0, 1e-4, "K")
    case.samples.update(zero=zero, frozen=frozen, isolated=isolated, coupled=full,
                        exact_pressure_Pa=exact.tolist(), exact_produced_kg=produced.tolist())


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_drawdown", solve))
