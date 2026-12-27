"""水合物动力学算子回归。运行 python -m unittest zmlx.demos.operators.test_hydrate_kinetic。

Created by DeepSeek, 2026-12-26
Modified by Codex, 2026-12-27: 实测拒步重试、掩码隔离、双向反应和显热收支。
"""

import math
import unittest

import numpy as np

from zmlx import create_cube, hydrate, tfc
from zmlx.demos.operators import hydrate_kinetic as demo
from zmlx.fluids import create_ch4, create_h2o
from zmlx.operators.hydrate_kinetic import (
    MG,
    HydrateKineticOperator,
    disable_builtin_reaction,
)


def build_model(*, order=None, **extra):
    """按 demo.create_model 的参数建模型；``extra`` 透传给 hydrate.create_kwargs，
    ``order`` 可重排 fludefs（如 ``(1, 0, 2)`` 把液/气对调，固体仍在末尾）."""
    kw = hydrate.create_kwargs(
        gravity=(0, 0, 0), dt_min=1.0e-6, dt_max=10.0, cfl=0.1,
        mesh=create_cube(x=(-0.5, 0.5), y=(-0.5, 0.5), z=(-0.5, 0.5)),
        porosity=0.30, pore_modulus=1.0e8, denc=1.82e6,
        temperature=273.15 + 1.2, p=4.0e6,
        s={'h2o': 0.5, 'ch4_hydrate': 0.5},
        perm=2.96e-13, dist=0.001, heat_cond=3.1,
        ch4_def=create_ch4(t_min=270.0, t_max=350.0, p_min=1.0e5, p_max=45.0e6),
        h2o_def=create_h2o(t_min=270.0, t_max=330.0, p_min=1.0e5, p_max=45.0e6),
        **extra)
    if order is not None:
        kw['fludefs'] = [kw['fludefs'][i] for i in order]
    return tfc.create(**kw)


def heated_dm(model, **kw):
    """关闭内置反应、把各流体温度抬到 285 K 后调用一次算子，返回分解量 [kg]."""
    disable_builtin_reaction(model)
    ft = model.get_flu_key('temperature')
    c = model.get_cell(0)
    for i in range(c.fluid_number):
        c.get_fluid(i).set_attr(ft, 285.0)
    res = HydrateKineticOperator(phi=0.30, perm=2.96e-13, **kw)(model, 1.0)
    assert res.accepted, res.max_residual
    return float(res.dm[0])


class TestHydrateKinetic(unittest.TestCase):
    """公式、静态关闭内置反应、局部隐式守恒与失败语义。"""

    def test_formulas(self):
        """Pe 分段多项式、盐温降、PR 密度、饱和蒸气压与 TOUGH+HYDRATE 参考值一致。"""
        err = demo.check_formulas()
        self.assertLess(err, 1.0e-3)

    def test_disable_and_operator(self):
        """关闭内置反应后 iterate 不改水合物；算子步满足计量、区间、降温与残差。"""
        out = demo.run_decomposition()
        self.assertGreater(out['dm'], 0.0)
        self.assertLess(out['residual'], 1.0e-2)
        self.assertLess(out['temperature_after'], 285.0)
        self.assertGreater(out['p_after'], 0.0)

    def test_failure_and_validation(self):
        """非法 dt 抛 ValueError；未接受时不改写模型状态。"""
        model = demo.create_model()
        disable_builtin_reaction(model)
        op = HydrateKineticOperator(phi=0.30, perm=2.96e-13)
        with self.assertRaises(ValueError):
            op(model, dt=0.0)
        with self.assertRaises(ValueError):
            op(model, dt=np.nan)
        # 低温平衡态：无分解驱动力，dm 应为 0 或极小且状态可接受
        before = demo.fluid_masses(model)
        result = op(model, dt=1.0)
        self.assertTrue(result.accepted)
        after = demo.fluid_masses(model)
        self.assertLess(max(abs(a - b) for a, b in zip(after, before)), 1.0e-6)

    def test_rejection_and_retry(self):
        """强制迭代不收敛，验证拒步原子性和重试结果。

        Created by Codex, 2026-12-27
        """
        model = build_model()
        disable_builtin_reaction(model)
        c = model.get_cell(0)
        ft = model.get_flu_key('temperature')
        for i in range(c.fluid_number):
            c.get_fluid(i).set_attr(ft, 285.)

        def snapshot():
            """Created by Codex, 2026-12-27"""
            return (demo.fluid_masses(model), c.pre, tfc.get_time(model), tfc.get_step(model),
                    [c.get_fluid(i).get_attr(ft) for i in range(c.fluid_number)])

        before = snapshot()
        result = HydrateKineticOperator(n_iter=1)(model, 1.)
        self.assertFalse(result.accepted)
        self.assertGreater(result.max_residual, 0.01)
        self.assertEqual(snapshot(), before)
        retry = HydrateKineticOperator()(model, 1.)
        self.assertTrue(retry.accepted)
        self.assertAlmostEqual(retry.dm[0], heated_dm(build_model()), places=12)

    def test_nonfinite_and_shape(self):
        """非法参数不能产生成功报告。

        Created by Codex, 2026-12-27
        """
        model = build_model()
        for kw in (dict(K0=np.nan), dict(tol=np.inf), dict(n_iter=0),
                   dict(cells=[True, False]), dict(phase_factor=[np.nan]),
                   dict(phase_factor=[[1.]]), dict(ice_c=0), dict(salt_c=0), dict(phi=1.)):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                HydrateKineticOperator(**kw)(model, 1.)

    def test_disabled_rate(self):
        """同时有气、水、水合物时，关闭速率也必须严格保持静止。

        Created by Codex, 2026-12-27
        """
        model = build_model()
        disable_builtin_reaction(model)
        c = model.get_cell(0)
        c.get_fluid(0).vol = 0.03
        c.get_fluid(1).vol = 0.12
        before = demo.fluid_masses(model)
        for kw in (dict(K0=0.), dict(area_factor=0.), dict(phase_factor=0.)):
            result = HydrateKineticOperator(**kw)(model, 1.)
            self.assertTrue(result.accepted)
            self.assertEqual((result.dm[0], result.rate[0]), (0., 0.))
            self.assertEqual(demo.fluid_masses(model), before)

    def test_initial_rate(self):
        """用独立三次方程求根和定点物性，检查两向初始速率的绝对量级。

        Created by Codex, 2026-12-27
        """
        def fugacity(p, t):
            """用 PR 最大实根算逸度，独立于被测算子的 Newton 实现。

            Created by Codex, 2026-12-27
            """
            tr = t / 190.56
            pr = p / 4.600155e6
            kappa = 0.37464 + 1.54226 * 0.011 - 0.26992 * 0.011 ** 2
            a = 0.45724 * pr * ((1 + kappa * (1 - math.sqrt(tr))) / tr) ** 2
            b = 0.07780 * pr / tr
            roots = np.roots([1, b - 1, a - 2*b - 3*b*b, b*(b + b*b - a)])
            z = max(r.real for r in roots if abs(r.imag) < 1e-10)
            ratio = (z + b + math.sqrt(2)*b) / (z + b - math.sqrt(2)*b)
            return p * math.exp(z - 1 - a * math.log(ratio) / (math.sqrt(8)*b)) / (z - b)

        for t, pe, ps in [(274.0, 2814159.75863, 650.02), (280., 5184949.23468, 991.81636)]:
            model = build_model()
            disable_builtin_reaction(model)
            c = model.get_cell(0)
            c.get_fluid(0).vol = .03
            c.get_fluid(1).vol = .12
            for i in range(3):
                c.get_fluid(i).set_attr(model.get_flu_key('temperature'), t)
            area = 3 * math.sqrt(.30**3 / (45 * 2.96e-13)) * .5**(2/3)
            drive = fugacity(pe, t) - fugacity(4e6, t)
            initial = (0.016043 + 6*0.018015268) * 3.6e4 * math.exp(-81000 / (8.314*t))
            initial *= area * drive * (1 - ps / 4e6)
            dt = 1e-5
            result = HydrateKineticOperator()(model, dt)
            self.assertTrue(result.accepted)
            # 1 m³ 体积。容差计入隐式末态与初态之差及 PR 对数项常数的舍入。
            self.assertAlmostEqual(result.dm[0] / dt / initial, 1., delta=2e-4)

    def test_bidirectional_energy(self):
        """从各相实际质量、比热和温度独立核算生成与分解的收支。

        Created by Codex, 2026-12-27
        """
        for temperature, direction in ((274.35, -1), (285., 1)):
            model = build_model(has_inh=True)
            disable_builtin_reaction(model)
            c = model.get_cell(0)
            ft = model.get_flu_key('temperature')
            fc = model.get_flu_key('specific_heat')
            gas, liquid, solid = (c.get_fluid(i) for i in range(3))
            water, salt = (liquid.get_component(i) for i in range(2))
            hyd, ice = (solid.get_component(i) for i in range(2))
            gas.vol, water.vol, salt.vol = 0.03, 0.119, 0.001
            for phase in (gas, liquid, solid):
                phase.set_attr(ft, temperature)
            components = (gas, water, hyd, salt, ice)
            before = np.array([f.mass for f in components])
            energy = sum(f.mass * f.get_attr(fc) * (temperature - 273.15) for f in components)
            result = HydrateKineticOperator()(model, 1.)
            self.assertTrue(result.accepted)
            dm = before[2] - hyd.mass
            self.assertGreater(direction * dm, 0)
            change = np.array([f.mass for f in components]) - before
            np.testing.assert_allclose(change, dm * np.array([16/124, 108/124, -1, 0, 0]),
                                       rtol=0, atol=1e-12)
            self.assertEqual((salt.get_attr(ft), ice.get_attr(ft)), (temperature, temperature))
            final = sum(f.mass * f.get_attr(fc) * (f.get_attr(ft) - 273.15) for f in components)
            latent = dm * 33.72995 * (13521 - 4.02 * temperature)
            self.assertAlmostEqual(final - energy + latent, 0, delta=1e-6)

    def test_index_resolution(self):
        """流体/组分索引：缺省按名称识别；打乱顺序/显式索引/无名称回退结果一致."""
        op = HydrateKineticOperator(phi=0.30, perm=2.96e-13)
        idx = op._resolve(build_model())
        self.assertEqual((idx['gas'], idx['liq'], idx['solid']), (0, 1, 2))
        self.assertEqual((idx['water_c'], idx['salt_c']), (0, None))
        self.assertEqual((idx['hydrate_c'], idx['ice_c']), (0, 1))

        base = heated_dm(build_model())
        # 流体顺序 [liq, gas, sol]：按 FluDef 名称识别
        swapped = build_model(order=(1, 0, 2))
        idx2 = op._resolve(swapped)
        self.assertEqual((idx2['gas'], idx2['liq'], idx2['solid']), (1, 0, 2))
        self.assertAlmostEqual(heated_dm(swapped), base, places=12)
        # 显式索引（序号或名称）
        explicit = heated_dm(build_model(), gas_f='gas', liq_f=1, sol_f='sol',
                             water_c=0, salt_c=False, ice_c='h2o_ice')
        self.assertAlmostEqual(explicit, base, places=12)
        # 无名称 → 回退旧约定 0/1/2
        anon = build_model()
        for i in range(anon.fludef_number):
            anon.get_fludef(i).name = ''
        idx3 = op._resolve(anon)
        self.assertEqual((idx3['gas'], idx3['liq'], idx3['solid']), (0, 1, 2))
        self.assertEqual(idx3['ice_c'], 1)
        self.assertAlmostEqual(heated_dm(anon), base, places=12)
        # 含盐模型：salt_c 自动识别为 1
        idx4 = op._resolve(build_model(has_inh=True))
        self.assertEqual((idx4['water_c'], idx4['salt_c']), (0, 1))
        # 非法参数 / 越界索引
        with self.assertRaises(ValueError):
            HydrateKineticOperator(phi=0.30, gas_f=True)
        with self.assertRaises(ValueError):
            HydrateKineticOperator(phi=0.30, sol_f=9)(build_model(), 1.0)
        with self.assertRaises(ValueError):
            HydrateKineticOperator(phi=0.30, gas_f=1)(build_model(), 1.0)

    def test_unsupported_components_rejected(self):
        """多组分气相/溶解态 CH4 自动识别时抛 ValueError；显式液相索引可绕过."""
        op = HydrateKineticOperator(phi=0.30, perm=2.96e-13)
        with self.assertRaises(ValueError):
            op(build_model(has_co2=True), 1.0)
        with self.assertRaises(ValueError):
            op(build_model(has_ch4_in_liq=True), 1.0)
        # 显式 water_c/salt_c：忽略未列出的液相组分（已知近似）
        dm = heated_dm(build_model(has_ch4_in_liq=True), water_c=0, salt_c=False)
        self.assertGreater(dm, 0.0)

    def test_mass_conservation_with_heat(self):
        """把温度抬到 285 K 后分解量不超过初始水合物，且组分系数为 16/124。"""
        model = demo.create_model()
        disable_builtin_reaction(model)
        c = model.get_cell(0)
        ft = model.get_flu_key('temperature')
        for i in range(c.fluid_number):
            c.get_fluid(i).set_attr(ft, 285.0)
        mh0, mg0, mw0 = demo.fluid_masses(model)
        op = HydrateKineticOperator(phi=0.30, perm=2.96e-13)
        res = op(model, dt=1.0)
        self.assertTrue(res.accepted)
        mh1, mg1, mw1 = demo.fluid_masses(model)
        dm = mh0 - mh1
        self.assertLessEqual(dm, mh0)
        self.assertAlmostEqual(dm, float(res.dm[0]), places=10)
        self.assertAlmostEqual(mg1 - mg0, MG * dm, places=10)
        self.assertAlmostEqual(mw1 - mw0, (1.0 - MG) * dm, places=10)


if __name__ == '__main__':
    unittest.main()
