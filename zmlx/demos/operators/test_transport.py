"""外部流量输运回归。运行 python -m unittest zmlx.demos.operators.test_transport。

Created by Codex, 2026-12-25
"""

import unittest

import numpy as np

from zmlx import Seepage, tfc
from zmlx.demos.operators import external_flow, flow
from zmlx.exts import Map, Vector


class TestTransport(unittest.TestCase):
    """用解析收支、原求解器回放和不可行流量检验输运。"""

    def test_replay(self):
        """回放两相流量，核对每个 Cell 的相状态与每个 Face 的分相体积。

        Created by Codex, 2026-12-25
        """
        a, b = flow.create_model(), flow.create_model()
        for model in (a, b):
            for i, cell in enumerate(model.cells):
                for fluid in cell.fluids:
                    fluid.set_attr('temperature', 280.0 + i)
        pre = b.reg_cell_key('pre')
        b.get_cell(0).set_attr(pre, 123.0)
        for dt in (100.0, 50.0, 20.0):
            ref = a.iterate(dt=dt)
            q = tfc.as_numpy(a).faces.get_dv() / dt
            result = b.transport(dt, q=q)
            self.assertEqual(result['dt'], dt)
            self.assertAlmostEqual(result['cfl'], ref['cfl'], places=12)
            self.assertIsNone(b.get_flow_sol().solver)
            self.assertEqual(b.get_cell(0).get_attr(pre), 123.0)
            for fid in (0, 1):
                np.testing.assert_allclose(
                    [f.get_dv(fid) for f in b.faces], [f.get_dv(fid) for f in a.faces],
                    rtol=1e-10, atol=1e-17)
            np.testing.assert_allclose(_state(a), _state(b), rtol=1e-12)
        self.assertEqual(b.iterate(dt=1.0)['dt'], 1.0)

    def test_direction_and_reset(self):
        """核对正负方向、非连续数组、报告缓存及零流量清除旧记录。

        Created by Codex, 2026-12-25
        """
        model = external_flow.create_model()
        rate = model.reg_face_key('rate')
        q = np.array([-2e-5, 1e-5])[::-1]
        report = Map()
        result = model.get_flow_sol().transport(model, 10, q=q, fa_q=rate, report=report)
        self.assertEqual(report.to_dict(), result)
        self.assertAlmostEqual(result['cfl'], 0.2)
        np.testing.assert_allclose(flow.get_masses(model)[:, 0], [0.9, 1.3, 0.8])
        np.testing.assert_array_equal([f.get_attr(rate) for f in model.faces], q)
        mass = flow.get_masses(model)
        model.transport(10, q=Vector([0, 0]))
        np.testing.assert_array_equal(flow.get_masses(model), mass)
        self.assertEqual([f.get_dv(0) for f in model.faces], [0, 0])
        self.assertEqual(Seepage().transport(1, q=[])['cfl'], 0)

    def test_split_and_revisit(self):
        """两相线性相渗，区分整面一次完成、分批按原序和分批重排。

        Created by Codex, 2026-12-26
        """
        model = Seepage()
        for fid in range(2):
            model.set_kr(fid, [0., 1.], [0., 1.])
        for i, s in enumerate((.6, .2, .5, .5)):
            cell = model.add_cell()
            cell.pos = (i, 0, 0)
            cell.set_pore(p=1.e5, v=1., dp=1.e6, dv=.001)
            cell.fluid_number = 2
            for fluid, volume in zip(cell.fluids, (1 - s, s)):
                fluid.den, fluid.vis = 1000., 1.
                fluid.mass = volume * fluid.den
        for a, b in [(2, 3), (0, 1), (1, 2)]:
            model.add_face(a, b).cond = 1.

        q = [.05, .27, .27]
        report = model.transport(1., q=q)
        self.assertEqual(report['transport0'], 2)
        self.assertEqual(report['transport1'], 0)
        # 首轮 Face 0 完成，另外两面各走 0.135。Face 2 补入空位，第二轮
        # 在 Face 1 前完成，故两次从 Cell 1 转出时组成相同。
        fraction = (.2 + .135 * .6) / (1. + .135)
        np.testing.assert_allclose([f.get_dv(1) for f in model.faces],
                                   [.05 * .5, .27 * .6, .27 * fraction], rtol=0, atol=1.e-14)
        np.testing.assert_allclose(tfc.as_numpy(model).faces.get_dv(), q, rtol=0, atol=1.e-14)

    def test_exchange(self):
        """总量为零时，仅显式开启分异才允许发生反向交换。

        Created by Codex, 2026-12-25
        """
        model = flow.create_model()
        model.gravity = (9.81, 0, 0)
        q = np.zeros(model.face_number)
        mass = flow.get_masses(model)
        model.transport(1, q=q)
        np.testing.assert_array_equal(flow.get_masses(model), mass)
        model.transport(1, q=q, exchange_by_dr=True)
        self.assertGreater(abs(model.get_face(0).get_dv(0)), 0)
        np.testing.assert_allclose(tfc.as_numpy(model).faces.get_dv(), 0, atol=1e-20)
        np.testing.assert_allclose(flow.get_masses(model).sum(0), mass.sum(0), rtol=1e-12)

    def test_rejection(self):
        """第二条面输运不足时，应撤销第一条面的流量、流体和属性更新。

        Created by Codex, 2026-12-25
        """
        model = external_flow.create_model()
        rate = model.reg_face_key('rate')
        model.transport(1, q=[1e-5, 2e-5], fa_q=rate)
        model.get_cell(2).get_fluid(0).vis = 1e25
        mass = flow.get_masses(model)
        for q in ([1, 0], [1e-5, -1e-5], Vector([0, float('nan')])):
            with self.assertRaises(RuntimeError):
                model.transport(1, q=q, fa_q=rate)
            np.testing.assert_array_equal(flow.get_masses(model), mass)
            for f, value in zip(model.faces, (1e-5, 2e-5)):
                self.assertEqual(f.get_attr(rate), value)
                self.assertEqual(f.get_dv(0), value)
        for dt, q in [(0, [0, 0]), (np.inf, [0, 0]), (1, [0]), (1, [[0, 0]]),
                      (1, [np.nan, 0]), (1, [0, np.inf])]:
            with self.assertRaises(ValueError):
                model.transport(dt, q=q)
        model.transport(1, q=[1e-5, 0])


def _state(model):
    """返回质量、体积、饱和度和温度。

    Created by Codex, 2026-12-25
    """
    return np.array([(f.mass, f.vol, f.vol / cell.fluid_vol, f.get_attr('temperature'))
                     for cell in model.cells for f in cell.fluids])
