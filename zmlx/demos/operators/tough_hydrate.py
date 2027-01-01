"""ToughHydrateOperator 验证脚本（TOUGH+HYDRATE v1.5 全耦合算子，th.dll）。

复刻 TOUGH+HYDRATE 随包算例 Test_1T（1D 热激）与 Test_1P（1D 降压），均为平衡相变：
左端为大孔隙边界单元（1T：45 C、4 MPa；1P：1 C、2.7 MPa），柱内 10 个单元初始
含水/水合物饱和度各 0.5（1T：4 MPa / 1.2 C；1P：6 MPa / 7.2 C）。用本算子分别
推进到 2.2e5 s 与 8.64e5 s，检查：

  1. 与 T+H 随包参考（zmlx/verifications/tough_hydrate/refs.json 的
     cases.Test_1T / Test_1P）对照：累计产甲烷、终态 p/T/相饱和度剖面；
  2. 写回一致性：tfc.get_p / get_t / 各相体积分数与 T+H 内部状态逐单元一致
     （压力差 < 1e-3 Pa，温度差 0，总流体体积 = v0 + k*p）；
  3. 时间步进：advance() 步数、逐步 __call__ 与 advance 前缀一致、末步精确落到目标时刻；
  4. 多个独立算子实例结果一致（每个实例加载独立 DLL 副本、独立工作目录）。

运行（无头）:  python zmlx/demos/operators/tough_hydrate.py [--no-gui]
依赖: 用户自行编译的 zmlx/operators/th.dll（TOUGH+HYDRATE 是商业软件，本仓库/发布包
不随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
zmlx/operators/th_dll/build_dll.sh；也可用环境变量 ZMLX_TH_DLL 指定路径）。

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 明确 th.dll 不随包分发、须用授权 T+H 源码自行编译，
并统一 DLL 缺失时的提示。
"""
from __future__ import annotations

import os
import shutil
import tempfile

import numpy as np

from zmlx import create_cube, tfc
from zmlx.scen import hydrate
from zmlx.operators.tough_hydrate import DEFAULT_TH_DLL, TH_DLL_MISSING_HINT, ToughHydrateOperator

# TOUGH+HYDRATE 随包 Test_1T 参考终态（refs.json cases.Test_1T，t = 220000 s）
REF_1T = dict(
    time=220000.0,
    cum_mass=12.62798,             # 释放 CH4 [kg] = 水合物质量减少 * 16/124
    profile=[  # 单元 A00 1..A0010：p [Pa], T [C], sh, sa, sg, si
        dict(p=4005692.3, T=41.49, sh=0.0, sa=0.91781, sg=0.082192, si=0.0),
        dict(p=4007670.2, T=34.5668, sh=0.0, sa=0.87104, sg=0.12896, si=0.0),
        dict(p=4008670.7, T=27.8118, sh=0.0, sa=0.84645, sg=0.15355, si=0.0),
        dict(p=4009327.5, T=21.4552, sh=0.0, sa=0.83019, sg=0.16981, si=0.0),
        dict(p=4009810.8, T=15.6629, sh=0.0, sa=0.81835, sg=0.18165, si=0.0),
        dict(p=4010190.2, T=10.5883, sh=0.0, sa=0.8094, sg=0.1906, si=0.0),
        dict(p=4010501.7, T=6.48234, sh=0.0, sa=0.80273, sg=0.19727, si=0.0),
        dict(p=4011391.0, T=4.28234, sh=0.44985, sa=0.43363, sg=0.11652, si=0.0),
        dict(p=4011269.7, T=4.28204, sh=0.51052, sa=0.39131, sg=0.098165, si=0.0),
        dict(p=4011178.6, T=4.28181, sh=0.50026, sa=0.40317, sg=0.09657, si=0.0),
    ],
)

# TOUGH+HYDRATE 随包 Test_1P 参考终态（refs.json cases.Test_1P，t = 8.64e5 s）
REF_1P = dict(
    time=864000.0,
    cum_mass=8.8002839,
    profile=[
        dict(p=2704264.3, T=0.883678, sh=0.0, sa=0.94851, sg=0.051491, si=0.0),
        dict(p=2705553.6, T=0.651725, sh=0.0, sa=0.92109, sg=0.078914, si=0.0),
        dict(p=2706259.9, T=0.437533, sh=0.072403, sa=0.83945, sg=0.088149, si=0.0),
        dict(p=2706303.4, T=0.437726, sh=0.35654, sa=0.58157, sg=0.06189, si=0.0),
        dict(p=2706357.8, T=0.437967, sh=0.35863, sa=0.57875, sg=0.062624, si=0.0),
        dict(p=2706402.4, T=0.438165, sh=0.36022, sa=0.57654, sg=0.063242, si=0.0),
        dict(p=2706437.7, T=0.438321, sh=0.36145, sa=0.57481, sg=0.063734, si=0.0),
        dict(p=2706464.0, T=0.438437, sh=0.36233, sa=0.57357, sg=0.064106, si=0.0),
        dict(p=2706481.4, T=0.438515, sh=0.36286, sa=0.57278, sg=0.064358, si=0.0),
        dict(p=2706490.1, T=0.438553, sh=0.36303, sa=0.57247, sg=0.064494, si=0.0),
    ],
)


def build_column_model(*, p_ini=4.0e6, t_ini=273.15 + 1.2, p_b=4.0e6, t_b=318.15,
                       n_cells=10, dx=0.1, bc_width=0.001, sh=0.5,
                       phi=0.30, perm=2.96e-13, denc=1.82e6, kt=3.1,
                       pore_modulus=1.0e8, f_bc=1.0e10):
    """构建 1D 水合物柱的 zmlx Seepage 模型（1 个大孔隙边界 + n_cells 个柱单元）。

    T+H 随包 1T（热激）：p_ini=4 MPa, t_ini=1.2 C, p_b=4 MPa, t_b=45 C；
    1P（降压）：p_ini=6 MPa, t_ini=7.2 C, p_b=2.7 MPa, t_b=1 C。
    """
    edges = np.concatenate(([-bc_width, 0.0],
                            np.linspace(0.0, dx * n_cells, n_cells + 1)[1:]))
    mesh = create_cube(x=edges, y=(-0.5, 0.5), z=(-0.5, 0.5))

    def is_bc(x, y, z):
        return x < 0.0

    def get_s(x, y, z):
        return {'h2o': 1.0} if is_bc(x, y, z) else {'h2o': 1.0 - sh, 'ch4_hydrate': sh}

    def get_fai(x, y, z):
        return f_bc if is_bc(x, y, z) else phi

    def get_t(x, y, z):
        return t_b if is_bc(x, y, z) else t_ini

    def get_p(x, y, z):
        return p_b if is_bc(x, y, z) else p_ini

    def get_denc(x, y, z):
        return 1.0e20 if is_bc(x, y, z) else denc

    kw = hydrate.create_kwargs(
        gravity=[0, 0, 0], dt_min=1e-6, dt_max=100.0, cfl=0.1, mesh=mesh,
        porosity=get_fai, pore_modulus=pore_modulus, denc=get_denc,
        temperature=get_t, p=get_p, s=get_s, perm=perm,
        dist=0.001, heat_cond=kt,
    )
    return tfc.create(**kw)


def build_1t_model():
    """Test_1T 同构模型：4 MPa / 1.2 C 初始，左端 45 C 边界。"""
    return build_column_model()


def build_1p_model():
    """Test_1P 同构模型：6 MPa / 7.2 C 初始，左端 2.7 MPa / 1 C 边界（降压）。"""
    return build_column_model(p_ini=6.0e6, t_ini=273.15 + 7.2, p_b=2.7e6, t_b=273.15 + 1.0)


def hydrate_ch4_mass(model) -> float:
    """模型当前水合物组分质量 [kg]（CH4 当量 = 质量 * 16/124）。"""
    m = np.array(tfc.as_numpy(model).fluids((2, 0)).mass)
    return float(m.sum())


def state_summary(model):
    """返回单元 p, T[C], [sg, sa, sh, si]（形状 (n, ...)）。"""
    an = tfc.as_numpy(model)
    p = np.array(tfc.get_p(model))
    T = np.array(tfc.get_t(model)) - 273.15
    vols = np.stack([np.array(an.fluids(0).vol), np.array(an.fluids(1).vol),
                     np.array(an.fluids((2, 0)).vol), np.array(an.fluids((2, 1)).vol)])
    sat = vols / np.maximum(vols.sum(axis=0), 1e-300)
    return p, T, sat.T


def writeback_error(model, op) -> dict:
    """写回后 zmlx 状态与 T+H 内部状态的最大偏差。"""
    an = tfc.as_numpy(model)
    st = op._th.state()
    n = model.cell_number
    p = np.array(tfc.get_p(model))
    T = np.array(tfc.get_t(model)) - 273.15
    vols = np.stack([np.array(an.fluids(0).vol), np.array(an.fluids(1).vol),
                     np.array(an.fluids((2, 0)).vol), np.array(an.fluids((2, 1)).vol)])
    vpore = np.array(an.cells.v0) + np.array(an.cells.k) * p
    return dict(
        dp=float(np.abs(p - st['p'][:n]).max()),
        dT=float(np.abs(T - st['t'][:n]).max()),
        dvol=float(np.abs(vols.sum(axis=0) - vpore).max()),
        dsat=float(np.abs(vols / vpore - st['sat'][:, :n]).max()),
    )


def run_checks(work_root=None, verbose=True) -> dict:
    """运行 1T 对照 + 一致性检查；返回指标字典。失败时抛 AssertionError。"""
    if not os.path.exists(DEFAULT_TH_DLL):
        raise FileNotFoundError(f'th.dll 不存在: {DEFAULT_TH_DLL}。{TH_DLL_MISSING_HINT}')
    work_root = work_root or tempfile.mkdtemp(prefix='zmlx_th_demo_')
    try:
        # ---------- 实例 1：advance 到 2.2e5 s ----------
        model = build_1t_model()
        mh0 = hydrate_ch4_mass(model)
        wd1 = os.path.join(work_root, 'case1')
        op1 = ToughHydrateOperator(work_dir=wd1)
        res = op1.advance(model, 220000.0)
        assert res.accepted and res.status == 1, res
        assert abs(res.time - 220000.0) < 1e-6, res.time
        err = writeback_error(model, op1)
        assert err['dp'] < 1e-3 and err['dT'] < 1e-9 and err['dvol'] < 1e-9 and err['dsat'] < 1e-12, err

        p, T, sat = state_summary(model)
        ch4 = (mh0 - hydrate_ch4_mass(model)) * 16.0 / 124.0
        ref = REF_1T
        prof = np.array([[r['p'], r['T'], r['sh'], r['sa'], r['sg'], r['si']] for r in ref['profile']])
        mine = np.stack([p[1:], T[1:], sat[1:, 2], sat[1:, 1], sat[1:, 0], sat[1:, 3]], axis=1)
        diff = mine - prof
        rmse = np.sqrt((diff ** 2).mean(axis=0))
        metrics = dict(
            n_steps=int(res.n_steps), n_newton=int(res.n_newton),
            ch4_released=float(ch4), ch4_ref=float(ref['cum_mass']),
            ch4_rel_err=float((ch4 - ref['cum_mass']) / ref['cum_mass']),
            rmse_p=float(rmse[0]), rmse_T=float(rmse[1]), rmse_sh=float(rmse[2]),
            rmse_sa=float(rmse[3]), rmse_sg=float(rmse[4]),
            max_abs_dp_ref=float(np.abs(diff[:, 0]).max()),
            writeback=err, info=dict(op1.info),
        )
        assert abs(metrics['ch4_rel_err']) < 5e-3, metrics
        assert metrics['rmse_T'] < 0.05, metrics
        assert metrics['rmse_sh'] < 5e-3 and metrics['rmse_sg'] < 5e-3, metrics
        assert metrics['max_abs_dp_ref'] < 2.0e3, metrics

        # ---------- 实例 2：逐步 __call__（同初始模型的新副本）----------
        model2 = build_1t_model()
        wd2 = os.path.join(work_root, 'case2')
        op2 = ToughHydrateOperator(work_dir=wd2)
        steps = []
        while steps.__len__() < 500:
            r = op2(model2)
            assert r.accepted, r
            steps.append((r.dt, r.n_newton, r.time))
            if r.status == 1 or r.time >= 220000.0 - 1e-9:
                break
        # 不设终止时刻的单步推进：自适应步长序列与 advance 前缀一致；
        # 跨过 2.2e5 s 时最后一步不夹步（因此步数与 advance 相同或 +1）
        assert len(steps) in (res.n_steps, res.n_steps + 1), (len(steps), res.n_steps)
        assert steps[0] == (100.0, 3, 100.0), steps[0]
        t_mid = steps[-2][2]
        assert t_mid < 220000.0
        # 2b：同一起点逐单步走到 t_mid（len(steps)-1 步）
        model2b = build_1t_model()
        op2b = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case2b'))
        for _ in range(len(steps) - 1):
            rb = op2b(model2b)
            assert rb.accepted and rb.status == 0
        # 3：advance 到 t_mid（末步夹步，正好落在 t_mid）
        model3 = build_1t_model()
        op3 = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case3'))
        r3 = op3.advance(model3, t_mid)
        assert r3.accepted and abs(r3.time - t_mid) < 1e-6
        assert r3.n_steps == len(steps) - 1, (r3.n_steps, len(steps))
        assert r3.n_newton == sum(s[1] for s in steps[:-1])
        dp_mid = float(np.abs(np.array(tfc.get_p(model2b)) - np.array(tfc.get_p(model3))).max())
        dT_mid = float(np.abs(np.array(tfc.get_t(model2b)) - np.array(tfc.get_t(model3))).max())
        assert dp_mid < 1e-6 and dT_mid < 1e-10, (dp_mid, dT_mid)

        # ---------- 实例 4：再独立跑一遍 advance（与实例 1 同参数，独立 DLL 副本）----------
        model4 = build_1t_model()
        op4 = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case4'))
        r4 = op4.advance(model4, 220000.0)
        assert r4.n_steps == res.n_steps and r4.n_newton == res.n_newton
        d_p = float(np.abs(np.array(tfc.get_p(model)) - np.array(tfc.get_p(model4))).max())
        d_s = float(np.abs(state_summary(model)[2] - state_summary(model4)[2]).max())
        assert d_p < 1e-6 and d_s < 1e-12, (d_p, d_s)
        metrics['instances_identical'] = True
        metrics['step_dt'] = [float(s[0]) for s in steps]
        if verbose:
            print(f"1T: {res.n_steps} steps, {res.n_newton} Newton iters, "
                  f"CH4 released {ch4:.4f} kg (ref {ref['cum_mass']:.4f}, {metrics['ch4_rel_err']*100:+.3f}%)")
            print(f"    RMSE: p={rmse[0]:.1f} Pa, T={rmse[1]:.3f} K, sh={rmse[2]:.4f}, sa={rmse[3]:.4f}, sg={rmse[4]:.4f}")
            print(f"    write-back: dp={err['dp']:.2e} Pa, dT={err['dT']:.1e} K, dvol={err['dvol']:.1e} m3, dsat={err['dsat']:.1e}")
            print(f"    info: n_media={op1.info['n_media']}, perm_fit={op1.info['perm_fit_max_rel']:.1e}, "
                  f"states={op1.info['state_names']}")
        return metrics
    finally:
        shutil.rmtree(work_root, ignore_errors=True)


def _compare(model, ref, t_end, work_dir):
    """用算子推进到 t_end，与 T+H 参考对比；返回指标。"""
    import shutil as _sh
    _sh.rmtree(work_dir, ignore_errors=True)
    mh0 = hydrate_ch4_mass(model)
    op = ToughHydrateOperator(work_dir=work_dir)
    res = op.advance(model, t_end)
    assert res.accepted and res.status == 1 and abs(res.time - t_end) < 1e-6, res
    err = writeback_error(model, op)
    assert err['dp'] < 1e-3 and err['dT'] < 1e-9 and err['dvol'] < 1e-9 and err['dsat'] < 1e-12, err
    p, T, sat = state_summary(model)
    ch4 = (mh0 - hydrate_ch4_mass(model)) * 16.0 / 124.0
    prof = np.array([[r['p'], r['T'], r['sh'], r['sa'], r['sg'], r['si']] for r in ref['profile']])
    mine = np.stack([p[1:], T[1:], sat[1:, 2], sat[1:, 1], sat[1:, 0], sat[1:, 3]], axis=1)
    diff = mine - prof
    rmse = np.sqrt((diff ** 2).mean(axis=0))
    m = dict(n_steps=int(res.n_steps), n_newton=int(res.n_newton),
             ch4_released=float(ch4), ch4_ref=float(ref['cum_mass']),
             ch4_rel_err=float((ch4 - ref['cum_mass']) / ref['cum_mass']),
             rmse_p=float(rmse[0]), rmse_T=float(rmse[1]), rmse_sh=float(rmse[2]),
             rmse_sa=float(rmse[3]), rmse_sg=float(rmse[4]),
             max_abs_dp_ref=float(np.abs(diff[:, 0]).max()),
             writeback=err, info=dict(op.info))
    assert abs(m['ch4_rel_err']) < 5e-3, m
    assert m['rmse_T'] < 0.05, m
    assert m['rmse_sh'] < 5e-3 and m['rmse_sg'] < 5e-3, m
    assert m['max_abs_dp_ref'] < 2.0e3, m
    return m


def run_checks(work_root=None, verbose=True) -> dict:
    """运行 1T + 1P 对照与一致性检查；返回指标字典。失败时抛 AssertionError。"""
    if not os.path.exists(DEFAULT_TH_DLL):
        raise FileNotFoundError(f'th.dll 不存在: {DEFAULT_TH_DLL}。{TH_DLL_MISSING_HINT}')
    work_root = work_root or tempfile.mkdtemp(prefix='zmlx_th_demo_')
    try:
        metrics = {}
        # ---------- 1T：热激 ----------
        m1 = _compare(build_1t_model(), REF_1T, 220000.0, os.path.join(work_root, '1T'))
        metrics['1T'] = m1
        # ---------- 1P：降压 ----------
        mp = _compare(build_1p_model(), REF_1P, 864000.0, os.path.join(work_root, '1P'))
        metrics['1P'] = mp

        # ---------- 实例 2：逐步 __call__（1T 的新副本）----------
        model2 = build_1t_model()
        wd2 = os.path.join(work_root, 'case2')
        op2 = ToughHydrateOperator(work_dir=wd2)
        steps = []
        while len(steps) < 500:
            r = op2(model2)
            assert r.accepted, r
            steps.append((r.dt, r.n_newton, r.time))
            if r.status == 1 or r.time >= 220000.0 - 1e-9:
                break
        n_steps_1t = m1['n_steps']
        # 不设终止时刻的单步推进：自适应步长序列与 advance 前缀一致；
        # 跨过 2.2e5 s 时最后一步不夹步（因此步数与 advance 相同或 +1）
        assert len(steps) in (n_steps_1t, n_steps_1t + 1), (len(steps), n_steps_1t)
        assert steps[0] == (100.0, 3, 100.0), steps[0]
        t_mid = steps[-2][2]
        assert t_mid < 220000.0
        # 2b：同一起点逐单步走到 t_mid（len(steps)-1 步）
        model2b = build_1t_model()
        op2b = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case2b'))
        for _ in range(len(steps) - 1):
            rb = op2b(model2b)
            assert rb.accepted and rb.status == 0
        # 3：advance 到 t_mid（末步夹步，正好落在 t_mid）
        model3 = build_1t_model()
        op3 = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case3'))
        r3 = op3.advance(model3, t_mid)
        assert r3.accepted and abs(r3.time - t_mid) < 1e-6
        assert r3.n_steps == len(steps) - 1, (r3.n_steps, len(steps))
        assert r3.n_newton == sum(s[1] for s in steps[:-1])
        dp_mid = float(np.abs(np.array(tfc.get_p(model2b)) - np.array(tfc.get_p(model3))).max())
        dT_mid = float(np.abs(np.array(tfc.get_t(model2b)) - np.array(tfc.get_t(model3))).max())
        assert dp_mid < 1e-6 and dT_mid < 1e-10, (dp_mid, dT_mid)

        # ---------- 实例 4：再独立跑一遍 advance（独立 DLL 副本）----------
        model4 = build_1t_model()
        op4 = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case4'))
        r4 = op4.advance(model4, 220000.0)
        assert r4.n_steps == n_steps_1t and r4.n_newton == m1['n_newton']
        m1b = build_1t_model()
        op5 = ToughHydrateOperator(work_dir=os.path.join(work_root, 'case5'))
        op5.advance(m1b, 220000.0)
        dp4 = float(np.abs(np.array(tfc.get_p(m1b)) - np.array(tfc.get_p(model4))).max())
        ds4 = float(np.abs(state_summary(m1b)[2] - state_summary(model4)[2]).max())
        assert dp4 < 1e-6 and ds4 < 1e-12, (dp4, ds4)
        metrics['instances_identical'] = True

        if verbose:
            for name, m in (('1T', m1), ('1P', mp)):
                print(f"{name}: {m['n_steps']} steps, {m['n_newton']} Newton iters, "
                      f"CH4 released {m['ch4_released']:.4f} kg (ref {m['ch4_ref']:.4f}, "
                      f"{m['ch4_rel_err']*100:+.3f}%)")
                print(f"    RMSE: p={m['rmse_p']:.1f} Pa, T={m['rmse_T']:.3f} K, "
                      f"sh={m['rmse_sh']:.4f}, sa={m['rmse_sa']:.4f}, sg={m['rmse_sg']:.4f}")
                w = m['writeback']
                print(f"    write-back: dp={w['dp']:.2e} Pa, dT={w['dT']:.1e} K, "
                      f"dvol={w['dvol']:.1e} m3, dsat={w['dsat']:.1e}")
            print(f"    info(1T): n_media={m1['info']['n_media']}, "
                  f"perm_fit={m1['info']['perm_fit_max_rel']:.1e}, states={m1['info']['state_names']}")
        return metrics
    finally:
        shutil.rmtree(work_root, ignore_errors=True)


if __name__ == '__main__':
    run_checks()
