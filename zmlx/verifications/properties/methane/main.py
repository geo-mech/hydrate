"""甲烷物性与高压适用范围。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 提供甲烷状态更新与采气算例共用的独立参考表。
"""

import numpy as np

from zmlx.fluids import ch4
from zmlx.verifications.properties._reference import compare, reference_table


def _formula(p, t):
    """按甲烷默认经验式直接计算，压力单位 Pa，温度单位 K。

    Created by Codex, 2026-12-21
    """
    q = p / 1e6
    return np.array([0.016042 / 8.314 * p / t * (1 + q * (0.025 - 0.000645 * q)),
                     10.3e-6 * (1 + 0.053 * q * (280 / t)**3)])


def methane_reference():
    """重建甲烷默认网格，供单元和双室参考方程查询。

    Created by Codex, 2026-12-21
    """
    return reference_table(_formula, 270., 290.)


def solve(case):
    """对照原始参考数据和解析公式，单独暴露高压端的负斜率。

    Created by Codex, 2026-12-21
    """
    fluid = ch4.create()
    compare(case, "ch4", fluid, _formula, [270., 290.], 35.69e3 / 16.04)
    # ρ 对 MPa 的导数正比于 1 + 0.05q − 0.001935q²。
    peak = (0.05 + np.sqrt(0.05**2 + 4 * 0.001935)) / (2 * 0.001935)
    pressures = np.arange(10, 401) * 1e5
    density = np.array([fluid.den(p, 280.) for p in pressures])
    valid = pressures <= peak * 1e6
    if np.any(np.diff(density[valid]) <= 0):
        raise ValueError("正斜率区间内甲烷密度未随压力递增")
    case.samples.update(turning_MPa=peak, peak_node_MPa=pressures[density.argmax()] / 1e6,
                        high_pressure_MPa=(pressures[-11:] / 1e6).tolist(), density_280_K=density[-11:].tolist())
    if np.any(np.diff(density) <= 0):
        case.samples["observations"].append(
            f"适用性警告：经验式在 {peak:.5f} MPa 后密度随压力下降，"
            f"280 K 下 39 → 40 MPa 时从 {density[-11]:.3f} 降至 {density[-1]:.3f} kg/m³。")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("methane", solve))
