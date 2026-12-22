"""展示物性相对参考数据的带符号偏差与封闭单元压力松弛过程。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK


def _properties(a, b, case):
    """沿三个等温截面展示密度与黏度误差，完整网格保存在 JSON 中。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    p = np.array(d["pressure_Pa"]) / 1e6
    bias = 100 * np.array(d["nist_bias"])
    fluid = "Methane" if case.name == "methane" else "Liquid water"
    for k, ax in enumerate([a, b]):
        ax.axhline(0., color=INK, lw=0.8)
        for t, color in zip([274., 280., 290.], [BLUE, "#268879", AMBER]):
            ax.plot(p, bias[k, d["temperature_K"].index(t)], lw=2, color=color, label=f"{t:g} K")
        ax.set(title=fluid + [" density", " viscosity"][k], xlabel="Pressure (MPa)",
               ylabel="Deviation from NIST (%)")
        ax.legend(loc="best")


def _closed(a, b, case):
    """对照压力阶跃后的响应与末段残差，误差以独立求根结果为基准。

    Created by Codex, 2026-12-21
    """
    for row, color in zip(case.samples["runs"], [INK, BLUE, "#268879", AMBER]):
        p = row["initial_Pa"]
        values = np.array(row["history"])
        i = np.arange(len(values))
        label = f'{p/1e6:.3g} MPa, {row["target_K"]:g} K'
        a.plot(i, (values[:, 0] - p) / 1e6, lw=2, color=color, label=label)
        b.plot(i, values[:, 3], lw=1.4, color=color)
    a.set(title="Pressure response", xlabel="Update count", ylabel="Pressure change (MPa)", xlim=(0, 25))
    a.legend(loc="center right")
    b.axhline(0., color=INK, lw=0.7)
    b.set(title="Final 20 updates", xlabel="Update count", ylabel="Pressure minus root (Pa)",
          xlim=(61, 80), ylim=(-65, 65))


RENDERERS = {"methane": _properties, "water_hydrate": _properties, "closed_gas": _closed}
