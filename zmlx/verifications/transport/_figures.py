"""溶质扩散验证算例的绘图。

Created by WorkBuddy, 2026-12-21
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK


def _solute_diffusion(a, b, case):
    """比较最终浓度剖面与误差函数解，并显示沿程偏差。"""
    d = case.samples
    x = np.array(d["x_m"])
    profile = d["profiles"][-1]
    exact = np.array(profile["exact"])
    actual = np.array(profile["concentration"])
    a.plot(x, exact, color=AMBER, lw=2, label="erfc theory")
    a.plot(x[::8], actual[::8], "o", color=BLUE, ms=4, mfc="white", label="Numerical")
    a.set(title="Concentration profile", xlabel="Distance (m)", ylabel="CO2 mass fraction")
    a.legend(loc="center right")
    b.plot(x, (actual - exact) * 1e4, color=BLUE, lw=1.8, label="Numerical minus theory")
    b.axhline(0, color=INK, lw=1)
    b.set(title="Profile deviation", xlabel="Distance (m)", ylabel="Deviation (x1e-4)")
    b.legend(loc="upper right")


def _advection_dispersion(a, b, case):
    """比较终态对流-弥散剖面与两份解析解偏差。"""
    d = case.samples
    x = np.array(d["x_m"])
    profile = d["profiles"][-1]
    exact = np.array(profile["exact"])
    actual = np.array(profile["concentration"])
    a.plot(x, exact, color=AMBER, lw=2, label="Ogata-Banks")
    a.plot(x[::8], actual[::8], "o", color=BLUE, ms=4, mfc="white", label="Numerical")
    a.set(title="Advection-dispersion profile", xlabel="Distance (m)", ylabel="CO2 mass fraction")
    a.legend(loc="upper right")
    for item, color, label in zip(d["profiles"], [AMBER, BLUE], ["t = 50 ks", "t = 100 ks"]):
        err = (np.array(item["concentration"]) - np.array(item["exact"])) * 1e4
        b.plot(x, err, color=color, lw=1.6, label=label)
    b.axhline(0, color=INK, lw=1)
    b.set(title="Profile deviation", xlabel="Distance (m)", ylabel="Deviation (x1e-4)")
    b.legend(loc="upper right")


RENDERERS = {"solute_diffusion": _solute_diffusion, "advection_dispersion": _advection_dispersion}
