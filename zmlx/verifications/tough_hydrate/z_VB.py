"""Test_VB（1D 降压+瞬态 P/T 边界，平衡）在 zmlx 中的复刻。

Modified by Codex, 2026-12-26: 用 PARAM 终点，表末保持最后一组 P/T。
"""
import sys
import time
import numpy as np
from z_common import ROOT, th_status, parse_th_final_1d
from zmlx import create_cube, hydrate, tfc
from zmlx.fluids import create_ch4, create_h2o
from z_1T import th_kr

P_INI = 6.0e6
T_INI = 273.15 + 7.2
P_B0 = 3.5e6
T_B0 = 273.15 + 2.0
T_END = 8.84e5
PHI = 0.3
PERM = 2.96e-13
SH = 0.5
DENC = 1.82e6
KT = 3.1
PORE_MOD = 1.0e8
F_BC = 1.0e10
MG = 16.0 / (18.0 * 6.0 + 16.0)

# T+H 瞬态边界表：time[s], P[Pa], T[K]
_TAB = [(0.0, 3.50e6, 273.15 + 2.0),
        (4.32e5, 3.00e6, 273.15 + 1.5),
        (8.64e5, 2.70e6, 273.15 + 1.0),
        (8.74e5, 2.70e6, 273.15 + 1.0)]


def _interp(t, tab=None):
    tab = _TAB if tab is None else tab
    ts = [r[0] for r in tab]
    ps = [r[1] for r in tab]
    Ts = [r[2] for r in tab]
    if t <= ts[0]:
        return ps[0], Ts[0]
    if t >= ts[-1]:
        return ps[-1], Ts[-1]
    return float(np.interp(t, ts, ps)), float(np.interp(t, ts, Ts))


def build(dt_max=120.0, dt_min=1e-6, cfl=0.1, perm=PERM, denc=DENC, kt=KT,
          th_fluid=False, gr_crit=None, p_b0=None, t_b0=None, gr_n=None):
    """p_b0 / t_b0：边界格(0)的初始 P/T；缺省用 VB 平衡例的 P_B0 / T_B0。
    VBk 的 INCON 边界格是 P=2.7 MPa、T=1.0 C（P 不随表变化，恒为 2.7 MPa）。"""
    p_b0 = P_B0 if p_b0 is None else float(p_b0)
    t_b0 = T_B0 if t_b0 is None else float(t_b0)
    edges = np.concatenate(([-0.001, 0.0], np.linspace(0.0, 1.0, 11)[1:]))
    mesh = create_cube(x=edges, y=(-0.5, 0.5), z=(-0.5, 0.5))

    def is_bc(x, y, z):
        return x < 0.0

    def get_s(x, y, z):
        if is_bc(x, y, z):
            return {'h2o': 1.0}
        return {'h2o': 1.0 - SH, 'ch4_hydrate': SH}

    def get_fai(x, y, z):
        return F_BC if is_bc(x, y, z) else PHI

    def get_t(x, y, z):
        return t_b0 if is_bc(x, y, z) else T_INI

    def get_p(x, y, z):
        return p_b0 if is_bc(x, y, z) else P_INI

    def get_denc(x, y, z):
        return 1e20 if is_bc(x, y, z) else denc

    kw = dict(gravity=[0, 0, 0], dt_min=dt_min, dt_max=dt_max, cfl=cfl,
              mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
              denc=get_denc, temperature=get_t, p=get_p, s=get_s,
              perm=perm, dist=0.001, heat_cond=kt)
    if th_fluid:
        from z_fluid import create_ch4_th, create_h2o_th
        kw['ch4_def'] = create_ch4_th(t_min=270.0, t_max=350.0, p_min=5e5, p_max=20e6)
        kw['h2o_def'] = create_h2o_th(t_min=273.17, t_max=350.0, p_min=5e5, p_max=20e6)
    else:
        kw['ch4_def'] = create_ch4(t_min=270, t_max=350, p_min=1e5, p_max=45e6)
        kw['h2o_def'] = create_h2o(t_min=270, t_max=330, p_min=1e5, p_max=45e6)
    kwargs = hydrate.create_kwargs(**kw)
    from z_th import patch_reaction
    patch_reaction(kwargs, t_ref=T_INI)
    if gr_crit is not None or gr_n is not None:
        from zmlx.krs.base import create_krf
        kwargs['gr'] = create_krf(faic=gr_crit if gr_crit is not None else 0.05,
                                  n=gr_n if gr_n is not None else 3.0,
                                  as_interp=True)
    vs, kg, kwr = th_kr()
    kwargs['kr'] = [(0, vs, kg), (1, vs, kwr)]
    model = tfc.create(**kwargs)
    return model


# Test_VBk 的边界条件实际上是常数 Dirichlet：P=2.7 MPa、T=1.0 C（纯水）。
# 依据（Test_VBk 输入 + 官方运行输出 Test_VBk.out）：
#  * ELEME 中 A00 0 带 V01 标记，是 Dirichlet 边界格（普通 DIRT1 物性）；
#  * INCON 给 A00 0：P=2.700e6、T=1.0 C、S_hyd=0；
#  * >>>BOUNDARIES 写 num_PV_to_read=1, PV_numbers=3, RowColNum_to_PrimVarNum=3,-1,0,-1：
#    只映射第 1 列（表里的“温度”列），第 4 列（压力列 3.5/3.0/2.7 MPa）映射为 -1 被忽略；
#  * 官方输出 31 s 时边界格仍是 P=2.7000000E+06、T=1.00000E+00（既不是表里的 2.0 C，
#    也不是 3.5 MPa），终态全域压力≈2.71 MPa、近边界格温度 0.89/0.67 C（>内部 0.45 C）。
_TAB_K = [(0.0, 2.70e6, 273.15 + 1.0)]


def boundary_updater(model, tab=None):
    """返回 cond_updater：按 T+H 瞬态表设置边界 Cell(0) 的压力和温度。"""
    from zmlx.tfc import cell_keys, flu_keys
    ca = cell_keys(model)
    fu = flu_keys(model)

    def upd(m):
        t = tfc.get_time(m)
        p, T = _interp(t, tab)
        c = m.get_cell(0)
        # 调 v0 让当前流体体积对应目标压力：p = (v - v0)/k
        k = c.k
        if k > 1e-20:
            c.v0 = max(0.0, c.fluid_vol - p * k)
        c.set_attr(ca.temperature, T)
        for i in range(c.fluid_number):
            c.get_fluid(i).set_attr(fu.temperature, T)

    return upd


def profile(model):
    tid = model.get_cell_key('temperature')
    out = []
    for i in range(1, model.cell_number):
        c = model.get_cell(i)
        f = [c.get_fluid(k) for k in range(3)]
        v = [x.vol for x in f]
        sol = f[2]
        c0 = sol.get_component(0) if sol.component_number >= 1 else None
        mh = c0.mass if c0 is not None else 0.0
        vh = c0.vol if c0 is not None else 0.0
        vt = v[0] + v[1] + vh
        out.append(dict(i=i, T=c.get_attr(tid), p=c.pre,
                        sh=vh / vt, sw=v[1] / vt, sg=v[0] / vt, mh=mh))
    return out


if __name__ == '__main__':
    kw = {}
    for a in sys.argv[1:]:
        k, v = a.split('=', 1)
        kw[k] = eval(v)
    cap_on = kw.pop('cap', True)
    m = build(**kw)
    mh0 = sum(r['mh'] for r in profile(m))
    from zmlx import tfc as _t
    bupd = boundary_updater(m)
    from z_cap4 import capillary_diffusion_kernel
    opts = dict(cond_updaters=[bupd])
    if cap_on:
        ck = dict(inv_p0=8.0e-5, ds_max=0.2)
        def cupd(mm, dt, _kw=ck):
            return capillary_diffusion_kernel(mm, dt, **_kw)
        opts['diffusions'] = [cupd]
    t0 = time.time()
    _t.solve(m, time_max=T_END, dt_max=kw.get('dt_max', 120.0),
             show_state=False, opt_iter=opts)
    pr = profile(m)
    mh = sum(r['mh'] for r in pr)
    ts = th_status('Test_VB')
    print('elapsed %.1fs steps=%d t=%.4fd remain=%.3f released=%.3f (TH %.3f)' % (
        time.time() - t0, _t.get_step(m), _t.get_time(m) / 86400, mh,
        (mh0 - mh) * MG, ts['cum_mass'][-1]))
    for r in pr:
        print(' %2d T=%6.2f p=%.3f sh=%.4f sw=%.4f sg=%.4f' % (
            r['i'], r['T'] - 273.15, r['p'] / 1e6, r['sh'], r['sw'], r['sg']))
