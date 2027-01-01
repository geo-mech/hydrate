"""ToughHydrateOperator 的 prod_v2 版本回归测试（短时 10 天，完整 3 年见 demo）。

运行（在 projects/zml 下）::

    python -m unittest zmlx.demos.operators.test_tough_hydrate_prod_v2

约 8 s；需要用户自行编译的 ``zmlx/operators/th.dll``（TOUGH+HYDRATE 是商业软件，
本仓库/发布包不随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
``zmlx/operators/th_dll/build_dll.sh``；缺省时整组跳过）。
完整 3 年（约 2 min）用 ``tough_hydrate_prod_v2.run_th()`` 或直接跑 demo。

覆盖：10 天推进被接受并到达目标时刻；水合物开始分解、井附近降压；写回一致；
介质分组 5 个（储层/隔层/上边界/下边界/井 —— k 覆盖生效）。

Created by DeepSeek, 2026-12-28
Modified by DeepSeek, 2026-12-30: 说明 th.dll 不随包分发，须用授权 T+H 源码自行编译。
"""
import os
import unittest

from zmlx.demos.operators import tough_hydrate_prod_v2 as demo
from zmlx.operators.tough_hydrate import DEFAULT_TH_DLL

HAVE_DLL = os.path.exists(DEFAULT_TH_DLL)
T_SHORT = 10.0 * 86400.0


@unittest.skipUnless(HAVE_DLL, 'th.dll missing (commercial TOUGH+HYDRATE DLL is not bundled; build locally from licensed T+H source via zmlx/operators/th_dll/build_dll.sh)')
class ProdV2ThTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = demo.run_th(dict(time_s=T_SHORT))

    def test_accepted(self):
        r = self.r
        self.assertTrue(r['accepted'], r)
        self.assertTrue(r['finished'], r)
        self.assertAlmostEqual(r['t_final'], T_SHORT, delta=1e-6)

    def test_hydrate_dissociates(self):
        r = self.r
        self.assertLess(r['m_hyd1'], r['m_hyd0'])
        frac = r['ch4_released'] / (r['m_hyd0'] * demo.MG)
        self.assertGreater(frac, 1e-3)
        self.assertLess(frac, 0.1)
        self.assertLess(r['p_min'], 0.6 * demo.PARAMS['p_ref'])   # 井附近降压到 6 MPa 以下

    def test_media_groups(self):
        """逐单元 k 覆盖生效：储层/隔层/上边界/下边界/井 共 5 组介质。"""
        self.assertEqual(self.r['n_media'], 5)

    def test_writeback_consistent(self):
        r = self.r
        self.assertLess(r['writeback_dp'], 1e-6, r['writeback_dp'])
        self.assertLess(r['writeback_dT'], 1e-9, r['writeback_dT'])
        self.assertLess(r['writeback_dvol'], 1e-9, r['writeback_dvol'])


if __name__ == '__main__':
    unittest.main()
