"""单相渗流验证算例的绘图。

Created by WorkBuddy, 2026-12-21
Modified by Codex, 2026-12-26: 增加 Stokes 速度和压力收敛图。
Modified by WorkBuddy, 2026-12-26: 增加 Stokes 方腔输运的示踪剂初末态图。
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


def _stokes(a, b, case):
    """对比速度与压力均方根误差，虚线给出二阶斜率。

    Created by Codex, 2026-12-26
    Modified by WorkBuddy, 2026-12-26: 增加三维 Mesh3 曲线。
    Modified by WorkBuddy, 2026-12-26: 增加三维变黏度（μ=1+x）曲线。
    """
    curves = [('mac', 'MAC', BLUE, 'o'), ('variable', 'MAC, variable viscosity', AMBER, 's'),
              ('mesh2', 'Mesh3, 2D', '#21806b', '^'), ('box3', 'Box, 3D', '#765091', 'D'),
              ('mesh3', 'Mesh3, 3D', '#b04a3a', 'v'), ('var3', 'Mesh3, 3D, variable', '#5c7d1e', 'P')]
    a.figure.subplots_adjust(top=.81, bottom=.28, wspace=.32)
    for ax, field, title in ((a, 'velocity', 'Velocity RMS error (m/s)'), (b, 'pressure', 'Pressure RMS error (Pa)')):
        for kind, label, color, marker in curves:
            row = case.samples[kind]
            ax.loglog(row['n'], row[field], color=color, marker=marker, ms=5, mfc='white', label=label)
        n = np.array(case.samples['mac']['n'])
        ax.loglog(n, case.samples['mac'][field][0] * .4 * (n[0] / n) ** 2, '--', color=INK, label='Order 2')
        ax.set_xticks(n, labels=[str(i) for i in n])
        ax.tick_params(which='minor', bottom=False, labelbottom=False)
        ax.set(title=title, xlabel='Cells per axis')
    a.figure.legend(*a.get_legend_handles_labels(), loc='lower center', ncol=4, frameon=False, fontsize=9)


def _stokes_transport(a, b, case):
    """并列显示方腔示踪剂浓度的初态与末态。

    Created by WorkBuddy, 2026-12-26
    """
    d = case.samples
    extent = (0, d['length_m'], 0, d['length_m'])
    fields = [np.array(d['c_initial']), np.array(d['c_final'])]
    vmax = max(float(grid.max()) for grid in fields)
    image = None
    for ax, grid, title in zip((a, b), fields, ('Tracer A, initial', f"Tracer A, {d['steps']} steps")):
        image = ax.imshow(grid, origin='lower', extent=extent, cmap='magma', vmin=0, vmax=vmax)
        ax.grid(False)
        ax.set(title=title, xlabel='x (m)', ylabel='y (m)')
    a.figure.colorbar(image, ax=[a, b], location='right', shrink=.82, label='Tracer A volume fraction')


RENDERERS = {"layered_series": _layered_series, "stokes": _stokes, "stokes_transport": _stokes_transport}
