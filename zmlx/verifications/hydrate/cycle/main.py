"""水合物分解与再生成循环。

Created by Codex, 2026-12-21
Modified by DeepSeek, 2026-12-22: 复用绝热算例的独立平衡参考解，新增十次加热分解量、十次撤热再生成量及加热末压力、温度的定量判据。
"""

import numpy as np

from zmlx.verifications.hydrate._cell import CP, P0, PV, RHO, SAT, TEQ, balances, create, set_temperature, state, step
from zmlx.verifications.hydrate._equilibrium import P1, T1, _equilibrium


def _equilibrium_for_heat(initial, heat):
    """把相对初态的累计外部供热折算为等效初始温度，返回理论平衡态。

    Args:
        initial: 三相（甲烷、水、水合物）的初始质量，单位 kg。
        heat: 相对初态的累计外部供热，单位 J。

    Returns:
        tuple: 水合物分解量 (kg)、平衡压力 (Pa) 和平衡温度 (K)。

    Created by DeepSeek, 2026-12-22
    """
    return _equilibrium(initial, TEQ + heat / (initial @ CP))


def solve(case):
    """交替输入和移除相同热量，逐步核算收支，在每次循环结束时检查状态回归。

    Created by Codex, 2026-12-21
    Modified by DeepSeek, 2026-12-22: 增加独立平衡参考解和四项最大偏差判据，原六项检查与逐半周期样本保持不变。
    """
    cycles, steps, dt, pulse = 10, 6, 1., 1e6
    case.inputs.update(cycles=cycles, steps_per_pulse=steps, dt_s=dt, pulse_J=pulse, initial_K=TEQ)
    model = create(case, TEQ)
    case.inputs["segment_Pa_K"] = [[P0, TEQ], [P1, T1]]
    initial = PV * RHO * SAT
    heated_ref = _equilibrium_for_heat(initial, pulse)
    cooled_ref = _equilibrium_for_heat(initial, 0.)
    mass, p, temp = state(model)
    net, history, residuals = 0., [], []
    for i in range(cycles):
        for sign in (1, -1):
            before = mass[2]
            net += sign * pulse
            set_temperature(model, temp + sign * pulse / (mass @ CP))
            for _ in range(steps):
                mass, p, temp = step(model, dt)
                inventory, energy = balances(mass, temp, initial, TEQ)
                residuals.append([abs(inventory).max(), abs(energy - net)])
            if sign * (before - mass[2]) <= 0:
                raise ValueError("加热未分解或撤热未再生成")
            history.append([i + (0.5 if sign > 0 else 1.), net, *mass, p, temp, energy - net])
    heated, cooled = np.array(history)[::2], np.array(history)[1::2]
    amounts = initial[2] - heated[:, 4]
    if min(amounts) < 0.1:
        raise ValueError("循环反应量过小，不能据此判断可逆性")
    case.check("加热后分解量极差", np.ptp(amounts), 0, 1e-8, "kg")
    case.check("循环末各相最大质量漂移", abs(cooled[:, 2:5] - initial).max(), 0, 1e-8, "kg")
    case.check("循环末最大压力漂移", abs(cooled[:, 5] - P0).max(), 0, 0.01, "Pa")
    case.check("循环末最大温度漂移", abs(cooled[:, 6] - TEQ).max(), 0, 1e-8, "K")
    inventory_err, energy_err = np.max(residuals, axis=0)
    case.check("组分库存最大残差", inventory_err, 0, 1e-9, "kg")
    case.check("累计热量最大残差", energy_err, 0, 1e-4, "J")
    heated_ref_x, heated_ref_p, heated_ref_t = heated_ref
    cooled_ref_x = cooled_ref[0]
    hydrate_ref_heated = initial[2] - heated_ref_x
    hydrate_ref_cooled = initial[2] - cooled_ref_x
    decomposed_ref = hydrate_ref_cooled - hydrate_ref_heated
    regenerated = cooled[:, 4] - heated[:, 4]
    regenerated_ref = hydrate_ref_cooled - hydrate_ref_heated
    case.check("加热末分解量最大偏差", abs(amounts - decomposed_ref).max(), 0, 1e-8, "kg")
    case.check("冷却末再生成量最大偏差", abs(regenerated - regenerated_ref).max(), 0, 1e-8, "kg")
    case.check("加热末压力最大偏差", abs(heated[:, 5] - heated_ref_p).max(), 0, 0.01, "Pa")
    case.check("加热末温度最大偏差", abs(heated[:, 6] - heated_ref_t).max(), 0, 1e-8, "K")
    case.samples.update(columns=["cycle", "net_heat_J", "gas_kg", "water_kg", "hydrate_kg",
                                 "pressure_Pa", "temperature_K", "energy_error_J"],
                        initial_kg=initial.tolist(), history=history,
                        reference_columns=["decomposed_kg", "hydrate_kg", "pressure_Pa", "temperature_K"],
                        reference=dict(heated=[heated_ref_x, hydrate_ref_heated, heated_ref_p, heated_ref_t],
                                       cooled=[cooled_ref_x, hydrate_ref_cooled, cooled_ref[1], cooled_ref[2]],
                                       regenerated_kg=regenerated_ref))


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_cycle", solve))
