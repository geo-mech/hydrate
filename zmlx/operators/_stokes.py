"""二维、三维 Mesh3 算子的共用编号匹配、梯度重构和混合线性系统。

Created by Codex, 2026-12-26
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

from zmlx.exts import Seepage
from zmlx.operators._stokes_solvers import block_minres, direct_report, options
from zmlx.operators.stokes_box import _box_inverse, _solve_mesh_box


def _cell_order(centers, model, element_ids):
    """默认按中心匹配 Cell，可显式传入每个 Cell 的网格单元编号。

    Created by Codex, 2026-12-26
    """
    n = len(centers)
    if model is None:
        if element_ids is not None:
            raise ValueError('显式指定网格编号时需要提供 model')
        return np.arange(n)
    if not isinstance(model, Seepage):
        raise TypeError('model 须为 Seepage')
    if model.cell_number != n:
        raise ValueError('Cell 数与网格单元数不一致')
    if element_ids is None:
        distance, ids = cKDTree(centers).query([cell.pos[:centers.shape[1]] for cell in model.cells])
        if max(distance) > 1.e-9 * np.ptp(centers, axis=0).max():
            raise ValueError('Cell 中心与网格单元不匹配，请核对网格或显式指定映射')
    else:
        ids = np.asarray(element_ids)
    if ids.dtype.kind not in 'iu' or ids.shape != (n,) or not np.array_equal(np.sort(ids), np.arange(n)):
        raise ValueError('Cell 与网格单元必须一一对应')
    return ids.astype(int)


def _face_order(model, ids, owners):
    """以两个端点匹配内部面，确定 Seepage 的方向和次序。

    Created by Codex, 2026-12-26
    """
    internal = np.flatnonzero(owners[:, 1] >= 0)
    pairs = {tuple(sorted(owners[i])): i for i in internal}
    if len(pairs) != len(internal):
        raise ValueError('同一对网格单元存在多个共享面')
    if model is None:
        return internal, np.ones(len(internal))
    if model.face_number != len(internal):
        raise ValueError('Seepage 面数与 Mesh3 内部面数不同')
    faces = np.empty(len(internal), dtype=int)
    signs = np.empty(len(internal))
    for face in model.faces:
        a, b = (ids[c.index] for c in face.cells)
        i = pairs.pop(tuple(sorted((a, b))), None)
        if i is None:
            raise ValueError(f'Seepage 面 {face.index} 连接与 Mesh3 不符或存在重复')
        faces[face.index] = i
        signs[face.index] = 1 if owners[i, 0] == a else -1
    return faces, signs


def _connected(owners, n):
    """利用内部面的共享关系检查单一连通域。

    Created by Codex, 2026-12-26
    """
    pairs = owners[owners[:, 1] >= 0]
    graph = sparse.coo_matrix((np.ones(len(pairs)), pairs.T), shape=(n, n))
    if sparse.csgraph.connected_components(graph, directed=False, return_labels=False) != 1:
        raise ValueError('网格单元须通过共享的通流截面连通')


def _edge_depth(centers, points, owners, normals, depth):
    """按中心到边的法向距离线性插值，保证两侧共用同一个通流截面。

    Created by Codex, 2026-12-26
    """
    result = np.zeros(len(owners))
    used = owners[:, 0] >= 0
    result[used] = depth[owners[used, 0]]
    inside = owners[:, 1] >= 0
    a, b = owners[inside].T
    s = normals[inside]
    da = ((points[inside] - centers[a]) * s).sum(axis=1)
    db = ((centers[b] - points[inside]) * s).sum(axis=1)
    result[inside] = (db * depth[a] + da * depth[b]) / (da + db)
    return result


@dataclass
class _CellGroup:
    """具有相同面数的一批单元及其局部矩阵，前一维均为组内单元。"""

    ids: np.ndarray
    faces: np.ndarray
    dofs: np.ndarray
    average: np.ndarray
    vectors: np.ndarray
    offsets: np.ndarray
    gradient: np.ndarray
    cross: np.ndarray
    divergence: Optional[np.ndarray]


class _Discretization:
    """预计算几何矩阵。局部自由度依次为各面速度的各坐标分量。"""

    def __init__(self, centers, owners, points, areas, cells, *, depth=None, weights=None):
        """缓存梯度、仿射重构、面通量及体积力投影。

        Created by Codex, 2026-12-26
        """
        self.geometry = (centers, owners, points, areas) if weights is None else None
        n, m = len(cells), len(points)
        dim = centers.shape[1]
        self.depth = np.ones(n) if depth is None else depth
        self.varying = np.ptp(self.depth) > 0
        self.vectors = areas.copy()
        if depth is not None:
            self.vectors *= _edge_depth(centers, points, owners, areas, depth)[:, None]
        self.volume = np.empty(n)
        self.free = np.flatnonzero(np.repeat(owners[:, 1] >= 0, dim))
        self.groups = []
        self.n_faces = m
        sizes = np.array([len(c) for c in cells])
        for size in np.unique(sizes):
            ids = np.flatnonzero(sizes == size)
            faces = np.array([cells[i] for i in ids])
            signs = np.where(owners[faces, 0] == ids[:, None], 1., -1.)
            s = signs[:, :, None] * areas[faces]
            r = points[faces] - centers[ids, None]
            sd = (s * r).sum(axis=2)
            vol = sd.sum(axis=1) / dim
            self.volume[ids] = vol * self.depth[ids]
            g = s / vol[:, None, None]
            # ∇u = Σ u_F ⊗ S_F / V。消去单元常量后稳定项仅作用于非仿射部分。
            weight = (s * s).sum(axis=2) / sd
            if weights is not None:
                weight *= weights[faces]
            residual = np.eye(size) - r @ g.transpose(0, 2, 1)
            average = np.einsum('ni,nij->nj', weight / weight.sum(axis=1)[:, None], residual)
            residual -= average[:, None, :]
            stab = residual.transpose(0, 2, 1) @ (weight[:, :, None] * residual)
            scalar = g @ s.transpose(0, 2, 1)
            # 试函数 i,a 和 j,b 的交叉项为 S_i,b S_j,a / V。
            cross = np.einsum('nib,nja->niajb', g, s)
            full = np.einsum('nij,ab->niajb', scalar + stab, np.eye(dim))
            dofs = (dim * faces[:, :, None] + np.arange(dim)).reshape(len(ids), -1)
            shape = (len(ids), size * dim, size * dim)
            # 对变厚度，div(h u) = 0 不再意味着 div u = 0。常系数交叉导数
            # 积分分部后需保留 div u div v，保证完整的对称梯度弱式。
            correction = None
            if self.varying:
                correction = np.einsum('nia,njb->niajb', g, s).reshape(shape)
            force_vectors = signs[:, :, None] * self.vectors[faces]
            self.groups.append(_CellGroup(ids, faces, dofs, average, force_vectors, r,
                                          full.reshape(shape), cross.reshape(shape), correction))

        # 内部面共用一个速度向量，两个相邻体取相反的面积向量。
        inside = self.free[::dim] // dim
        entries = self.vectors[inside].ravel()
        cols = np.arange(len(entries))
        a, b = owners[inside].T
        self.flux = sparse.csr_matrix((np.r_[entries, -entries],
                                      (np.repeat(np.r_[a, b], dim), np.tile(cols, 2))),
                                     shape=(n, len(entries)))
        self.flux.eliminate_zeros()
        # 采用体积与内截面的比值作为压力缩放长度，避免长棱柱的厚度影响条件数。
        self.length = np.median(self.volume) / np.median(np.linalg.norm(self.vectors[inside], axis=1))

    def solve(self, mu, force, boundary, wall, *, solver, rtol, maxiter, info):
        """求解变黏度应力和不可压约束，直接法固定一个压力基准。

        Created by Codex, 2026-12-26
        Modified by Codex, 2026-12-26: 分派压力迭代，或对原混合系统使用块预条件 MINRES。
        Modified by Codex, 2026-12-26: 为规则网格增加常系数速度块逆预条件，保留原变黏度矩阵。
        """
        options(solver, rtol, maxiter, info, mesh=True)
        inverse = None
        if solver == 'minres_dst':
            if self.varying or self.geometry is None:
                raise ValueError('minres_dst 需要二维等厚或三维不设有效壁间距的规则网格')
            inverse = _box_inverse(*self.geometry, np.median(mu) * np.median(self.volume))
        if solver in ('schur', 'uzawa'):
            if self.varying or self.geometry is None or np.ptp(mu):
                raise ValueError('压力迭代需要常黏度、二维等厚、三维不设有效壁间距')
            return _solve_mesh_box(*self.geometry, mu[0], force, boundary, wall,
                                   solver=solver, rtol=rtol, maxiter=maxiter, info=info)
        # 对无散速度和零边界试函数，常黏度的对称梯度弱式等于全梯度弱式。
        # 常数部分用全梯度控制逐体刚性转动，剩余黏度保留完整对称应力。
        scale = np.median(mu) / self.length
        integrated = mu * self.depth
        base = integrated.min()
        rows, cols, values = [], [], []
        load = np.zeros((self.n_faces, force.shape[1]))
        for group in self.groups:
            dofs = group.dofs
            coeff = integrated[group.ids, None, None]
            local = coeff * group.gradient + (coeff - base) * group.cross
            if group.divergence is not None:
                local += base * group.divergence
            rows.append(np.broadcast_to(dofs[:, :, None], local.shape).ravel())
            cols.append(np.broadcast_to(dofs[:, None, :], local.shape).ravel())
            values.append(local.ravel())
            # 以面通量的一阶矩离散体积力，使常力与线性静水压力严格平衡。
            potential = np.einsum('nid,nd->ni', group.offsets, force[group.ids])
            np.add.at(load, group.faces, group.vectors * potential[:, :, None])

        matrix = sparse.csr_matrix((np.concatenate(values), (np.concatenate(rows), np.concatenate(cols))),
                                   shape=(load.size, load.size))
        matrix.eliminate_zeros()
        u = np.zeros_like(load)
        u[boundary] = wall
        free = self.free
        momentum = matrix[free]
        stiffness = momentum[:, free]
        rhs = load.ravel()[free] - momentum @ u.ravel()
        if solver == 'direct':
            div = -scale * self.flux[1:]
            system = sparse.bmat([[stiffness, div.T], [div, None]], format='csc')
            rhs = np.r_[rhs, np.zeros(div.shape[0])]
            solution = splu(system).solve(rhs)
            direct_report(system, solution, rhs, info)
            p = np.r_[0., scale * solution[len(free):]]
        else:
            if inverse is None:
                diagonal = stiffness.diagonal()

                def inverse(x):
                    """以速度块对角元做预条件。

                    Created by Codex, 2026-12-26
                    """
                    return x / diagonal
            solution = block_minres(stiffness, -scale * self.flux, rhs, inverse,
                                    mu / (scale ** 2 * self.volume), rtol, maxiter, info)
            p = scale * solution[len(free):]
        if not np.isfinite(solution).all():
            raise RuntimeError('Stokes 线性系统返回非有限解，请检查网格质量和物性')
        u.ravel()[free] = solution[:len(free)]
        p -= np.average(p, weights=self.volume)
        velocity = np.empty_like(force)
        for group in self.groups:
            velocity[group.ids] = np.einsum('ni,nid->nd', group.average, u[group.faces])
        divergence = (self.flux @ solution[:len(free)]) / self.volume
        return velocity, p, u, divergence


def _values(value, shape, name):
    """检查常量或逐项输入，拒绝含糊的广播。

    Created by Codex, 2026-12-26
    """
    array = np.asarray(value, dtype=float)
    if array.shape not in (shape, shape[1:]) or not np.isfinite(array).all():
        raise ValueError(f'{name} 须为有限值，形状为 {shape} 或 {shape[1:]}')
    return np.broadcast_to(array, shape)
