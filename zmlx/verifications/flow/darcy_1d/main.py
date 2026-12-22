"""达西流与流向反转。

Created by Codex, 2026-12-21
"""

import math

import numpy as np

from zmlx.verifications._checks import verify_step
from zmlx.verifications.flow._column import MU, RHO, _column, _mass


def solve(case):
    """用线性初压验证达西定律的量级、方向、零流量和渗透率响应。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 保存左右端的有符号输运量和理论值供绘图。
    """
    length, area, dt, count = 20.0, 1.0, 1e8, 21
    cases = [("正向", 2e6, 1e6, 1e-15), ("反向", 1e6, 2e6, 1e-15),
             ("等压", 1e6, 1e6, 1e-15), ("双倍渗透率", 2e6, 1e6, 2e-15)]
    case.inputs.update(length_m=length, area_m2=area, dt_s=dt, nodes=count,
                       runs_name_leftPa_rightPa_perm_m2=cases)
    dx = length / (count - 1)
    for label, left, right, k in cases:
        initial = np.linspace(left, right, count)
        model = _column(case, initial, dx, k * area / dx, boundary_volume=1e6)
        before = _mass(model)
        verify_step(model.iterate(dt=dt), dt)
        change = _mass(model) - before
        target = k * area * (left - right) * dt / (length * MU)
        case.samples[label] = dict(expected_m3=target, left_m3=-change[0] / RHO, right_m3=change[-1] / RHO)
        # 两端是有限储量的大单元，非零流量下允许小幅压降。
        limit = abs(target) * 5e-4 if target else 1e-9
        case.check(label + " · 左端流出", -change[0] / RHO, target, limit, "m³")
        case.check(label + " · 右端流入", change[-1] / RHO, target, limit, "m³")
        pressure = np.array([c.pre for c in model.cells])
        # 有限储量端单元近似定压：实测最大约 100 Pa，取 240 Pa 留约一倍裕度。
        case.check(label + " · 最大压力漂移", abs(pressure - initial).max(), 0, 240 if target else 1e-5, "Pa")
        case.check(label + " · 质量残差", math.fsum(change), 0, 1e-5, "kg")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("darcy", solve))
