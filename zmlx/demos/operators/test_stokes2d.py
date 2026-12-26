"""二维 Stokes 算子验证。运行 python -m unittest zmlx.demos.operators.test_stokes2d。

Created by Codex, 2026-12-25
"""

import unittest

import numpy as np

from zmlx import Seepage
from zmlx.demos.operators.stokes2d import simulate
from zmlx.operators.stokes2d import Stokes2DOperator, solve_stokes_2d


def manufactured_error(n):
    """在单位方腔用解析流函数、压力和变黏度反推体积力，返回离散 L² 误差。

    ψ = sin²(πx) sin²(πy)，(u,v) = (ψ_y,-ψ_x)，p = x+y-1，μ = 1+x+2y。
    该速度在四壁为零。体积力由连续方程解析求导，不使用求解器的差分矩阵。

    Created by Codex, 2026-12-25
    """
    pi = np.pi
    h = 1. / n
    faces = np.arange(n + 1) * h
    centers = faces[:-1] + h / 2
    x, y = np.meshgrid(centers, centers)
    a, b = np.sin(pi * x)**2, np.sin(pi * y)**2
    sx, sy = np.sin(2 * pi * x), np.sin(2 * pi * y)
    cx, cy = np.cos(2 * pi * x), np.cos(2 * pi * y)
    mu = 1 + x + 2 * y
    ux = pi**2 * sx * sy
    shear = 2 * pi**2 * (a * cy - b * cx)
    fx = 1 - mu * 2 * pi**3 * (cx - 2 * a) * sy - 2 * ux - 2 * shear
    fy = 1 + mu * 2 * pi**3 * (cy - 2 * b) * sx + 4 * ux - shear
    u, v, p = solve_stokes_2d(mu, dx=h, dy=h, force_x=fx, force_y=fy)
    exact_u = pi * np.sin(pi * faces)**2 * np.sin(2 * pi * centers[:, None])
    exact_v = -pi * np.sin(pi * faces[:, None])**2 * np.sin(2 * pi * centers)
    return h * np.array([np.linalg.norm(u - exact_u), np.linalg.norm(v - exact_v),
                         np.linalg.norm(p - (x + y - 1))])


class TestStokes2D(unittest.TestCase):
    """独立验证方程、网格映射、守恒与黏度反馈。"""

    def test_manufactured(self):
        """网格间距减半，速度和压力误差均应接近原来的四分之一。

        Created by Codex, 2026-12-25
        """
        errors = np.array([manufactured_error(n) for n in (8, 16, 32)])
        self.assertTrue(np.all(errors[:-1] / errors[1:] > 3), errors)
        self.assertLess(max(errors[-1, :2]), 0.002)

    def test_hydrostatic(self):
        """任意正黏度下均匀体积力应由静压力梯度平衡。

        Created by Codex, 2026-12-25
        """
        y, x = np.indices((5, 8))
        u, v, p = solve_stokes_2d(1 + x + y, dx=0.2, dy=0.3, force_x=2., force_y=-3.)
        exact = 2 * 0.2 * x - 3 * 0.3 * y
        np.testing.assert_allclose(p, exact - exact.mean(), atol=1e-12)
        np.testing.assert_allclose(u, 0., atol=1e-13)
        np.testing.assert_allclose(v, 0., atol=1e-13)

    def test_face_mapping(self):
        """乱序单元、反向连接和非正方形单元的流量方向及面积。

        Created by Codex, 2026-12-25
        """
        model = Seepage()
        for x, y in [(2, 3), (0, 0), (0, 3), (2, 0)]:
            model.add_cell().pos = (x, y, 0.)
        for i, j in [(0, 3), (0, 2), (1, 2), (3, 1)]:
            model.add_face(i, j)
        op = Stokes2DOperator(model, depth=0.4)
        np.testing.assert_array_equal(op.cell_ids, [[1, 3], [2, 0]])
        field = op([1., 2., 3., 4.], lid_velocity=1.)
        self.assertGreater(field.u[1, 1], 0.)
        self.assertLess(field.v[1, 1], 0.)
        expected = [-2 * field.v[1, 1], -3 * field.u[1, 1],
                    2 * field.v[1, 0], -3 * field.u[0, 1]]
        np.testing.assert_allclose(field.q, np.array(expected) * 0.4, rtol=1e-12)
        balance = np.zeros(4)
        for f, q in zip(model.faces, field.q):
            a, b = f.cells
            balance[a.index] -= q
            balance[b.index] += q
        np.testing.assert_allclose(balance, 0., atol=1e-13)

    def test_invalid_grid(self):
        """拒绝缺面网格及非物理的黏度或间距。

        Created by Codex, 2026-12-25
        """
        model = Seepage()
        for x, y in [(0, 0), (0, 1), (1, 0), (1, 1)]:
            model.add_cell().pos = (x, y, 0.)
        with self.assertRaises(ValueError):
            Stokes2DOperator(model, depth=1.)
        for value in (0., -1., np.inf, np.nan):
            with self.assertRaises(ValueError):
                solve_stokes_2d([[1, 1], [1, value]], dx=1., dy=1.)
            with self.assertRaises(ValueError):
                solve_stokes_2d(np.ones((2, 2)), dx=value, dy=1.)

    def test_feedback(self):
        """同黏度时两相仍移动而流场恒定；不同黏度时流场随组分改变。

        Created by Codex, 2026-12-25
        """
        for mu1 in (1., 8.):
            samples, errors = simulate(n=12, steps=16, length=0.02, depth=0.005,
                                       mu0=1., mu1=mu1, speed=0.001, courant=0.35)
            self.assertLess(errors['mass'], 1e-10)
            self.assertLess(errors['volume'], 1e-9)
            self.assertLess(errors['divergence'], 1e-10)
            self.assertLessEqual(errors['cfl'], 0.35 + 1e-12)
            _, s0, _, start = samples[0]
            _, s1, mu, end = samples[-1]
            self.assertGreater(np.max(abs(s0 - s1)), 0.1)
            np.testing.assert_allclose(mu, 1 + (mu1 - 1) * s1, atol=1e-13)
            change = np.linalg.norm(end.q - start.q) / np.linalg.norm(start.q)
            if mu1 == 1.:
                self.assertLess(change, 1e-12)
            else:
                self.assertGreater(change, 0.01)
