"""ToughHydrateOperator 复算 TOUGH+HYDRATE v1.5 随包 15 算例的回归测试。

运行（在 projects/zml 下，或本目录内 ``python -m unittest``）::

    python -m unittest zmlx.demos.operators.test_tough_hydrate_cases

需要用户自行编译的 ``zmlx/operators/th.dll``（TOUGH+HYDRATE 是商业软件，本仓库/发布包
不随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
``zmlx/operators/th_dll/build_dll.sh``），没有时整组跳过。全部 15 例约 9 s。

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 说明 th.dll 不随包分发，须用授权 T+H 源码自行编译。
"""
import os
import unittest

from zmlx.demos.operators import tough_hydrate_cases as demo
from zmlx.operators.tough_hydrate import DEFAULT_TH_DLL

HAVE_DLL = os.path.exists(DEFAULT_TH_DLL)


@unittest.skipUnless(HAVE_DLL, 'th.dll missing (commercial TOUGH+HYDRATE DLL is not bundled; build locally from licensed T+H source via zmlx/operators/th_dll/build_dll.sh)')
class OperatorCasesTest(unittest.TestCase):
    """15 个随包算例经算子（th.dll）复算与参考对照。"""

    @classmethod
    def setUpClass(cls):
        cls.results = {}
        for name in demo.CASES:
            summary, _ = demo.run_case(name)
            cls.results[name] = summary

    def test_all_cases_accepted(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertTrue(m['accepted'], m)
                self.assertGreater(m['steps'], 0, m)
                self.assertGreater(m['t_final'], 0.99 * m['t_ref'], m)

    def test_ch4_released_matches_reference(self):
        """累计释放 CH4 与 T+H 参考差 < 0.5%（多数 < 0.2%）。"""
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertLess(abs(m['ch4_rel_err_pct']), 0.5, (name, m['ch4_rel_err_pct']))

    def test_final_profile_matches_reference(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertLess(m['rmse_T'], 5e-3, (name, m['rmse_T']))
                self.assertLess(m['rmse_sh'], 5e-3, (name, m['rmse_sh']))
                self.assertLess(m['rmse_sg'], 5e-3, (name, m['rmse_sg']))
                self.assertLess(m['rmse_sa'], 5e-2, (name, m['rmse_sa']))
                if m['rmse_xinh'] is not None:
                    self.assertLess(m['rmse_xinh'], 1e-4, (name, m['rmse_xinh']))

    def test_writeback_consistent(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertLess(m['writeback_dp'], 1e-6, (name, m['writeback_dp']))
                self.assertLess(m['writeback_dT'], 1e-9, (name, m['writeback_dT']))
                self.assertLess(m['writeback_dvol'], 1e-9, (name, m['writeback_dvol']))

    def test_feature_coverage(self):
        """15 例覆盖：动力学 6、含盐 3、井/加热 4。"""
        ms = self.results
        self.assertEqual(len(ms), 15)
        self.assertEqual(sum(m['eos'] == 'kinetic' for m in ms.values()), 6)
        self.assertEqual(sum(m['inhibitor'] for m in ms.values()), 3)
        self.assertEqual(sum(m['wells'] for m in ms.values()), 4)


if __name__ == '__main__':
    unittest.main()
