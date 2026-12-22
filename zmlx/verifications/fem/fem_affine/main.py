"""有限元常应变、应力与应变能。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.verifications.fem._elements import NAMES, NU, E, element, geometry

GRADIENT = 1e-3 * np.array([[1., 0.6, -0.4], [-0.2, -0.3, 0.7], [0.1, 0.2, 0.5]])


def _run(name, skew):
    """以位移梯度的对称部分和各向同性张量关系独立计算应力与能量。

    Created by Codex, 2026-12-21
    """
    nodes, volume, samples = geometry(name, skew)
    dim = nodes.shape[1]
    g = GRADIENT[:dim, :dim]
    u = (nodes @ g.T).ravel()
    strain = (g + g.T) / 2
    shear = E / (2 * (1 + NU))
    lame = E * NU / (1 - NU**2) if name.startswith("planar_stress") else E * NU / ((1 + NU) * (1 - 2*NU))
    stress = 2 * shear * strain + lame * np.trace(strain) * np.eye(dim)
    energy = volume * np.sum(strain * stress) / 2
    pairs = [(0, 1)] if dim == 2 else [(0, 1), (1, 2), (2, 0)]
    ref_e = np.array([*strain.diagonal(), *(2 * strain[i, j] for i, j in pairs)])
    ref_s = np.array([*stress.diagonal(), *(stress[i, j] for i, j in pairs)])
    el = element(name)
    strains = np.array([el.calc_strain(nodes, u, *pt) for pt in samples])
    stresses = np.array([el.calc_stress(nodes, u, E, NU, *pt) for pt in samples])
    k = el.calc_stiffness(nodes, E, NU)
    internal = k @ u
    return dict(name=name, skew=skew, nodes_m=nodes.tolist(), points=samples, volume_m3=volume,
                strain=strains.tolist(), reference_strain=ref_e.tolist(),
                stress_Pa=stresses.tolist(), reference_Pa=ref_s.tolist(),
                energy_J=u @ internal / 2, reference_J=energy,
                errors=[abs(strains - ref_e).max(), abs(stresses - ref_s).max(),
                        abs(u @ internal / (2 * energy) - 1),
                        abs(internal.reshape(nodes.shape).sum(axis=0)).max()])


def solve(case):
    """逐一核对平面应力、平面应变及三维单元的常应变场。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(E_Pa=E, poisson=NU, thickness_m=1., names=NAMES, skew=[0., 0.5],
                       displacement_gradient=GRADIENT.tolist())
    runs = [_run(name, skew) for skew in case.inputs["skew"] for name in NAMES]
    for group, label in [("planar_stress", "平面应力"), ("planar_strain", "平面应变"), ("c3d", "三维")]:
        rows = [r["errors"] for r in runs if r["name"].startswith(group)]
        strain, stress, energy, force = np.max(rows, axis=0)
        case.check(label + "最大应变误差", strain, 0, 1e-14)
        case.check(label + "最大应力误差", stress, 0, 1e-5, "Pa")
        case.check(label + "应变能最大相对误差", energy, 0, 1e-11)
        case.check(label + "内力合力最大分量", force, 0, 1e-5, "N")
    case.samples.update(runs=runs, error_columns=["strain", "stress_Pa", "energy_relative", "force_N"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("fem_affine", solve))
