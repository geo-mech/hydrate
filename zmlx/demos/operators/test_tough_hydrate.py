"""TOUGH+HYDRATE 全耦合算子回归。运行 python -m unittest zmlx.demos.operators.test_tough_hydrate。

需要用户自行编译的 zmlx/operators/th.dll（TOUGH+HYDRATE 是商业软件，本仓库/发布包不
随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
zmlx/operators/th_dll/build_dll.sh）；没有时整组跳过。

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 说明 th.dll 不随包分发，须用授权 T+H 源码自行编译。
"""
import os
import unittest

import numpy as np

from zmlx import create_cube, tfc
from zmlx.demos.operators import tough_hydrate as demo
from zmlx.operators.tough_hydrate import (
    DEFAULT_TH_DLL,
    ToughHydrateOperator,
    _elem_name,
    _fit_element_perm,
)

HAVE_DLL = os.path.exists(DEFAULT_TH_DLL)


class TestToughHydrateHelpers(unittest.TestCase):
    """不依赖 DLL 的纯函数：渗透率拟合、单元命名。"""

    def test_perm_fit_uniform_is_exact(self):
        """均匀面 perm → 逐单元 perm 等于面 perm，残差为 0。"""
        n = 5
        f0 = np.arange(0, n - 1); f1 = f0 + 1
        p = np.full(n - 1, 2.96e-13)
        k, keep, err = _fit_element_perm(n, f0, f1, p)
        self.assertTrue(keep.all())
        self.assertLess(err, 1e-12)
        self.assertLess(np.abs(k - 2.96e-13).max() / 2.96e-13, 1e-6)

    def test_perm_fit_zero_face_dropped(self):
        """perm<=0 的面被标记为断开、不参与拟合。"""
        n = 4
        f0 = np.array([0, 1, 2]); f1 = np.array([1, 2, 3])
        p = np.array([2.0e-13, 0.0, 2.0e-13])
        k, keep, err = _fit_element_perm(n, f0, f1, p)
        self.assertEqual(keep.tolist(), [True, False, True])
        self.assertTrue(np.all(np.isfinite(k)))

    def test_elem_names_unique(self):
        names = [_elem_name(i) for i in range(2500)]
        self.assertEqual(len(set(names)), 2500)
        self.assertTrue(all(len(x) == 5 for x in names))


@unittest.skipUnless(HAVE_DLL, 'th.dll missing (commercial TOUGH+HYDRATE DLL is not bundled; build locally from licensed T+H source via zmlx/operators/th_dll/build_dll.sh)')
class TestToughHydrateOperator(unittest.TestCase):
    """1T 对照、写回一致性、步进语义与拒绝路径（需要 th.dll）。"""

    @classmethod
    def setUpClass(cls):
        cls.metrics = demo.run_checks(verbose=False)

    def test_1t_matches_tough_reference(self):
        m = self.metrics['1T']
        self.assertEqual(m['n_steps'], 55)
        self.assertLess(abs(m['ch4_rel_err']), 5e-3)
        self.assertLess(m['rmse_T'], 0.05)
        self.assertLess(m['rmse_sh'], 5e-3)
        self.assertLess(m['rmse_sg'], 5e-3)
        self.assertLess(m['max_abs_dp_ref'], 2.0e3)
        self.assertLess(m['writeback']['dp'], 1e-3)
        self.assertLess(m['writeback']['dsat'], 1e-12)
        self.assertEqual(m['info']['n_media'], 2)
        self.assertLess(m['info']['perm_fit_max_rel'], 1e-10)

    def test_1p_matches_tough_reference(self):
        m = self.metrics['1P']
        self.assertEqual(m['n_steps'], 28)
        self.assertLess(abs(m['ch4_rel_err']), 5e-3)
        self.assertLess(m['rmse_T'], 0.05)
        self.assertLess(m['rmse_sh'], 5e-3)
        self.assertLess(m['rmse_sg'], 5e-3)
        self.assertLess(m['max_abs_dp_ref'], 2.0e3)

    def test_multiple_instances(self):
        """demo 中多个独立算子实例（各自 DLL 副本）的一致性检查已通过。"""
        self.assertTrue(self.metrics['instances_identical'])

    def test_advance_validation(self):
        model = demo.build_1t_model()
        op = ToughHydrateOperator()
        with self.assertRaises(ValueError):
            op.advance(model, 0.0)
        with self.assertRaises(ValueError):
            op.advance(model, -1.0)
        self.assertFalse(op.attached)

    def test_second_model_rejected(self):
        m1 = demo.build_1t_model(); m2 = demo.build_1t_model()
        op = ToughHydrateOperator()
        r = op(m1)
        self.assertTrue(r.accepted)
        with self.assertRaises(RuntimeError):
            op(m2)

    def test_unsupported_model_rejected(self):
        """不是 3 种流体（gas/liq/sol）布局的模型 → ValueError；有注入器 → NotImplementedError。"""
        mesh = create_cube(x=(-0.5, 0.5), y=(-0.5, 0.5), z=(-0.5, 0.5))
        # 用 hydrate.create_kwargs 去掉固体，构造只有两相流体的模型
        from zmlx.scen import hydrate
        kw = hydrate.create_kwargs(gravity=[0, 0, 0], mesh=mesh, porosity=0.3,
                                   pore_modulus=1e8, denc=1.82e6, temperature=280.0,
                                   p=4e6, s={'h2o': 1.0}, perm=2.96e-13, dist=0.1,
                                   heat_cond=3.1)
        kw['fludefs'] = kw['fludefs'][:2]
        kw['reactions'] = None
        m2 = tfc.create(**kw)
        with self.assertRaises(ValueError):
            ToughHydrateOperator()(m2)

        m3 = demo.build_1t_model()
        m3.set_text(key='prod_settings', text='[]')
        m3.set_text(key='prod_settings', text='''
- index: 0
  t: [0, 1e20]
  p: [3e6, 3e6]
''')
        with self.assertRaises(NotImplementedError):
            ToughHydrateOperator()(m3)


if __name__ == '__main__':
    unittest.main()
