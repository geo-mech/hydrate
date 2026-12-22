"""密度差驱动的重力分异。

Created by Codex, 2026-12-21
Modified by DeepSeek, 2026-12-22: 增加两格准不可压瞬态衰减参考与短步加密试验。
Modified by Codex, 2026-12-22: 将解析参考限定为本例的对称初态和给定物性。
"""

import numpy as np

from zmlx.verifications._checks import verify_step
from zmlx.verifications.multiphase._column import column, saturation


def _quasi_incompressible_sw(time_s, cond, dz, gravity, volume):
    """反向等体积流的两格准不可压解析水饱和度。

    两单元初始水饱和度均为 0.5，重力向下。设 Sw 为下端水饱和度，
    上端水和下端油的相对渗透率同为 1 - Sw。等黏度、零净体积流
    给出上端减下端压差 Δp = -(ρw + ρo) |g| dz / 2，故
    dSw/dt = k (1 - Sw)，k = cond |g| dz (ρw - ρo) / (2 μ V)。
    可压初始压力调整仅留下 O(β |Δp|) 的饱和度修正。

    Created by DeepSeek, 2026-12-22
    Modified by Codex, 2026-12-22: 使用题设密度、黏度与对称初态，避免跟随建模侧物性偏差。
    """
    rho_w, rho_o, mu = 1000., 800., 0.001
    rate = cond * abs(gravity) * dz * (rho_w - rho_o) / (2. * mu * volume)
    return 1. - 0.5 * np.exp(-rate * time_s)


def solve(case):
    """对调重力方向并设置零重力对照，量化分层和镜像误差。

    Created by Codex, 2026-12-21
    Modified by DeepSeek, 2026-12-22: 保留原设置、样本与判据，增加短步瞬态衰减判据。
    Modified by Codex, 2026-12-22: 参考解不再回读建模函数记录的物性。
    """
    dt, steps, cond = 1000., 60, 1e-10
    rate_dt, rate_steps = 25., 400
    rate_time = rate_dt * rate_steps
    rate_tolerance = 5e-4
    case.inputs.update(dt_s=dt, steps=steps, cond_m3=cond, dz_m=1., sw=0.5, volume_m3=1.,
                       pressure_Pa=1e6, accelerations_m_s2=[-10., 0., 10.],
                       rate_dt_s=rate_dt, rate_steps=rate_steps, rate_time_s=rate_time)
    histories, changes = [], []
    for g in case.inputs["accelerations_m_s2"]:
        m = column(case, [0.5]*2, [1e6]*2, [1.]*2, cond, gravity=g, power=1)
        before = np.array([m.get_fluid_mass(i) for i in (0, 1)])
        history = [saturation(m)]
        for _ in range(steps):
            verify_step(m.iterate(dt=dt), dt)
            history.append(saturation(m))
            changes.append(np.array([m.get_fluid_mass(i) for i in (0, 1)]) - before)
        histories.append(np.array(history))
    down, zero, up = histories
    case.check("零重力最大变化", abs(zero - 0.5).max(), 0, 1e-9)
    case.check("反向重力镜像最大偏差", abs(down - up[:, ::-1]).max(), 0, 1e-5)
    case.check("下端最终水饱和度", down[-1, 0], 1, 0.005)
    case.check("上端最终水饱和度", down[-1, 1], 0, 0.005)
    case.check("下端最大逆向变化", np.maximum(-np.diff(down[:, 0]), 0).max(), 0, 1e-8)
    for label, err in zip(["水", "油"], np.max(np.abs(changes), axis=0)):
        case.check(label + " · 最大质量残差", err, 0, 1e-8, "kg")
    rate_gravity = case.inputs["accelerations_m_s2"][0]
    m = column(case, [0.5]*2, [1e6]*2, [1.]*2, cond, gravity=rate_gravity, power=1)
    for _ in range(rate_steps):
        verify_step(m.iterate(dt=rate_dt), rate_dt)
    sw_rate = float(saturation(m)[0])
    expected = float(_quasi_incompressible_sw(
        rate_time, cond, case.inputs["dz_m"], rate_gravity, case.inputs["volume_m3"]))
    case.check("10 ks 短步瞬态水饱和度", sw_rate, expected, rate_tolerance)
    case.samples.update(time_s=(np.arange(steps + 1)*dt).tolist(), down=down.tolist(),
                        zero=zero.tolist(), up=up.tolist())


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("segregation", solve))
