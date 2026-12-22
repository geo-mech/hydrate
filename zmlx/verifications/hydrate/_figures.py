"""甲烷水合物单元及降压柱验证的相平衡、质量和能量对照图。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 增加井端产气、分解带和离散敏感性对照。
Modified by DeepSeek, 2026-12-22: 增加变密度甲烷水合物相变的平衡弛豫与误差图。
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK, _pair


def _equilibrium(a, b, case):
    """在全表和反应方向两个尺度上比较原始曲线与插值对象。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    _pair(a, np.array(d["pressure_Pa"]) / 1e6, d["reference_K"], d["lookup_K"], stride=4)
    a.set(xscale="log", xlabel="Pressure (MPa)", ylabel="Temperature (K)", title="Phase equilibrium")
    a.legend(["Original table", "Interpolator"])
    _, dt, rate, _, _ = np.array(d["reactions"]).T
    b.axhline(0, color=INK, lw=0.8)
    b.scatter(dt, rate, c=[BLUE if v < 0 else AMBER if v > 0 else INK for v in dt], s=45)
    for x, y, label in zip(dt[:3], rate[:3], ["Formation", "Equilibrium", "Dissociation"]):
        b.annotate(label, (x, y), xytext=(0, 10), textcoords="offset points", ha="center")
    b.set(title="Rate at three pressures", xlabel="Temperature above equilibrium (K)",
          ylabel="Reaction rate (1/s)", xlim=(-0.24, 0.24), ylim=(-0.22, 0.24))


def _co2_equilibrium(a, b, case):
    """对比原表与插值对象的相平衡曲线及修复前重采样偏差。"""
    d = case.samples
    x = np.array(d["pressure_Pa"]) / 1e6
    ref = np.array(d["reference_K"])
    _pair(a, x, ref, d["lookup_K"], stride=4)
    a.set(xscale="log", xlabel="Pressure (MPa)", ylabel="Temperature (K)",
          title="CO2 hydrate phase equilibrium")
    a.legend(["Original table", "Interpolator"])
    b.axhline(0, color=INK, lw=0.8)
    b.plot(x, np.array(d["old_K"]) - ref, color=AMBER, lw=2, label="Old 300-point resample")
    b.plot(x[::4], (np.array(d["lookup_K"]) - ref)[::4], "o", ms=3, color=BLUE, label="Current raw nodes")
    b.set(xscale="log", xlabel="Pressure (MPa)", ylabel="Temperature deviation (K)",
          title="Deviation from raw table")
    b.legend(loc="upper right")


def _co2_mass(a, b, case):
    """比较二氧化碳封闭单元三种限量情形与恒温浴供热。"""
    runs = case.samples["runs"]
    x = np.arange(len(runs))
    for i, (label, color) in enumerate(zip(["CO2", "Water", "Hydrate"], [BLUE, "#268879", AMBER])):
        pos = x + (i - 1) * 0.25
        a.bar(pos, [r["expected_kg"][i] for r in runs], 0.23, color=color, label=label)
        a.plot(pos, [r["actual_kg"][i] for r in runs], "o", ms=4, color=INK, mfc="white")
    a.set(title="Mass change by phase", ylabel="Mass change (kg)")
    a.legend(ncol=3, loc="upper center", columnspacing=0.9, handlelength=1.2)
    b.bar(x, [r["expected_heat_J"] / 1000 for r in runs], 0.6, color="#b8d8e6", label="Reference")
    b.plot(x, [r["bath_heat_J"] / 1000 for r in runs], "o", color=INK, mfc="white", label="Numerical")
    b.set(title="Heat supplied by bath", ylabel="Heat (kJ)")
    b.legend(loc="upper center", ncol=2)
    for ax in [a, b]:
        ax.axhline(0, color=INK, lw=0.7)
        ax.set_xticks(x)
        ax.set_xticklabels([f'{r["limiting"]}' for r in runs])
        ax.set_xlabel("Limiting phase index (0 gas, 1 water, 2 hydrate)")


def _mass(a, b, case):
    """比较六种反应终态的质量变化与恒温浴累计供热。

    Created by Codex, 2026-12-21
    """
    runs = case.samples["runs"]
    x = np.arange(len(runs))
    for i, (label, color) in enumerate(zip(["Methane", "Water", "Hydrate"], [BLUE, "#268879", AMBER])):
        pos = x + (i - 1) * 0.25
        a.bar(pos, [r["expected_kg"][i] for r in runs], 0.23, color=color, label=label)
        a.plot(pos, [r["actual_kg"][i] for r in runs], "o", ms=4, color=INK, mfc="white")
    a.set(title="Mass change by phase", ylabel="Mass change (kg)", ylim=(-0.32, 0.42))
    a.legend(ncol=3, loc="upper center", columnspacing=0.9, handlelength=1.2)
    b.bar(x, [r["expected_heat_J"] / 1000 for r in runs], 0.6, color="#b8d8e6", label="Reference")
    b.plot(x, [r["bath_heat_J"] / 1000 for r in runs], "o", color=INK, mfc="white", label="Numerical")
    b.set(title="Heat supplied by bath", ylabel="Heat (kJ)", ylim=(-180, 180))
    b.legend(loc="upper center", ncol=2)
    for ax in [a, b]:
        ax.axhline(0, color=INK, lw=0.7)
        ax.set_xticks(x)
        ax.set_xticklabels([["Gas", "Water", "Hyd."][r["limiting"]] + f'\nn={r["nh"]}' for r in runs])
        ax.set_xlabel("Limiting phase and hydration number")


def _adiabatic(a, b, case):
    """显示各个初始温度的降温过程与终态分解量。

    Created by Codex, 2026-12-21
    """
    runs = case.samples["runs"]
    excess = case.inputs["initial_excess_K"]
    for row, color, dt in zip(runs, [BLUE, "#268879", AMBER, "#874458"], excess):
        history = np.array(row["history"])
        a.plot(history[:, 0], history[:, 3], color=color, lw=2, label=f"+{dt:g} K")
        a.plot(history[-1, 0], row["reference"][2], "o", color=color, mfc="white")
    a.set(title="Adiabatic cooling", xlabel="Time (s)", ylabel="Temperature (K)", ylim=(278.8, 282.))
    a.legend(loc="upper right", ncol=2)
    _pair(b, excess, [r["reference"][0] for r in runs], [r["history"][-1][1] for r in runs])
    b.set(title="Final dissociation", xlabel="Initial excess temperature (K)", ylabel="Hydrate consumed (kg)")
    b.legend()


def _cycle(a, b, case):
    """比较各半周期的水合物变化和撤热后的能量漂移。

    Created by Codex, 2026-12-21
    """
    rows = np.array(case.samples["history"])
    consumed = case.samples["initial_kg"][2] - rows[:, 4]
    a.plot(np.r_[0., rows[:, 0]], np.r_[0., consumed], lw=1.5, color=INK)
    for i, color, label in [(0, AMBER, "Heating"), (1, BLUE, "Cooling")]:
        a.plot(rows[i::2, 0], consumed[i::2], "o", color=color, ms=5, label=label)
    a.set(title="Alternating heat pulses", xlabel="Cycle", ylabel="Net hydrate consumed (kg)", ylim=(-0.08, 0.9))
    a.legend(loc="upper center", ncol=2)
    b.axhline(0, color=INK, lw=0.8)
    b.plot(rows[1::2, 0], rows[1::2, 7] * 1e6, "o-", color=BLUE, lw=2)
    b.set(title="Energy balance after cooling", xlabel="Completed cycles", ylabel="Energy residual (µJ)")


def _variable_density(a, b, case):
    """显示热脉冲后分解量向平衡态的弛豫与相对独立参考解的误差。

    Created by DeepSeek, 2026-12-22
    """
    colors = {0.: INK, 5e5: BLUE, 1e6: AMBER}
    for run in case.samples["runs"]:
        history = np.array(run["history"])
        heat, dt = run["heat_J"], run["dt_s"]
        label = f"{heat / 1e6:g} MJ, dt={dt:g} s"
        color = colors[heat]
        ls = "--" if dt < 1. else "-"
        a.plot(history[:, 0], history[:, 1], color=color, ls=ls, lw=1.6, label=label)
        if dt == 1.:
            a.axhline(run["reference"][0], color=color, ls=":", lw=1.0)
        error = abs(history[:, 1] - run["reference"][0])
        b.semilogy(history[:, 0], np.maximum(error, 1e-16), color=color, ls=ls, lw=1.4,
                   label=label)
    end = case.inputs["duration_s"]
    b.axvspan(end - case.samples["tail_s"], end, color="#dce6eb", alpha=0.5, zorder=0)
    a.set(title="Relaxation to equilibrium", xlabel="Time (s)", ylabel="Hydrate decomposed (kg)")
    b.set(title="Error to theoretical equilibrium", xlabel="Time (s)",
          ylabel="|decomposed − reference| (kg)")
    a.legend(loc="lower right", ncol=2)
    b.legend(loc="upper right")


def _drawdown(a, b, case):
    """比较降压柱压力与井端采气量，标出无相变时的解析解。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    x = d["coupled"]["x_m"]
    a.plot(x[::3], np.array(d["exact_pressure_Pa"])[::3] / 1e6, "o", ms=5, mfc="white",
           color=INK, label="Diffusion solution", zorder=4)
    for name, color, label in [("frozen", INK, "No reaction"), ("isolated", BLUE, "No rock heat"),
                               ("coupled", AMBER, "Coupled")]:
        row = d[name]
        a.plot(x, np.array(row["pressure_Pa"]) / 1e6, color=color, lw=2)
        time, gas = np.array(row["history"]).T[:2]
        b.plot(np.r_[0., time] / 60, np.r_[0., gas], color=color, lw=2, label=label)
    a.set(title="Pressure after 40 minutes", xlabel="Distance from well (m)", ylabel="Pressure (MPa)")
    b.set(title="Methane collected at the well", xlabel="Time (min)", ylabel="Cumulative methane (kg)")
    a.legend(loc="lower right")
    b.legend(loc="upper left")


def _convergence(a, b, case):
    """展示分解阈值及独立改变空间、时间分辨率时的采气量。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    for r, color in zip(d["spatial"], [INK, BLUE, "#268879", AMBER]):
        a.plot(r["x_m"], 100 * np.array(r["decomposed_fraction"]), lw=1.8, color=color,
               label=f'{r["cells"]} cells')
    a.axhline(100 * case.inputs["front_fraction"], color=INK, ls="--", lw=1.2, label="1% front")
    a.set(title="Hydrate loss at a 5 s time step", xlabel="Distance from well (m)",
          ylabel="Fraction decomposed (%)", xlim=(0., 4.), ylim=(-0.5, None))
    a.legend()
    x = np.arange(4)
    for rows, color, label in [(d["spatial"], AMBER, "Grid at 5 s"), (d["temporal"], BLUE, "Time at 80 cells")]:
        b.plot(x, [r["gas_kg"] for r in rows], "o-", color=color, lw=2, label=label)
    b.set_xticks(x)
    b.set_xticklabels([f'{s["cells"]} cells\n{t["dt_s"]:g} s' for s, t in zip(d["spatial"], d["temporal"])])
    b.set(title="Independent refinements", xlabel="Grid (top) or time step (bottom)", ylabel="Methane (kg)")
    b.legend(loc="lower right")


RENDERERS = {
    "hydrate_drawdown": _drawdown,
    "hydrate_convergence": _convergence,
    "hydrate_equilibrium": _equilibrium,
    "co2_equilibrium": _co2_equilibrium,
    "co2_mass": _co2_mass,
    "hydrate_mass": _mass,
    "hydrate_adiabatic": _adiabatic,
    "hydrate_cycle": _cycle,
    "hydrate_variable_density": _variable_density,
}
