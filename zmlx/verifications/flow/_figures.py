"""单相渗流验证算例的绘图。

Created by WorkBuddy, 2026-12-21
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK


def _layered_series(a, b, case):
    """显示两层串联介质的稳态压力与温度剖面。"""
    d = case.samples
    x = np.array(d["x_m"]) / np.array(d["x_m"]).max()
    for ax, exact, actual, title, ylabel in (
            (a, d["exact_Pa"], d["pressure_Pa"], "Steady pressure", "Pressure (MPa)"),
            (b, d["exact_K"], d["temperature_K"], "Steady temperature", "Temperature (K)")):
        exact = np.array(exact)
        actual = np.array(actual)
        scale = 1e-6 if ylabel.startswith("Pressure") else 1.0
        ax.plot(x, exact * scale, color=AMBER, lw=2, label="Series theory")
        ax.plot(x[::4], actual[::4] * scale, "o", color=BLUE, ms=4, mfc="white", label="Numerical")
        ax.axvline(0.5, color=INK, ls=":", lw=1.2)
        ax.set(title=title, xlabel="Distance / length", ylabel=ylabel)
        ax.legend(loc="upper right")


RENDERERS = {"layered_series": _layered_series}
