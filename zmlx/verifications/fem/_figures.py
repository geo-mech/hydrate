"""显示刚度谱、能量、应力和拉压位移的物理参考值与实测值。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications._figures import AMBER, BLUE, INK

LABELS = ["Stress · T3", "Stress · T6", "Stress · Q4", "Stress · Q8",
          "Strain · T3", "Strain · T6", "Strain · Q4", "Strain · Q8", "Tet4", "Hex8"]


def _rigid(a, b, case):
    """比较斜单元中零模态与弹性模态的谱间隔，以及转动下的内力残差。

    Created by Codex, 2026-12-21
    """
    rows = [r for r in case.samples["runs"] if r["skew"]]
    y = np.arange(len(rows))
    for i, row in enumerate(rows):
        n = row["modes"]
        eig = np.abs(row["spectrum"])
        a.scatter(eig[:n], [i] * n, s=17, color=AMBER, label="Rigid" if not i else None)
        a.scatter(eig[n:], [i] * (len(eig) - n), s=17, color=BLUE, label="Elastic" if not i else None)
    a.axvline(1e-10, color=INK, lw=1, ls="--")
    a.set(xscale="log", title="Skew elements", xlabel="Absolute eigenvalue / spectral radius",
          yticks=y, yticklabels=LABELS, ylim=(len(rows) - 0.3, -0.8))
    a.legend(loc="center", bbox_to_anchor=(0.66, 0.5), fontsize=8, frameon=True, facecolor="white", edgecolor="none")
    for skew, color, label, offset in [(0., BLUE, "Aligned", -0.18), (0.5, AMBER, "Skew", 0.18)]:
        subset = [r for r in case.samples["runs"] if r["skew"] == skew]
        residual = [max(v[0] for v in r["residuals"][len(r["nodes_m"][0]):]) for r in subset]
        b.barh(y + offset, np.array(residual) * 1e17, 0.33, color=color, label=label)
    b.set(title="Rigid rotation", xlabel="Relative force residual (×10⁻¹⁷)", yticks=y, yticklabels=LABELS,
          ylim=(len(rows) - 0.3, -0.8))
    b.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="none")
    a.figure.subplots_adjust(left=0.13, wspace=0.49)


def _affine(a, b, case):
    """展示同一仿射场下按体积归一的单元能量与正应力。

    Created by Codex, 2026-12-21
    """
    rows = [r for r in case.samples["runs"] if r["skew"]]
    y = np.arange(len(rows))
    for ax, exact, actual, title, unit in (
            (a, [r["reference_J"] / r["volume_m3"] for r in rows],
             [r["energy_J"] / r["volume_m3"] for r in rows], "Strain energy density", "Energy density (J/m³)"),
            (b, [r["reference_Pa"][0] / 1e6 for r in rows],
             [r["stress_Pa"][0][0] / 1e6 for r in rows], "Axial stress", "Normal stress (MPa)")):
        ax.barh(y, exact, 0.52, color="#b8d8e6", label="Analytical")
        ax.plot(actual, y, "D", color=AMBER, ms=5, label="Element")
        ax.set(title=title, xlabel=unit, yticks=y, yticklabels=LABELS, ylim=(len(rows) - 0.25, -2.))
        ax.legend(loc="upper left", ncol=2, fontsize=8)
    a.figure.subplots_adjust(left=0.13, wspace=0.49)


def _patch(a, b, case):
    """画出拉压工况每个节点的轴向和横向位移，参考线由连续解给定。

    Created by Codex, 2026-12-21
    """
    plane = case.name == "fem_plane"
    for j, ax in enumerate((a, b)):
        for tension, color in [(True, BLUE), (False, AMBER)]:
            for row in case.samples["runs"]:
                if (row["traction_Pa"] > 0) != tension:
                    continue
                axis = np.array(row["nodes_m"])[:, j]
                mm = np.array(row["displacement_m"])[:, j] * 1000
                constrained = row["name"].startswith("planar_strain")
                if row["name"] in ("planar_stress_cst", "planar_strain_cst", "c3d4"):
                    x = np.array([0., axis.max()])
                    label = "Tension" if tension else "Compression"
                    if plane:
                        label += " · " + ("strain" if constrained else "stress")
                    ax.plot(x, row["exact_strain"][j] * x * 1000, "--" if constrained else "-",
                            color=color, lw=1.6, label=label)
                ax.plot(axis, mm, "o", mfc="white", color=color, ms=4)
        ax.set(title=["Axial response", "Lateral response"][j], xlabel=["x (m)", "y (m)"][j],
               ylabel=["Axial displacement (mm)", "Transverse displacement (mm)"][j])
        ax.margins(y=0.1)
    a.set_ylim(-2.45, 3.6 if plane else 3.1)
    a.legend(loc="upper center", fontsize=8, ncol=2, columnspacing=1., handlelength=1.6)


RENDERERS = {"fem_rigid": _rigid, "fem_affine": _affine, "fem_plane": _patch, "fem_solid": _patch}


def _bending(a, b, case):
    """显示纯弯梁顶边挠度与各单元相对误差。"""
    runs = case.samples["runs"]
    by_key = {(r["mode"], r["shape"], r["nx"]): r for r in runs}
    ref = by_key[("stress", "quad8", 4)]
    x = np.array(ref["top_x"])
    a.plot(x, np.array(ref["top_exact"]) * 1000, "--", color=AMBER, lw=2, label="Theory")
    for key, color, marker, label in [
        (("stress", "quad8", 4), BLUE, "o", "Q8"),
        (("stress", "quad4", 32), INK, "s", "Q4 (32x8)"),
        (("stress", "cst", 64), AMBER, "^", "T3 (64x16)"),
    ]:
        r = by_key[key]
        step = max(1, len(x) // 12)
        a.plot(np.array(r["top_x"])[::step], np.array(r["top_actual"])[::step] * 1000,
               marker, color=color, ms=4, mfc="white", label=label)
    a.set(title="Top-edge deflection", xlabel="x (m)", ylabel="v (mm)")
    a.legend(loc="lower left")
    labels = ["T3", "T6", "Q4", "Q8"]
    keys = [("cst", 64), ("t6", 4), ("quad4", 32), ("quad8", 4)]
    idx = np.arange(len(keys))
    disp = [by_key[("stress", s, n)]["displacement_error"] for s, n in keys]
    stress = [by_key[("stress", s, n)]["stress_error"] for s, n in keys]
    b.bar(idx - 0.18, disp, 0.34, color=BLUE, label="Displacement")
    b.bar(idx + 0.18, stress, 0.34, color=AMBER, label="Stress")
    b.set_yscale("log")
    b.set_xticks(idx)
    b.set_xticklabels(labels)
    b.set_ylim(1e-15, 1e2)
    b.set(title="Bending error (plane stress)", xlabel="Element", ylabel="Relative error")
    b.legend(loc="upper left", ncol=2)


RENDERERS["fem_bending"] = _bending
