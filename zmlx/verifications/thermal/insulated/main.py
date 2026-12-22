"""绝热杆与空间收敛。

Created by Codex, 2026-12-21
"""

import math

import numpy as np

from zmlx.verifications.thermal._rod import _rod


def solve(case):
    """固定步长加密绝热杆，按同一后向欧拉时间离散单独检验空间精度。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 输出各级空间误差、最细网格的温度与两种参考解。
    """
    length, k, capacity, mean, amplitude = 10.0, 2.0, 2e6, 300.0, 40.0
    dt, steps, counts = 1e5, 100, [8, 16, 32]
    case.inputs.update(length_m=length, cells=counts, area_m2=1.0, k_W_mK=k,
                       capacity_J_m3K=capacity, mean_K=mean, amplitude_K=amplitude, dt_s=dt, steps=steps)
    rate = k / capacity * (math.pi / length) ** 2
    decay = (1 + rate * dt) ** (-steps)
    errors = []
    for n in counts:
        dx = length / n
        x = (np.arange(n) + 0.5) * dx
        mode = amplitude * np.cos(math.pi * x / length)
        initial = mean + mode
        actual = _rod(initial, dx, k, capacity, dt, steps)
        errors.append(abs(actual - (mean + mode * decay)).max())
        # 经验验收阈值：约为实测误差的 2 倍，收敛阶另由观测阶判据约束。
        case.check(f"{n} 单元 · 空间最大误差", errors[-1], 0, 0.5 * (counts[0] / n)**2, "K")
        case.check(f"{n} 单元 · 总能量变化", math.fsum(actual - initial) * capacity * dx, 0, 0.1, "J")
    case.orders(errors, 2, 0.15)
    exact = mean + mode * math.exp(-rate * dt * steps)
    case.samples.update(x_m=x.tolist(), exact_K=exact.tolist(), actual_K=actual.tolist(),
                        implicit_K=(mean + mode * decay).tolist(), max_error_K=errors)
    # 实测 0.084 K，取 0.2 K 留约一倍裕度。
    case.check("最细网格 · 连续解最大温差", abs(actual - exact).max(), 0, 0.2, "K")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("insulated", solve))
