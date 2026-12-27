"""Test_1P / Test_1P_ice（1D 降压、平衡）在 zmlx 中的复刻。

Modified by Codex, 2026-12-26: 甲烷释放量按模型初始库存计算。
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
P_B = 2.7e6
T_B = 273.15 + 1.0
T_END = 8.64e5
PHI = 0.3
PERM = 2.96e-13
SH = 0.5
DENC = 1.82e6  # (1-phi)*rho_rock*cp_rock = 0.7*2600*1000
KT = 3.1
PORE_MOD = 1.0e8
F_BC = 1.0e10
MG = 16.0 / (18.0 * 6.0 + 16.0)


def build(dt_min=1e-6, dt_max=7200.0, cfl=0.1, dist=0.001,
          use_th_kr=True, kt=KT, denc=DENC, perm=PERM, bc_width=0.001,
          wide_fluid=True, cap=None, p_b=None, t_b=None, n_cells=10,
          has_solid=True, use_gr=True, rate=None, use_th_curve=True,
          gr_crit=None, gr_n=None, th_fluid=False, no_gr=False, th_ice=False):
    """建立降压柱模型。

    Modified by Codex, 2026-12-26: 带冰对照可采用 273.16 K 相变点与常潜热近似。
    """
    p_b = P_B if p_b is None else p_b
    t_b = T_B if t_b is None else t_b
    edges = np.concatenate(([-bc_width, 0.0],
                            np.linspace(0.0, 0.1 * n_cells, n_cells + 1)[1:]))
    mesh = create_cube(x=edges, y=(-0.5, 0.5), z=(-0.5, 0.5))

    caps = None
    if cap:
        from z_cap import make_caps
        caps = make_caps(**cap)

    def is_bc(x, y, z):
        return x < 0.0

    def get_s(x, y, z):
        if is_bc(x, y, z):
            return {'h2o': 1.0}
        return {'h2o': 1.0 - SH, 'ch4_hydrate': SH}

    def get_fai(x, y, z):
        return F_BC if is_bc(x, y, z) else PHI

    def get_t(x, y, z):
        return t_b if is_bc(x, y, z) else T_INI

    def get_p(x, y, z):
        return p_b if is_bc(x, y, z) else P_INI

    def get_denc(x, y, z):
        return 1e20 if is_bc(x, y, z) else denc

    kw = dict(
        gravity=[0, 0, 0], dt_min=dt_min, dt_max=dt_max, cfl=cfl,
        mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
        denc=get_denc, temperature=get_t, p=get_p, s=get_s,
        perm=perm, dist=dist, heat_cond=kt,
    )
    if wide_fluid:
        if th_fluid:
            from z_fluid import create_ch4_th, create_h2o_th
            kw['ch4_def'] = create_ch4_th(t_min=270.0, t_max=350.0, p_min=5e5, p_max=20e6)
            kw['h2o_def'] = create_h2o_th(t_min=273.17, t_max=350.0, p_min=5e5, p_max=20e6)
        else:
            kw['ch4_def'] = create_ch4(t_min=270, t_max=350, p_min=1e5, p_max=45e6)
            kw['h2o_def'] = create_h2o(t_min=270, t_max=330, p_min=1e5, p_max=45e6)
    kwargs = hydrate.create_kwargs(**kw)
    kwargs['has_solid'] = has_solid
    if not use_gr or no_gr:
        kwargs['gr'] = None
    if gr_crit is not None or gr_n is not None:
        from zmlx.krs.base import create_krf
        kwargs['gr'] = create_krf(faic=gr_crit if gr_crit is not None else 0.05,
                                  n=gr_n if gr_n is not None else 3.0,
                                  as_interp=True)
    if rate is not None:
        kwargs['reactions'][0]['t2q'] = ([-1000.0, 0.0, 1000.0],
                                         [-1000.0 * rate, 0.0, 1000.0 * rate])
    if use_th_curve:
        from z_th import patch_reaction
        patch_reaction(kwargs)
    if th_ice:
        # T+H 的 AIG 共存态为 0.01 °C。以常数近似液水和冰在熔点的焓差。
        ice = kwargs['reactions'][1]
        ice.update(temp=273.16, heat=-333500.0, p2t=[[1e4, 1e8], [273.16, 273.16]])
    if use_th_kr:
        vs, kg, kwr = th_kr()
        kwargs['kr'] = [(0, vs, kg), (1, vs, kwr)]
    model = tfc.create(**kwargs)
    if caps is not None:
        from zmlx.tfc import _cap
        for c in caps:
            _cap.add_setting(model, **c)
    return model


def profile(model):
    tid = model.get_cell_key('temperature')
    out = []
    for i in range(1, model.cell_number):
        c = model.get_cell(i)
        f = [c.get_fluid(k) for k in range(3)]
        v = [x.vol for x in f]
        sol = f[2]
        c0 = sol.get_component(0) if sol.component_number >= 1 else None
        c1 = sol.get_component(1) if sol.component_number >= 2 else None
        mh = c0.mass if c0 is not None else 0.0
        mi = c1.mass if c1 is not None else 0.0
        vh = c0.vol if c0 is not None else 0.0
        vi = c1.vol if c1 is not None else 0.0
        vt = v[0] + v[1] + vh + vi
        out.append(dict(i=i, T=c.get_attr(tid), p=c.pre,
                        sh=vh / vt, si=vi / vt, sw=v[1] / vt, sg=v[0] / vt,
                        mh=mh, mi=mi))
    return out


def solve(model, time_max=T_END, dt_max=7200.0):
    tfc.solve(model, time_max=time_max, dt_max=dt_max, show_state=False)


def main():
    """单独运行降压模型。

    Modified by Codex, 2026-12-26: 用活动单元初始水合物质量替换固定常量。
    """
    import json
    case = sys.argv[1] if len(sys.argv) > 1 else 'Test_1P'
    kw = {}
    for a in sys.argv[2:]:
        k, v = a.split('=', 1)
        kw[k] = eval(v)
    p_b = 0.5e6 if case == 'Test_1P_ice' else None
    m = build(p_b=p_b, **kw)
    mh0 = sum(r['mh'] for r in profile(m))
    t0 = time.time()
    solve(m, dt_max=kw.get('dt_max', 7200.0))
    print('elapsed %.1fs step=%d time=%.3f d' % (
        time.time() - t0, tfc.get_step(m), tfc.get_time(m) / 86400))
    pr = profile(m)
    for r in pr:
        print('%2d T=%6.2fC sh=%.4f sw=%.4f sg=%.4f mh=%.3f mi=%.3f' % (
            r['i'], r['T'] - 273.15, r['sh'], r['sw'], r['sg'], r['mh'], r['mi']))
    mh = sum(r['mh'] for r in pr)
    print('remaining hydrate %.3f kg, released CH4 %.3f kg' % (mh, (mh0 - mh) * MG))
    ts = th_status(case)
    print('TH last: time=%.3f d, cum_mass=%.4f kg, remain=%.3f kg' % (
        ts['time'][-1], ts['cum_mass'][-1], ts['remain'][-1]))
    res = dict(case=case, z_remain=mh, z_released=(mh0 - mh) * MG,
               th_remain=float(ts['remain'][-1]),
               th_released=float(ts['cum_mass'][-1]))
    print(json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    main()
