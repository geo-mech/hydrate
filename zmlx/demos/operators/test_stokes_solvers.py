"""逐分量核对不同 Stokes 线性求解器的结果和失败行为。

Created by Codex, 2026-12-26
"""

import unittest

import numpy as np

from zmlx import Mesh3
from zmlx.demos.operators.test_stokes2d_mesh import _mixed
from zmlx.operators.stokes_box import _box_inverse, solve_stokes_box
from zmlx.operators.stokes2d import solve_stokes_2d
from zmlx.operators.stokes2d_mesh import Stokes2DMeshOperator
from zmlx.operators.stokes3d import Stokes3DOperator


class TestStokesSolvers(unittest.TestCase):
    """直接法作小网格基准，检查压力规范、边界映射和面通量。"""

    def test_mac(self):
        """非方格，常黏度和变黏度，叠加体积力与壁速。

        Created by Codex, 2026-12-26
        """
        shape = (12, 17)
        rng = np.random.default_rng(7)
        loads = dict(dx=.2, dy=.35, lid_velocity=-.2,
                     force_x=rng.normal(size=shape), force_y=rng.normal(size=shape))
        for method in ('schur', 'uzawa', 'minres'):
            mu = 1. + rng.random(shape) if method == 'minres' else np.full(shape, 1.2)
            info = {}
            actual = solve_stokes_2d(mu, **loads, solver=method, info=info, rtol=1.e-11)
            self.assertTrue(info['converged'])
            self.assertLessEqual(info['relative_residual'], 1.e-11)
            for value, ref in zip(actual, solve_stokes_2d(mu, **loads)):
                np.testing.assert_allclose(value, ref, atol=1.e-9, rtol=0.)

    def test_mesh(self):
        """常黏度长方体、变厚度混合网格、变黏度四面体，与直接解逐面核对。

        Created by Codex, 2026-12-26
        """
        rng = np.random.default_rng(8)
        for op, regular in (
                (Stokes2DMeshOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 0, .2, .25), depth=.3), True),
                (Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, .2, .25, .5)), True),
                (Stokes2DMeshOperator(_mixed(), depth=[1., 1.5, 1., 2.]), False),
                (Stokes3DOperator(Mesh3.create_tetra(0, 0, 0, 1, 1, 1, .5)), False)):
            mu = .3 if regular else 1. + op.cell_centers[:, 0]
            wall = np.zeros_like(op.boundary_centers)
            if regular:
                wall[op.boundary_normals[:, -1] > .999, 0] = 1.
                wall[op.boundary_normals[:, 0] < -.999, -1] = -.2
            loads = dict(force=rng.normal(size=op.cell_centers.shape), wall_velocity=wall)
            ref = op(mu, **loads)
            for method in (('minres', 'schur', 'uzawa') if regular else ('minres',)):
                actual = op(mu, solver=method, rtol=1.e-12, **loads)
                for key in vars(ref):
                    np.testing.assert_allclose(getattr(actual, key), getattr(ref, key), atol=1.e-9, rtol=0.)

    def test_minres_dst(self):
        """非正方形格上的变黏度应力、非均匀载荷和面流量，与直接解逐项核对。

        Created by Codex, 2026-12-26
        """
        rng = np.random.default_rng(10)
        for op in (Stokes2DMeshOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 0, .1, .125), depth=.17),
                   Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, .2, .25, .5))):
            wall = np.zeros_like(op.boundary_centers)
            wall[op.boundary_normals[:, -1] > .999, 0] = .25
            loads = dict(force=rng.normal(size=op.cell_centers.shape), wall_velocity=wall)
            x = op.cell_centers[:, 0]
            for mu in (1. + 3. * x, np.where(x < .5, .5, 4.)):
                info = {}
                ref = op(mu, **loads)
                actual = op(mu, **loads, solver='minres_dst', info=info, rtol=1.e-12)
                self.assertTrue(info['converged'])
                self.assertLessEqual(info['relative_residual'], 1.e-12)
                for key in vars(ref):
                    np.testing.assert_allclose(getattr(actual, key), getattr(ref, key), atol=1.e-9, rtol=0.)

    def test_reference_inverse(self):
        """将正弦变换得到的速度代回常系数局部刚度矩阵，核对全部自由分量。

        Created by Codex, 2026-12-26
        """
        for op in (Stokes2DMeshOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 0, .2, .25), depth=.3),
                   Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, .2, .25, .5))):
            system = op._system
            mu = 1.7
            invert = _box_inverse(*system.geometry, mu * np.median(system.volume))
            load = np.random.default_rng(9).normal(size=len(system.free))
            velocity = np.zeros(system.n_faces * op.cell_centers.shape[1])
            velocity[system.free] = invert(load)
            recovered = np.zeros_like(velocity)
            for group in system.groups:
                local = np.einsum('nij,nj->ni', group.gradient, velocity[group.dofs])
                np.add.at(recovered, group.dofs, local * (mu * system.depth[group.ids, None]))
            np.testing.assert_allclose(recovered[system.free], load, rtol=0, atol=1.e-12)

    def test_minres_dst_limits(self):
        """拒绝不支持的几何及无效入口，不能悄悄退回对角预条件。

        Created by Codex, 2026-12-26
        """
        layer = Mesh3.create_cube(0, 0, 0, 1, 1, 1, .5, .5, 1.)
        for op in (Stokes2DMeshOperator(_mixed(), depth=1.),
                   Stokes2DMeshOperator(_mixed(), depth=[1., 2., 1., 2.]),
                   Stokes3DOperator(layer, depth=np.inf),
                   Stokes3DOperator(Mesh3.create_tetra(0, 0, 0, 1, 1, 1, .5))):
            with self.assertRaises(ValueError):
                op(1., solver='minres_dst')
        with self.assertRaises(ValueError):
            solve_stokes_2d(np.ones((4, 4)), dx=.25, dy=.25, solver='minres_dst')

    def test_box(self):
        """单层静水压力及静止零右端，独立用面速度重算散度。

        Created by Codex, 2026-12-26
        """
        params = dict(shape=(6, 4, 1), spacing=(.2, .1, .3), viscosity=2.)
        result = solve_stokes_box(**params, force=(1., 0., 0.))
        np.testing.assert_allclose(result.p[:, 0, 0], .2 * (np.arange(6) - 2.5), atol=1.e-10)
        info = {}
        solve_stokes_box(**params, info=info)
        self.assertEqual(info['iterations'], 0)
        result = solve_stokes_box(**params, lid_velocity=.25)
        div = sum(np.diff(f[..., i], axis=i) / params['spacing'][i] for i, f in enumerate(result.faces))
        np.testing.assert_allclose(div, result.divergence, atol=1.e-13)
        self.assertLess(np.max(abs(div)), 1.e-9)

    def test_limits(self):
        """禁止隐式切换方法或返回未收敛的解。

        Created by Codex, 2026-12-26
        """
        mu = np.ones((10, 10))
        info = {}
        for method in ('minres', 'schur', 'uzawa'):
            with self.assertRaises(RuntimeError):
                solve_stokes_2d(mu, dx=.1, dy=.1, solver=method, lid_velocity=1., maxiter=1, info=info)
            self.assertFalse(info['converged'])
        mu[0, 0] = 2.
        for kwargs in (dict(solver='schur'), dict(solver='cg'), dict(rtol=0.), dict(maxiter=0)):
            with self.assertRaises(ValueError):
                solve_stokes_2d(mu, dx=.1, dy=.1, **kwargs)
        with self.assertRaises(ValueError):
            Stokes2DMeshOperator(_mixed(), depth=1.)(1., solver='schur')
        with self.assertRaises(ValueError):
            solve_stokes_box((2, 2), spacing=(1., 1.), viscosity=1., walls={(0, 0): (1., 0.)})


if __name__ == '__main__':
    unittest.main()
