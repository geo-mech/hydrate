"""对比 DynSys 离散解、连续解和有限质量约束。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK, _pair


def _free(a, b, case):
    """展示两自由度在载荷切换前后的连续轨迹。

    Created by Codex, 2026-12-21
    """
    t, x, y, u, v, ref_y, ref_v = np.array(case.samples["history"]).T
    x0, _ = case.inputs["initial_m"]
    v0, _ = case.inputs["initial_m_s"]
    for ax, ref, actual, loaded_ref, loaded, ylabel in (
            (a, x0 + v0 * t, x, ref_y, y, "Position (m)"),
            (b, t * 0 + v0, u, ref_v, v, "Velocity (m/s)")):
        for time in (1., 2.):
            ax.axvline(time, color="#b5c9d2", ls="--", lw=1)
        _pair(ax, t, ref, actual, BLUE, "Free", 6)
        _pair(ax, t, loaded_ref, loaded, AMBER, "Loaded", 6)
        ax.set(xlabel="Time (s)", ylabel=ylabel, xlim=(0., 3.))
    a.set_title("Independent trajectories")
    a.legend(loc="upper left")
    b.set_title("Load sequence: +6, 0, −6 N")
    b.legend(loc="lower center")


def _oscillator(a, b, case):
    """同图展示位移幅值衰减和最大误差随步长的变化。

    Created by Codex, 2026-12-21
    """
    runs = case.samples["runs"]
    t, _, _, ref, *_ = np.array(runs[0]["history"]).T
    a.plot(t / t[-1], ref, lw=2, color=INK, label="Exact")
    for r, color in zip((runs[0], runs[-1]), (AMBER, BLUE)):
        a.plot(t / t[-1], np.array(r["history"])[:, 1], "o", ms=4, mfc="white", color=color,
               label=f'{r["steps"]} steps')
    a.set(title="One undamped cycle", xlabel="Time / period", ylabel="Displacement (m)", ylim=(-1.15, 1.55))
    a.legend(loc="upper center", ncol=3, fontsize=8, columnspacing=0.8, handlelength=1.3)
    n = np.array([r["steps"] for r in runs])
    b.loglog(n, [r["max_x_m"] for r in runs], "o-", color=BLUE, label="Peak position error (m)")
    b.loglog(n, [r["loss_fraction"] for r in runs], "s-", color=AMBER, label="Energy loss fraction")
    b.loglog(n, 5 / n, "--", lw=1.3, color=INK, label="First order")
    b.set(title="Time-step refinement", xlabel="Steps per period", ylabel="Error or loss", xticks=n,
          xticklabels=[str(i) for i in n], ylim=(0.005, 2))
    b.minorticks_off()
    b.legend(loc="upper right", fontsize=8, frameon=True, facecolor="white", framealpha=1, edgecolor="none")


def _chain(a, b, case):
    """显示三个自由度及其质心的运动。

    Created by Codex, 2026-12-21
    """
    data = np.array(case.samples["history"]).T
    t = data[0]
    for i, color in enumerate((BLUE, "#268879", AMBER)):
        _pair(a, t, data[i + 4], data[i + 1], color, f"DOF {i}", 5)
    a.set(title="Three coupled masses", xlabel="Time (s)", ylabel="Position (m)", ylim=(-0.35, 0.65))
    a.legend(loc="upper left", ncol=3, columnspacing=0.9, handlelength=1.5)
    _pair(b, t, data[8], data[7], stride=4)
    b.set(title="Center of mass", xlabel="Time (s)", ylabel="Position (m)")
    b.legend(loc="upper left")


def _support(a, b, case):
    """展示步长加大时支座漂移和准静力误差之间的关系。

    Created by Codex, 2026-12-21
    """
    for mass, color in zip(case.inputs["support_mass_kg"], (AMBER, BLUE)):
        rows = [row for row in case.samples["runs"] if row["mass_kg"] == mass]
        dt = [row["dt_s"] for row in rows]
        x = np.array([row["x_m"] for row in rows])
        label = f"{mass:.0e} kg"
        a.loglog(dt, abs(x[:, 0]), "o-", color=color, label=label)
        b.loglog(dt, abs(x[:, 2] - case.samples["static_m"][2]), "o-", color=color, label=label)
    for ax in (a, b):
        ax.set(xlabel="Single time step (s)", ylabel="Absolute distance (m)")
        ax.legend(loc="best")
    a.set_title("Motion of the support")
    b.set_title("Tip error vs. fixed support")


RENDERERS = {"dyn_free": _free, "dyn_oscillator": _oscillator, "dyn_chain": _chain, "dyn_support": _support}
