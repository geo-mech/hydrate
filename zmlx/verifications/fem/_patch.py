"""在有内节点偏移的二维和三维网格上施加均匀面力，以解析解核对组装及推进。

Created by Codex, 2026-12-21
"""

import numpy as np

from zmlx.exts import ConjugateGradientSolver
from zmlx.fem import create_dyn, enrich_with_mid_nodes
from zmlx.verifications.fem._elements import NU, E, element

DT, FIXED, THICKNESS = 10., 1e20, 0.4
TRACTIONS = [1e6, -1e6]


def _mesh(name):
    """生成 2×2 或 2×2×2 网格，保留平直外边界，将唯一内部角节点偏离网格中心。

    Created by Codex, 2026-12-21
    """
    xy = [(x, y) for y in (0., 0.5, 1.) for x in (0., 1., 2.)]
    quads = [[i, i+1, i+4, i+3] for i in (0, 1, 3, 4)]
    if name.startswith("planar"):
        xy[4] = (1.17, 0.41)
        faces = quads
        if name.endswith(("cst", "t6")):
            faces = [tri for a, b, c, d in quads for tri in ([a, b, c], [a, c, d])]
        if name.endswith(("t6", "quad8")):
            faces, xy, _ = enrich_with_mid_nodes(faces, xy, element_type=name.split("_")[-1])
        return np.array(xy), faces

    xyz = [(x, y, z) for z in (0., 0.5, 1.) for x, y in xy]
    xyz[13] = (1.17, 0.41, 0.56)
    cells = [[i + offset for offset in (layer, layer + 9) for i in face]
             for layer in (0, 9) for face in quads]
    if name == "c3d4":
        ring = [1, 2, 3, 7, 4, 5, 1]
        cells = [[c[0], c[i], c[j], c[6]] for c in cells for i, j in zip(ring, ring[1:])]
    return np.array(xyz), cells


def _weights(nodes, cells):
    """积分右侧面力，线性边均分，二次边按辛普森权重，三维平面三角形或矩形均分。

    Created by Codex, 2026-12-21
    """
    weights = np.zeros(len(nodes))
    for cell in cells:
        ids = [i for i in cell if nodes[i, 0] == 2.]
        if nodes.shape[1] == 2 and len(ids) >= 2:
            length = abs(nodes[ids[1], 1] - nodes[ids[0], 1])
            factors = np.array([1., 1., 4.]) / 6 if len(ids) == 3 else np.array([0.5, 0.5])
            weights[ids] += length * THICKNESS * factors
        elif len(ids) >= 3:
            a, b, c = nodes[ids[:3]]
            area = np.linalg.norm(np.cross(b - a, c - a))
            if len(ids) == 3:
                area /= 2
            weights[ids] += area / len(ids)
    return weights


def _run(name, traction):
    """从静止状态一步逼近静力平衡，用对称面限制法向位移并保留横向变形。

    Created by Codex, 2026-12-21
    """
    el = element(name)
    nodes, cells = _mesh(name)
    dim = nodes.shape[1]
    area = THICKNESS if dim == 2 else 1.
    kwargs = {"thickness": area} if dim == 2 else {}
    matrices = [el.calc_stiffness(nodes[c], E, NU, **kwargs) for c in cells]
    dofs = [[dim * i + j for i in c for j in range(dim)] for c in cells]
    load = np.zeros_like(nodes)
    load[:, 0] = _weights(nodes, cells) * traction
    fixed = nodes == 0.
    masses = np.where(fixed, FIXED, 1.)
    model = create_dyn(masses.ravel().tolist(), dofs, matrices, forces=load.ravel().tolist())
    model.iterate(DT, ConjugateGradientSolver(tolerance=1e-20))
    u = np.array([model.get_pos(i) for i in range(nodes.size)]).reshape(nodes.shape)
    force = np.array([model.get_lexpr_value(model.get_p2f(i))
                      for i in range(nodes.size)]).reshape(nodes.shape)
    reaction = -force[fixed[:, 0], 0].sum()
    strain = np.full(dim, -NU * traction / E)
    strain[0] = traction / E
    if name.startswith("planar_strain"):
        strain[0] *= 1 - NU**2
        strain[1] *= 1 + NU
    reference = nodes * strain
    stresses = np.array([el.calc_stress(nodes[c], u[c].ravel(), E, NU) for c in cells])
    target = np.zeros(stresses.shape[1])
    target[0] = traction
    energy = sum(u[c].ravel() @ k @ u[c].ravel() / 2 for c, k in zip(cells, matrices))
    expected = traction * area * strain[0]  # 1/2 × 2 m
    measured = np.array([u[nodes[:, j] == nodes[:, j].max(), j].mean() / nodes[:, j].max()
                         for j in range(dim)])
    ratio = -measured[1:] / measured[0]
    errors = [load[:, 0].sum() - traction * area, abs(u[fixed]).max(), abs(u - reference).max(),
              abs(ratio + strain[1:] / strain[0]).max(), abs(stresses - target).max(),
              abs(force[~fixed]).max(), reaction + traction * area, energy / expected - 1]
    if not np.isfinite(errors).all():
        raise ValueError(f"{name} 的组装结果含非有限值")
    return dict(name=name, traction_Pa=traction, nodes_m=nodes.tolist(), cells=cells,
                displacement_m=u.tolist(), reference_m=reference.tolist(), reaction_N=reaction,
                transverse_ratio=ratio.tolist(), axial_strain=measured[0], exact_strain=strain.tolist(),
                energy_J=energy, reference_J=expected, errors=errors)


def verify(case, names, dim):
    """按每组全部拉压工况的最大绝对误差判定，分别保留每种单元的结果。

    Created by Codex, 2026-12-21
    """
    case.inputs.update(names=names, E_Pa=E, poisson=NU, dimensions_m=[2.] + [1.] * (dim-1),
                       thickness_m=THICKNESS if dim == 2 else None, traction_Pa=TRACTIONS,
                       dt_s=DT, support_mass_kg=FIXED, free_mass_kg=1.,
                       solver="ConjugateGradientSolver", tolerance=1e-20)
    runs = [_run(name, t) for name in names for t in TRACTIONS]
    errors = np.max(np.abs([r["errors"] for r in runs]), axis=0)
    labels = ["加载合力", "支座位移", "全节点位移", "横向与轴向应变负比", "单元中心应力",
              "自由度不平衡力", "轴向支座反力", "应变能相对值"]
    units = ["N", "m", "m", "", "Pa", "N", "N", ""]
    limits = [1e-7, 1e-10, 1e-10, 1e-7, 0.1, 0.001, 0.01, 1e-7]
    for label, error, limit, unit in zip(labels, errors, limits, units):
        case.check(label + "最大误差", error, 0., limit, unit)
    case.samples.update(runs=runs, error_columns=["load_N", "support_m", "displacement_m", "ratio",
                                                 "stress_Pa", "residual_N", "reaction_N", "relative_energy"])
