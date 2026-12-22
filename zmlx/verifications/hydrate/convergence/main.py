"""降压开采的网格与时间步敏感性。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-22: 将时间外推产量与独立有限体积解比较。
"""

from zmlx.verifications.hydrate._column import WELL_P, check_balance, simulate
from zmlx.verifications.hydrate.convergence._reference import reference


def solve(case):
    """在相同物理时刻，分别改变网格和时间步，比较相邻两级的差值。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-22: 用固定空间网格的独立参考解检查三项累计量的共同偏差。
    """
    cells, steps = [20, 40, 80, 160], [20., 10., 5., 2.5]
    case.inputs.update(cells=cells, dt_s=steps, well_Pa=WELL_P, fixed_dt_s=5., fixed_cells=80)
    spatial = [simulate(case, n, 5.) for n in cells]
    temporal = [spatial[cells.index(80)] if dt == 5. else simulate(case, 80, dt) for dt in steps]
    check_balance(case, spatial + temporal)
    for group, runs in [("网格", spatial), ("时间步", temporal)]:
        for key, name, tolerance in [("gas_kg", "采气量", 0.015), ("decomposed_kg", "分解量", 0.008),
                                     ("front_m", "分解前缘", 0.007), ("water_kg", "采水量", 0.006)]:
            values = [row[key] for row in runs]
            a, b, c = values[-3:]
            if min(values) <= 0:
                raise ValueError(f"{group}加密时{name}应为正")
            if abs(c - b) >= abs(b - a):
                raise ValueError(f"{group}加密时{name}的最后两级差值未减小")
            case.check(f"{group}加密 · {name}末两级相对差", abs(c - b) / c, 0, tolerance)
    case.samples.update(spatial=spatial, temporal=temporal)

    # 独立求解固定物理问题，只共用网格规格，不从模拟结果反求参数。
    ref_n, ref_dt, duration = 80, 0.25, 2400.
    case.inputs.update(reference_cells=ref_n, reference_dt_s=ref_dt, reference_duration_s=duration)
    expected = reference(n=ref_n, dt=ref_dt, duration=duration)
    coarse, fine = temporal[-2:]
    for key, name, target in zip(("gas_kg", "water_kg", "decomposed_kg"),
                                 ("采气量", "采水量", "净分解量"), expected):
        extrapolated = 2 * fine[key] - coarse[key]
        case.check(f"独立对照 · {name}时间外推值", extrapolated, target, 0.0025 * target, "kg")


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("hydrate_convergence", solve))
