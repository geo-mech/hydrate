"""恒温加热与时间收敛。

Created by Codex, 2026-12-21
"""

import math

import numpy as np
from scipy.special import erfc

from zmlx.verifications.thermal._rod import _rod


def solve(case):
    """用恒温加热半无限杆的解析解检查固定网格下的时间收敛。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 输出各级误差和最小步长的温度剖面。
    """
    n, dx, k, capacity = 500, 0.2, 1.69, 2640 * 754.4
    hot, cold, hot_capacity = 373.15, 273.15, 2e19
    end, dts = 100000000, [200000, 100000, 50000]
    case.inputs.update(cells=n, dx_m=dx, area_m2=1.0, k_W_mK=k, capacity_J_m3K=capacity,
                       hot_K=hot, initial_K=cold, hot_capacity_J_K=hot_capacity,
                       end_s=end, dt_s=dts)
    initial = np.full(n, cold)
    initial[0] = hot
    x = np.arange(n) * dx
    exact = cold + (hot - cold) * erfc(x / (2 * math.sqrt(k * end / capacity)))
    errors = []
    for dt in dts:
        actual = _rod(initial, dx, k, capacity, float(dt), end // dt, hot_capacity=hot_capacity)
        diff = actual - exact
        errors.append(abs(diff).max())
        # 经验验收阈值：约为实测最大/均方根误差的 2 倍，收敛性另由观测阶判据约束。
        case.check(f"Δt={dt} s · 最大温差", errors[-1], 0, 0.07 * dt / dts[0], "K")
        case.check(f"Δt={dt} s · 均方根误差", np.sqrt(np.mean(diff**2)), 0, 0.024 * dt / dts[0], "K")
    case.orders(errors, 1, 0.15)
    case.samples.update(x_m=x.tolist(), exact_K=exact.tolist(), actual_K=actual.tolist(), max_error_K=errors)


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("conduction", solve))
