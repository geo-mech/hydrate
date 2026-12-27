"""基于 Mesh3 共形体网格的三维不可压缩变黏度 Stokes 算子。

求解 -div(2μ sym ∇u) + ∇p = f，div u = 0。稳态牛顿流体，无惯性。
每个面共享一个三分量平均速度，每个体一个常压力。由有向面积向量重构
单元梯度，对面值与仿射重构之差施加稳定项。每体对平移取加权最小二乘，
面权重为面积除以体中心到该面的距离。散度直接使用面体积通量。
默认用稀疏直接法解速度和压力，适合中小规模问题。坐标单位 m。

网格须为单个连通的封闭流域，凸体以完整的平面凸多边形共面相邻，无悬挂面、
重叠或裂缝。可用四面体、三棱柱、四棱锥、平面六面体及满足上述条件的混合网格。
五面体可用 Mesh3.add_body5 构造。只按拓扑认定共享面，不自动合并位置相同的面，也不做全局几何相交检测。仅属于一个
体的面为不透流壁，可指定切向速度。无所属体的面忽略。

单层直棱柱可令 depth=np.inf 忽略端盖阻力，或令 depth=1.e10 保留极小的
端盖阻力。这是有效壁间距，流量仍对应 Mesh3 中的实际截面。端盖在无限
厚度模式下仅作为截面标记，返回相邻单元的面内速度。初始化后复用几何与编号映射。算子不读写流体或压力属性，不修改模型，
失败时不推进状态。逐步更新混合黏度、选择步长、输运和时间记账由调用方负责::

    op = Stokes3DOperator(mesh, model)
    wall = np.zeros_like(op.boundary_centers)
    wall[op.boundary_normals[:, 2] > 0.999999, 0] = 0.001
    field = op(mu, wall_velocity=wall)
    report = model.transport(dt, q=field.q)

同一步不要再执行达西流动。示例见 zmlx/demos/operators/stokes3d.py。
运行 python -m unittest zmlx.demos.operators.test_stokes3d 检验静水压、
变黏度制造解加密收敛、网格与面方向映射及两相质量守恒（相对误差 < 1e-10）。

可指定 solver='minres' 求解混合系统。规则网格常黏度优先用 'schur'，
变黏度可用 'minres_dst' 加速，几何限制与 'schur' 相同。
大规模规则网格可用 stokes_box 跳过 Mesh3 的几何预处理。实测见
zmlx/verifications/flow/stokes/ReadMe.md，对照见 demos/operators/test_stokes_solvers.py。

Created by Codex, 2026-12-26
"""

from dataclasses import dataclass
from typing import Optional

import numpy as np

from zmlx.exts import Mesh3, Seepage
from zmlx.exts._dll import core
from zmlx.exts._mesh import _raw_mesh3
from zmlx.operators._stokes import _Discretization, _cell_order, _connected, _face_order, _values

__all__ = ['Stokes3DOperator', 'Stokes3DResult']


@dataclass(frozen=True)
class Stokes3DResult:
    """返回独立数组。标量按下标排列，向量最后一维为 x、y、z。

    Attributes:
        velocity: Cell 中心重构速度 [m/s]。
        p: Cell 压力 [Pa]，体积加权均值为零。
        q: Seepage 内部 Face 流量 [m³/s]，正号由第一个 Cell 流向第二个。
        divergence: Cell 净流出量除以体积 [1/s]。
        face_velocity: 按 Mesh3.Face 编号排列的平均速度 [m/s]，孤立面填零。
    """

    velocity: np.ndarray
    p: np.ndarray
    q: np.ndarray
    divergence: np.ndarray
    face_velocity: np.ndarray


def _polygons(nodes, ring, kappa, used):
    """批量计算各面的面积向量与形心，并检查退化与平面凸性。

    Created by WorkBuddy, 2026-12-26
    """
    m, K = ring.shape
    v = nodes[np.where(ring >= 0, ring, 0)]
    valid = ring >= 0
    origin = v[:, 0, :]
    x = np.where(valid[:, :, None], v - origin[:, None, :], 0.)
    cross = np.cross(x[:, 1:K - 1, :], x[:, 2:K, :]) if K >= 3 else np.zeros((m, 0, 3))
    area = cross.sum(axis=1) * 0.5
    norm = np.linalg.norm(area, axis=1)
    bad = used & (norm == 0)
    if bad.any():
        raise ValueError(f'Mesh3 面 {int(np.flatnonzero(bad)[0])} 退化')
    normal = np.zeros_like(area)
    ok = norm > 0
    normal[ok] = area[ok] / norm[ok, None]
    size = np.linalg.norm(x, axis=2).max(axis=1)
    planar = np.einsum('mkj,mj->mk', x, normal)
    cols = np.arange(K)[None, :]
    nxt = (cols + 1) % np.maximum(kappa, 1)[:, None]
    edges = np.empty_like(x)
    for j in range(K):
        edges[:, j] = x[:, (j + 1) % K] - x[:, j]
    edges_next = np.take_along_axis(edges, nxt[:, :, None].repeat(3, axis=2), axis=1)
    turns = np.einsum('mkj,mj->mk', np.cross(edges, edges_next), normal)
    lengths = np.linalg.norm(edges, axis=2)
    lengths_next = np.take_along_axis(lengths, nxt, axis=1)
    viol_turn = (turns <= 1.e-12 * lengths * lengths_next) & (cols < kappa[:, None])
    planar_viol = (np.abs(planar) > 1.e-9 * size[:, None]) & valid
    bad = used & (planar_viol.any(axis=1) | viol_turn.any(axis=1))
    if bad.any():
        raise ValueError(f'Mesh3 面 {int(np.flatnonzero(bad)[0])} 须为平面凸多边形')
    w = np.einsum('mkj,mj->mk', cross, normal)
    pair = x[:, 1:K - 1, :] + x[:, 2:K, :]
    center = origin + np.einsum('mk,mkj->mj', w, pair) / (6 * np.where(ok, norm, 1.))[:, None]
    points = np.where(used[:, None], center, 0.)
    areas = np.where(used[:, None], area, 0.)
    return points, areas


def _geometry(mesh):
    """读取 Mesh3，面向量由首个体指向邻体或外部，检查局部闭合及连通性。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 按各面的法向跨度检查凸性，复用共用连通性检查。
    Modified by WorkBuddy, 2026-12-26: 拓扑改用内核裸函数一次性读出、面与体的几何
        校验向量化；合法网格的返回值与原逐元素实现一致，10 万格三维初始化约快 10 倍。
    """
    if not isinstance(mesh, Mesh3):
        raise TypeError('mesh 须为 Mesh3')
    raw = _raw_mesh3()
    handle = mesh.handle
    n_body = int(raw['body_number'](handle))
    if n_body < 2:
        raise ValueError('需要至少两个共面的 Body')
    m = int(raw['face_number'](handle))
    if m == 0:
        raise ValueError('Body 0 未闭合')
    n_node = int(raw['node_number'](handle))
    nodes = np.empty((n_node, 3))
    for i in range(n_node):
        nodes[i, 0] = raw['node_pos'](handle, i, 0)
        nodes[i, 1] = raw['node_pos'](handle, i, 1)
        nodes[i, 2] = raw['node_pos'](handle, i, 2)
    if not np.isfinite(nodes).all():
        raise ValueError('网格坐标须有限')

    kappa = np.empty(m, dtype=int)
    rings = []
    owners = np.full((m, 2), -1, dtype=int)
    for i in range(m):
        k = int(raw['face_node_number'](handle, i))
        kappa[i] = k
        rings.append([int(raw['face_node_id'](handle, i, j)) for j in range(k)])
        nb = int(raw['face_body_number'](handle, i))
        if nb:
            bodies = [int(raw['face_body_id'](handle, i, j)) for j in range(nb)]
            if nb > 2 or len(set(bodies)) != nb:
                raise ValueError(f'面 {i} 的 Body 邻接关系非法')
            owners[i, :nb] = bodies

    body_faces = []
    body_nodes = []
    for b in range(n_body):
        nf = int(raw['body_face_number'](handle, b))
        body_faces.append([int(raw['body_face_id'](handle, b, j)) for j in range(nf)])
        nn = int(raw['body_node_number'](handle, b))
        body_nodes.append([int(raw['body_node_id'](handle, b, j)) for j in range(nn)])
    core.check_error()

    # 体中心 = 节点坐标按 Nodes 顺序的算术平均（与 Body.pos 的加法顺序相同）
    centers = np.empty((n_body, 3))
    for k, ns in enumerate(body_nodes):
        if not ns:
            raise ValueError(f'Body {k} 未闭合')
        x = y = z = 0.
        for j in ns:
            x += nodes[j, 0]
            y += nodes[j, 1]
            z += nodes[j, 2]
        centers[k] = (x / len(ns), y / len(ns), z / len(ns))

    K = int(kappa.max())
    ring = np.full((m, K), -1, dtype=int)
    for i, r in enumerate(rings):
        ring[i, :len(r)] = r
    used = owners[:, 0] >= 0
    points, areas = _polygons(nodes, ring, kappa, used)
    sign = np.einsum('ij,ij->i', points[used] - centers[owners[used, 0]], areas[used])
    areas[np.flatnonzero(used)[sign < 0]] *= -1

    n_f = max(len(fs) for fs in body_faces)
    n_n = max(len(ns) for ns in body_nodes)
    bf = np.full((n_body, n_f), -1, dtype=int)
    bn = np.full((n_body, n_n), -1, dtype=int)
    for k in range(n_body):
        bf[k, :len(body_faces[k])] = body_faces[k]
        bn[k, :len(body_nodes[k])] = body_nodes[k]
    bf_ok = bf >= 0
    bn_ok = bn >= 0

    # 闭合：把每体的全部边编码后排序，要求恰好两两成对且不出现三连
    big = np.iinfo(np.int64).max
    cols = np.arange(K)[None, :]
    valid_edge = cols < kappa[:, None]
    ring_nxt = np.take_along_axis(ring, (cols + 1) % np.maximum(kappa, 1)[:, None], axis=1)
    lo = np.minimum(ring, ring_nxt).astype(np.int64)
    hi = np.maximum(ring, ring_nxt).astype(np.int64)
    eid = np.where(valid_edge, lo * n_node + hi, big)
    e_body = np.where(bf_ok[:, :, None], eid[np.where(bf_ok, bf, 0)], big)
    E = np.sort(e_body.reshape(n_body, n_f * K), axis=1)
    if E.shape[1] % 2:
        E = np.concatenate([E, np.full((n_body, 1), big, dtype=np.int64)], axis=1)
    half = E.shape[1] // 2
    bad = bf_ok.sum(axis=1) < 4
    if half:
        first, second = E[:, 0::2], E[:, 1::2]
        bad |= (first != second).any(axis=1)
        if half > 1:
            # 哨兵 big 会成串出现，不算「同一边出现三次」
            repeated = (second[:, :half - 1] == first[:, 1:]) & (first[:, 1:] != big)
            bad |= repeated.any(axis=1)
    if bad.any():
        raise ValueError(f'Body {int(np.flatnonzero(bad)[0])} 未闭合')

    # 凸性：外向面积、法向与节点投影，逐体批量算
    face_out = np.zeros((n_body, n_f, 3))
    r = np.zeros((n_body, n_f, 3))
    for k in range(n_body):
        fs = bf[k, bf_ok[k]]
        face_out[k, :len(fs)] = np.where((owners[fs, 0] == k)[:, None], areas[fs], -areas[fs])
        r[k, :len(fs)] = points[fs] - centers[k]
    nrm = np.linalg.norm(face_out, axis=2)
    normal = np.zeros_like(face_out)
    ok = bf_ok & (nrm > 0)
    normal[ok] = face_out[ok] / nrm[ok, None]
    d = np.einsum('kfj,kfj->kf', normal, r)
    xrel = np.zeros((n_body, n_n, 3))
    for k in range(n_body):
        ns = bn[k, bn_ok[k]]
        xrel[k, :len(ns)] = nodes[ns] - centers[k]
        if 0 < len(ns) < n_n:
            xrel[k, len(ns):] = xrel[k, 0]
    projected = np.einsum('knj,kfj->knf', xrel, normal)
    span = projected.max(axis=1) - projected.min(axis=1)
    bad = bf_ok & ((d <= 1.e-10 * span) |
                   ((projected - d[:, None, :]) > 1.e-9 * span[:, None, :]).any(axis=1))
    if bad.any():
        raise ValueError(f'Body {int(np.flatnonzero(bad)[0])} 退化、非凸或邻体位于面的同侧')

    _connected(owners, n_body)
    return centers, owners, points, areas, [list(fs) for fs in body_faces]


def _layer_weights(centers, owners, points, areas, cells, axis, depth):
    """只改变静止端盖对面内速度的阻力，通量换算保留网格的实际厚度。

    Created by Codex, 2026-12-26
    """
    if not isinstance(axis, (int, np.integer)) or axis not in (0, 1, 2) or not depth > 0.:
        raise ValueError('depth_axis 应为 0、1 或 2，depth 应为正数或正无穷')
    used = owners[:, 0] >= 0
    norms = np.linalg.norm(areas, axis=1)
    caps = used & (np.linalg.norm(np.delete(areas, axis, axis=1), axis=1) <= 1.e-12 * norms)
    sides = used & ~caps
    if np.any(owners[caps, 1] >= 0) or np.any(abs(areas[sides, axis]) > 1.e-12 * norms[sides]):
        raise ValueError('depth 仅支持沿指定坐标轴直拉伸的单层网格')
    if any(np.count_nonzero(caps[faces]) != 2 for faces in cells):
        raise ValueError('每个 Body 必须具有两个垂直于厚度方向的端盖')
    h = np.ptp(points[caps, axis])
    if not h > 0 or np.ptp(centers[:, axis]) > 1.e-10 * h:
        raise ValueError('单层网格端盖间距必须一致')
    # 静止端盖速度为零，切向梯度和体积守恒只涉及侧面。
    # 端盖稳定项的 A/d 除以厚度后正比于 1/H²。
    weights = np.ones(len(areas))
    weights[caps] = (h / depth) ** 2
    return weights, caps


class Stokes3DOperator:
    """在固定的 Mesh3 上重复求解，改动几何、连接或编号后须重新初始化。

    Attributes:
        body_ids: 各 Cell 对应的 Mesh3.Body 编号。
        face_ids: 各 Seepage.Face 对应的 Mesh3.Face 编号。
        cell_centers: 按 Cell 排列的 Body 中心 [m]。
        volumes: 按 Cell 排列的几何体积 [m³]。
        boundary_ids: 外壁在 Mesh3 中的面编号。
        boundary_centers: 按 boundary_ids 排列的面形心 [m]。
        boundary_normals: 按 boundary_ids 排列的外法向单位向量。
    """

    def __init__(self, mesh: Mesh3, model: Optional[Seepage] = None, *, body_ids=None,
                 depth=None, depth_axis=2):
        """只读网格及可选的模型拓扑。

        Args:
            mesh: 完整体网格，须包含外壁。
            model: 若省略，输入输出采用 SeepageMesh.from_mesh3 的顺序与方向。
            body_ids: 每个 Cell 的 Body 编号，默认按中心匹配。显式提供时
                不再检查坐标，仍逐面验证邻接，物理几何始终取自 mesh。

            depth: 可选单层直棱柱的有效壁间距 [m]。默认按网格求完整三维解。
                指定有限正值时保留两静止端盖的单层离散阻力。np.inf 取面内
                流动极限，不再计端盖阻力。两者均按原网格几何厚度返回 q 和
                volumes，避免与输运时的流体体积不一致。
            depth_axis: 厚度轴，0、1、2 分别为 x、y、z。仅在指定 depth 时使用。

        Created by Codex, 2026-12-26
        Modified by Codex, 2026-12-26: 增加单层棱柱有效壁间距及无限厚度极限。
        """
        centers, owners, points, areas, cells = _geometry(mesh)
        self.body_ids = _cell_order(centers, model, body_ids)
        self._cell_ids = np.argsort(self.body_ids)
        self.face_ids, signs = _face_order(model, self.body_ids, owners)
        self._vectors = signs[:, None] * areas[self.face_ids]
        self.boundary_ids = np.flatnonzero((owners[:, 0] >= 0) & (owners[:, 1] < 0))
        self.boundary_centers = points[self.boundary_ids]
        normals = areas[self.boundary_ids]
        self.boundary_normals = normals / np.linalg.norm(normals, axis=1)[:, None]
        self.cell_centers = centers[self.body_ids]
        self.depth = None if depth is None else float(depth)
        self.depth_axis = depth_axis
        weights = None
        if self.depth is not None:
            weights, caps = _layer_weights(centers, owners, points, areas, cells, depth_axis, self.depth)
            self._caps = caps[self.boundary_ids]
            self._cap_owners = owners[caps, 0]
        self._system = _Discretization(centers, owners, points, areas, cells, weights=weights)
        self.volumes = self._system.volume[self.body_ids]

    def __call__(self, viscosity, *, force=(0., 0., 0.), wall_velocity=(0., 0., 0.),
                 solver='direct', rtol=1.e-10, maxiter=1000, info=None) -> Stokes3DResult:
        """根据当前动力黏度、体积力和壁速求稳态流场。

        Args:
            viscosity: 正动力黏度 [Pa·s]，标量或按 Cell 排列的一维数组。
            force: 体积力 [N/m³]，三分量常向量或每个 Cell 一个三分量向量。
            wall_velocity: 不透流壁上的切向速度 [m/s]，默认静止。按
                boundary_ids 排列，每行一个三分量向量。
            solver: 默认 direct 稀疏 LU。minres 用速度对角和压力质量预条件，允许变黏度。
                minres_dst 用参考黏度的正弦变换速度预条件，支持变黏度，
                网格及厚度限制同 schur。
                schur（共轭梯度）与 uzawa（定步）只用于沿坐标轴完整均匀的常黏度
                长方体网格，不能设置有效壁间距 depth。
            rtol: 相对残差目标，MINRES 检查缩放后的联立系统，压力迭代检查 Schur 补。
            maxiter: 最大迭代次数，未达到目标抛出 RuntimeError。直接法不使用迭代参数。
            info: 可选字典，记录 solver、iterations、relative_residual 和 converged。

        Returns:
            Stokes3DResult，q 可直接传给同一拓扑的 model.transport。

        Created by Codex, 2026-12-26
        Modified by Codex, 2026-12-26: 单层模式检查面内载荷，无限厚度时端盖返回体中心速度。
        Modified by Codex, 2026-12-26: 增加 solver、迭代容差、步数上限与诊断参数。
        Modified by Codex, 2026-12-26: 注明 minres_dst 的物性与几何适用范围。
        """
        ids = self.body_ids
        mu = _values(viscosity, (len(ids),), 'viscosity')
        if np.any(mu <= 0):
            raise ValueError('动力黏度必须为正')
        f = _values(force, (len(ids), 3), 'force')
        wall = _values(wall_velocity, self.boundary_normals.shape, 'wall_velocity')
        if self.depth is not None:
            if np.any(f[:, self.depth_axis]) or np.any(wall[:, self.depth_axis]) or np.any(wall[self._caps]):
                raise ValueError('指定 depth 时须使用面内体积力和壁速，两个端盖须静止')
        normal = np.sum(wall * self.boundary_normals, axis=1)
        if np.any(abs(normal) > 1.e-10 * np.linalg.norm(wall, axis=1)):
            raise ValueError('不透流壁的速度须与壁面相切')
        wall = wall - normal[:, None] * self.boundary_normals
        v, p, u, div = self._system.solve(mu[self._cell_ids], f[self._cell_ids], self.boundary_ids, wall,
                                         solver=solver, rtol=rtol, maxiter=maxiter, info=info)
        if self.depth == np.inf:
            u[self.boundary_ids[self._caps]] = v[self._cap_owners]
        q = np.einsum('ij,ij->i', u[self.face_ids], self._vectors)
        return Stokes3DResult(v[ids], p[ids], q, div[ids], u)
