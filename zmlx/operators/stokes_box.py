"""常黏度二维矩形或三维长方体的紧凑数组求解器。

与 Stokes2DMeshOperator（等厚）和 Stokes3DOperator（真实厚度）使用相同的面速度
离散。完整均匀正交格中，稳定化梯度能量可写成每个面与单元加权平均速度之差
的平方和，权为 2μV/h²。先消去内面速度，每个速度分量得到单元中心 Dirichlet
泊松方程，用快速正弦变换求逆。再用 Schur 补 CG 或 Uzawa 解零均值压力。
不组装全局稀疏矩阵，不创建 Mesh3。每次迭代 O(N log N)，工作空间 O(N)。

只读数组，返回稳态不可压牛顿流场，不操作 Seepage 或推进时间。面数组按坐标
正方向编号，法向分量乘实际通流面积即流量，调用方负责映射到模型。已有 Mesh3
时可直接用上述算子的 solver='schur' 取得对应的 q。测试见
zmlx.demos.operators.test_stokes_solvers，与直接解在小网格逐面核对。解析解及实测
规模见 zmlx/verifications/flow/stokes/ReadMe.md。

Created by Codex, 2026-12-26
"""

from dataclasses import dataclass

import numpy as np
from scipy.fft import dstn, idstn
from scipy.sparse import csr_matrix

from zmlx.operators._stokes_solvers import options, pressure_solve


@dataclass
class StokesBoxResult:
    """单元速度 [m/s]、压力 [Pa]、各方向面速度向量 [m/s] 和单元散度 [1/s]。"""

    velocity: np.ndarray
    p: np.ndarray
    faces: tuple
    divergence: np.ndarray


def _spectrum(shape, h, scale):
    """单元中心 Dirichlet 泊松矩阵在 DST-II 基下的特征值。

    Created by Codex, 2026-12-26
    """
    eigen = np.zeros(shape)
    for i, n in enumerate(shape):
        freq = 2 * np.sin(np.arange(1, n + 1) * np.pi / (2 * n)) / h[i]
        eigen += (scale * freq ** 2).reshape((n,) + (1,) * (len(shape) - 1 - i))
    return eigen


def solve_stokes_box(shape, *, spacing, viscosity, force=None, lid_velocity=0., walls=None,
                     solver='schur', rtol=1.e-10, maxiter=1000, info=None):
    """按 x、y、z 顺序指定轴，向量分量总在末维。

    Args:
        shape: (nx, ny) 或 (nx, ny, nz)，允许单层。
        spacing: 各方向步长 [m]。
        viscosity: 常动力黏度 [Pa·s]。
        force: 体积力 [N/m³]，常向量或形状 (*shape, dim)，默认零。
        lid_velocity: 最后一轴上端沿 x 移动速度 [m/s]，与 walls 互斥。
        walls: (轴号, 0 下端或 1 上端) 到切向速度 [m/s] 的字典。可给常向量
            或去掉该轴的面阵列，未指定的壁静止。
        solver: schur 或 uzawa。
        rtol: Schur 补相对残差目标。
        maxiter: 最大迭代次数，失败抛出 RuntimeError。
        info: 可选字典，记录 solver、iterations、relative_residual 和 converged。

    Returns:
        StokesBoxResult，faces[i] 在第 i 轴比单元多一项，含两端壁面。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 与规则 Mesh3 速度预条件器共用泊松谱。
    """
    options(solver, rtol, maxiter, info)
    if solver not in ('schur', 'uzawa'):
        raise ValueError('紧凑网格请选择 schur 或 uzawa')
    shape = tuple(shape)
    dim = len(shape)
    if dim not in (2, 3) or any(not isinstance(n, (int, np.integer)) or n < 1 for n in shape):
        raise ValueError('shape 须为两个或三个正整数')
    h = np.asarray(spacing, dtype=float)
    if h.shape != (dim,) or not np.isfinite(h).all() or min(h) <= 0:
        raise ValueError('各轴步长须为有限正数')
    mu = float(viscosity)
    if not np.isfinite(mu) or mu <= 0:
        raise ValueError('黏度须为有限正数')
    if force is not None:
        force = np.asarray(force, dtype=float)
        if force.shape not in ((dim,), shape + (dim,)) or not np.isfinite(force).all():
            raise ValueError('体积力形状或数值无效')
        force = np.broadcast_to(force, shape + (dim,))
    if walls is None:
        walls = {(dim - 1, 1): [lid_velocity] + [0.] * (dim - 1)}
    elif lid_velocity != 0.:
        raise ValueError('walls 与 lid_velocity 不可同时指定')

    edges = []
    for (i, side), value in walls.items():
        if i not in range(dim) or side not in (0, 1):
            raise ValueError('壁面编号无效')
        w = np.broadcast_to(np.asarray(value, dtype=float), shape[:i] + shape[i + 1:] + (dim,))
        if not np.isfinite(w).all() or np.any(w[..., i]):
            raise ValueError('壁速须有限且与壁面相切')
        edges.append(((slice(None),) * i + (-side,), w, 2 * mu / h[i] ** 2))

    eigen = _spectrum(shape, h, mu)
    pairs = []
    for i in range(dim):
        prefix = (slice(None),) * i
        pairs.append((prefix + (slice(None, -1),), prefix + (slice(1, None),)))

    def response(pressure, external=False, save=False):
        """对指定压力与外载恢复速度，压力迭代期间只计算面法向分量。

        Created by Codex, 2026-12-26
        """
        div = np.zeros(shape)
        if save:
            velocity = np.empty(shape + (dim,))
            faces = []
        for i, (low, high) in enumerate(pairs):
            drive = 0.
            if pressure is not None:
                drive = -np.diff(pressure, axis=i) / h[i]
            if external and force is not None:
                f = force[..., i]
                drive = drive + (f[low] + f[high]) * .5
            load = np.zeros(shape)
            load[low] += .5 * drive
            load[high] += .5 * drive
            if external:
                for idx, w, factor in edges:
                    load[idx] += factor * w[..., i]
            work = dstn(load, type=2, norm='ortho', overwrite_x=True)
            work /= eigen
            center = idstn(work, type=2, norm='ortho', overwrite_x=True)
            normal = .5 * (center[low] + center[high]) + drive * (h[i] ** 2 / (4 * mu))
            div[low] += normal / h[i]
            div[high] -= normal / h[i]
            if save:
                velocity[..., i] = center
                face = np.zeros(shape[:i] + (shape[i] + 1,) + shape[i + 1:] + (dim,))
                face[..., i][(slice(None),) * i + (slice(1, -1),)] = normal
                faces.append(face)
        if not save:
            return div
        for i, (low, high) in enumerate(pairs):
            interior = faces[i][(slice(None),) * i + (slice(1, -1),)]
            for j in range(dim):
                if i != j:
                    interior[..., j] = .5 * (velocity[..., j][low] + velocity[..., j][high])
        for idx, w, _ in edges:
            faces[len(idx) - 1][idx] = w
        return StokesBoxResult(velocity, pressure, tuple(faces), div)

    # 每个方向的面修正都贡献压力对角项，Uzawa 步长按维数缩小。
    p = pressure_solve(response, -response(None, external=True), solver, mu / dim, rtol, maxiter, info)
    return response(p, external=True, save=True)


def _box_layout(centers, owners, points, areas):
    """核对均匀正交格并取得单元、面双向编号映射。

    Created by Codex, 2026-12-26
    """
    dim = centers.shape[1]
    bad = '该方法需要完整且各轴等距的正交网格，请改用 minres 或 direct'
    used = owners[:, 0] >= 0
    axes = abs(areas).argmax(axis=1)
    axes[~used] = -1
    origin = points[used].min(axis=0)
    extent = points[used].max(axis=0) - origin
    counts = np.bincount(axes[used], minlength=dim) - len(centers)
    if np.any(counts <= 0) or np.any(len(centers) % counts):
        raise ValueError(bad)
    shape = tuple(len(centers) // counts)
    if np.prod(shape) != len(centers):
        raise ValueError(bad)
    h = extent / shape
    pos = (centers - origin) / h - .5
    coord = np.rint(pos).astype(int)
    cells = tuple(coord.T)
    if (not np.allclose(pos, coord, atol=1.e-8, rtol=0) or
            len(np.unique(np.ravel_multi_index(cells, shape))) != len(centers)):
        raise ValueError(bad)
    maps = []
    cell_ids = np.empty(shape, dtype=int)
    cell_ids[cells] = np.arange(len(centers))
    for i in range(dim):
        ids = np.flatnonzero(axes == i)
        expected = np.eye(dim)[i] * (np.prod(h) / h[i])
        if not np.allclose(abs(areas[ids]), expected, atol=1.e-10 * expected[i], rtol=1.e-9):
            raise ValueError(bad)
        pos = (points[ids] - origin) / h - .5
        pos[:, i] += .5
        coord = np.rint(pos).astype(int)
        if not np.allclose(pos, coord, atol=1.e-8, rtol=0):
            raise ValueError(bad)
        mapping = np.full(shape[:i] + (shape[i] + 1,) + shape[i + 1:], -1, dtype=int)
        if np.any(coord < 0) or np.any(coord >= mapping.shape):
            raise ValueError(bad)
        mapping[tuple(coord.T)] = ids
        if np.any(mapping < 0):
            raise ValueError(bad)
        for side in (0, 1):
            plane = np.take(mapping, -side, axis=i)
            if np.any(owners[plane, 1] >= 0):
                raise ValueError(bad)
            adjacent = np.take(mapping, np.arange(shape[i]) + side, axis=i)
            if not np.all((owners[adjacent] == cell_ids[..., None]).any(axis=-1)):
                raise ValueError(bad)
        maps.append(mapping)
    return shape, h, cells, maps


def _box_inverse(centers, owners, points, areas, scale):
    """构造等厚正交格的常黏度速度块逆，作为变黏度 MINRES 的预条件器。

    scale 为参考动力黏度乘单元体积。内部面载荷 r 平分给两个相邻单元，
    解各分量的中心泊松方程，再取两侧平均并补上面局部项 h²r/(4 scale)。
    这两次投影互为转置，所得逆保持对称正定。输入和输出均按内部面编号排列。

    Created by Codex, 2026-12-26
    """
    shape, h, cells, _ = _box_layout(centers, owners, points, areas)
    dim = len(shape)
    inside = np.flatnonzero(owners[:, 1] >= 0)
    grid_ids = np.ravel_multi_index(cells, shape)
    rows = grid_ids[owners[inside]].ravel()
    cols = np.repeat(np.arange(len(inside)), 2)
    project = csr_matrix((np.full(len(rows), .5), (rows, cols)), shape=(len(centers), len(inside)))
    average = project.T.tocsr()
    axis = np.argmax(abs(areas[inside]), axis=1)
    local = (h[axis] ** 2 / (4 * scale))[:, None]
    eigen = _spectrum(shape, h, scale)[..., None]
    axes = tuple(range(dim))

    def invert(rhs):
        """批量解各个分量，末维为速度方向，不参与正弦变换。

        Created by Codex, 2026-12-26
        """
        r = rhs.reshape(-1, dim)
        load = (project @ r).reshape(shape + (dim,))
        work = dstn(load, type=2, axes=axes, norm='ortho', overwrite_x=True)
        work /= eigen
        center = idstn(work, type=2, axes=axes, norm='ortho', overwrite_x=True)
        return (average @ center.reshape(-1, dim) + local * r).ravel()

    return invert


def _solve_mesh_box(centers, owners, points, areas, viscosity, force, boundary, wall, **kwargs):
    """验证并重排规则网格，恢复原始面编号和单元编号。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 提取网格验证与编号映射供速度预条件器复用。
    """
    shape, h, cells, maps = _box_layout(centers, owners, points, areas)
    grid_force = np.empty(shape + (len(shape),))
    grid_force[cells] = force
    u = np.zeros_like(points)
    u[boundary] = wall
    walls = {}
    for i, mapping in enumerate(maps):
        for side in (0, 1):
            w = u[np.take(mapping, -side, axis=i)]
            w[..., i] = 0.
            walls[i, side] = w
    result = solve_stokes_box(shape, spacing=h, viscosity=viscosity, force=grid_force, walls=walls, **kwargs)
    for mapping, face in zip(maps, result.faces):
        u[mapping] = face
    return result.velocity[cells], result.p[cells], u, result.divergence[cells]
