# ** desc = 'Stokes 方腔的线性求解器选择，比较直接法、MINRES、Schur 补和 Uzawa'
"""运行 python -m zmlx.demos.operators.stokes_solvers --no-gui。

Created by Codex, 2026-12-26
"""

import numpy as np

from zmlx import Mesh3, gui
from zmlx.operators.stokes_box import solve_stokes_box
from zmlx.operators.stokes2d import solve_stokes_2d
from zmlx.operators.stokes3d import Stokes3DOperator


def main():
    """同一立方腔比较四种方法，并示范二维变黏度和三维紧凑数组。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 增加逐单元变黏度下 minres_dst 与直接法的流量对照。
    """
    info = {}
    op = Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, 1 / 6))
    wall = np.zeros_like(op.boundary_centers)
    wall[op.boundary_normals[:, 2] > .999, 0] = 1.
    reference = None
    for solver in ('direct', 'minres', 'schur', 'uzawa'):
        field = op(1., wall_velocity=wall, solver=solver, rtol=1.e-10, info=info)
        if reference is None:
            reference = field.q
        print(info, '最大面流量差 [m³/s]', np.max(abs(field.q - reference)))

    viscosity = 1. + 3. * op.cell_centers[:, 0]
    direct = op(viscosity, wall_velocity=wall)
    field = op(viscosity, wall_velocity=wall, solver='minres_dst', info=info)
    print('三维变黏度', info, '最大面流量差 [m³/s]', np.max(abs(field.q - direct.q)))

    mu = np.ones((64, 64))
    mu[:, 32:] = 4.
    u, v, p = solve_stokes_2d(mu, dx=1 / 64, dy=1 / 64, lid_velocity=1., solver='minres', info=info)
    print('二维分区黏度', info, '压差 [Pa]', np.ptp(p))

    box = solve_stokes_box((32, 32, 32), spacing=(1 / 32,) * 3, viscosity=1.,
                           lid_velocity=1., solver='schur', info=info)
    print('三维紧凑数组', info, '最大散度 [1/s]', np.max(abs(box.divergence)))


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
