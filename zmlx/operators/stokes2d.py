"""规则矩形网格上的二维不可压缩变黏度 Stokes 流。

稳态牛顿流体满足 -div[μ(∇u + ∇uᵀ)] + ∇p = f、div u = 0。四壁不透流，
底壁和侧壁无滑移，顶壁可以水平移动。忽略惯性、表面张力和相间滑移。
采用 MAC 交错网格，压力及动力黏度在单元中心，法向速度在面中心。
法向应变在中心计算，剪切应变在角点计算，角点黏度取相邻单元的调和平均。
默认用 SciPy 稀疏直接法解速度和压力，适用于中小规模网格。变黏度可选
solver='minres'，常黏度大网格优先用 solver='schur'。选择示例见
zmlx.demos.operators.stokes_solvers，规模实测见 zmlx/verifications/flow/stokes/ReadMe.md。

``solve_stokes_2d`` 只依赖数组。``Stokes2DOperator`` 读取单层 XY Seepage 网格
的坐标和连接关系，按 Face 顺序给出有符号流量。算子不修改模型，求解失败时
不会推进状态。调用方负责混合黏度、步长、输运及时间记账，例如::

    op = Stokes2DOperator(model, depth=0.001)
    field = op(mu, lid_velocity=0.001)  # mu 按 Cell 顺序，每步重新计算
    report = model.transport(dt=dt, q=field.q)

同一步不要再做达西流动迭代。示例见 ``zmlx/demos/operators/stokes2d.py``。
运行 ``python -m unittest zmlx.demos.operators.test_stokes2d`` 检验静水压、
变黏度制造解的网格收敛（速度误差至少下降 3 倍）及两相守恒（相对误差 ≤ 1e-10）。

Created by Codex, 2026-12-25
"""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

from zmlx.exts import Seepage
from zmlx.operators._stokes_solvers import block_minres, direct_report, mac_inverse, mac_schur, options

__all__ = ['Stokes2DOperator', 'Stokes2DResult', 'solve_stokes_2d']


@dataclass(frozen=True)
class Stokes2DResult:
    """网格数组按 [y, x] 排列，原点在左下角，速度正向为 +x 和 +y。

    Attributes:
        u: 竖直面 x 速度 [m/s]，形状 (ny, nx+1)。
        v: 水平面 y 速度 [m/s]，形状 (ny+1, nx)。
        p: 中心相对压力 [Pa]，形状 (ny, nx)，全域均值为零。
        q: 各 Face 总体积流量 [m³/s]，从第 0 个 Cell 流向第 1 个为正。
    """

    u: np.ndarray
    v: np.ndarray
    p: np.ndarray
    q: np.ndarray


def _differences(n, h):
    """返回内面到中心、中心到含边界面的一阶差分矩阵和内面补零矩阵。

    Created by Codex, 2026-12-25
    """
    extend = sparse.eye(n + 1, n - 1, k=-1, format='csr')
    diff = sparse.diags([-1., 1.], [0, 1], shape=(n, n + 1), format='csr') / h
    # 壁面到第一个中心的距离是半个网格间距。
    wall = sparse.diags(np.r_[2., np.ones(n - 1), 2.])
    return diff @ extend, -wall @ diff.T, extend


@lru_cache(maxsize=4)
def _operators(nx, ny, dx, dy):
    """缓存仅由网格确定的应变和散度矩阵，未知量按 u 内面、v 内面排列。

    Created by Codex, 2026-12-25
    """
    gx, tx, ex = _differences(nx, dx)
    gy, ty, ey = _differences(ny, dy)
    ux = sparse.kron(sparse.eye(ny), gx)
    vy = sparse.kron(gy, sparse.eye(nx))
    shear = sparse.hstack([sparse.kron(ty, ex), sparse.kron(ey, tx)])
    strain = sparse.vstack([sparse.block_diag([ux, vy]), shear], format='csr')
    div = sparse.hstack([ux, vy], format='csr')
    return strain, div


def solve_stokes_2d(viscosity, *, dx, dy, lid_velocity=0., force_x=0., force_y=0.,
                    solver='direct', rtol=1.e-10, maxiter=1000, info=None):
    """求解一个矩形腔体的稳态流场，返回交错速度 u、v 和零均值压力 p。

    Args:
        viscosity: 单元动力黏度 [Pa·s]，正数数组 (ny, nx)，两方向至少各 2 格。
        dx: x 方向单元宽度 [m]。
        dy: y 方向单元高度 [m]。
        lid_velocity: 顶盖向右速度 [m/s]，可为负。
        force_x: x 方向单位体积力 [N/m³]，标量或 (ny, nx) 中心值。
        force_y: y 方向单位体积力 [N/m³]，同上。
        solver: direct 保留原稀疏直接法。minres 为正弦变换预条件迭代法，
            支持变黏度。schur 和 uzawa 仅限常黏度，分别用 CG 和定步迭代解压力。
        rtol: 迭代残差相对容差。minres 检查缩放后的全系统，压力法检查压力方程。
        maxiter: 最大迭代次数，超限且未收敛抛出 RuntimeError。
        info: 可选字典，写入 solver、iterations、relative_residual 和 converged。

    Returns:
        (u, v, p)，单位和形状见 Stokes2DResult。

    Created by Codex, 2026-12-25
    Modified by Codex, 2026-12-26: 增加迭代法选择与残差检查，保留直接法默认路径。
    """
    options(solver, rtol, maxiter, info)
    mu = np.asarray(viscosity, dtype=float)
    if mu.ndim != 2 or min(mu.shape) < 2 or not np.isfinite(mu).all() or np.any(mu <= 0):
        raise ValueError('viscosity 必须是至少 2×2 的有限正数矩阵')
    dx, dy, lid_velocity = float(dx), float(dy), float(lid_velocity)
    if not np.isfinite([dx, dy, lid_velocity]).all() or min(dx, dy) <= 0:
        raise ValueError('网格间距须为有限正数，顶壁速度须有限')
    ny, nx = mu.shape
    loads = [np.asarray(f, dtype=float) for f in (force_x, force_y)]
    if any(f.shape not in ((), mu.shape) or not np.isfinite(f).all() for f in loads):
        raise ValueError('体积力须为有限标量或与黏度同形状的数组')
    fx, fy = (np.broadcast_to(f, mu.shape) for f in loads)

    # 应力散度用离散应变的转置组装，保留变黏度下的交叉导数。
    inv = np.pad(1. / mu, 1, mode='edge')
    corner = 4. / (inv[:-1, :-1] + inv[1:, :-1] + inv[:-1, 1:] + inv[1:, 1:])
    corner[[0, -1], :] *= 0.5
    corner[:, [0, -1]] *= 0.5
    rhs = np.r_[(fx[:, 1:] + fx[:, :-1]).ravel(), (fy[1:] + fy[:-1]).ravel()] / 2
    nu = ny * (nx - 1)
    # 顶边角点的剪切应变含 2(U_lid - u_top)/dy，已在 corner 中计算半权重。
    rhs[nu - nx + 1:nu] += 4 * corner[-1, 1:-1] * lid_velocity / dy**2

    if solver in ('schur', 'uzawa'):
        if np.ptp(mu) != 0:
            raise ValueError('压力迭代只支持常黏度，请使用 minres 或 direct')
        velocity, p = mac_schur(rhs, mu.shape, dx, dy, mu.flat[0], solver, rtol, maxiter, info)
    else:
        strain, div = _operators(nx, ny, dx, dy)
        weights = np.r_[2 * mu.ravel(), 2 * mu.ravel(), corner.ravel()]
        stiffness = strain.T @ sparse.diags(weights) @ strain
        scale = np.median(mu) / min(dx, dy)
        if solver == 'direct':
            # 最后一行连续性方程线性相关。直接法固定最后一个压力。
            constraint = -scale * div[:-1]
            system = sparse.bmat([[stiffness, constraint.T], [constraint, None]], format='csc')
            load = np.r_[rhs, np.zeros(mu.size - 1)]
            solution = spsolve(system, load)
            direct_report(system, solution, load, info)
            p = np.r_[scale * solution[rhs.size:], 0.].reshape(ny, nx)
        else:
            inverse = mac_inverse(nx, ny, dx, dy, np.median(mu))
            solution = block_minres(stiffness, -scale * div, rhs, inverse, mu.ravel() / scale ** 2,
                                    rtol, maxiter, info)
            p = (scale * solution[rhs.size:]).reshape(ny, nx)
        velocity = solution[:rhs.size]
    if not np.isfinite(velocity).all() or not np.isfinite(p).all():
        raise RuntimeError('Stokes 方程未得到有限解')
    u = np.zeros((ny, nx + 1))
    v = np.zeros((ny + 1, nx))
    u[:, 1:-1] = velocity[:nu].reshape(ny, nx - 1)
    v[1:-1, :] = velocity[nu:].reshape(ny - 1, nx)
    return u, v, p - p.mean()


class Stokes2DOperator:
    """将固定 Seepage 网格的 Cell 和 Face 映射到二维交错网格。

    网格必须覆盖整个矩形，每对相邻单元之间恰好一个 Face。坐标或连接改变
    后请重建算子。``cell_ids[j, i]`` 为第 j 行第 i 列的模型单元编号。
    """

    def __init__(self, model: Seepage, *, depth: float):
        """从模型读取网格，depth 为统一的 z 向厚度 [m]。

        Created by Codex, 2026-12-25
        """
        if not isinstance(model, Seepage):
            raise TypeError('model 必须为 Seepage')
        self.depth = float(depth)
        if not np.isfinite(self.depth) or self.depth <= 0:
            raise ValueError('depth 须为有限正数')
        pos = np.array([cell.pos for cell in model.cells])
        if len(pos) < 4 or not np.isfinite(pos).all() or np.ptp(pos[:, 2]) != 0:
            raise ValueError('需要单层 XY 网格')
        self.x, ix = np.unique(pos[:, 0], return_inverse=True)
        self.y, iy = np.unique(pos[:, 1], return_inverse=True)
        nx, ny = len(self.x), len(self.y)
        ids = iy * nx + ix
        if min(nx, ny) < 2 or nx * ny != len(pos) or len(np.unique(ids)) != len(pos):
            raise ValueError('需要完整的矩形网格，两个方向至少各 2 格')
        self.dx, self.dy = np.diff(self.x).mean(), np.diff(self.y).mean()
        if not all(np.allclose(np.diff(a), h, atol=0, rtol=1e-8)
                   for a, h in ((self.x, self.dx), (self.y, self.dy))):
            raise ValueError('各轴方向的网格间距必须均匀')
        self.cell_ids = np.argsort(ids).reshape(ny, nx)

        if model.face_number != ny * (nx - 1) + (ny - 1) * nx:
            raise ValueError('Face 数量与完整矩形网格不符')
        ends = np.array([[cell.index for cell in face.cells] for face in model.faces])
        a, b = ends.T
        di, dj = ix[b] - ix[a], iy[b] - iy[a]
        if np.any(abs(di) + abs(dj) != 1) or len(np.unique(np.sort(ends), axis=0)) != len(ends):
            raise ValueError('Face 必须连接相邻单元且不可重复')
        self._i = np.maximum(ix[a], ix[b])
        self._j = np.maximum(iy[a], iy[b])
        self._area_x = di * self.dy * self.depth
        self._area_y = dj * self.dx * self.depth

    def __call__(self, viscosity, *, lid_velocity=0., force_x=0., force_y=0.,
                 solver='direct', rtol=1.e-10, maxiter=1000, info=None) -> Stokes2DResult:
        """输入按 Cell 顺序的一维黏度 [Pa·s]，返回可用于 model.transport 的流场。

        体积力可以是标量或按 Cell 顺序的一维数组，单位见 solve_stokes_2d。
        顶盖速度单位为 m/s。压力仅随结果返回，不写入模型。
        solver、rtol、maxiter 和 info 的含义与 solve_stokes_2d 相同。

        Created by Codex, 2026-12-25
        Modified by Codex, 2026-12-26: 将求解策略、容差及诊断字典传给 solve_stokes_2d。
        """
        def grid(values):
            """按单元编号重排物理量。

            Created by Codex, 2026-12-25
            """
            values = np.asarray(values, dtype=float)
            if values.ndim == 0:
                return np.full(self.cell_ids.shape, values)
            if values.shape != (self.cell_ids.size,):
                raise ValueError('请提供标量或按 Cell 顺序排列的一维数组')
            return values[self.cell_ids]

        u, v, p = solve_stokes_2d(
            grid(viscosity), dx=self.dx, dy=self.dy, lid_velocity=lid_velocity,
            force_x=grid(force_x), force_y=grid(force_y), solver=solver, rtol=rtol, maxiter=maxiter, info=info,
        )
        q = u[self._j, self._i] * self._area_x + v[self._j, self._i] * self._area_y
        return Stokes2DResult(u, v, p, q)
