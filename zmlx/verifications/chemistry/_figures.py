"""化学反应验证算例的绘图。

Created by WorkBuddy, 2026-12-21
Modified by WorkBuddy, 2026-12-21: 增加绝热反应温降绘图。
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK


def _reaction_kinetics(a, b, case):
    """比较恒速反应的剩余反应物与产物随时间的解析直线。"""
    d = case.samples
    records = d["records"]

    def row(step):
        return records[step] if step in records else records[str(step)]

    steps = sorted(int(k) for k in records)
    left = np.array([row(s)["left"] for s in steps])
    right = np.array([row(s)["right"] for s in steps])
    expected = np.array([row(s)["expected"] for s in steps])
    line_x = np.linspace(0, steps[-1], 100)
    line_y = d["initial_kg"] - d["rate_per_s"] * d["initial_kg"] * line_x
    a.plot(line_x, line_y, "--", color=AMBER, lw=1.8, label="Linear theory")
    a.plot(steps, left, "o", color=BLUE, ms=6, label="Remaining A")
    a.set(title="Constant-rate batch reaction", xlabel="Time (s)", ylabel="Mass (kg)")
    a.legend(loc="upper right")
    b.plot(steps, right, "o-", color=BLUE, lw=1.8, label="Product B")
    b.plot(steps, d["initial_kg"] - expected, "--", color=AMBER, lw=1.6, label="Stoichiometric B")
    b.set(title="Product and mass balance", xlabel="Time (s)", ylabel="Mass (kg)")
    b.legend(loc="lower right")


def _reaction_heat(a, b, case):
    """比较绝热吸热反应的温降直线与显热-反应热收支。"""
    d = case.samples
    records = d["records"]

    def row(step):
        return records[step] if step in records else records[str(step)]

    steps = sorted(int(k) for k in records)
    time = np.array(steps, dtype=float)
    temp = np.array([row(s)["temperature_K"] for s in steps])
    expected = np.array([row(s)["expected_K"] for s in steps])
    left = np.array([row(s)["left"] for s in steps])
    total, t0, cp, heat = d["initial_kg"], d["initial_K"], d["specific_heat_J_kgK"], d["heat_J_kg"]
    line_x = np.linspace(0, steps[-1], 100)
    line_t = t0 - heat * (total * case.inputs["rate_per_s"] * line_x) / (total * cp)
    a.plot(line_x, line_t, "--", color=AMBER, lw=1.8, label="Linear theory")
    a.plot(time, temp, "o", color=BLUE, ms=6, label="Fluid")
    a.plot(time, expected, "x", color=AMBER, ms=6, mew=1.5, label="Energy balance")
    a.set(title="Adiabatic endothermic reaction", xlabel="Time (s)", ylabel="Temperature (K)")
    a.legend(loc="upper right")
    measured = total * cp * (temp - t0)
    b.plot(time, measured, "o", color=BLUE, ms=6, label="Measured sensible heat")
    b.plot(time, -heat * (total - left), "--", color=AMBER, lw=1.8, label="Reaction heat")
    b.set(title="Energy balance", xlabel="Time (s)", ylabel="Heat (J)")
    b.legend(loc="lower left")


def _dissolution(a, b, case):
    """显示三种初态的浓度与溶解量随时间趋近平衡。"""
    d = case.samples
    labels = {"unsaturated": "Unsaturated", "supersaturated": "Supersaturated", "limited": "Limited"}
    for run, color in zip(d["runs"], [BLUE, AMBER, INK]):
        hist = run["history"]
        time = np.array([h["time_s"] for h in hist])
        conc = np.array([h["concentration"] for h in hist])
        dissolved = np.array([h["dissolved_kg"] for h in hist])
        label = labels.get(run["name"], run["name"])
        a.plot(time, conc, color=color, lw=1.8, label=label)
        b.plot(time, dissolved, color=color, lw=1.8, label=label)
    a.axhline(d["solubility"], color=INK, ls="--", lw=1.2, label="Solubility")
    a.set(title="Concentration", xlabel="Time (s)", ylabel="Mass fraction")
    a.legend(loc="center right")
    b.set(title="Dissolved mass", xlabel="Time (s)", ylabel="Dissolved mass (kg)")
    b.legend(loc="lower right")


def _ice_water_phase(a, b, case):
    """显示冷/热初态趋近冰点的温度与液相质量演化。"""
    d = case.samples
    for run, color, label in zip(d["runs"], [BLUE, AMBER], ["Heating (268 K)", "Cooling (278 K)"]):
        hist = run["history"]
        time = np.array([h["time_s"] for h in hist])
        temp = np.array([h["temperature_K"] for h in hist])
        water = np.array([h["water_kg"] for h in hist])
        a.plot(time, temp, color=color, lw=1.8, label=label)
        b.plot(time, water, color=color, lw=1.8, label=label)
        b.axhline(run["expected_kg"][0], color=color, ls=":", lw=1.1)
    a.axhline(d["melting_K"], color=INK, ls="--", lw=1.2, label="Melting point")
    a.set(title="Adiabatic ice-water mixture", xlabel="Time (s)", ylabel="Temperature (K)")
    a.legend(loc="upper right")
    b.set(title="Liquid mass", xlabel="Time (s)", ylabel="Water mass (kg)")
    b.legend(loc="center right")


RENDERERS = {"reaction_kinetics": _reaction_kinetics, "reaction_heat": _reaction_heat,
             "dissolution_equilibrium": _dissolution, "ice_water_phase": _ice_water_phase}
