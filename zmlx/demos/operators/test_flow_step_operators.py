"""流动步骤算子的回归：组合算子与 ``FlowSol.iterate`` 逐位一致。

运行 python -m unittest zmlx.demos.operators.test_flow_step_operators。

覆盖默认路径（单相、两相、惯性、CFL 缩步）与 implicit_upwind 路径（静态 /
惯性，有 / 无 CFL 控制），比较模型状态（Face 分相体积、Cell 相体积、写回的压力与
流量）和报告字段（dt / cfl / dt_modify_times）。

Created by ZCode, 2026-12-30
Modified by Codex, 2027-01-01: Compare disabled IDs and inertia defaults with the native driver.
"""

import unittest

import numpy as np

from zmlx import Seepage, create_aqueous, create_cube, tfc
from zmlx.exts._sol import ConjugateGradientSolver
from zmlx.operators.flow_steps import FlowStepOperator, ImplicitUpwindFlowStepOperator
from zmlx.verifications._checks import Case
from zmlx.verifications.multiphase._column import column

DT_UPWIND = 0.15 * 365.25 * 86400


def single_phase(n=21):
    """一维达西柱，左端高压，单相。"""
    mesh = create_cube(x=np.arange(n + 1) * 1.0, y=[0.0, 1.0], z=[0.0, 1.0])
    return tfc.create(
        mesh=mesh, fludefs=[create_aqueous()], s=1.0, porosity=0.2,
        p=lambda x, y, z: 1.1e6 - 1.0e5 * min(max(x, 0.0), float(n - 1)) / (n - 1),
        sample_dist=0.25, tags=['disable_ther'], disable_update_den=True,
        disable_update_vis=True, strict=True)


def two_phase(gravity):
    """六单元的水油柱，饱和度不均；gravity 非零时重力分异生效。"""
    return column(Case('flow_steps', '两相柱'), [0.5, 0.6, 0.4, 0.7, 0.3, 0.5],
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


def upwind_model(*, inertia=False):
    """两网格气水模型（同 tests/test_implicit_upwind.py），带 implicit_upwind 标签。

    inertia 为 True 时在 Face 上加面积 / 流量 / 惯性属性；返回 (model, keys)，
    keys 为 [ca_p, fa_k, fa_q, fa_s]，不带惯性时 keys 为 None。
    """
    g, dz, area, v = 9.81, 10.0, 20.0, 9.6
    k, cp, p0 = 1.68e-15, 5.0e-9, 40.0e6
    rho, mu = (183.0, 970.0), (2.41e-5, 2.48e-4)
    m = Seepage()
    m.add_tag('implicit_upwind')
    m.gravity = (0, 0, -g)
    s = np.linspace(0, 1, 101)
    m.set_kr(0, s.tolist(), (np.clip((s - 0.02) / 0.78, 0, 1) ** 2).tolist())
    m.set_kr(1, s.tolist(), (np.clip((s - 0.20) / 0.80, 0, 1) ** 3).tolist())
    for z, p, sg in ((0.0, p0, 0.0), (dz, p0 - 0.5 * sum(rho) * g * dz, 0.8)):
        c = m.add_cell()
        c.pos = [0, 0, z]
        c.set_pore(p=p0, v=v, dp=1e6, dv=v * cp * 1e6)
        c.fluid_number = 2
        for j, part in enumerate((sg, 1 - sg)):
            f = c.get_fluid(j)
            f.den, f.vis, f.vol = rho[j], mu[j], c.p2v(p) * part
    m.add_face(0, 1).cond = k * area / dz
    if not inertia:
        return m, None
    keys = [m.reg_cell_key('pre'), m.reg_face_key('inertia'),
            m.reg_face_key('rate'), m.reg_face_key('area')]
    f = m.get_face(0)
    f.set_attr(keys[1], 1.0e8)   # inertia: momentum = k * rate
    f.set_attr(keys[2], 0.0)     # rate of the previous step
    f.set_attr(keys[3], area)    # cross-section area
    return m, keys


def face_dv(model, fluid_n):
    return np.array([[f.get_dv(k) for k in range(fluid_n)] for f in model.faces])


def phase_volumes(model, fluid_n):
    return np.array([[c.get_fluid(k).vol for k in range(fluid_n)] for c in model.cells])


def cell_attr(model, key):
    return np.array([c.get_attr(key) for c in model.cells])


def face_attr(model, key):
    return np.array([f.get_attr(key) for f in model.faces])


def assert_same_model(test, a, b, fluid_n, *, ca_p=None, fa_q=None):
    """Face 分相体积、Cell 相体积（以及可选的写回属性）逐位相等。"""
    np.testing.assert_array_equal(face_dv(a, fluid_n), face_dv(b, fluid_n))
    np.testing.assert_array_equal(phase_volumes(a, fluid_n), phase_volumes(b, fluid_n))
    if ca_p is not None:
        np.testing.assert_array_equal(cell_attr(a, ca_p[0]), cell_attr(b, ca_p[1]))
    if fa_q is not None:
        np.testing.assert_array_equal(face_attr(a, fa_q[0]), face_attr(b, fa_q[1]))


def assert_same_report(test, report, result):
    test.assertTrue(result.accepted)
    test.assertEqual(result.dt, report['dt'])
    test.assertEqual(result.cfl, report['cfl'])
    test.assertEqual(result.dt_modify_times, report['dt_modify_times'])


class TestFlowStepOperator(unittest.TestCase):
    """默认路径：``FlowStepOperator`` 与 ``FlowSol.iterate`` 逐位一致。"""

    def setUp(self):
        self.solver = ConjugateGradientSolver(tolerance=1e-12)

    def test_disabled_ids_and_inertia_defaults(self):
        """Disabled pressure IDs must never map to coordinates or pore fields.

        Created by Codex, 2027-01-01
        """
        for operator in (FlowStepOperator, ImplicitUpwindFlowStepOperator):
            for case in ('pressure', 'missing_rate', 'missing_area', 'missing_k',
                         'disabled_rate', 'disabled_k', 'bounds'):
                with self.subTest(operator=operator.__name__, case=case):
                    a, (_, k, q, s) = inertia_column()
                    if operator is ImplicitUpwindFlowStepOperator:
                        a.add_tag('implicit_upwind')
                    for face in a.faces:
                        if case.startswith('missing_'):
                            face.set_attr({'missing_rate': q, 'missing_area': s, 'missing_k': k}[case], None)
                        if case == 'bounds':
                            face.set_attr(s, 0.0)
                            face.set_attr(q, 1e10)
                    b = a.get_copy()
                    opts = dict(ca_p=-1 if case == 'pressure' else None, fa_s=s,
                                fa_q=-1 if case == 'disabled_rate' else q,
                                fa_k=1000 if case == 'disabled_k' else k)
                    report = a.iterate(0.1, solver=self.solver, **opts)
                    result = operator(solver=self.solver)(b, 0.1, **opts)
                    self.assertEqual([c.pos for c in b.cells], [c.pos for c in a.cells])
                    self.assertEqual([f.cond for f in b.faces], [f.cond for f in a.faces])
                    assert_same_report(self, report, result)
                    assert_same_model(self, a, b, 1, fa_q=(q, q))

    def test_single_phase(self):
        a, b = single_phase(), single_phase()
        ca = (a.reg_cell_key('pre'), b.reg_cell_key('pre'))
        op = FlowStepOperator(solver=self.solver)
        for _ in range(4):
            report = a.iterate(100.0, ca_p=ca[0], solver=self.solver)
            result = op(b, 100.0, ca_p=ca[1])
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 1, ca_p=ca)

    def test_two_phase(self):
        """带重力（分异生效）与不带重力各一遍。"""
        for gravity in (-9.81, 0.0):
            a, b = two_phase(gravity), two_phase(gravity)
            op = FlowStepOperator(solver=self.solver)
            for _ in range(4):
                report = a.iterate(1000.0, solver=self.solver)
                result = op(b, 1000.0)
                assert_same_report(self, report, result)
                assert_same_model(self, a, b, 2)

    def test_inertia(self):
        a, ka = inertia_column()
        b, kb = inertia_column()
        op = FlowStepOperator(solver=self.solver)
        for _ in range(8):
            report = a.iterate(0.1, fa_s=ka[3], fa_q=ka[2], fa_k=ka[1],
                               ca_p=ka[0], solver=self.solver)
            result = op(b, 0.1, fa_s=kb[3], fa_q=kb[2], fa_k=kb[1], ca_p=kb[0])
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 1, ca_p=(ka[0], kb[0]), fa_q=(ka[2], kb[2]))

    def test_cfl_reduction(self):
        """带 CFL 控制时缩步次数与实际步长逐位一致。"""
        a, b = two_phase(-9.81), two_phase(-9.81)
        op = FlowStepOperator(cfl=0.05, solver=self.solver)
        for _ in range(4):
            report = a.iterate(43200.0, cfl=0.05, solver=self.solver)
            result = op(b, 43200.0)
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 2)


class TestImplicitUpwindFlowStepOperator(unittest.TestCase):
    """implicit_upwind 路径：与 ``FlowSol.iterate`` 逐位一致。"""

    def setUp(self):
        self.solver = ConjugateGradientSolver(tolerance=1e-12)

    def test_static_no_cfl(self):
        """固定步长、无 CFL：静止接触面保持零流量（与内核一致）。"""
        a, _ = upwind_model()
        b, _ = upwind_model()
        op = ImplicitUpwindFlowStepOperator(solver=self.solver)
        for _ in range(8):
            report = a.iterate(DT_UPWIND)
            result = op(b, DT_UPWIND)
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 2)

    def test_static_with_cfl(self):
        """带 CFL 控制的缩步路径。"""
        a, _ = upwind_model()
        b, _ = upwind_model()
        op = ImplicitUpwindFlowStepOperator(cfl=0.05, solver=self.solver)
        for _ in range(6):
            report = a.iterate(43200.0, cfl=0.05, solver=self.solver)
            result = op(b, 43200.0)
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 2)

    def test_static_with_cfl_and_pressure(self):
        """带 CFL 与压力写回。"""
        a, _ = upwind_model()
        b, _ = upwind_model()
        ca = (a.reg_cell_key('pre'), b.reg_cell_key('pre'))
        op = ImplicitUpwindFlowStepOperator(cfl=0.35, solver=self.solver)
        for _ in range(6):
            report = a.iterate(43200.0, cfl=0.35, ca_p=ca[0], solver=self.solver)
            result = op(b, 43200.0, ca_p=ca[1])
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 2, ca_p=ca)

    def test_inertia_with_cfl(self):
        """惯性分支：压力写回与流量写回。"""
        a, ka = upwind_model(inertia=True)
        b, kb = upwind_model(inertia=True)
        op = ImplicitUpwindFlowStepOperator(cfl=0.05, solver=self.solver)
        for _ in range(6):
            report = a.iterate(43200.0, fa_s=ka[3], fa_q=ka[2], fa_k=ka[1],
                               ca_p=ka[0], cfl=0.05, solver=self.solver)
            result = op(b, 43200.0, fa_s=kb[3], fa_q=kb[2], fa_k=kb[1], ca_p=kb[0])
            assert_same_report(self, report, result)
            assert_same_model(self, a, b, 2, ca_p=(ka[0], kb[0]), fa_q=(ka[2], kb[2]))


if __name__ == '__main__':
    unittest.main()
