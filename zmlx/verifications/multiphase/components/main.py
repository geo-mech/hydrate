"""两相三组分输运与守恒。

Created by Codex, 2026-12-21
Modified by DeepSeek, 2026-12-22: 增加按题设独立重建的两格瞬态输运参考。
Modified by DeepSeek, 2026-12-22: 独立参考改传上游油相 A 的初始质量分数。
"""

import numpy as np

from zmlx.verifications._checks import verify_step
from zmlx.verifications.multiphase._column import BETA, P_REF, RHO, column, saturation
from zmlx.verifications.multiphase.components._reference import received_masses


def _masses(model):
    """分别读取水和两个油组分的质量，保留单元维度。

    Created by Codex, 2026-12-21
    """
    return np.array([[c.get_fluid(0).mass, c.get_fluid(1, 0).mass, c.get_fluid(1, 1).mass]
                     for c in model.cells])


def solve(case):
    """跟踪封闭柱两端的交换和上游油组分配比。

    Created by Codex, 2026-12-21
    Modified by DeepSeek, 2026-12-22: 保留原五项判据和既有样本，加入不得读取
        求解器状态的瞬态输运参考，分别核对首步和后续各步的三组分累计输运量。
    Modified by DeepSeek, 2026-12-22: 独立参考只传入上游油相 A 初始质量分数。
    """
    sw, pressure, volume = [0.35, 0.25], [1.1e6, 1e6], [1., 1.]
    fraction_a = [0.7, 0.25]
    dt, steps, cond = 1., 10, 1e-12
    case.inputs.update(sw=sw, pressure_Pa=pressure, volume_m3=volume, oil_a_fraction=fraction_a,
                       dt_s=dt, steps=steps, cond_m3=cond)
    m = column(case, sw, pressure, volume, cond)
    for c, a in zip(m.cells, fraction_a):
        oil = c.get_fluid(1)
        v = oil.vol
        oil.component_number = 2
        for i, fraction in enumerate((a, 1 - a)):
            part = oil.get_component(i)
            part.den = RHO[1]
            part.vis = 0.001
            part.vol = v * fraction
    initial = _masses(m)
    changes = []
    for _ in range(steps):
        verify_step(m.iterate(dt=dt), dt)
        saturation(m)
        changes.append(_masses(m) - initial)
    changes = np.array(changes)
    residual = changes.sum(axis=1)
    received = changes[:, 1, :]
    for i, label in enumerate(["水", "油 A", "油 B"]):
        case.check(label + " · 最大质量残差", abs(residual[:, i]).max(), 0, 1e-9, "kg")
    case.check("油相最大质量残差", abs(residual[:, 1:].sum(axis=1)).max(), 0, 1e-9, "kg")
    if not np.all(received > 0):
        raise ValueError("下游未收到全部三种组分")
    fraction = received[:, 1] / received[:, 1:].sum(axis=1)
    case.check("累计来油中 A 的最大比例偏差", abs(fraction - fraction_a[0]).max(), 0, 1e-8)
    reference = received_masses(
        steps=steps, dt_s=dt, sw=sw, pressure_Pa=pressure, volume_m3=volume,
        oil_a_fraction=fraction_a[0], cond_m3=cond, density_kg_m3=RHO,
        viscosity_Pa_s=(0.001, 0.001), beta_per_Pa=BETA, reference_Pa=P_REF, kr_power=2,
    )
    tolerance = 1e-5
    first_error = (received[0] - reference[0]) / reference[0]
    later_error = np.max(np.abs(received[1:] - reference[1:]) / reference[1:], axis=0)
    for i, label in enumerate(["水", "油 A", "油 B"]):
        case.check("首步 " + label + " · 输运量相对偏差", first_error[i], 0, tolerance)
    for i, label in enumerate(["水", "油 A", "油 B"]):
        case.check("后续 " + label + " · 累计输运量最大相对偏差", later_error[i], 0, tolerance)
    case.samples.update(time_s=(dt * np.arange(1, steps + 1)).tolist(), columns=["water", "oil_a", "oil_b"],
                        received_kg=received.tolist(), residual_kg=residual.tolist(),
                        reference_kg=reference.tolist())


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("components", solve))
