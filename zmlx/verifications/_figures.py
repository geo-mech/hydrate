"""从当次复算的采样值绘图，数值与参考曲线重叠时单独显示偏差。

Created by Codex, 2026-12-21
Modified by Codex, 2026-12-21: 接入两相流图形。
Modified by Codex, 2026-12-21: 接入水合物相变图形。
Modified by Codex, 2026-12-21: 接入物性对照和压力松弛图形。
Modified by Codex, 2026-12-21: 接入孔隙储量图形。
Modified by Codex, 2026-12-21: 接入 DynSys 图形。
Modified by Codex, 2026-12-21: 接入有限元图形。
Modified by Codex, 2026-12-21: 可压缩达西图展示初压和进出口质量流量的变化。
"""

import numpy as np

from zmlx.ui import plot

BLUE = "#146488"
AMBER = "#c05222"
INK = "#14364a"


def _pair(ax, x, theory, actual, color=BLUE, label=None, stride=1):
    """连续线为参考解，空心点为数值解。

    Created by Codex, 2026-12-21
    """
    ax.plot(x, theory, color=color, lw=2, label=label or "Reference")
    ax.plot(x[::stride], actual[::stride], "o", color=color, mfc="white", ms=5,
            mew=1.5, label=None if label else "Numerical")


def _darcy(a, b, case):
    """对比有符号输运量及两端偏差。

    Created by Codex, 2026-12-21
    """
    ref, left, right = np.array([[v["expected_m3"], v["left_m3"], v["right_m3"]]
                                 for v in case.samples.values()]).T
    x = np.arange(len(ref))
    for ax in (a, b):
        ax.axhline(0, color="#7a94a3", lw=1)
        ax.set_xticks(x)
        ax.set_xticklabels(["Forward", "Reverse", "Equal", "Double k"])
    a.bar(x, ref, 0.56, color="#b8d8e6", label="Darcy law")
    a.plot(x, left, "D", color=BLUE, ms=6, label="Left outflow")
    a.set(title="Signed volume", ylabel="Volume (m³)", ylim=(-6, 12))
    b.bar(x - 0.17, (left - ref) * 1000, 0.34, color=BLUE, label="Left outflow")
    b.bar(x + 0.17, (right - ref) * 1000, 0.34, color=AMBER, label="Right inflow")
    b.set(title="Finite boundary storage", ylabel="Numerical minus theory (L)", ylim=(-2.4, 0.9))
    a.legend(loc="upper left")
    b.legend(loc="lower left")


def _hydrostatic(a, b, case):
    """绝对压力与去重力引起的局部压力变化。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    z = d["z_m"]
    p = np.array(d["initial_Pa"])
    _pair(a, z, p / 1000, np.array(d["equilibrium_Pa"]) / 1000)
    a.set(title="Hydrostatic equilibrium", ylabel="Pressure (kPa)", xlabel="Elevation (m)")
    _pair(b, z, (d["reference_Pa"] - p) / 1000, (d["actual_Pa"] - p) / 1000)
    b.set(title="First step without gravity", ylabel="Pressure change (kPa)", xlabel="Elevation (m)")
    a.legend()
    b.legend()


def _relaxation(a, b, case):
    """双单元流动和流固换热均可用指数弛豫描述。

    Created by Codex, 2026-12-21
    """
    d = case.samples
    t = np.array(d["time_s"])
    if case.name == "mass_balance":
        actual = np.array(d["pressure_Pa"]).T / 1e6
        exact = np.array(d["exact_Pa"]).T / 1e6
        t = t / 1000
        labels, unit, time = ("Cell 1", "Cell 2"), "Pressure (MPa)", "Time (10³ s)"
        err_unit, scale = "Deviation (kPa)", 1000
    else:
        actual = np.array([d["fluid_K"], d["solid_K"]])
        eq = d["equilibrium_K"]
        exact = np.array([eq + (case.inputs[key] - eq) * np.exp(-d["decay_per_s"] * t)
                          for key in ("fluid_K", "solid_K")])
        labels, unit, time = ("Fluid", "Solid"), "Temperature (K)", "Time (s)"
        err_unit, scale = "Deviation (µK)", 1e6
    for i, color in enumerate([AMBER, BLUE]):
        _pair(a, t, exact[i], actual[i], color, labels[i], max(1, len(t) // 12))
        b.plot(t, (actual[i] - exact[i]) * scale, lw=2, color=color, label=labels[i])
    a.set(title="Theory (lines) and solver (circles)", xlabel=time, ylabel=unit)
    b.set(title="Numerical minus theory", xlabel=time, ylabel=err_unit)
    b.legend(loc="center right", ncol=2)


def _convergence(a, b, case):
    """温度剖面与双对数误差曲线，参考斜率与实测值独立绘制。

    Created by Codex, 2026-12-21
    """
    from matplotlib.ticker import NullFormatter

    d = case.samples
    temporal = case.name == "conduction"
    _pair(a, d["x_m"], d["exact_K"], d["actual_K"], stride=10 if temporal else 1)
    a.set(title="Temperature at the finest resolution", xlabel="Distance (m)", ylabel="Temperature (K)")
    a.legend()
    if temporal:
        x = np.array(case.inputs["dt_s"]) / 1000
        order, xlabel = 1, "Time step (10³ s)"
    else:
        x = case.inputs["length_m"] / np.array(case.inputs["cells"])
        order, xlabel = 2, "Cell width (m)"
    y = np.array(d["max_error_K"])
    guide = y[0] * 0.55 * (x / x[0]) ** order
    b.loglog(x, guide, "--", lw=1.6, color=AMBER, label=f"Order {order} guide")
    b.loglog(x, y, "o-", lw=2, ms=6, color=BLUE, label="Measured")
    for axis, values in [(b.xaxis, x), (b.yaxis, y)]:
        axis.set_ticks(values)
        axis.set_ticklabels([f"{v:.4g}" for v in values])
        axis.set_minor_formatter(NullFormatter())
    b.set(title="Time convergence" if temporal else "Space convergence",
          xlabel=xlabel, ylabel="Maximum error (K)", ylim=(guide[-1] * 0.8, y[0] * 1.5))
    b.legend(loc="upper left")


def _thermal_advection(a, b, case):
    """比较流体/岩石温度剖面与解析热前沿。"""
    d = case.samples
    x = np.array(d["x_m"])
    a.plot(x, d["fluid_K"], color=BLUE, lw=2, label="Fluid")
    a.plot(x, d["rock_K"], "--", color=AMBER, lw=1.8, label="Rock")
    a.axvline(d["expected_front_m"], color=INK, ls=":", lw=1.2, label="Theory front")
    a.set(title="Temperature after 1000 s", xlabel="Distance (m)", ylabel="Temperature (K)")
    a.legend(loc="upper right")
    h = np.array(d["history"])
    t = h[:, 0] / 1000
    a2 = b
    a2.plot(t, h[:, 1], "o", color=BLUE, ms=6, label="Measured")
    a2.plot(t, d["speed_m_s"] * t * 1000, "--", color=AMBER, lw=1.8, label="v t")
    a2.set(title="Thermal front advance", xlabel="Time (10³ s)", ylabel="Front position (m)")
    a2.legend(loc="upper left")


def _conduction_2d(a, b, case):
    """二维导热：中心线温度剖面与空间收敛。"""
    from matplotlib.ticker import NullFormatter

    d = case.samples
    a.plot(d["x_m"], d["exact_K"], color=AMBER, lw=2, label="Theory")
    a.plot(d["x_m"], d["line_K"], "o", color=BLUE, ms=4, mfc="white", label="Numerical")
    a.set(title="Center line at n=32", xlabel="Distance (m)", ylabel="Temperature (K)")
    a.legend()
    h = np.array(d["h_m"])
    y = np.array(d["errors"])
    guide = y[0] * 0.55 * (h / h[0]) ** 2
    b.loglog(h, guide, "--", lw=1.6, color=AMBER, label="Order 2 guide")
    b.loglog(h, y, "o-", lw=2, ms=6, color=BLUE, label="Measured")
    for axis, values in [(b.xaxis, h), (b.yaxis, y)]:
        axis.set_ticks(values)
        axis.set_ticklabels([f"{v:.4g}" for v in values])
        axis.set_minor_formatter(NullFormatter())
    b.set(title="Space convergence", xlabel="Cell width (m)", ylabel="Maximum error (K)",
          ylim=(guide[-1] * 0.8, y[0] * 1.5))
    b.legend(loc="upper left")


def _compressible_darcy(a, b, case):
    """对比初始与稳态压力平方剖面，展示两端流量趋于平衡的过程。

    Modified by Codex, 2026-12-21: 增加初始剖面和分段实测质量流量。
    """
    d = case.samples
    x = np.array(d["x_m"])
    a.plot(x, (np.array(d["initial_Pa"]) / 1e6) ** 2, "--", color=INK, label="Initial")
    a.plot(x, np.array(d["exact_squared_Pa2"]) / 1e12, color=AMBER, lw=2, label="Steady theory")
    a.plot(x[::4], np.array(d["pressure_squared_Pa2"])[::4] / 1e12, "o", color=BLUE, ms=4,
           mfc="white", label="Final")
    a.set(title="Pressure squared", xlabel="Distance (m)", ylabel="p² (MPa²)")
    a.legend()
    t, inlet, outlet = np.array(d["history"]).T
    b.axhline(d["expected_kg_s"], color=INK, ls="--", label="Steady theory")
    b.plot(t, inlet, "o-", color=BLUE, ms=5, label="Inlet")
    b.plot(t, outlet, "s-", color=AMBER, ms=4, label="Outlet")
    b.set(title="Mean mass flow rate", xlabel="Window end (s)", ylabel="Mass flow rate (kg/s)")
    b.legend()


def _theis_radial(a, b, case):
    """Theis 径向压力与绝对偏差随半径的变化。"""
    d = case.samples
    r = np.array(d["radius_m"])
    for key, color, label in [("final", BLUE, "t=500 s"), ("mid", AMBER, "t=250 s")]:
        snap = d[key]
        a.plot(r, np.array(snap["exact_Pa"]) / 1e6, color=color, lw=1.8, label=label + " theory")
        a.plot(r[::6], np.array(snap["pressure_Pa"])[::6] / 1e6, "o", color=color, ms=3, mfc="white")
    a.set(xscale="log", title="Radial pressure rise", xlabel="Radius (m)", ylabel="Pressure (MPa)")
    a.legend(loc="upper right")
    for key, color, label in [("final", BLUE, "t=500 s"), ("mid", AMBER, "t=250 s")]:
        b.plot(r, np.abs(d[key]["error_Pa"]) / 1e3, color=color, lw=1.8, label=label)
    b.set(xscale="log", yscale="log", title="Absolute pressure error", xlabel="Radius (m)",
          ylabel="Error (kPa)")
    b.legend(loc="upper right")


def _on_figure(fig, case):
    """为命令行导图设置统一的双栏布局。

    Created by Codex, 2026-12-21
    Modified by Codex, 2026-12-21: 复用双栏布局绘制两相流算例。
    Modified by Codex, 2026-12-21: 登记水合物绘图函数。
    Modified by Codex, 2026-12-21: 登记物性绘图函数。
    Modified by Codex, 2026-12-21: 登记孔隙储量绘图函数。
    Modified by Codex, 2026-12-21: 登记 DynSys 绘图函数。
    Modified by Codex, 2026-12-21: 登记有限元绘图函数。
    """
    from matplotlib import rc_context

    from zmlx.ui import gui
    from zmlx.verifications.chemistry._figures import RENDERERS as chemistry_renderers
    from zmlx.verifications.dynsys._figures import RENDERERS as dynsys_renderers
    from zmlx.verifications.fem._figures import RENDERERS as fem_renderers
    from zmlx.verifications.flow._figures import RENDERERS as flow_renderers
    from zmlx.verifications.hydrate._figures import RENDERERS as hydrate_renderers
    from zmlx.verifications.multiphase._figures import RENDERERS as multiphase_renderers
    from zmlx.verifications.properties._figures import RENDERERS as property_renderers
    from zmlx.verifications.storage._figures import RENDERERS as storage_renderers
    from zmlx.verifications.transport._figures import RENDERERS as transport_renderers

    if not gui.exists():
        fig.set_size_inches(10.5, 4.2)
    with rc_context({"font.family": "DejaVu Sans", "font.size": 10, "axes.labelsize": 10,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlepad": 14,
                     "legend.fontsize": 9, "legend.frameon": False, "text.color": INK,
                     "axes.labelcolor": INK, "axes.titlecolor": INK}):
        a, b = fig.subplots(1, 2)
        fig.subplots_adjust(left=0.09, right=0.97, top=0.86, bottom=0.17, wspace=0.36)
        for ax in (a, b):
            ax.set_axisbelow(True)
            ax.grid(axis="y", color="#dce6eb", lw=0.8)
            ax.tick_params(colors=INK, length=0, pad=7)
            for edge in ("top", "right", "left"):
                ax.spines[edge].set_visible(False)
            ax.spines["bottom"].set_color("#a2b6bf")
        renderer = {"darcy": _darcy, "hydrostatic": _hydrostatic, "mass_balance": _relaxation,
                    "heat_exchange": _relaxation, "conduction": _convergence, "insulated": _convergence,
                    "thermal_advection": _thermal_advection, "conduction_2d": _conduction_2d,
                    "compressible_darcy": _compressible_darcy, "theis_radial": _theis_radial}
        renderer.update(flow_renderers)
        renderer.update(multiphase_renderers)
        renderer.update(hydrate_renderers)
        renderer.update(chemistry_renderers)
        renderer.update(transport_renderers)
        renderer.update(property_renderers)
        renderer.update(storage_renderers)
        renderer.update(dynsys_renderers)
        renderer.update(fem_renderers)
        renderer[case.name](a, b, case)


def draw(case, path):
    """使用项目统一绘图入口输出 PNG，并确认落盘。

    Created by Codex, 2026-12-21
    """
    plot(_on_figure, case, fname=str(path), dpi=150)
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"图形未生成 {path}")
