"""孔隙储量和导流更新的数值解与参考解。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK, _pair

COLORS = (BLUE, "#268879", AMBER)


def _cycle(a, b, case):
    """左图为初始孔隙曲线，右图为固定质量下的压力响应。

    Created by Codex, 2026-12-21
    """
    for row, color in zip(case.samples["runs"], COLORS):
        k = row["modulus_Pa"]
        p = np.array(case.samples["probes_Pa"])
        v = case.inputs["reference_volume_m3"]
        p0 = case.inputs["initial_Pa"]
        _pair(a, p / 1e6, 1000 * v * (1 + (p - p0) / k), 1000 * np.array(row["volumes_m3"]),
              color, f"{k/1e6:g} MPa")
        ref, _, measured = np.array(row["history"]).T[:3]
        _pair(b, np.arange(1, len(ref) + 1), ref / 1e6, measured / 1e6, color, "_nolegend_")
    a.set(title="Initial pore law", xlabel="Pressure (MPa)", ylabel="Pore volume (L)")
    a.legend(title="Pore modulus")
    b.set(title="Sealed cell at fixed mass", xlabel="Update number", ylabel="Pressure (MPa)",
          xticks=[1, 4, 8, 12, 16])


def _diffusion(a, b, case):
    """比较相同降压时长下的压力剖面和累计采水量。

    Created by Codex, 2026-12-21
    """
    for row, color in zip(case.samples["runs"], COLORS):
        label = f'{row["modulus_Pa"]/1e6:g} MPa'
        _pair(a, case.samples["x_m"], np.array(row["reference_Pa"]) / 1e6,
              np.array(row["pressure_Pa"]) / 1e6, color, label, stride=5)
        t, m, ref = np.array(row["history"]).T[:3]
        _pair(b, t / 60, ref, m, color, label, stride=2)
    a.set(title="Pressure after 40 minutes", xlabel="Distance from outlet (m)", ylabel="Pressure (MPa)")
    a.legend(loc="lower right")
    b.set(title="Cumulative water production", xlabel="Time (min)", ylabel="Mass (kg)")
    b.legend(loc="upper left")


def _gas(a, b, case):
    """对比中等模量的压力弛豫以及三种模量下的采出质量组成。

    Created by Codex, 2026-12-21
    """
    runs = case.samples["runs"]
    mid = runs[1]
    t, high, low, _ = np.array(mid["history"]).T
    a.plot(t, high / 1e6, color=AMBER, lw=2, label="Source")
    a.plot(t, low / 1e6, color=BLUE, lw=2, label="Receiver")
    a.axhline(mid["equilibrium_Pa"] / 1e6, ls="--", color=INK, label="Mass balance")
    a.set(title="Pressure at 100 MPa pore modulus", xlabel="Time (s)", ylabel="Pressure (MPa)", xlim=(0, 400))
    a.legend(loc="upper right")
    x = np.arange(len(runs))
    expansion = [r["expansion_kg"] for r in runs]
    b.bar(x, expansion, 0.54, color="#b8d8e6", label="Gas density change")
    b.bar(x, [r["contraction_kg"] for r in runs], 0.54, bottom=expansion, color=BLUE, label="Pore contraction")
    b.plot(x, [r["history"][-1][-1] for r in runs], "D", ms=6, color=AMBER, label="Collected mass")
    b.set(title="Methane recovered", xlabel="Pore modulus (MPa)", ylabel="Mass (kg)", ylim=(0, 14),
          xticks=x, xticklabels=[f'{r["modulus_Pa"]/1e6:g}' for r in runs])
    b.legend(loc="lower center", frameon=True, facecolor="white", framealpha=0.94, edgecolor="none")


def _conductance(a, b, case):
    """显示自定义分段曲线与逐次松弛，虚线为无曲线对照。

    Created by Codex, 2026-12-21
    """
    runs = case.samples["runs"]
    a.plot(case.inputs["gr_x"], case.inputs["gr_y"], color=INK, lw=2, label="Input curve")
    a.plot([1 - r["solid"] for r in runs], [r["ratios"][-1] for r in runs], "o",
           color=AMBER, label="After 40 updates")
    a.set(title="Prescribed conductance law", xlabel="Mobile volume / initial pore volume",
          ylabel="Conductance ratio")
    a.legend()
    b.plot(case.samples["control"]["ratios"], ls="--", color=INK, label="No curve, 75% solid")
    for row, color in zip([runs[1], runs[2], runs[4]], COLORS):
        _pair(b, np.arange(len(row["ratios"])), row["reference"], row["ratios"],
              color, f'{row["solid"]:.0%} solid', stride=2)
    b.set(title="Relaxation at fixed pressure", ylabel="Conductance ratio", xlabel="Update number")
    b.set_ylim(0., 1.37)
    b.legend(loc="upper center", ncol=2, columnspacing=1., fontsize=8)


RENDERERS = {"pore_cycle": _cycle, "pore_diffusion": _diffusion,
             "gas_depletion": _gas, "conductance": _conductance}
