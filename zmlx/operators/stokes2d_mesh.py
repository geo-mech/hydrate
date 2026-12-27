"""Mesh3 平面网格上的二维变黏度、变厚度 Stokes 算子。

只取节点的 x、y [m]，忽略 z。一个 Mesh3.Face 对应一个 Seepage.Cell，
两个面共享的 Link 对应一个内部 Seepage.Face。支持连通、共形、投影后仍为
凸多边形的三角形、四边形及混合网格。单侧 Link 为不透流壁，可沿切向移动。
要求网格无重叠、裂缝或悬挂边，初始化只检查局部几何和拓扑，修改后须重建。

稳态、无惯性、速度沿厚度不变，厚度方向不施加端盖摩擦。对给定厚度 h 求
-div(2hμ sym ∇u) + h∇p = hf，div(h u) = 0。单元体积为投影面积乘 h。
在公共边按两个中心到该边的垂距线性插值厚度，保证两侧使用同一流量。
适合沿面缓变的厚度。突变处采用上述插值近似，不描述台阶回流、薄隙
润滑阻力或厚度方向剪切。需要这些效应时应解析厚度方向的三维结构。

速度在边上、压力与黏度在单元内，与 Stokes3DOperator 共用梯度重构和稀疏
直接求解器，适用于中小网格。等厚时对应三维单层直棱柱的 depth=np.inf。
原 Stokes2DOperator 继续提供规则矩形 MAC 交错网格接口与原有数值结果。

算子只读拓扑和坐标，不更改模型。调用方负责步长、混合黏度、输运和时间记账。
失败时不推进状态。示例见 zmlx/demos/operators/stokes2d_mesh.py。运行
python -m unittest zmlx.demos.operators.test_stokes2d_mesh，检验静水压、
变厚度收支、流量方向及单层无限厚度与二维速度的相符性（绝对误差 < 1e-10）。

可指定 solver='minres' 求解混合系统。规则网格常黏度优先用 'schur'，
变黏度可用 'minres_dst' 加速，几何限制与 'schur' 相同。
大规模规则网格可用 stokes_box 跳过 Mesh3 的几何预处理。实测见
zmlx/verifications/flow/stokes/ReadMe.md，对照见 demos/operators/test_stokes_solvers.py。

Created by Codex, 2026-12-26
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np

from zmlx.exts import Mesh3, Seepage, SeepageMesh
from zmlx.exts._dll import core
from zmlx.exts._mesh import _raw_mesh3
from zmlx.operators._stokes import _Discretization, _cell_order, _connected, _face_order, _values

__all__ = ['Stokes2DMeshOperator', 'Stokes2DMeshResult']


@dataclass(frozen=True)
class Stokes2DMeshResult:
    """速度为 XY 两分量向量，标量按对应的模型编号排列。

    Attributes:
        velocity: Cell 中心的重构速度 [m/s]。
        p: Cell 压力 [Pa]，体积加权均值为零。
        q: Seepage 内部 Face 流量 [m³/s]，正号由第一个 Cell 流向第二个。
        divergence: Cell 净流出量除以体积 [1/s]，即 div(h u)/h。
        link_velocity: 按 Mesh3.Link 编号排列的速度 [m/s]，孤立边填零。
    """

    velocity: np.ndarray
    p: np.ndarray
    q: np.ndarray
    divergence: np.ndarray
    link_velocity: np.ndarray


def _geometry(mesh):
    """由 XY 投影得到边中点、长度法向量、单元中心和有向邻接。

    Created by Codex, 2026-12-26
    Modified by WorkBuddy, 2026-12-26: 拓扑改用内核裸函数一次性读出、面的投影
        校验向量化；合法网格的返回值与原逐元素实现一致。
    """
    if not isinstance(mesh, Mesh3):
        raise TypeError('mesh 须为 Mesh3')
    raw = _raw_mesh3()
    handle = mesh.handle
    n = int(raw['face_number'](handle))
    m = int(raw['link_number'](handle))
    if raw['body_number'](handle) or n < 2:
        raise ValueError('需要无 Body、至少两个 Face 的二维 Mesh3')
    n_node = int(raw['node_number'](handle))
    nodes = np.empty((n_node, 3))
    for i in range(n_node):
        nodes[i, 0] = raw['node_pos'](handle, i, 0)
        nodes[i, 1] = raw['node_pos'](handle, i, 1)
        nodes[i, 2] = raw['node_pos'](handle, i, 2)
    if not np.isfinite(nodes[:, :2]).all():
        raise ValueError('XY 坐标须有限')

    face_nodes = []
    face_links = []
    for i in range(n):
        k = int(raw['face_node_number'](handle, i))
        face_nodes.append([int(raw['face_node_id'](handle, i, j)) for j in range(k)])
        kl = int(raw['face_link_number'](handle, i))
        face_links.append([int(raw['face_link_id'](handle, i, j)) for j in range(kl)])

    la = np.full(m, -1, dtype=int)
    lb = np.full(m, -1, dtype=int)
    owners = np.full((m, 2), -1, dtype=int)
    for i in range(m):
        nf = int(raw['link_face_number'](handle, i))
        if not nf:
            continue
        fs = [int(raw['link_face_id'](handle, i, j)) for j in range(nf)]
        if nf > 2 or len(set(fs)) != nf:
            raise ValueError(f'Link {i} 的相邻面非法')
        owners[i, :nf] = fs
        la[i] = int(raw['link_node_id'](handle, i, 0))
        lb[i] = int(raw['link_node_id'](handle, i, 1))
    core.check_error()

    # 单元中心 = 顶点坐标按 Face.nodes 顺序的算术平均（与 Face.pos 的加法顺序相同）
    centers = np.empty((n, 2))
    for i, ns in enumerate(face_nodes):
        if not ns:
            raise ValueError(f'Face {i} 投影退化、非凸或相邻面位于 Link 同侧')
        x = y = z = 0.
        for j in ns:
            x += nodes[j, 0]
            y += nodes[j, 1]
            z += nodes[j, 2]
        centers[i] = (x / len(ns), y / len(ns))

    used = la >= 0
    points, areas = np.zeros((m, 2)), np.zeros((m, 2))
    a = nodes[la[used], :2]
    b = nodes[lb[used], :2]
    points[used] = (a + b) / 2
    d = b - a
    areas[used] = np.stack([d[:, 1], -d[:, 0]], axis=1)
    sgn = np.einsum('ij,ij->i', points[used] - centers[owners[used, 0]], areas[used])
    areas[np.flatnonzero(used)[sgn < 0]] *= -1

    # 逐面投影校验（向量化）：环上 Link 与节点按环序一一对应
    K = max(max(len(fs) for fs in face_links), max(len(ns) for ns in face_nodes))
    lr = np.full((n, K), -1, dtype=int)
    nr = np.full((n, K), -1, dtype=int)
    for i in range(n):
        lr[i, :len(face_links[i])] = face_links[i]
        nr[i, :len(face_nodes[i])] = face_nodes[i]
    lv = lr >= 0
    nv = nr >= 0
    li = np.where(lv, lr, 0)
    ni = np.where(nv, nr, 0)
    own = (owners[li, 0] == np.arange(n)[:, None])[:, :, None]
    outward = np.where(lv[:, :, None], np.where(own, areas[li], -areas[li]), 0.)
    offsets = np.einsum('nkj,nkj->nk', points[li] - centers[:, None, :], outward)
    offsets = np.where(lv, offsets, np.inf)
    xs = np.where(nv[:, :, None], nodes[ni, :2] - centers[:, None, :], 0.)
    tol = 1.e-12 * np.max(np.sum(xs * xs, axis=2), axis=1)
    dist = np.einsum('nkj,nlj->nkl', xs, outward) - offsets[:, None, :]
    dist = np.where(nv[:, :, None] & lv[:, None, :], dist, -np.inf)
    count = (np.abs(dist) <= tol[:, None, None]).sum(axis=1)
    bad = (offsets.min(axis=1) <= tol) | (dist.max(axis=(1, 2)) > tol) | ((count != 2) & lv).any(axis=1)
    if bad.any():
        raise ValueError(f'Face {int(np.flatnonzero(bad)[0])} 投影退化、非凸或相邻面位于 Link 同侧')

    _connected(owners, n)
    return centers, owners, points, areas, face_links


class Stokes2DMeshOperator:
    """二维封闭域算子，可从已有模型匹配编号，也可先生成配套的 SeepageMesh。

    Attributes:
        mesh_face_ids: 每个 Cell 对应的 Mesh3.Face 编号。
        link_ids: 每个内部流动面对应的 Mesh3.Link 编号。
        boundary_ids: 外壁的 Link 编号。
        boundary_centers: 按 boundary_ids 排列的壁面中点 [m]。
        boundary_normals: 外壁单位法向量。
        cell_centers: 按 Cell 排列的 XY 中心 [m]。
        depth: 每个 Cell 的厚度 [m]。
        volumes: 每个 Cell 的几何体积 [m³]。
        face_areas: 每个内部流动面的通流面积 [m²]。
    """

    def __init__(self, mesh: Mesh3, model: Optional[Seepage] = None, *, depth, mesh_face_ids=None):
        """缓存几何和拓扑。厚度变化后须同步修改模型体积、通流面积并重建算子。

        Args:
            mesh: 二维 Mesh3。
            model: 可选 Seepage。省略时 Cell 按 Face 编号、流动面按内部 Link
                编号排列，流量从 Link 的第一个相邻 Face 流向第二个。
            depth: 厚度 [m]，有限正标量或按 Cell 排列的一维数组。
            mesh_face_ids: 显式给出各 Cell 的 Mesh3.Face 编号，默认按 XY 中心匹配。

        Created by Codex, 2026-12-26
        """
        centers, owners, points, areas, cells = _geometry(mesh)
        ids = self.mesh_face_ids = _cell_order(centers, model, mesh_face_ids)
        self._cell_ids = np.argsort(ids)
        self.link_ids, signs = _face_order(model, ids, owners)
        self.depth = _values(depth, (len(ids),), 'depth').copy()
        if np.any(self.depth <= 0):
            raise ValueError('厚度须为正')
        self._system = _Discretization(centers, owners, points, areas, cells, depth=self.depth[self._cell_ids])
        self.cell_centers = centers[ids]
        self.volumes = self._system.volume[ids]
        self._vectors = signs[:, None] * self._system.vectors[self.link_ids]
        self.face_areas = np.linalg.norm(self._vectors, axis=1)
        self._ends = self._cell_ids[owners[self.link_ids]]
        self._ends[signs < 0] = self._ends[signs < 0, ::-1]
        self.boundary_ids = np.flatnonzero((owners[:, 0] >= 0) & (owners[:, 1] < 0))
        self.boundary_centers = points[self.boundary_ids]
        normals = areas[self.boundary_ids]
        self.boundary_normals = normals / np.linalg.norm(normals, axis=1)[:, None]

    def create_seepage_mesh(self) -> SeepageMesh:
        """以相同顺序和方向返回配套网格，Cell 的 z 坐标为零。

        Created by Codex, 2026-12-26
        """
        mesh = SeepageMesh()
        for (x, y), volume in zip(self.cell_centers, self.volumes):
            mesh.add_cell(pos=(x, y, 0.), vol=volume)
        for (a, b), area in zip(self._ends, self.face_areas):
            distance = np.linalg.norm(self.cell_centers[b] - self.cell_centers[a])
            mesh.add_face(mesh.get_cell(int(a)), mesh.get_cell(int(b)), dist=distance, area=area)
        return mesh

    def __call__(self, viscosity, *, force=(0., 0.), wall_velocity=(0., 0.),
                 solver='direct', rtol=1.e-10, maxiter=1000, info=None) -> Stokes2DMeshResult:
        """求解当前稳态，结果 q 可直接传给同一拓扑的 model.transport。

        Args:
            viscosity: 动力黏度 [Pa·s]，正标量或按 Cell 排列的一维数组。
            force: 体积力 [N/m³]，常向量或按 Cell 排列的 XY 向量。
            wall_velocity: 各边的切向壁速 [m/s]，按 boundary_ids 排列，默认静止。
            solver: 默认 direct 稀疏 LU。minres 用速度对角和压力质量预条件，允许变黏度。
                minres_dst 用参考黏度的正弦变换速度预条件，支持变黏度，
                网格及厚度限制同 schur。
                schur（共轭梯度）与 uzawa（定步）只用于沿坐标轴完整均匀的常黏度
                矩形网格，要求等厚。
            rtol: 相对残差目标，MINRES 检查缩放后的联立系统，压力迭代检查 Schur 补。
            maxiter: 最大迭代次数，未达到目标抛出 RuntimeError。直接法不使用迭代参数。
            info: 可选字典，记录 solver、iterations、relative_residual 和 converged。

        Created by Codex, 2026-12-26
        Modified by Codex, 2026-12-26: 增加 solver、迭代容差、步数上限与诊断参数。
        Modified by Codex, 2026-12-26: 注明 minres_dst 的物性与几何适用范围。
        """
        ids = self.mesh_face_ids
        mu = _values(viscosity, (len(ids),), 'viscosity')
        if np.any(mu <= 0):
            raise ValueError('动力黏度必须为正')
        force = _values(force, (len(ids), 2), 'force')
        wall = _values(wall_velocity, self.boundary_normals.shape, 'wall_velocity')
        normal = np.sum(wall * self.boundary_normals, axis=1)
        if np.any(abs(normal) > 1.e-10 * np.linalg.norm(wall, axis=1)):
            raise ValueError('不透流壁的速度须与壁面相切')
        wall = wall - normal[:, None] * self.boundary_normals
        v, p, u, div = self._system.solve(mu[self._cell_ids], force[self._cell_ids], self.boundary_ids, wall,
                                         solver=solver, rtol=rtol, maxiter=maxiter, info=info)
        q = np.einsum('ij,ij->i', u[self.link_ids], self._vectors)
        return Stokes2DMeshResult(v[ids], p[ids], q, div[ids], u)
