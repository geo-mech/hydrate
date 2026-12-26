"""二维 Mesh3 的变厚度制造解、两相收支及与三维单层的逐面比较。

Created by Codex, 2026-12-26
"""

import unittest

import numpy as np

from zmlx import Mesh3, Seepage, tfc
from zmlx.demos.operators.stokes2d_mesh import _lid, simulate
from zmlx.operators.stokes2d_mesh import Stokes2DMeshOperator
from zmlx.operators.stokes3d import Stokes3DOperator


def _exact(x):
    """取 h = μ = 1+x，v = h u 无散，此时 f = -Δv - ∇v_x / h + ∇p。

    Created by Codex, 2026-12-26
    """
    h = 1 + x[:, 0]
    a, b = (np.pi * x).T
    v = np.column_stack((np.sin(a) * np.cos(b), -np.cos(a) * np.sin(b)))
    p = np.cos(a) * np.cos(b)
    grad = np.pi * np.column_stack((p, -np.sin(a) * np.sin(b)))
    f = 2 * np.pi ** 2 * v - grad / h[:, None] - np.pi * v * [1., -1.]
    return v / h[:, None], p, h, f


def _mixed():
    """由两个三角形和两个四边形围成一个有内部环路的斜网格，节点 z 不共面。

    Created by Codex, 2026-12-26
    """
    mesh = Mesh3()
    for i, (x, y) in enumerate([(0, 0), (1, 0), (2, 0), (2, 2), (1, 2), (0, 2), (0.8, 0.9)]):
        mesh.add_node(x, y, i ** 2)
    for r in ([0, 1, 6], [1, 2, 3, 6], [3, 4, 6], [4, 5, 0, 6]):
        mesh.add_face([mesh.add_link([a, b]) for a, b in zip(r, r[1:] + r[:1])])
    return mesh


class TestStokes2DMesh(unittest.TestCase):
    """独立检查方程、映射及厚度极限。"""

    def test_variable_depth(self):
        """变厚度、变黏度制造解的速度及压力均应收敛。

        Created by Codex, 2026-12-26
        """
        errors = []
        for n in (8, 16):
            mesh = Mesh3.create_cube(0, 0, 0, 1, 1, 0, 1 / n)
            op = Stokes2DMeshOperator(mesh, depth=[1 + face.pos[0] for face in mesh.faces])
            v, p, mu, force = _exact(op.cell_centers)
            wall = _exact(op.boundary_centers)[0]
            wall[abs(wall) < 1.e-14] = 0.
            field = op(mu, force=force, wall_velocity=wall)
            self.assertLess(max(abs(field.divergence)), 1.e-10)
            errors.append(np.sqrt([np.mean((field.velocity - v) ** 2), np.mean((field.p - p) ** 2)]))
            self.assertAlmostEqual(op.volumes.sum(), 1.5)
            for i, area in zip(op.link_ids, op.face_areas):
                self.assertAlmostEqual(area, (1 + mesh.get_link(int(i)).pos[0]) / n)
        self.assertTrue(np.all(errors[1] < 0.4 * errors[0]), errors)
        self.assertTrue(np.all(errors[1] < [0.002, 0.02]), errors)

    def test_mixed(self):
        """忽略 z，核对混合单元、真实通流面积、重排及反向连接。

        Created by Codex, 2026-12-26
        """
        mesh = _mixed()
        depth = np.array([1., 2., 1.5, 1.25])
        ref = Stokes2DMeshOperator(mesh, depth=depth)
        source = ref.create_seepage_mesh()
        self.assertAlmostEqual(sum(ref.volumes / depth), 4.)
        self.assertAlmostEqual(source.volume, ref.volumes.sum())
        field = ref(1., wall_velocity=_lid(ref, 1.))
        self.assertGreater(max(abs(field.q)), 1.e-3)
        model = Seepage()
        for c in reversed(list(source.cells)):
            model.add_cell().pos = (*c.pos[:2], -19.)
        for face in reversed(list(source.faces)):
            a, b = face.link
            model.add_face(3 - b, 3 - a)
        op = Stokes2DMeshOperator(mesh, model, depth=depth[::-1])
        result = op(1., wall_velocity=_lid(op, 1.))
        np.testing.assert_allclose(result.q, -field.q[::-1], atol=1.e-14)
        np.testing.assert_allclose(result.p, field.p[::-1], atol=1.e-13)
        for a, b in zip(op.create_seepage_mesh().faces, model.faces):
            self.assertEqual(tuple(a.link), tuple(c.index for c in b.cells))
        net = np.zeros(4)
        for face, q in zip(model.faces, result.q):
            a, b = (c.index for c in face.cells)
            net[a] += q
            net[b] -= q
        np.testing.assert_allclose(net, 0., atol=1.e-13)

    def test_triangles(self):
        """三角网格在常体积力下保持静止，变厚度静水压力与理论解一致。

        Created by Codex, 2026-12-26
        """
        mesh = Mesh3.create_tri(0, 0, 1, 1, 0.2)
        op = Stokes2DMeshOperator(mesh, depth=[1. + face.pos[1] for face in mesh.faces])
        f = [2., -3.]
        result = op(1 + op.cell_centers[:, 0], force=f)
        p = op.cell_centers @ f
        np.testing.assert_allclose(result.p, p - np.average(p, weights=op.volumes), atol=1.e-12)
        np.testing.assert_allclose(result.link_velocity, 0., atol=1.e-12)

    def test_limit(self):
        """两种有效壁间距和真实极厚三维层，逐单元、逐面核对同一二维流场。

        Created by Codex, 2026-12-26
        """
        length, d, h = 0.02, 0.005, 0.0025
        plane = Mesh3.create_cube(0, 0, 0, length, length, 0, h)
        op = Stokes2DMeshOperator(plane, depth=d)
        model = Seepage()
        tfc.add_mesh(model, op.create_seepage_mesh())
        x, y = op.cell_centers.T / length
        mu = 1. + 4. * x
        force = np.column_stack([30 * y, -20 * x])
        ref = op(mu, force=force, wall_velocity=_lid(op, 0.001))
        self.assertGreater(max(abs(ref.q)), 1.e-10)
        for height, spacing in [(d, np.inf), (d, 1.e10), (1.e10, None)]:
            mesh = Mesh3.create_cube(0, 0, -height / 2, length, length, height / 2, h, h, height)
            three = Stokes3DOperator(mesh, model, depth=spacing)
            result = three(mu, force=np.column_stack([force, 0. * x]), wall_velocity=_lid(three, 0.001))
            np.testing.assert_allclose(result.velocity[:, :2], ref.velocity, atol=1.e-13, rtol=0)
            np.testing.assert_allclose(result.velocity[:, 2], 0., atol=1.e-13)
            np.testing.assert_allclose(result.p, ref.p, atol=1.e-10, rtol=0)
            np.testing.assert_allclose(result.q * d / height, ref.q, atol=1.e-18, rtol=0)
            np.testing.assert_allclose(three.volumes * d / height, op.volumes, rtol=1.e-12)

    def test_prism_limit(self):
        """将三角形、斜四边形沿 z 拉伸成混合单层网格，端盖无阻力时逐面一致。

        Created by Codex, 2026-12-26
        """
        plane, layer = _mixed(), Mesh3()
        for z in (-0.25, 0.25):
            for node in plane.nodes:
                layer.add_node(*node.pos[:2], z)
        n = plane.node_number
        for face in plane.faces:
            lower = [v.index for v in face.nodes]
            rings = [lower, [i + n for i in lower]]
            rings.extend([a, b, b + n, a + n] for a, b in zip(lower, lower[1:] + lower[:1]))
            sides = [layer.add_face([layer.add_link([a, b]) for a, b in zip(r, r[1:] + r[:1])])
                     for r in rings]
            if len(sides) == 5:
                layer.add_body5(sides)
            else:
                layer.add_body(sides)
        op = Stokes2DMeshOperator(plane, depth=0.5)
        model = Seepage()
        tfc.add_mesh(model, op.create_seepage_mesh())
        mu = 1. + op.cell_centers[:, 0]
        field = op(mu, wall_velocity=_lid(op, 1.))
        three = Stokes3DOperator(layer, model, depth=np.inf)
        result = three(mu, wall_velocity=_lid(three, 1.))
        np.testing.assert_allclose(result.velocity[:, :2], field.velocity, atol=1.e-12, rtol=0)
        np.testing.assert_allclose(result.q, field.q, atol=1.e-12, rtol=0)
        np.testing.assert_allclose(result.p, field.p, atol=1.e-12, rtol=0)

    def test_thickness_and_transport(self):
        """变厚度两相输运且混合黏度反馈到流场，厚度不合法时拒绝初始化。

        Created by Codex, 2026-12-26
        """
        _, frames = simulate(6, 0.02, 0.005, 0.001, 6, 8.)
        self.assertGreater(max(abs(frames[-1][1] - frames[0][1])), 0.01)
        self.assertGreater(max(abs(frames[-1][2].q - frames[0][2].q)), 1.e-11)
        for h in (0., -1., np.nan, np.inf, [1., 2.]):
            with self.assertRaises(ValueError):
                Stokes2DMeshOperator(_mixed(), depth=h)
        with self.assertRaises(ValueError):
            Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 1, 0.5), depth=np.inf)
        layer = Mesh3.create_cube(0, 0, 0, 1, 1, 1, 0.5, 0.5, 1)
        three = Stokes3DOperator(layer, depth=np.inf)
        with self.assertRaises(ValueError):
            three(1., force=(0., 0., 1.))
