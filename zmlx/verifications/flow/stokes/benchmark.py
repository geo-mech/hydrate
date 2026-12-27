"""单进程 Stokes 规模测试。每个参数组合用独立进程运行，计时不含模块导入。

命令示例见本目录 ReadMe.md。直接法可能超出可用内存，大网格请使用带内存限制
的驱动程序。计时包含物性与壁速准备、矩阵组装、线性求解及结果恢复。

Created by Codex, 2026-12-26
"""

import argparse
import json
import time

import numpy as np

from zmlx import Mesh3
from zmlx.operators.stokes2d import solve_stokes_2d
from zmlx.operators.stokes2d_mesh import Stokes2DMeshOperator
from zmlx.operators.stokes3d import Stokes3DOperator

SIZES = {
    1000: ((40, 25), (10, 10, 10)),
    10000: ((100, 100), (25, 20, 20)),
    100000: ((400, 250), (50, 50, 40)),
    1000000: ((1000, 1000), (100, 100, 100)),
}


def run(grid, count, solver, variable=False, rtol=1.e-10):
    """单位方腔或立方腔，最后一轴上壁沿 x 以 1 m/s 移动。

    Created by Codex, 2026-12-26
    """
    if variable and grid.startswith('box'):
        raise ValueError('紧凑数组只支持常黏度')
    shape = SIZES[count][int(grid in ('mesh3', 'box3'))]
    spacing = tuple(1. / n for n in shape)
    info = {}
    kwargs = dict(solver=solver, rtol=rtol, maxiter=2000, info=info)
    if grid.startswith('box'):
        from zmlx.operators.stokes_box import solve_stokes_box

    start = time.perf_counter()
    if grid == 'mac':
        nx, ny = shape
        dx, dy = spacing
        mu = np.ones((ny, nx))
        if variable:
            mu += 3 * (np.arange(nx) + 0.5) / nx
        ready = time.perf_counter()
        u, v, pressure = solve_stokes_2d(mu, dx=dx, dy=dy, lid_velocity=1., **kwargs)
        end = time.perf_counter()
        div = np.diff(u, axis=1) / dx + np.diff(v, axis=0) / dy
        velocity = (u[:, 1:] + u[:, :-1]) * 0.5
    else:
        if grid.startswith('box'):
            ready = time.perf_counter()
            result = solve_stokes_box(shape, spacing=spacing, viscosity=1., lid_velocity=1., **kwargs)
        else:
            cube = grid == 'mesh3'
            mesh = Mesh3.create_cube(0, 0, 0, 1, 1, int(cube), *spacing)
            op = Stokes3DOperator(mesh) if cube else Stokes2DMeshOperator(mesh, depth=1.)
            if len(op.volumes) != count:
                raise RuntimeError('单元数不符')
            wall = np.zeros_like(op.boundary_centers)
            wall[op.boundary_normals[:, -1] > 0.999, 0] = 1.
            mu = 1. + 3. * op.cell_centers[:, 0] if variable else 1.
            ready = time.perf_counter()
            result = op(mu, wall_velocity=wall, **kwargs)
        end = time.perf_counter()
        velocity, pressure, div = result.velocity[..., 0], result.p, result.divergence
    if not np.isfinite(pressure).all() or not np.isfinite(velocity).all() or not np.isfinite(div).all():
        raise RuntimeError('非有限解')
    return dict(grid=grid, cells=count, shape=shape, variable=variable, rtol=rtol,
                setup_s=ready - start, solve_s=end - ready, total_s=end - start,
                rms_u=float(np.sqrt(np.mean(velocity ** 2))), rms_p=float(np.sqrt(np.mean(pressure ** 2))),
                max_div=float(np.max(abs(div))), **info)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('grid', choices=['mac', 'mesh2', 'mesh3', 'box2', 'box3'])
    parser.add_argument('count', type=int, choices=SIZES)
    parser.add_argument('solver', choices=['direct', 'minres', 'minres_dst', 'schur', 'uzawa'])
    parser.add_argument('--variable', action='store_true')
    print(json.dumps(run(**vars(parser.parse_args())), allow_nan=False))
