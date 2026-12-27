"""TOUGH+HYDRATE 对照的数据与步进检查，直接运行 python -m unittest。

Created by Codex, 2026-12-26
Modified by Codex, 2026-12-26: 检查毛管驱动、显热守恒和独立细步长参考。
Modified by Codex, 2026-12-27: 增加掩码隔离、井口组分、流量波动与精确终点检查。
Modified by Codex, 2026-12-27: 检查累计曲线保留反向净变化。
"""
import json
import unittest

import numpy as np
import run_all
import z_1T
import z_1TbS
import z_VB
import z_kinetic as zk
import z_th
from z_column import capillary_drive, phase_data, water_temperature
from z_common import ROOT, refs
from z_compare import compare_profile, compare_well, history, refined_reference
from zmlx import tfc


class VerificationTest(unittest.TestCase):
    def test_curve_direction(self):
        """生成、分解工况按主方向定正负，保留早期反向变化。

        Created by Codex, 2026-12-27
        """
        from plot_validation import clean_xy

        rows = [dict(t_s=0, z_kg=0, th_kg=0), dict(t_s=1, z_kg=-2, th_kg=3)]
        for consumed, sign in ((False, 1), (True, -1)):
            t, z, th = clean_xy(rows, consumed)
            self.assertEqual((t.tolist(), z.tolist(), th.tolist()), ([1], [-2 * sign], [3 * sign]))

    def test_drive(self):
        """同饱和度无驱动，交换两端符号翻转，边界使用内部水相流度占比。

        Created by Codex, 2026-12-26
        """
        wet = phase_data(1.0, 1e-3, 1e-5)
        dry = phase_data(0.8, 1e-3, 1e-5)
        self.assertEqual(capillary_drive(dry, dry), 0)
        self.assertGreater(capillary_drive(wet, dry), 0)
        self.assertAlmostEqual(capillary_drive(dry, wet), -capillary_drive(wet, dry))
        pc, w, g = dry
        self.assertAlmostEqual(capillary_drive(wet, dry, boundary=True), -pc * w / (w + g))

    def test_net_heat(self):
        """验证净通量为零、内流、外流、内部双向汇流时的显热平衡。

        Created by Codex, 2026-12-26
        """
        old = np.array([2., 3., 4.])
        t = np.array([315., 300., 280., 290.])
        np.testing.assert_allclose(water_temperature(old, old, t), t[1:])
        for new in (np.array([1., 5., 3.]), np.array([2., 4., 5.]), np.array([2., 2., 3.])):
            result = water_temperature(old, new, t)
            inflow = sum(new - old)
            upstream = t[0] if inflow > 0 else result[0]
            self.assertAlmostEqual(new @ result - old @ t[1:], inflow * upstream)
            self.assertTrue(np.all((result >= t.min()) & (result <= t.max())))

    def test_ice_refinement(self):
        """检验同一重启流程的粗步长对照及最细两档冰剖面的差异。

        Created by Codex, 2026-12-26
        """
        data = json.loads((ROOT / 'ice_steps.json').read_text(encoding='utf-8'))
        times, masses = history(data['case'], data['end_s'])
        early = times <= data['split_s']
        np.testing.assert_allclose(data['early_times_s'], times[early])
        trials = data['trials']
        np.testing.assert_allclose(trials[0]['early_ch4_kg'], masses[early], atol=1e-7)
        # 使用相同的后期步长上限隔离 SAVE 续算误差。原随包算例的后期上限不同。
        np.testing.assert_allclose(trials[0]['final_si'], data['uninterrupted_si'], atol=2e-5)
        self.assertTrue(np.all(np.diff([d['dt_max_s'] for d in trials]) < 0))
        np.testing.assert_allclose(trials[-1]['final_si'], trials[-2]['final_si'], atol=0.002)

    def test_references(self):
        """六组时序和活动网格必须完整，打印值补足水相舍入误差后逐项核对。

        Created by Codex, 2026-12-26
        """
        counts = {'1T': 55, '1P': 34, '1P_ice': 57, '1TbS': 235, '3T': 34, 'VB': 51}
        self.assertEqual(set(counts), set(run_all.CASES))
        for name, count in counts.items():
            with self.subTest(case=name):
                case = 'Test_' + name
                module = run_all.CASES[name][0]
                end = module.T_CMP if name == '1TbS' else module.T_END
                times, mass = history(case, end)
                self.assertEqual(len(times), count)
                self.assertEqual(times[-1], end)
                self.assertEqual(mass[-1] < 0, name == '1TbS')
                rows = refs()['cases'][case]['profile']
                n = 31 if name == '3T' else 10
                self.assertEqual([r['name'] for r in rows], [f'A00{i:2d}' for i in range(1, n + 1)])
                actual = [dict(r, sa=1 - r['sh'] - r['sg'] - r['si']) for r in rows]
                metrics, _ = compare_profile(actual, rows)
                self.assertLess(metrics.pop('rmse_SA'), 2e-5)
                self.assertFalse(any(metrics.values()))

    def test_misalignment(self):
        """旧 VB 终点、少格、错序、重复、非有限值和饱和度不闭合均须失败。

        Created by Codex, 2026-12-26
        """
        with self.assertRaises(ValueError):
            history('Test_VB', 874000)
        rows = refs()['cases']['Test_VB']['profile']
        for bad in (rows[:-1], rows[::-1], rows[1:] + rows[-1:],
                    [dict(rows[0], T=np.nan)] + rows[1:],
                    [dict(rows[0], sg=0.9)] + rows[1:]):
            with self.assertRaises(ValueError):
                compare_profile(bad, rows)

    def test_salt(self):
        """用冷端参考盐度和 T-Shift 检查质量分数向摩尔分数的转换。

        Created by Codex, 2026-12-26
        """
        cold = refs()['cases']['Test_1TbS']['profile'][0]
        self.assertEqual(z_1TbS.salt_shift(0.0), 0)
        self.assertAlmostEqual(z_1TbS.salt_shift(cold['xinh']), 2.763239, delta=0.001)
        with self.assertRaises(ValueError):
            z_1TbS.salt_shift(-0.01)

    def test_kinetic_formula(self):
        """动力学辅助公式与 T+H：Pe、盐温降、PR 密度与饱和蒸气压。

        Created by DeepSeek, 2026-12-26
        """
        ts = np.array([271.6, 272.5, 273.15, 274.0, 274.7, 275.2, 280.0, 290.0])
        pe = zk.pe_vec(ts)
        np.testing.assert_allclose(pe, [z_th.pe_th(t) for t in ts], rtol=1e-12)
        np.testing.assert_allclose(zk.salt_shift_mass(np.array([0.0, 0.01])),
                                   [0.0, z_1TbS.salt_shift(0.01)], rtol=1e-12)
        # T+H 输出 Dens_Gas：4.8503435 MPa / 279.33672 K = 38.232 kg/m3
        z, phi = zk.pr_z_phi(np.array([4.8503435e6]), np.array([279.33672]))
        rho = 4.8503435e6 * 0.016043 / (z[0] * 8.314 * 279.33672)
        self.assertAlmostEqual(rho, 38.232, delta=0.01)
        self.assertTrue(0 < phi[0] < 1)
        self.assertAlmostEqual(zk.psat_vec(np.array([274.15]))[0], 657.09, delta=1.0)

    def test_kinetic_operator(self):
        """0D 检查：静态关反应、组分守恒、温度下降、dm 区间与二分残差。

        Created by DeepSeek, 2026-12-26
        """
        model = z_1T.build(dt_max=10.0, th_fluid=True)
        zk.disable_builtin_reaction(model)
        idx = model.get_cell_key('temperature')
        before = [model.get_cell(i).get_fluid(2).get_component(0).mass
                  for i in (1, 2)]
        tfc.iterate(model, dt=1.0)
        after = [model.get_cell(i).get_fluid(2).get_component(0).mass
                 for i in (1, 2)]
        np.testing.assert_allclose(after, before, rtol=1e-12)

        # 把 cell 1 流体温度抬高到 285 K（远高于 4 MPa 下的 Teq），应分解
        ft, fc = model.get_flu_key('temperature'), model.get_flu_key('specific_heat')
        d = tfc.as_numpy(model)
        c1 = model.get_cell(1)
        c1.get_fluid(0).set_attr(ft, 285.0)
        c1.get_fluid(1).set_attr(ft, 285.0)
        c1.get_fluid(2).get_component(0).set_attr(ft, 285.0)
        mh0 = c1.get_fluid(2).get_component(0).mass
        mg0 = c1.get_fluid(0).mass
        mw0 = c1.get_fluid(1).get_component(0).mass
        T0 = 285.0
        op = zk.THKineticOperator(phi=0.30, perm=z_1T.PERM)
        res = op(model, dt=1.0)
        self.assertTrue(res.accepted, res.max_residual)
        dm = res.dm[1]
        self.assertGreater(dm, 0.0)
        self.assertLessEqual(dm, mh0)
        other = np.arange(len(res.dm)) != 1
        self.assertTrue(np.all(np.abs(res.dm[other]) < 1.0e-50))
        mh1 = c1.get_fluid(2).get_component(0).mass
        mg1 = c1.get_fluid(0).mass
        mw1 = c1.get_fluid(1).get_component(0).mass
        self.assertAlmostEqual(mh0 - mh1, dm, places=10)
        self.assertAlmostEqual(mg1 - mg0, zk.MG * dm, places=10)
        self.assertAlmostEqual(mw1 - mw0, (1.0 - zk.MG) * dm, places=10)
        # 分解吸热：流体加权温度应下降
        Tf = c1.get_fluid(0).get_attr(ft)
        self.assertLess(Tf, T0)
        # 与 T+H 相平衡、PR 逸度同式的独立手算比较速率符号
        Tk = 0.5 * (T0 + Tf)
        pe = z_th.pe_th(Tk)
        self.assertGreater(pe, c1.pre)  # 高温下 Peq > P，应分解

    def test_masked_cell_is_unchanged(self):
        """另一格正在反应时，掩码外的非等温单元必须不受影响。

        Created by Codex, 2026-12-27
        """
        model = z_1T.build(dt_max=10.0, th_fluid=True)
        zk.disable_builtin_reaction(model)
        ft = model.get_flu_key('temperature')
        cell = model.get_cell(1)
        cell.get_fluid(1).set_attr(ft, 285.)
        mask = np.zeros(model.cell_number, dtype=bool)
        mask[2] = True
        for j in range(3):
            model.get_cell(2).get_fluid(j).set_attr(ft, 285.)
        fluids = [cell.get_fluid(j) for j in range(3)]
        before = [(f.mass, f.get_attr(ft)) for f in fluids]
        result = zk.THKineticOperator(cells=mask)(model, 1.)
        self.assertTrue(result.accepted)
        self.assertGreater(result.dm[2], 0)
        self.assertEqual((result.dm[1], result.rate[1]), (0., 0.))
        self.assertEqual(before, [(f.mass, f.get_attr(ft)) for f in fluids])

    def test_vb_step(self):
        """短算验证大步跨多个输出时刻、截尾、边界表末外推和初始库存。

        Created by Codex, 2026-12-26
        """
        self.assertEqual(z_VB._interp(884000), (2.7e6, 274.15))
        model, opts, active = run_all.build_case('VB', 30)
        tfc.set_dt(model, 1.0)
        times = np.array([0.25, 0.5, 1.0, 1.125])
        initial, masses, peak = run_all.advance(model, opts, active, times, 30)
        self.assertAlmostEqual(initial, 137.955)
        self.assertAlmostEqual(masses[1], (initial + masses[2]) / 2)
        self.assertAlmostEqual(masses[0], (initial + masses[1]) / 2)
        self.assertEqual(tfc.get_time(model), times[-1])
        self.assertEqual(peak, 1.0)
        self.assertAlmostEqual(masses[-1], sum(
            row['mh'] for row in run_all.profile(model, active, False)))


    def test_extended_references(self):
        """九个新增算例（动力学 5 + 定流量井 4）的参考数据完整、网格与闭合一致。

        Created by DeepSeek, 2026-12-27
        """
        spec = {'Test_1Tk': (10, 61), 'Test_1Pk': (10, 33),
                'Test_1TbSk': (10, 299), 'Test_1TbSk2': (10, 300),
                'Test_VBk': (10, 31), 'Test_2Qp': (32, 47),
                'Test_3Qp': (32, 88), 'Test_3Qpk': (32, 27),
                'Test_2D': (2500, 17)}
        r = refs()
        for case, (n, count) in spec.items():
            with self.subTest(case=case):
                data = r['cases'][case]
                times, mass = history(case, data['time_s'])
                self.assertEqual(len(times), count)
                self.assertEqual(times[-1], data['time_s'])
                self.assertEqual(len(data['profile']), n)
                rows = data['profile']
                names = [x['name'] for x in rows]
                if n == 10:
                    expect = [f'A00{i:2d}' for i in range(1, 11)]
                elif n == 32:
                    expect = [f'A00{i:2d}' for i in range(0, 32)]
                else:
                    expect = None
                if expect is not None:
                    self.assertEqual(names, expect)
                else:
                    self.assertEqual(names[0], 'A00 0')
                    self.assertEqual(names[-1], 'A1D49')
                    self.assertEqual(len(set(names)), n)
                for row in rows:
                    total = row['sh'] + row['sa'] + row['sg'] + row['si']
                    self.assertAlmostEqual(total, 1.0, delta=1e-4)
                if case == 'Test_3Qpk':
                    # 3Qpk 的网格/初态与 3Qp 相同，只是动力学参数不同
                    self.assertAlmostEqual(data['status_final']['cum_mass'], 17100.128, delta=1e-2)
                if case == 'Test_VBk':
                    self.assertAlmostEqual(data['status_final']['cum_mass'], 8.9752683, delta=1e-6)

    def test_refined_references(self):
        """refined_refs.json：六例加密参考完整、终值与抽稀时序一致，可切换对照。

        Created by DeepSeek, 2026-12-27
        """
        expected = {'Test_1Tk': 30.0, 'Test_1Pk': 100.0, 'Test_2Qp': 500.0,
                    'Test_3Qp': 200.0, 'Test_3Qpk': 200.0, 'Test_2D': 200.0}
        r = refs()
        for case, dt_max in expected.items():
            with self.subTest(case=case):
                ref = refined_reference(case)
                self.assertIsNotNone(ref)
                self.assertEqual(ref['dt_max_s'], dt_max)
                self.assertEqual(ref['time_s'], r['cases'][case]['time_s'])
                self.assertEqual(float(ref['times'][-1]), ref['time_s'])
                self.assertTrue(np.all(np.diff(ref['times']) > 0))
                self.assertAlmostEqual(float(ref['mass'][-1]), ref['th_value'], places=6)
                times, mass = history(case, ref['time_s'], refined=True)
                self.assertTrue(np.array_equal(times, ref['times']))
                self.assertTrue(np.array_equal(mass, ref['mass']))
        # 未提供加密参考的算例：refined_reference 为 None，history(refined=True) 抛错
        self.assertIsNone(refined_reference('Test_1TbSk'))
        with self.assertRaises(ValueError):
            history('Test_1TbSk', r['cases']['Test_1TbSk']['time_s'], refined=True)
        self.assertAlmostEqual(refined_reference('Test_1Tk')['th_value'], 12.671865, delta=1e-4)
        self.assertAlmostEqual(refined_reference('Test_2Qp')['th_value'], 118219.06, delta=0.05)

    def test_vb_trace_reference(self):
        """vb_ref_trace.json：26 个时刻 × 11 格饱和闭合，终态与 refs.json 剖面逐项一致。

        Created by DeepSeek, 2026-12-27
        """
        import z_vb_trace
        ref = z_vb_trace.load_reference()
        times = ref['times']
        self.assertEqual(len(times), 26)
        self.assertEqual(times[0], 3.0)
        self.assertEqual(times[-1], z_VB.T_END)
        names = [f'A00{i:2d}' if i < 10 else 'A0010' for i in range(1, 11)]
        self.assertEqual(set(ref['cells']), set(names) | {'A00 0'})
        prof = {r['name']: r for r in refs()['cases']['Test_VB']['profile']}
        for name, row in prof.items():
            c = ref['cells'][name]
            for key, k in (('T', 'T'), ('P', 'p'), ('SH', 'sh'), ('SA', 'sa'), ('SG', 'sg')):
                self.assertEqual(c[key][-1], row[k])
        for name in names:
            c = ref['cells'][name]
            for i in range(len(times)):
                self.assertAlmostEqual(c['SH'][i] + c['SA'][i] + c['SG'][i], 1.0, delta=2e-5)
                self.assertGreater(c['P'][i], 0.0)
        # 边界格由瞬态表给定，终态 2.7 MPa、1.0 ℃
        self.assertAlmostEqual(ref['cells']['A00 0']['P'][-1], 2.7e6, delta=1e-3)
        self.assertAlmostEqual(ref['cells']['A00 0']['T'][-1], 1.0, delta=1e-5)

    def test_geometry_refs(self):
        """随 refs 保存的径向/2D 几何（ELEME/CONNE）单元数、面数与不活动单元。

        Created by DeepSeek, 2026-12-27
        """
        r = refs()
        for key, n, nf, inactive in (
                ('geometry_Test_2Qp', 33, 32, ['A0032']),
                ('geometry_Test_3Qp', 33, 32, ['A0032']),
                ('geometry_Test_3T', 33, 32, None),
                ('geometry_Test_2D', 2500, 4900, [])):
            with self.subTest(key=key):
                g = r[key]
                self.assertEqual(len(g['order']), n)
                self.assertEqual(len(g['faces']), nf)
                got = [x for x in g['order'] if g['cells'][x]['inactive']]
                if inactive is not None:
                    self.assertEqual(got, inactive)
                # 2Qp/3Qp 的活动区总体积 ≈ π·100²·10 = 314159 m³
                if key in ('geometry_Test_2Qp', 'geometry_Test_3Qp'):
                    active_vol = sum(g['cells'][x]['vol'] for x in g['order']
                                     if not g['cells'][x]['inactive'])
                    self.assertAlmostEqual(active_vol, 314159.5, delta=1.0)
                    self.assertFalse(g['cells']['A00 0']['inactive'])
                    self.assertFalse(g['cells']['A0031']['inactive'])

    def test_well_history(self):
        """总量正确也须暴露流量振荡，并分别核对两相携带的水与甲烷。

        Created by Codex, 2026-12-27
        """
        import run_kinetic
        import run_wells

        for name, end in [('Test_1TbSk', 19006535.), ('Test_1TbSk2', 17418047.)]:
            self.assertEqual(run_kinetic.TIME_S[name], end)
            self.assertEqual(history(name, end)[0][-1], end)
        for cfg in run_wells.CASES.values():
            case, q, end = cfg['case'], cfg['rate'], cfg['t_end']
            # 两个等长步，分别抽取目标的 50% 和 150%。
            m = end * q
            sample = [(0, 0, 0), (end/2, m/8, m/8), (end, m/2, m/2)]
            metrics, series = compare_well(case, q, sample)
            self.assertAlmostEqual(metrics['well_total_err_pct'], 0.)
            self.assertAlmostEqual(metrics['well_rate_rmse_pct'], 50.)
            self.assertEqual(metrics['well_rate_over_10pct_s'], end)
            self.assertEqual(len(series), len(history(case, end)[0]))
            if case == 'Test_2Qp':
                self.assertAlmostEqual(series[-1]['th_ch4_kg'], 14650.7 + 6477.43)
            if case == 'Test_3Qpk':
                self.assertAlmostEqual(metrics['th_dissolved_ch4_kg'], 9.97029)
                self.assertAlmostEqual(series[-1]['th_water_kg'], 5415.65 + 28.3899)
            with self.assertRaises(ValueError):
                compare_well(case, q, sample[:-1])
            with self.assertRaises(ValueError):
                compare_well(case, q, [sample[0], (end, np.nan, 0)])

    def test_regression_faults(self):
        """终值没有偏差时，时序退化、非有限量、井流量振荡也须失败。

        Created by Codex, 2026-12-27
        """
        from summarize_all import check_regression

        row = dict(case='Test_1Tk', rel_err_pct=0., rmse_history_kg=0., rmse_T=0., rmse_SH=0.)
        check_regression(row)
        for fault in [dict(rmse_history_kg=1.), dict(rmse_T=np.nan), dict(rmse_SH=.1)]:
            with self.assertRaises(ValueError):
                check_regression(dict(row, **fault))
        with self.assertRaises(ValueError):
            check_regression(dict(case='Test_3Qp', well_total_err_pct=0., well_rate_rmse_pct=19.))

    def test_heated_well_balance(self):
        """只包围井的 after 回调，逐步独立核算产出前后的质量与显热。

        Created by Codex, 2026-12-27
        """
        import run_wells

        model, opts, _, _, _, well, _ = run_wells.build_case('3Qp', 25.)
        ca_t, ca_mc = (model.get_cell_key(k) for k in ('temperature', 'mc'))
        ft, fc = (model.get_flu_key(k) for k in ('temperature', 'specific_heat'))
        cell = model.get_cell(0)
        ledger = []

        def inventory():
            """按岩石、气、液和固体各自的温度求和。

            Created by Codex, 2026-12-27
            """
            phases = [cell.get_fluid(0), cell.get_fluid(1),
                      model.temps['solid_buffer'].get_fluid(0)]
            energy = cell.get_attr(ca_mc) * (cell.get_attr(ca_t) - 273.15)
            energy += sum(f.mass * f.get_attr(fc) * (f.get_attr(ft) - 273.15)
                          for f in phases)
            return (phases[0].mass + well.produced_gas,
                    phases[1].mass + well.produced_water,
                    energy + well.produced_sensible_j)

        def check_after(m, dt):
            """Created by Codex, 2026-12-27"""
            before = inventory()
            well.after(m, dt)
            ledger.append(np.subtract(inventory(), before))

        opts['diffusions'][0] = check_after
        for i in range(40):
            tfc.iterate(model, dt=min(25., .03 * 1.5**i), strict=True, **opts)
        self.assertEqual(len(ledger), 40)
        self.assertGreater(well.produced_sensible_j, 0.)
        self.assertLess(np.max(np.abs(np.array(ledger)[:, :2])), 1e-10)
        self.assertLess(np.max(np.abs(np.array(ledger)[:, 2])), 1e-6)

    def test_well_operator(self):
        """定流量井算子：产出质量率、井格压力/温度有限，非法参数拒绝。

        Created by DeepSeek, 2026-12-27
        """
        import run_wells
        from zmlx import tfc as _t

        model, opts, geom, outside, out_names, well, op = \
            run_wells.build_case('2Qp', 100.0)
        # 非法速率应被构造器拒绝
        with self.assertRaises(ValueError):
            run_wells.z_well.RateWell(model, cell=0, rate=-1.0)
        tid = model.get_cell_key('temperature')
        for _ in range(20):
            _t.iterate(model, dt=1.0, strict=True, **opts)
        produced = well.produced_gas + well.produced_water
        self.assertGreater(produced, 10.0)
        self.assertLess(produced, 40.0)
        self.assertTrue(np.isfinite(well.scale) and well.scale > 0)
        c0 = model.get_cell(0)
        self.assertTrue(np.isfinite(c0.pre) and c0.pre > 1.0e5)
        self.assertTrue(np.isfinite(c0.get_attr(tid)))

    def test_vbk_boundary(self):
        """VBk 的边界是按官方输出核对的常数 Dirichlet：P=2.7 MPa、T=1.0 C。

        Created by DeepSeek, 2026-12-27
        """
        self.assertEqual(z_VB._TAB_K, [(0.0, 2.70e6, 273.15 + 1.0)])
        self.assertEqual(z_VB._interp(12345.0, z_VB._TAB_K), (2.70e6, 273.15 + 1.0))
        model = z_VB.build(dt_max=15.0, perm=2.96e-14, th_fluid=True,
                           gr_crit=0.05, gr_n=3.0,
                           p_b0=2.70e6, t_b0=273.15 + 1.0)
        c0 = model.get_cell(0)
        self.assertAlmostEqual(c0.pre, 2.70e6, delta=1.0e3)
        tid = model.get_cell_key('temperature')
        self.assertAlmostEqual(c0.get_attr(tid), 274.15, delta=1e-6)
        mh = sum(model.get_cell(i).get_fluid(2).get_component(0).mass
                 for i in range(1, model.cell_number))
        self.assertAlmostEqual(mh, 137.955, delta=0.01)


if __name__ == '__main__':
    unittest.main()
