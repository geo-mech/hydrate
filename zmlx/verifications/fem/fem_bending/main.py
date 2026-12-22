"""矩形梁纯弯曲：线性应力梯度、位移场与应变能。

Created by WorkBuddy, 2026-12-21
"""

import math

import numpy as np

from zmlx.exts import ConjugateGradientSolver
from zmlx.fem import create_dyn
from zmlx.fem.mesh_utils import enriched_mesh_from_grid
from zmlx.verifications.fem._elements import E, NU, element

L, H, THICK = 4.0, 1.0, 0.2
M = 1.0e4
I = THICK * H ** 3 / 12.0
SIGMA = M * (H / 2.0) / I
DT = 1.0e6
TOL_DISP, TOL_STRESS, TOL_ENERGY = 0.03, 0.15, 0.03
TOL_ORDER = 0.25


def _mesh_linear(nx, ny, quad):
    """生成矩形域的上、下边水平的结构化网格，y 以梁中性轴为零点。"""
    xs = np.linspace(0.0, L, nx + 1)
    ys = np.linspace(-H / 2.0, H / 2.0, ny + 1)
    coords = np.array([(x, y) for y in ys for x in xs])

    def idx(i, j):
        return j * (nx + 1) + i

    cells = []
    for j in range(ny):
        for i in range(nx):
            c00, c10, c11, c01 = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            if quad:
                cells.append([c00, c10, c11, c01])
            else:
                cells.extend([[c00, c10, c01], [c10, c11, c01]])
    return coords, cells


def _mesh_quadratic(nx, ny, kind):
    """用共享边中点的二次网格覆盖同一矩形域。"""
    coords, _, cells = enriched_mesh_from_grid(L, H, nx, ny, element_type=kind)
    coords = np.array([(x, y - H / 2.0) for x, y in coords])
    return coords, cells


def _shape_edge(xi, count):
    """边上一维等参形函数：线性边两个节点，二次边三个节点。"""
    if count == 2:
        return np.array([1.0 - xi, xi])
    return np.array([2.0 * (xi - 0.5) * (xi - 1.0), 4.0 * xi * (1.0 - xi),
                     2.0 * xi * (xi - 0.5)])


def _edge_loads(coords, cells, quadratic):
    """在左右端面施加线性轴向面力（弯矩 M 的等效节点力），3 点 Gauss 积分。"""
    load = np.zeros((len(coords), 2))
    gx = (0.5 * (1.0 - math.sqrt(3.0 / 5.0)), 0.5, 0.5 * (1.0 + math.sqrt(3.0 / 5.0)))
    gw = (5.0 / 18.0, 8.0 / 18.0, 5.0 / 18.0)
    want = 3 if quadratic else 2
    for cell in cells:
        for side, sign in ((0.0, -1.0), (L, 1.0)):
            ids = [n for n in cell if abs(coords[n][0] - side) < 1e-9]
            if len(ids) != want:
                continue
            ids = sorted(ids, key=lambda n: coords[n][1])
            y0, y1 = coords[ids[0]][1], coords[ids[-1]][1]
            for xi, w in zip(gx, gw):
                y = y0 + xi * (y1 - y0)
                traction = sign * M * y / I
                shape = _shape_edge(xi, len(ids))
                for k, n in enumerate(ids):
                    load[n, 0] += w * (y1 - y0) * THICK * shape[k] * traction
    return load


def _mesh(shape, nx, ny):
    """为一种平面单元生成网格，矩形单元直接生成，三角形按对角拆分。"""
    if shape == "cst":
        return _mesh_linear(nx, ny, quad=False)
    if shape == "quad4":
        return _mesh_linear(nx, ny, quad=True)
    if shape == "t6":
        return _mesh_quadratic(nx, ny, "t6")
    if shape == "quad8":
        return _mesh_quadratic(nx, ny, "quad8")
    raise ValueError(f"未知平面单元 {shape}")


def _run(mode, shape, nx, ny):
    """组装单元刚度并用固定自由度消元求解静力平衡，返回误差与位移场样本。"""
    coords, cells = _mesh(shape, nx, ny)
    name = f"planar_{mode}_{shape}"
    el = element(name)
    matrices = [el.calc_stiffness(coords[c], E, NU, thickness=THICK) for c in cells]
    load = _edge_loads(coords, cells, shape in ("t6", "quad8"))
    moments = {}
    force_sum = float(load[:, 0].sum())
    for side in (0.0, L):
        ids = [i for i in range(len(coords)) if abs(coords[i][0] - side) < 1e-9]
        moments[side] = float(-sum(coords[i][1] * load[i, 0] for i in ids))

    fixed = {2 * i for i in range(len(coords)) if abs(coords[i][0]) < 1e-9}
    middle = int(np.argmin(np.abs(coords[:, 0]) + np.abs(coords[:, 1])))
    fixed.add(2 * middle + 1)
    dofs = [[2 * n + d for n in cell for d in range(2)] for cell in cells]
    free = [i for i in range(2 * len(coords)) if i not in fixed]
    remap = {g: i for i, g in enumerate(free)}
    sub_cells, sub_mats = [], []
    for cell, k in zip(dofs, matrices):
        keep = [j for j, g in enumerate(cell) if g in remap]
        if not keep:
            continue
        sub_cells.append([remap[cell[j]] for j in keep])
        sub_mats.append(k[np.ix_(keep, keep)])
    model = create_dyn(np.ones(len(free)).tolist(), sub_cells, sub_mats,
                       forces=load.ravel()[free].tolist())
    model.iterate(DT, ConjugateGradientSolver(tolerance=1e-14))
    u = np.zeros(2 * len(coords))
    u[free] = [model.get_pos(i) for i in range(len(free))]
    U = u.reshape(-1, 2)

    e_eff, nu_eff = (E, NU) if mode == "stress" else (E / (1.0 - NU ** 2), NU / (1.0 - NU))
    exact = np.column_stack([M * coords[:, 0] * coords[:, 1] / (e_eff * I),
                             -M * (coords[:, 0] ** 2 + nu_eff * coords[:, 1] ** 2)
                             / (2.0 * e_eff * I)])
    disp_error = float(np.abs(U - exact).max() / np.abs(exact).max())
    n_corner = 3 if shape in ("cst", "t6") else 4
    stress_error = 0.0
    for cell in cells:
        stress = el.calc_stress(coords[cell], U[cell].ravel(), E, NU)
        yc = float(coords[cell[:n_corner], 1].mean())
        stress_error = max(stress_error, abs(float(stress[0]) - M * yc / I))
    stress_error /= SIGMA
    energy = sum(float(U[c].ravel() @ k @ U[c].ravel() / 2.0) for c, k in zip(cells, matrices))
    energy_error = abs(energy / (M * M * L / (2.0 * e_eff * I)) - 1.0)

    top = np.flatnonzero(np.isclose(coords[:, 1], H / 2.0, atol=1e-9))
    top = top[np.argsort(coords[top, 0])]
    return dict(name=name, mode=mode, shape=shape, nx=nx, ny=ny, cells=len(cells),
                displacement_error=disp_error, stress_error=stress_error,
                energy_error=energy_error, force_sum=force_sum,
                moment_left=moments[0.0], moment_right=moments[L],
                top_x=coords[top, 0].tolist(), top_exact=exact[top, 1].tolist(),
                top_actual=U[top, 1].tolist())


def solve(case):
    """用纯弯梁解析解核对二次单元的精确性与线性单元的网格收敛阶。"""
    case.inputs.update(length_m=L, height_m=H, thickness_m=THICK, moment_Nm=M,
                       E_Pa=E, poisson=NU, dt_s=DT,
                       quadratic_mesh=[4, 2], linear_meshes={"coarse": 16, "fine": 32},
                       cst_meshes={"coarse": 32, "fine": 64})
    runs = []
    for mode in ("stress", "strain"):
        for shape, nx, ny in (("t6", 4, 2), ("quad8", 4, 2)):
            runs.append(_run(mode, shape, nx, ny))
        for shape in ("quad4", "cst"):
            if shape == "quad4":
                coarse, fine, ny_c, ny_f = 16, 32, 4, 8
            else:
                coarse, fine, ny_c, ny_f = 32, 64, 8, 16
            runs.append(_run(mode, shape, coarse, ny_c))
            runs.append(_run(mode, shape, fine, ny_f))

    by_key = {(r["mode"], r["shape"], r["nx"]): r for r in runs}
    for mode, label in (("stress", "平面应力"), ("strain", "平面应变")):
        quad = [by_key[(mode, s, 4)] for s in ("t6", "quad8")]
        for field, name in (("displacement_error", "位移相对误差"), ("stress_error", "应力相对误差"),
                            ("energy_error", "应变能相对误差")):
            case.check(label + " · 二次单元最大" + name, max(r[field] for r in quad), 0, 1e-9)
        lin_fine = [by_key[(mode, "quad4", 32)], by_key[(mode, "cst", 64)]]
        case.check(label + " · 线性单元细网格最大位移相对误差",
                   max(r["displacement_error"] for r in lin_fine), 0, TOL_DISP)
        case.check(label + " · 线性单元细网格最大应力相对误差",
                   max(r["stress_error"] for r in lin_fine), 0, TOL_STRESS)
        case.check(label + " · 线性单元细网格最大应变能相对误差",
                   max(r["energy_error"] for r in lin_fine), 0, TOL_ENERGY)
        orders_disp, orders_stress = [], []
        for shape, n0, n1 in (("quad4", 16, 32), ("cst", 32, 64)):
            a, b = by_key[(mode, shape, n0)], by_key[(mode, shape, n1)]
            orders_disp.append(math.log2(a["displacement_error"] / b["displacement_error"]))
            orders_stress.append(math.log2(a["stress_error"] / b["stress_error"]))
        case.check(label + " · 线性单元位移收敛阶", min(orders_disp), 2.0, TOL_ORDER)
        case.check(label + " · 线性单元应力收敛阶", min(orders_stress), 1.0, TOL_ORDER)

    force_scale = SIGMA * THICK * H
    case.check("端部载荷合力相对残差",
               max(abs(r["force_sum"]) for r in runs) / force_scale, 0, 1e-9)
    case.check("端部力矩相对偏差",
               max(max(abs(r["moment_left"] - M), abs(r["moment_right"] + M))
                   for r in runs) / M, 0, 1e-9)
    case.samples.update(runs=runs, columns=["displacement_error", "stress_error", "energy_error"])


if __name__ == "__main__":
    from zmlx.verifications._cli import main

    raise SystemExit(main("fem_bending", solve))
