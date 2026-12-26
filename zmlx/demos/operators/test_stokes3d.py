"""三维 Stokes 的网格、离散、映射和输运验证。

运行 python -m unittest zmlx.demos.operators.test_stokes3d。

Created by Codex, 2026-12-26
"""

import unittest

import numpy as np

from zmlx import Mesh3, Seepage, SeepageMesh, tfc
from zmlx.demos.operators.stokes3d import simulate
from zmlx.operators.stokes2d import solve_stokes_2d
from zmlx.operators.stokes3d import Stokes3DOperator


def _exact(x):
    """立方体制造解。u_i = a_i sin(πx_i) Π_{j≠i} cos(πx_j)，Σ a_i = 0。

    p = Π cos(πx_j)，μ = 1+x。体积力含黏度梯度与对称梯度的收缩项。

    Created by Codex, 2026-12-26
    """
    c, s = np.cos(np.pi * x), np.sin(np.pi * x)
    a = np.array([1., 1., -2.])
    v = a * s * np.roll(c, 1, axis=1) * np.roll(c, 2, axis=1)
    mu = 1 + x[:, 0]
    p = c.prod(axis=1)
    grad_p = -np.pi * v / a
    sx = -np.pi * (a + a[0]) * s * s[:, 0:1] * c[:, [0, 2, 1]]
    sx[:, 0] = 2 * np.pi * p
    f = 3 * np.pi ** 2 * mu[:, None] * v - sx + grad_p
    return v, p, mu, f


def _body(mesh, *rings):
    """以节点环建面，测试构造共面五面体和混合网格。

    Created by Codex, 2026-12-26
    """
    faces = [mesh.add_face([mesh.add_link([a, b]) for a, b in zip(r, r[1:] + r[:1])])
             for r in rings]
    return mesh.add_body5(faces) if len(faces) == 5 else mesh.add_body(faces)


def _polyhedra(prisms):
    """返回四个三棱柱或六个四棱锥加一个六面体。

    Created by Codex, 2026-12-26
    """
    mesh = Mesh3()
    for z in [0., 1., 2.]:
        for x, y in [(0., 0.), (1., 0.), (1., 1.), (0., 1.)]:
            mesh.add_node(x, y, z)
    if prisms:
        for i in (0, 4):
            for j in (0, 1):
                a, b, c = i, i + j + 1, i + j + 2
                d, e, f = a + 4, b + 4, c + 4
                _body(mesh, [a, b, c], [d, e, f], [a, b, e, d], [b, c, f, e], [a, c, f, d])
    else:
        mesh.add_node(0.5, 0.5, 0.5)
        quads = [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4],
                 [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
        for r in quads:
            _body(mesh, r, *[[a, b, 12] for a, b in zip(r, r[1:] + r[:1])])
        _body(mesh, *[[i + 4 for i in r] for r in quads])
    return mesh


class TestStokes3D(unittest.TestCase):
    """检查 Mesh3 与 Seepage 的独立编号及各类体单元。"""

    def test_manufactured(self):
        """六面体与四面体加密后速度、压力误差均应下降。

        Created by Codex, 2026-12-26
        """
        for generate, sizes in [(Mesh3.create_cube, (4, 8)), (Mesh3.create_tetra, (2, 4))]:
            errors = []
            for n in sizes:
                op = Stokes3DOperator(generate(0, 0, 0, 1, 1, 1, 1 / n))
                v, p, mu, force = _exact(op.cell_centers)
                wall = _exact(op.boundary_centers)[0]
                wall[abs(wall) < 1.e-14] = 0.
                field = op(mu, force=force, wall_velocity=wall)
                self.assertLess(max(abs(field.divergence)), 1.e-10)
                errors.append(np.sqrt([np.mean((field.velocity - v) ** 2), np.mean((field.p - p) ** 2)]))
            self.assertTrue(np.all(errors[1] < 0.6 * errors[0]), errors)
            self.assertLess(errors[1][0], 0.035)

    def test_polyhedra(self):
        """验证非正交、三棱柱、四棱锥与混合体的静水压及移动壁面。

        Created by Codex, 2026-12-26
        """
        skew = Mesh3.create_cube(0, 0, 0, 1, 1, 1, 0.5)
        for node in skew.nodes:
            x, y, z = node.pos
            node.pos = (x * (1 + 0.25 * z) + 0.3 * z, y, z)
        for mesh, volume in [(skew, 1.125), (_polyhedra(True), 2.), (_polyhedra(False), 2.)]:
            model = Seepage()
            tfc.add_mesh(model, SeepageMesh.from_mesh3(mesh))
            op = Stokes3DOperator(mesh, model)
            self.assertAlmostEqual(op.volumes.sum(), volume)
            self.assertEqual(len(op.face_ids), model.face_number)
            np.testing.assert_allclose(op.volumes, [body.volume for body in mesh.bodies])
            mu = 1 + op.cell_centers[:, 0]
            force = [1., 2., -3.]
            hydro = op(mu, force=force)
            pressure = op.cell_centers @ force
            pressure -= np.average(pressure, weights=op.volumes)
            np.testing.assert_allclose(hydro.p, pressure, atol=1.e-12, rtol=0)
            np.testing.assert_allclose(hydro.face_velocity, 0, atol=1.e-12)
            w = np.zeros_like(op.boundary_centers)
            w[op.boundary_normals[:, 2] > 0.999, 0] = 1
            field = op(mu, wall_velocity=w)
            self.assertGreater(max(abs(field.q)), 1.e-5)
            np.testing.assert_allclose(field.divergence, 0, atol=1.e-12)

    def test_mapping(self):
        """打乱 Cell、Face 顺序并反向，独立核算每个单元的带符号收支。

        Created by Codex, 2026-12-26
        """
        mesh = Mesh3.create_tetra(0, 0, 0, 1, 1, 1, 0.5)
        source = SeepageMesh.from_mesh3(mesh)
        ref = Stokes3DOperator(mesh)
        mu = 1 + ref.cell_centers[:, 0]
        w = np.zeros_like(ref.boundary_centers)
        w[ref.boundary_normals[:, 2] == 1, 0] = 1.
        field = ref(mu, wall_velocity=w)
        order = np.random.default_rng(83).permutation(mesh.body_number)
        cells = np.argsort(order)
        model = Seepage()
        for i in order:
            model.add_cell().pos = mesh.get_body(int(i)).pos
        for a, b in reversed([face.link for face in source.faces]):
            model.add_face(int(cells[b]), int(cells[a]))
        op = Stokes3DOperator(mesh, model)
        result = op(mu[order], wall_velocity=w)
        np.testing.assert_array_equal(op.body_ids, order)
        np.testing.assert_allclose(result.q, -field.q[::-1], atol=1.e-14)
        np.testing.assert_allclose(result.p, field.p[order], atol=1.e-12)
        net = np.zeros(len(mu))
        for face, q in zip(model.faces, result.q):
            a, b = (cell.index for cell in face.cells)
            polygon = mesh.get_face(int(op.face_ids[face.index]))
            x, y, z = np.array([node.pos for node in polygon.nodes])
            area = np.cross(y - x, z - x) / 2
            if area @ (op.cell_centers[b] - op.cell_centers[a]) < 0:
                area *= -1
            self.assertAlmostEqual(q, area @ result.face_velocity[polygon.index], places=14)
            net[a] += q
            net[b] -= q
        np.testing.assert_allclose(net / op.volumes, 0, atol=1.e-11)
        model.get_cell(0).pos = (9., 9., 9.)
        with self.assertRaises(ValueError):
            Stokes3DOperator(mesh, model)
        explicit = Stokes3DOperator(mesh, model, body_ids=order)
        np.testing.assert_array_equal(explicit.face_ids, op.face_ids)

    def test_invalid(self):
        """拒绝非平面、断开、无厚度、连接不全的网格及非法物性或壁速。

        Created by Codex, 2026-12-26
        """
        mesh = Mesh3.create_cube(0, 0, 0, 1, 1, 1, 0.5)
        op = Stokes3DOperator(mesh)
        for mu in [-1., np.nan, np.inf, [1.]]:
            with self.assertRaises(ValueError):
                op(mu)
        with self.assertRaises(ValueError):
            op(1., wall_velocity=[1., 0., 0.])
        empty = Seepage()
        for body in mesh.bodies:
            empty.add_cell().pos = body.pos
        with self.assertRaises(ValueError):
            Stokes3DOperator(mesh, empty)
        for i, face in enumerate(SeepageMesh.from_mesh3(mesh).faces):
            a, b = face.link
            if i == 0:
                a, b = 0, 7
            empty.add_face(a, b)
        with self.assertRaisesRegex(ValueError, '连接'):
            Stokes3DOperator(mesh, empty)
        mesh.get_node(0).pos = (0.1, 0.1, 0.1)
        with self.assertRaisesRegex(ValueError, '平面'):
            Stokes3DOperator(mesh)
        separate = Mesh3.create_cube(0, 0, 0, 1, 1, 1, 1.)
        separate.append(Mesh3.create_cube(2, 0, 0, 3, 1, 1, 1.))
        with self.assertRaisesRegex(ValueError, '连通'):
            Stokes3DOperator(separate)
        with self.assertRaises(ValueError):
            Stokes3DOperator(Mesh3.create_cube(0, 0, 0, 1, 1, 0, 0.5))

    def test_depth(self):
        """相同方腔中，二维的厚度只换算流量，三维单层仍有两侧壁面阻力。

        Created by Codex, 2026-12-26
        """
        n, length, depth, speed = 8, 0.02, 0.005, 0.001
        h = length / n
        u, _, _ = solve_stokes_2d(np.ones((n, n)), dx=h, dy=h, lid_velocity=speed)
        q2 = np.maximum(u[:, n // 2], 0.).sum() * h * depth
        mesh = Mesh3.create_cube(0, 0, 0, length, length, depth, h, h, depth)
        op = Stokes3DOperator(mesh)
        wall = np.zeros_like(op.boundary_centers)
        wall[op.boundary_normals[:, 1] > 0.999, 0] = speed
        field = op(1., wall_velocity=wall)
        q3 = 0.
        for fid, q in zip(op.face_ids, field.q):
            left, right = (body.pos[0] < length / 2 for body in mesh.get_face(int(fid)).bodies)
            if left != right:
                q3 += max(q if left else -q, 0.)
        self.assertGreater(q3, 0.)
        self.assertLess(q3, 0.8 * q2)

    def test_feedback(self):
        """两相在等黏度下也应移动，黏度差异使流场持续变化。

        Created by Codex, 2026-12-26
        """
        for tetra in (False, True):
            for mu1 in (1., 8.):
                _, samples, errors = simulate(n=3, tetra=tetra, steps=5, length=0.02,
                                              mu0=1., mu1=mu1, speed=0.001, courant=0.3)
                _, s0, _, first = samples[0]
                _, s1, _, last = samples[-1]
                self.assertGreater(np.max(abs(s1 - s0)), 0.01)
                change = np.linalg.norm(last.q - first.q) / np.linalg.norm(first.q)
                if mu1 == 1.:
                    self.assertLess(change, 1.e-12)
                else:
                    self.assertGreater(change, 0.01)
                self.assertLess(errors['mass'], 1.e-10)
                self.assertLess(errors['volume'], 1.e-10)
                self.assertLess(errors['divergence'], 1.e-10)
                self.assertLess(errors['dv'], 1.e-18)
