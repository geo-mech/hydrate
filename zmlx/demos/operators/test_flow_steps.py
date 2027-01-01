"""无状态流动步骤的回归：分步组合与 ``iterate`` 逐位一致。

运行 python -m unittest zmlx.demos.operators.test_flow_steps。

Created by ZCode, 2026-12-30
"""

import unittest

import numpy as np

from zmlx import Seepage, create_aqueous, create_cube, tfc
from zmlx.exts import FlowCoefficient, PressureSolution
from zmlx.exts._flow_steps import solve_pressure
from zmlx.exts._sol import ConjugateGradientSolver
from zmlx.verifications._checks import Case
from zmlx.verifications.multiphase._column import column


def single_phase(n=21):
    """一维达西柱，左端高压，单相。"""
    mesh = create_cube(x=np.arange(n + 1) * 1.0, y=[0.0, 1.0], z=[0.0, 1.0])
    return tfc.create(
        mesh=mesh, fludefs=[create_aqueous()], s=1.0, porosity=0.2,
        p=lambda x, y, z: 1.1e6 - 1.0e5 * min(max(x, 0.0), float(n - 1)) / (n - 1),
        sample_dist=0.25, tags=["disable_ther"], disable_update_den=True,
        disable_update_vis=True, strict=True)


def two_phase(gravity):
    """六单元的水油柱，饱和度不均；gravity 非零时重力分异生效。"""
    return column(Case("flow_steps", "两相柱"), [0.5, 0.6, 0.4, 0.7, 0.3, 0.5],
                  [1e6] * 6, [1.0] * 6, 1e-12, dz=1.0, gravity=gravity, power=2)


def inertia_column(n=12, n_high=4):
    """单相链，Face 上带面积 / 流量 / 惯性属性（同 demos/flow_dy/dyn_1d.py）。"""
    model = Seepage()
    for idx in range(n):
        c = model.add_cell()
        c.pos = [0.0, 0.0, float(idx)]
        c.set_pore(p=1, v=1.0, dp=1, dv=0.5)
        c.fluid_number = 1
        c.get_fluid(0).vol = c.p2v(2.0 if idx < n_high else 1.0)
    for idx in range(1, n):
        model.add_face(idx - 1, idx).cond = 0.1
    keys = [model.reg_cell_key('p'), model.reg_face_key('k'),
            model.reg_face_key('q'), model.reg_face_key('s')]
    for f in model.faces:
        f.set_attr(keys[1], 1.0)
        f.set_attr(keys[2], 0.0)
        f.set_attr(keys[3], 1.0)
    return model, keys


def face_dv(model, fluid_n):
    return np.array([[f.get_dv(k) for k in range(fluid_n)] for f in model.faces])


def phase_volumes(model, fluid_n):
    return np.array([[c.get_fluid(k).vol for k in range(fluid_n)] for c in model.cells])


def phase_masses(model, fluid_n):
    return np.array([[c.get_fluid(k).mass for k in range(fluid_n)] for c in model.cells])


def cell_attr(model, key):
    return np.array([c.get_attr(key) for c in model.cells])


def face_attr(model, key):
    return np.array([f.get_attr(key) for f in model.faces])


class TestFlowSteps(unittest.TestCase):
    """分步组合 == ``iterate``：Face 分相体积、写回的压力与流量、Cell 相体积逐位相等。"""

    def setUp(self):
        self.solver = ConjugateGradientSolver(tolerance=1e-12)

    def compose(self, model, dt, *, ca_p=None, inertia=None):
        """默认路径的一步：物性 → 压力 → 写回 → 输运。"""
        coef = model.update_flow_properties()
        kw = {}
        if inertia is not None:
            ca_p, fa_k, fa_q, fa_s = inertia
            kw = dict(area=face_attr(model, fa_s), rate=face_attr(model, fa_q),
                      inertia=face_attr(model, fa_k))
        sol = model.solve_pressure(dt, coef=coef, solver=self.solver, **kw)
        if ca_p is not None:
            model.cells_read(index=ca_p, pointer=sol.fp)
        if inertia is not None:
            model.faces_read(index=inertia[2], pointer=sol.dv / dt)
        report = model.transport_fluids(dt, sol.dv, coef, cell_volume_target=sol.v_next)
        return coef, sol, report

    def assert_same_step(self, a, b, fluid_n, report, sol, counts, *, ca_p=None, fa_q=None):
        np.testing.assert_array_equal(face_dv(a, fluid_n), face_dv(b, fluid_n))
        np.testing.assert_array_equal(phase_volumes(a, fluid_n), phase_volumes(b, fluid_n))
        self.assertEqual(report['cfl'], sol.dv_rela)
        self.assertEqual(report['dv_rela'], sol.dv_rela)
        self.assertEqual((report['transport0'], report['transport1'], report['exchage_by_dr']),
                         (counts['transport0'], counts['transport1'], counts['exchage_by_dr']))
        if ca_p is not None:
            np.testing.assert_array_equal(cell_attr(a, ca_p[0]), cell_attr(b, ca_p[1]))
        if fa_q is not None:
            np.testing.assert_array_equal(face_attr(a, fa_q[0]), face_attr(b, fa_q[1]))

    def test_single_phase_matches_iterate(self):
        a, b = single_phase(), single_phase()
        ca = (a.reg_cell_key('pre'), b.reg_cell_key('pre'))
        for _ in range(4):
            report = a.iterate(100.0, ca_p=ca[0], solver=self.solver)
            coef, sol, counts = self.compose(b, 100.0, ca_p=ca[1])
            self.assert_same_step(a, b, coef.fluid_n, report, sol, counts, ca_p=ca)

    def test_two_phase_matches_iterate(self):
        """带重力（分异生效）与不带重力各一遍。"""
        for gravity in (-9.81, 0.0):
            a, b = two_phase(gravity), two_phase(gravity)
            for _ in range(4):
                report = a.iterate(1000.0, solver=self.solver)
                coef, sol, counts = self.compose(b, 1000.0)
                self.assert_same_step(a, b, coef.fluid_n, report, sol, counts)

    def test_inertia_matches_iterate(self):
        a, ka = inertia_column()
        b, kb = inertia_column()
        for _ in range(8):
            report = a.iterate(0.1, fa_s=ka[3], fa_q=ka[2], fa_k=ka[1],
                               ca_p=ka[0], solver=self.solver)
            coef, sol, counts = self.compose(b, 0.1, ca_p=kb[0], inertia=kb)
            self.assert_same_step(a, b, coef.fluid_n, report, sol, counts,
                                  ca_p=(ka[0], kb[0]), fa_q=(ka[2], kb[2]))


class TestSolvePressure(unittest.TestCase):
    """单独检验压力求解：守恒、CFL 数、p(V) 覆盖与输入校验。"""

    def setUp(self):
        self.solver = ConjugateGradientSolver(tolerance=1e-12)
        self.model = two_phase(-9.81)
        self.coef = self.model.update_flow_properties()

    def test_volumes_follow_the_face_fluxes(self):
        """v_next 由各面通量回算：每个 Cell 的体积变化等于它的净流入，总体积不变。"""
        sol = self.model.solve_pressure(1000.0, coef=self.coef, solver=self.solver)
        self.assertIsInstance(sol, PressureSolution)
        net = np.zeros(self.model.cell_number)
        for i, f in enumerate(self.model.faces):
            net[f.get_cell(0).index] -= sol.dv[i]
            net[f.get_cell(1).index] += sol.dv[i]
        np.testing.assert_allclose(sol.v_next - self.coef.cell_volume, net, rtol=0, atol=1e-14)
        self.assertAlmostEqual(sol.v_next.sum(), self.coef.cell_volume.sum(), delta=1e-12)

    def test_dv_rela_is_the_upstream_ratio(self):
        sol = self.model.solve_pressure(1000.0, coef=self.coef, solver=self.solver)
        worst = 0.0
        for i, f in enumerate(self.model.faces):
            upstream = f.get_cell(0) if sol.dv[i] >= 0 else f.get_cell(1)
            volume = self.coef.cell_volume[upstream.index]
            worst = max(worst, abs(sol.dv[i]) / max(1e-20, volume))
        self.assertEqual(sol.dv_rela, worst)

    def test_pv_override_follows_the_pore(self):
        """p0 / cv 取孔隙关系的割线时，与缺省路径一致。"""
        m = self.model
        p0, cv = [], []
        for c in m.cells:
            v0 = c.fluid_vol
            v1 = v0 + max(v0 * 0.001, 1e-30)
            slope = max(1e-30, (c.v2p(v1) - c.v2p(v0)) / max(1e-50, v1 - v0))
            p0.append(c.v2p(v0))
            cv.append(1.0 / slope)
        sol = m.solve_pressure(1000.0, coef=self.coef, solver=self.solver)
        over = m.solve_pressure(1000.0, coef=self.coef, p0=np.array(p0), cv=np.array(cv),
                                solver=self.solver)
        np.testing.assert_allclose(over.fp, sol.fp, rtol=1e-9)
        np.testing.assert_allclose(over.dv, sol.dv, rtol=1e-9, atol=1e-30)

    def test_input_errors(self):
        m, coef = self.model, self.coef
        n_face = coef.face_conductance.size
        n_cell = m.cell_number
        with self.assertRaises(TypeError):
            m.solve_pressure(1000.0)
        with self.assertRaises(TypeError):
            m.solve_pressure(True, coef=coef)
        with self.assertRaises(TypeError):
            solve_pressure('not a model', 1000.0, conductance=coef.face_conductance)
        with self.assertRaises(ValueError):
            m.solve_pressure(0.0, coef=coef)
        with self.assertRaises(ValueError):
            m.solve_pressure(float('nan'), coef=coef)
        with self.assertRaises(ValueError):
            m.solve_pressure(1000.0, coef=coef, drive=np.zeros(n_face + 1))
        with self.assertRaises(ValueError):
            m.solve_pressure(1000.0, coef=coef, area=np.ones(n_face))
        with self.assertRaises(ValueError):
            m.solve_pressure(1000.0, coef=coef, p0=np.ones(n_cell))
        with self.assertRaises(ValueError):
            m.solve_pressure(1000.0, coef=coef, p0=np.ones(n_cell), cv=np.zeros(n_cell))
        with self.assertRaises(ValueError):
            m.solve_pressure(1000.0, conductance=np.full(n_face, np.inf))
        with self.assertRaises(ValueError):
            m.solve_pressure(1000.0, conductance=np.ones(n_face + 1))


class TestTransportPhases(unittest.TestCase):
    """按分相体积输运：回放、拒绝超量与截断。"""

    def setUp(self):
        self.solver = ConjugateGradientSolver(tolerance=1e-12)

    def test_replays_iterate(self):
        a, b = two_phase(-9.81), two_phase(-9.81)
        a.iterate(1000.0, solver=self.solver)
        volumes = face_dv(a, 2)
        count = b.transport_phases(volumes)
        self.assertEqual(count, int(np.count_nonzero(volumes)))
        np.testing.assert_array_equal(face_dv(b, 2), volumes)
        # 同一批分相体积，两种输运内核的差别只在浮点运算次序
        np.testing.assert_allclose(phase_volumes(b, 2), phase_volumes(a, 2),
                                   rtol=1e-12, atol=1e-12)

    def test_strict_rejects_and_keeps_model(self):
        """超量时在改动模型之前拒绝。"""
        a, b = two_phase(-9.81), two_phase(-9.81)
        a.iterate(1000.0, solver=self.solver)
        volumes = face_dv(a, 2) * 1.0e6     # 远超各 Cell 的相体积
        before, masses = phase_volumes(b, 2), phase_masses(b, 2)
        self.assertRaises(RuntimeError, b.transport_phases, volumes)
        np.testing.assert_array_equal(phase_volumes(b, 2), before)
        np.testing.assert_array_equal(phase_masses(b, 2), masses)
        np.testing.assert_array_equal(face_dv(b, 2), np.zeros((b.face_number, 2)))

    def test_truncates_when_not_strict(self):
        a, b = two_phase(-9.81), two_phase(-9.81)
        a.iterate(1000.0, solver=self.solver)
        volumes = face_dv(a, 2) * 1.0e6
        total = phase_volumes(b, 2).sum()
        b.transport_phases(volumes, strict=False)
        vols = phase_volumes(b, 2)
        self.assertTrue(np.all(vols >= 0))
        self.assertAlmostEqual(vols.sum(), total, delta=1e-12)
        self.assertTrue(np.all(np.abs(face_dv(b, 2)) <= np.abs(volumes)))

    def test_shape_and_value_errors(self):
        m = two_phase(0.0)
        with self.assertRaises(ValueError):
            m.transport_phases(np.zeros((m.face_number, 3)))
        with self.assertRaises(ValueError):
            m.transport_phases(np.zeros((m.face_number, 2))[:-1])
        with self.assertRaises(ValueError):
            m.transport_phases(np.full((m.face_number, 2), np.nan))
        with self.assertRaises(TypeError):
            m.transport_phases(np.zeros((m.face_number, 2)), strict=1)


class TestMisc(unittest.TestCase):
    """相数补齐、物性步骤的校验、写回方向与输运参数校验。"""

    def test_uniform_fluid_number(self):
        m = Seepage()
        for count in (1, 2, 3):
            c = m.add_cell()
            c.set_pore(p=1, v=1.0, dp=1, dv=0.1)
            c.fluid_number = count
        self.assertEqual(m.uniform_fluid_number(), 3)
        self.assertEqual([c.fluid_number for c in m.cells], [3, 3, 3])

    def test_update_flow_properties(self):
        m = two_phase(0.0)
        coef = m.update_flow_properties()
        self.assertIsInstance(coef, FlowCoefficient)
        self.assertEqual(coef.fluid_n, 2)
        self.assertEqual(coef.cell_volume.shape, (m.cell_number,))
        self.assertEqual(coef.face_conductance.shape, (m.face_number,))
        self.assertEqual(coef.phase_conductance.shape, (m.face_number, 2))
        self.assertEqual(coef.phase_drive.shape, (m.face_number, 2))
        self.assertTrue(np.all(coef.phase_conductance <= coef.phase_conductance_unit_kr))
        with self.assertRaises(ValueError):
            m.update_flow_properties(upwind=np.zeros((m.face_number, 3)))
        with self.assertRaises(ValueError):
            m.update_flow_properties(upwind=np.full((m.face_number, 2), 2))
        up = np.zeros((m.face_number, 2), dtype=np.int8)
        np.testing.assert_array_equal(
            m.update_flow_properties(upwind=up).phase_conductance, coef.phase_conductance)

    def test_write_back_direction(self):
        """``cells_read`` 把数组写进模型，``cells_write`` 把模型导出到数组。"""
        m = two_phase(0.0)
        coef = m.update_flow_properties()
        sol = m.solve_pressure(1000.0, coef=coef)
        key = m.reg_cell_key('pre')
        m.cells_read(index=key, pointer=sol.fp)
        out = np.empty(m.cell_number)
        m.cells_write(index=key, pointer=out)
        np.testing.assert_array_equal(out, sol.fp)

    def test_transport_fluids_validation(self):
        m = two_phase(0.0)
        coef = m.update_flow_properties()
        with self.assertRaises(TypeError):
            m.transport_fluids(1000.0, np.zeros(m.face_number), 'coef')
        with self.assertRaises(ValueError):
            m.transport_fluids(0.0, np.zeros(m.face_number), coef)
        with self.assertRaises(ValueError):
            m.transport_fluids(1000.0, np.zeros(m.face_number + 1), coef)
        with self.assertRaises(TypeError):
            m.transport_fluids(1000.0, np.zeros(m.face_number), coef, exchange=1)
        with self.assertRaises(ValueError):
            m.transport_fluids(1000.0, np.full(m.face_number, np.nan), coef)


if __name__ == '__main__':
    unittest.main()
