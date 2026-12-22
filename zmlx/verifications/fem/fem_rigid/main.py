"""有限元刚度矩阵与刚体运动。

Created by Codex, 2026-12-21
"""

from itertools import combinations

import numpy as np

from zmlx.verifications.fem._elements import NAMES, NU, E, element, geometry


def _run(name, skew):
    """检查刚体子空间的方向和维数，按刚度谱半径归一化残差。

    Created by Codex, 2026-12-21
    """
    el = element(name)
    nodes, _, samples = geometry(name, skew)
    dim = nodes.shape[1]
    k = el.calc_stiffness(nodes, E, NU)
    eig = np.linalg.eigvalsh(k)
    scale = eig[-1]
    if not np.isfinite(eig).all() or scale <= 0:
        raise ValueError(f"{name} 刚度谱无效")
    modes = [np.tile(axis, (len(nodes), 1)) for axis in np.eye(dim)]
    for i, j in combinations(range(dim), 2):
        rotation = np.zeros_like(nodes)
        rotation[:, i], rotation[:, j] = -nodes[:, j], nodes[:, i]
        modes.append(rotation)
    residuals = []
    for mode in modes:
        u = 1e-3 * mode.ravel()
        force = k @ u
        strains = [el.calc_strain(nodes, u, *pt) for pt in samples]
        residuals.append([np.linalg.norm(force) / (scale * np.linalg.norm(u)),
                          np.abs(strains).max(), abs(u @ force) / 2])
    return dict(name=name, skew=skew, nodes_m=nodes.tolist(), modes=len(modes),
                symmetry=abs(k - k.T).max() / scale, spectrum=(eig / scale).tolist(),
                nullity=int(np.count_nonzero(abs(eig) <= 1e-10 * scale)), residuals=residuals)


def solve(case):
    """对比轴对齐与斜单元，逐个验证平移和无穷小转动。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(E_Pa=E, poisson=NU, thickness_m=1., names=NAMES, skew=[0., 0.5],
                       translation_m=1e-3, angle_rad=1e-3)
    runs = [_run(name, skew) for skew in case.inputs["skew"] for name in NAMES]
    case.check("归一化刚度不对称量", max(r["symmetry"] for r in runs), 0, 1e-12)
    case.check("负特征值相对幅度", max(0., -min(r["spectrum"][0] for r in runs)), 0, 1e-12)
    case.check("零模态数最大偏差", max(abs(r["nullity"] - r["modes"]) for r in runs), 0, 0)
    for mode, label in [(0, "平移"), (1, "转动")]:
        values = [v for r in runs for i, v in enumerate(r["residuals"])
                  if (i >= len(r["nodes_m"][0])) == bool(mode)]
        force, strain, energy = np.max(values, axis=0)
        case.check(label + "归一化最大内力", force, 0, 1e-12)
        case.check(label + "最大应变", strain, 0, 1e-14)
        case.check(label + "最大应变能绝对值", energy, 0, 1e-8, "J")
    case.samples.update(runs=runs, residual_columns=["force_relative", "strain", "energy_J"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("fem_rigid", solve))
