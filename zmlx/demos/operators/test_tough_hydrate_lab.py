"""ToughHydrateOperator 实验室尺度算例（lab_diss case_1/2/3）回归测试。

运行（在 projects/zml 下）::

    python -m unittest zmlx.demos.operators.test_tough_hydrate_lab

约 30 s；需要用户自行编译的 ``zmlx/operators/th.dll``（TOUGH+HYDRATE 是商业软件，
本仓库/发布包不随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
``zmlx/operators/th_dll/build_dll.sh``；缺省时整组跳过）。

覆盖：三例均被接受并推进到 3 天；水合物全部分解（释放 CH4 = 初始水合物中 CH4）；
终态压力降到背压量级、温度保持初值；写回一致（p/T/总流体体积）。

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 说明 th.dll 不随包分发，须用授权 T+H 源码自行编译。
"""
import os
import unittest

from zmlx.demos.operators import tough_hydrate_lab as demo
from zmlx.operators.tough_hydrate import DEFAULT_TH_DLL

HAVE_DLL = os.path.exists(DEFAULT_TH_DLL)


@unittest.skipUnless(HAVE_DLL, 'th.dll missing (commercial TOUGH+HYDRATE DLL is not bundled; build locally from licensed T+H source via zmlx/operators/th_dll/build_dll.sh)')
class LabDissThTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {name: demo.run_th(name) for name in demo.CASES}

    def test_all_accepted(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertTrue(m['accepted'], m)
                self.assertTrue(m['finished'], m)
                self.assertAlmostEqual(m['t_final'], demo.COMMON['time_s'], delta=1e-6)

    def test_hydrate_fully_dissociated(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertLess(m['sh_mean'], 1e-6, (name, m['sh_max']))
                ch4_full = m['m_hyd0'] * demo.MG
                self.assertLess(abs(m['ch4_released'] / ch4_full - 1.0), 1e-6,
                                (name, m['ch4_released']))

    def test_final_state_at_back_pressure(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                cfg = demo.CASES[name]
                self.assertLess(abs(m['p_mean'] / cfg['p_prod'] - 1.0), 0.05,
                                (name, m['p_mean']))
                self.assertLess(abs(m['T_mean'] - cfg['T']), 0.05, (name, m['T_mean']))

    def test_writeback_consistent(self):
        for name, m in self.results.items():
            with self.subTest(case=name):
                self.assertLess(m['writeback_dp'], 1e-6, (name, m['writeback_dp']))
                self.assertLess(m['writeback_dT'], 1e-9, (name, m['writeback_dT']))
                self.assertLess(m['writeback_dvol'], 1e-9, (name, m['writeback_dvol']))


if __name__ == '__main__':
    unittest.main()
