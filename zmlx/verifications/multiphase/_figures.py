"""两相流算例的对照曲线，沿用验证包统一的配色和布局。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 示踪剂横坐标按全柱长度归一化，参考前缘使用实测 PVI。
Modified by WorkBuddy, 2026-12-26: 增加两相变黏度 Stokes 方腔的饱和度图与剖面对比。
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK, _pair

TEAL = "#268879"


def _injection(a, b, case):
    """用实测质量和体积还原注入密度，单独展示质量收支。

    Created by Codex, 2026-12-21
    """
    rows = [case.samples[name] for name in ("油", "水")]
    for ax, key, values, title, unit in (
        (a, "density_kg_m3", [d["mass_kg"] / d["volume_m3"] for d in rows],
         "Density from injected mass / volume", "Density (kg/m³)"),
        (b, "expected_kg", [d["mass_kg"] for d in rows], "Mass added in 100 s", "Mass (kg)"),
    ):
        x = np.arange(2)
        ax.bar(x, [d[key] for d in rows], 0.5, color="#b8d8e6", label="Expected")
        ax.plot(x, values, "D", ms=7, color=AMBER, label="Numerical")
        for i, v in enumerate(values):
            ax.annotate(f"{v:g}", (i, v), xytext=(0, 10), textcoords="offset points", ha="center")
        ax.set_xticks(x)
        ax.set_xticklabels(["Oil", "Water"])
        ax.set(title=title, ylabel=unit, ylim=(0, 1.18 * max(values)))
        ax.legend(loc="upper left")


def _components(a, b, case):
    """把实际发生的净迁移与各组分的全域收支误差分开。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    for i, (label, color) in enumerate(zip(["Water", "Oil A", "Oil B"], [BLUE, AMBER, TEAL])):
        for ax, key in [(a, "received_kg"), (b, "residual_kg")]:
            ax.plot(d["time_s"], np.array(d[key])[:, i] * (1e3 if ax is a else 1e12),
                    "o-", color=color, ms=4, lw=1.7, label=label)
    a.set(title="Net gain in the downstream cell", ylabel="Mass (g)", xlabel="Time (s)")
    b.set(title="Closed system balance", ylabel="Mass residual (10⁻¹² kg)", xlabel="Time (s)")
    a.legend(loc="center right")


def _fractional_flow(a, b, case):
    """比较两相绝对输运量及其比值。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    ref, actual = np.array(d["exact"]).T, np.array(d["actual"]).T
    for i, label in enumerate(["Water", "Oil"]):
        _pair(a, d["sw"], 1e6 * ref[i], 1e6 * actual[i], [BLUE, AMBER][i], label)
    a.set(title="One step of two-phase flow", ylabel="Transported volume (cm³)", xlabel="Water saturation")
    _pair(b, d["sw"], ref[2], actual[2])
    b.set(title="Water fractional flow", ylabel="Water cut", xlabel="Water saturation")
    a.legend()
    b.legend()


def _buckley_leverett(a, b, case):
    """比较剖面与理论间断，并标出加密后的突破偏差。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    rows = d["profiles"]
    s = np.linspace(1., case.inputs["shock_sw"], 200)
    tau = case.inputs["snapshot_pvi"]
    x = tau * 2 * s * (1 - s) / (s**2 + (1 - s)**2)**2
    a.plot(np.r_[x, d["front"], 1.], np.r_[s, 0., 0.], "--", color=INK, lw=2, label="Theory", zorder=4)
    for row, color in zip(rows, [AMBER, TEAL, BLUE]):
        a.plot(row["x"], row["water"], color=color, lw=1.7, label=f'{row["n"]} cells')
    a.set(title=f"Displacement at {tau:g} PVI", xlabel="Distance / length", ylabel="Water saturation")
    a.legend(loc="upper right")
    cells = [row["n"] for row in rows]
    b.axhline(d["breakthrough"], ls="--", color=INK, label=f'Theory  {d["breakthrough"]:.4f}')
    b.plot(cells, [row["breakthrough"] for row in rows], "o-", lw=2, color=BLUE, label="Numerical")
    b.set_xticks(cells)
    b.set(title="Breakthrough at the outlet", xlabel="Number of cells", ylabel="Injected pore volumes",
          ylim=(0.79, 0.835))
    b.legend(loc="lower right")


def _segregation(a, b, case):
    """显示常规重力及反向重力下的分层，零重力结果作为对照。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    t = np.array(d["time_s"]) / 1000
    for ax, key in [(a, "down"), (b, "up")]:
        for i, label in enumerate(["Bottom", "Top"]):
            ax.plot(t, np.array(d[key])[:, i], color=[BLUE, AMBER][i], lw=2, label=label)
        ax.plot(t, np.array(d["zero"])[:, 0], "--", color=INK, label="No gravity")
        ax.set(xlabel="Time (10³ s)", ylabel="Water saturation", ylim=(-0.05, 1.05))
        ax.legend(loc="center right", bbox_to_anchor=(1., 0.71))
    a.set_title("Downward gravity")
    b.set_title("Reversed gravity")


def _capillary(a, b, case):
    """在两个单元中显示从不同初态趋近同一平衡的过程。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    t = np.array(d["time_s"]) / 1000
    for i, ax in enumerate([a, b]):
        for history, color, label in zip(d["saturation"], [BLUE, AMBER, INK],
                                         ["Low", "High", "Equilibrium"]):
            ax.plot(t, np.array(history)[:, i], "--" if color == INK else "-", color=color, lw=2, label=label)
        ax.set(xlabel="Time (10³ s)", ylabel="Oil saturation", ylim=(0., 1.))
    a.set_title("Left cell  ·  100 kPa per unit saturation")
    b.set_title("Right cell  ·  200 kPa per unit saturation")
    a.legend(title="Initial oil saturation on the left", loc="lower right")


def _stokes_2ph(a, b, case):
    """显示变黏度闭环的末态饱和度与一行剖面对比（初始、变黏度、等黏度）。

    Created by WorkBuddy, 2026-12-26
    """
    d = case.samples
    n = d['n']
    image = a.imshow(np.array(d['saturation_final']), origin='lower', extent=(0, 1, 0, 1),
                     cmap='magma', vmin=0, vmax=1)
    a.grid(False)
    a.set(title='Phase 1 volume fraction, final', xlabel='x / length', ylabel='y / length')
    a.figure.colorbar(image, ax=a, shrink=.85)
    x = (np.arange(n) + 0.5) / n
    b.plot(x, d['saturation_initial_row'], '--', color=INK, lw=1.6, label='Initial')
    b.plot(x, d['saturation_final_row'], '-', color=BLUE, lw=2, label='Final, μ updated')
    b.plot(x, d['saturation_final_iso_row'], '-', color=AMBER, lw=2, label='Final, μ constant')
    b.set(title=f'Profile at row {d["row"]}', xlabel='x / length', ylabel='Phase 1 volume fraction',
          ylim=(-0.05, 1.05))
    b.legend(loc='upper right')


def _tracer_breakthrough(a, b, case):
    """显示 1 PVI 时的示踪剂剖面与前缘位置随注入孔隙体积的变化。

    Modified by Codex, 2026-12-21: 正确区分末单元中心和柱端，按累计注入量标注参考解。
    """
    d = case.samples
    x = np.array(d["x_m"]) / case.inputs["length_m"]
    a.plot(x, d["fraction"], color=BLUE, lw=2, label="Tracer fraction")
    a.axvline(1.0, color=INK, ls=":", lw=1.2, label="Outlet")
    a.set(title="Tracer profile at 1 PVI", xlabel="Distance / length", ylabel="Tracer volume fraction")
    a.legend(loc="center left")
    rows = d["rows"]
    pvi = [r["pvi"] for r in rows]
    b.plot(pvi, [r["front_m"] for r in rows], "o", color=BLUE, ms=6, label="Measured front")
    b.plot(pvi, [r["expected_m"] for r in rows], "--", color=AMBER, lw=1.6, label="PVI × L")
    b.set(title="Front versus injected pore volume", xlabel="Injected pore volume", ylabel="Front (m)")
    b.legend(loc="upper left")


RENDERERS = {
    "injection": _injection,
    "tracer_breakthrough": _tracer_breakthrough,
    "components": _components,
    "fractional_flow": _fractional_flow,
    "buckley_leverett": _buckley_leverett,
    "segregation": _segregation,
    "capillary": _capillary,
    "stokes_2ph": _stokes_2ph,
}
