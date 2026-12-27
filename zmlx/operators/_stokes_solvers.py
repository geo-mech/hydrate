"""Stokes 线性系统的迭代求解及收敛检查。压力保留常数零空间，最终统一去均值。

Created by Codex, 2026-12-26
"""

from inspect import signature

import numpy as np
from scipy.fft import dst, idst
from scipy.sparse import bmat
from scipy.sparse.linalg import LinearOperator, minres


def options(solver, rtol, maxiter, info, *, mesh=False):
    """清空本次诊断并验证公共参数。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 仅 Mesh3 求解入口接受 minres_dst。
    """
    if info is not None:
        if not isinstance(info, dict):
            raise TypeError('info 应为 dict 或 None')
        info.clear()
        info.update(solver=solver, converged=False)
    methods = ('direct', 'minres', 'schur', 'uzawa')
    if mesh:
        methods += ('minres_dst',)
    if solver not in methods:
        raise ValueError('solver 可选 ' + '、'.join(methods))
    if not (0 < rtol < 1) or not isinstance(maxiter, (int, np.integer)) or maxiter < 1:
        raise ValueError('rtol 必须在 (0, 1) 内，maxiter 须为正整数')


def report(info, iterations, residual, rtol):
    """只接受真实残差达标的迭代结果。

    Created by Codex, 2026-12-26
    """
    ok = bool(np.isfinite(residual) and residual <= rtol)
    if info is not None:
        info.update(iterations=iterations, relative_residual=float(residual), converged=ok)
    if not ok:
        raise RuntimeError(f'Stokes 迭代未收敛，迭代 {iterations} 次，相对残差 {residual:.3e}，目标 {rtol:g}')


def direct_report(matrix, solution, rhs, info):
    """只在调用方请求时复核直接法残差。

    Created by Codex, 2026-12-26
    """
    if info is not None:
        residual = np.linalg.norm(matrix @ solution - rhs) / (np.linalg.norm(rhs) or 1.)
        info.update(iterations=0, relative_residual=float(residual), converged=bool(np.isfinite(residual)))


def block_minres(stiffness, constraint, load, velocity_inverse, pressure_inverse, rtol, maxiter, info):
    """对称块预条件 MINRES。显式复核动量和全部连续性方程，避免仅凭内部停止码接受。

    Created by Codex, 2026-12-26
    """
    n = len(load)
    system = bmat([[stiffness, constraint.T], [constraint, None]], format='csr')
    rhs = np.r_[load, np.zeros(constraint.shape[0])]
    norm = np.linalg.norm(load)
    if norm == 0.:
        report(info, 0, 0., rtol)
        return rhs
    count = 0

    def precondition(x):
        """速度块近似逆和压力质量矩阵逆。

        Created by Codex, 2026-12-26
        """
        return np.concatenate((velocity_inverse(x[:n]), pressure_inverse * x[n:]))

    def check(x):
        """每四步重算残差，收敛时提前结束。

        Created by Codex, 2026-12-26
        """
        nonlocal count
        count += 1
        if count % 4 == 0 and np.linalg.norm(system @ x - rhs) <= rtol * norm:
            raise StopIteration(x)

    pre = LinearOperator(system.shape, matvec=precondition, dtype=float)
    # SciPy 新旧版本分别使用 rtol 和 tol。内部估计与这里要求的原系统残差不同。
    tolerance = 'rtol' if 'rtol' in signature(minres).parameters else 'tol'
    try:
        x, _ = minres(system, rhs, M=pre, maxiter=maxiter, callback=check, **{tolerance: 0.})
    except StopIteration as stop:
        x = stop.value
    report(info, count, np.linalg.norm(system @ x - rhs) / norm, rtol)
    return x


def pressure_solve(apply, rhs, method, viscosity, rtol, maxiter, info):
    """零均值压力子空间上的 Schur 补 CG 或 Uzawa 定步迭代，算子含 1/μ。

    Created by Codex, 2026-12-26
    """
    rhs = rhs - rhs.mean()
    p = np.zeros_like(rhs)
    r = rhs.copy()
    norm = np.linalg.norm(rhs)
    if norm == 0.:
        report(info, 0, 0., rtol)
        return p
    direction = r.copy()
    rr = norm ** 2
    for step in range(1, maxiter + 1):
        product = apply(direction)
        if method == 'schur':
            denom = np.vdot(direction, product)
            if not denom > 0:
                break
            alpha = rr / denom
        else:
            alpha = viscosity
        p += alpha * direction
        r -= alpha * product
        r -= r.mean()
        new = np.vdot(r, r)
        if new <= (rtol * norm) ** 2:
            break
        direction *= new / rr if method == 'schur' else 0.
        direction += r
        rr = new
    p -= p.mean()
    report(info, step, np.linalg.norm(apply(p) - rhs) / norm, rtol)
    return p


def mac_inverse(nx, ny, dx, dy, viscosity):
    """交错网格 Dirichlet 向量拉普拉斯逆。法向用 DST-I，切向半格用 DST-II。

    Created by Codex, 2026-12-26
    """
    ex = (2 / dx * np.sin(np.arange(1, nx + 1) * np.pi / (2 * nx))) ** 2
    ey = (2 / dy * np.sin(np.arange(1, ny + 1) * np.pi / (2 * ny))) ** 2
    eigen = viscosity * (ey[:, None] + ex)
    nu = (nx - 1) * ny

    def invert(rhs):
        """分量独立快速正弦变换。

        Created by Codex, 2026-12-26
        """
        out = np.empty_like(rhs)
        for part, sl, axis in ((slice(None, nu), eigen[:, :-1], 1), (slice(nu, None), eigen[:-1], 0)):
            work = dst(rhs[part].reshape(sl.shape), type=1, axis=axis, norm='ortho')
            work = dst(work, type=2, axis=1 - axis, norm='ortho', overwrite_x=True)
            work /= sl
            work = idst(work, type=2, axis=1 - axis, norm='ortho', overwrite_x=True)
            out[part] = idst(work, type=1, axis=axis, norm='ortho', overwrite_x=True).ravel()
        return out

    return invert


def mac_schur(rhs, shape, dx, dy, viscosity, solver, rtol, maxiter, info):
    """常黏度下散度约束消去 grad div，无需显式组装交错网格矩阵。

    Created by Codex, 2026-12-26
    """
    ny, nx = shape
    nu = (nx - 1) * ny
    inverse = mac_inverse(nx, ny, dx, dy, viscosity)

    def divergence(x):
        """内面速度到单元净流出率。

        Created by Codex, 2026-12-26
        """
        u = x[:nu].reshape(ny, nx - 1) / dx
        v = x[nu:].reshape(ny - 1, nx) / dy
        d = np.zeros(shape)
        d[:, :-1] += u
        d[:, 1:] -= u
        d[:-1] += v
        d[1:] -= v
        return d

    def transpose(p):
        """散度转置，即负梯度。

        Created by Codex, 2026-12-26
        """
        return np.concatenate(((-np.diff(p, axis=1) / dx).ravel(), (-np.diff(p, axis=0) / dy).ravel()))

    p = pressure_solve(lambda x: divergence(inverse(transpose(x))), -divergence(inverse(rhs)),
                       solver, viscosity, rtol, maxiter, info)
    return inverse(rhs + transpose(p)), p
