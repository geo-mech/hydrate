"""Test_1T（热激、平衡）在 zmlx 中的复刻。"""
import numpy as np
from z_common import ROOT
from zmlx import create_cube, hydrate, tfc
from zmlx.fluids import create_ch4, create_h2o

P_INI = 4.0e6
T_INI = 273.15 + 1.2
T_B = 273.15 + 45.0
P_B = 4.0e6
T_END = 2.2e5
PHI = 0.3
PERM = 2.96e-13
SH = 0.5
DENC = 1.82e6  # (1-phi)*rho_rock*cp_rock = 0.7*2600*1000
KT = 3.1
PORE_MOD = 1.0e8
F_BC = 1.0e10


def th_kr(sirA=0.12, sirG=0.02, n=3.0, count=201):
    """TOUGH+ RPCAP type 9 的相对渗透率曲线 (返回 kg, kw)。"""
    vs = np.linspace(0.0, 1.0, count)
    kg = [max(0.0, min((s - sirG) / (1.0 - sirA), 1.0)) ** n for s in vs]
    kw = [max(0.0, min((s - sirA) / (1.0 - sirA), 1.0)) ** n for s in vs]
    return vs, kg, kw


def build(dx_cells=10, dist=0.001, dt_min=1e-6, dt_max=100.0, cfl=0.1,
          gravity=(0, 0, 0), perm=PERM, denc=DENC, kt=KT, nh=6.0,
          rate=1.0, use_th_kr=True, wide_fluid=True, bc_width=0.001,
          heat=None, cap=None, use_th_curve=True, gr_crit=None, gr_n=None,
          th_fluid=False, no_gr=False):
    edges = np.concatenate(([-bc_width, 0.0], np.linspace(0.0, 0.1 * dx_cells, dx_cells + 1)[1:]))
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
        return T_B if is_bc(x, y, z) else T_INI

    def get_p(x, y, z):
        return P_B if is_bc(x, y, z) else P_INI

    def get_denc(x, y, z):
        return 1e20 if is_bc(x, y, z) else denc

    kw = hydrate.create_kwargs(
        gravity=list(gravity), dt_min=dt_min, dt_max=dt_max, cfl=cfl,
        mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
        denc=get_denc, temperature=get_t, p=get_p, s=get_s,
        perm=perm, dist=dist, heat_cond=kt,
    )
    if wide_fluid:
        if th_fluid:
            from z_fluid import create_ch4_th, create_h2o_th
            ch4_def = create_ch4_th(t_min=270.0, t_max=350.0, p_min=5e5, p_max=20e6)
            h2o_def = create_h2o_th(t_min=273.17, t_max=350.0, p_min=5e5, p_max=20e6)
        else:
            ch4_def = create_ch4(t_min=270, t_max=350, p_min=1e5, p_max=45e6)
            h2o_def = create_h2o(t_min=270, t_max=330, p_min=1e5, p_max=45e6)
        kw2 = hydrate.create_kwargs(
            gravity=list(gravity), dt_min=dt_min, dt_max=dt_max, cfl=cfl,
            mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
            denc=get_denc, temperature=get_t, p=get_p, s=get_s,
            perm=perm, dist=dist, heat_cond=kt,
            ch4_def=ch4_def,
            h2o_def=h2o_def,
        )
        kw = kw2
    if use_th_kr:
        vs, kg, kwr = th_kr()
        kw['kr'] = [(0, vs, kg), (1, vs, kwr)]
    if gr_crit is not None or gr_n is not None:
        from zmlx.krs.base import create_krf
        kw['gr'] = create_krf(faic=gr_crit if gr_crit is not None else 0.05,
                              n=gr_n if gr_n is not None else 3.0,
                              as_interp=True)
    if use_th_curve:
        from z_th import patch_reaction
        patch_reaction(kw, t_ref=T_INI)
    if no_gr:
        kw['gr'] = None
    if heat is not None:
        kw['reactions'][0]['heat'] = -abs(float(heat))
    model = tfc.create(**kw)
    if caps is not None:
        from zmlx.tfc import _cap
        for c in caps:
            _cap.add_setting(model, **c)
    return model


def profile(model):
    """返回各 cell 的列表 dict（跳过 boundary cell 0）。"""
    out = []
    tid = model.get_cell_key('temperature')
    for i in range(model.cell_number):
        c = model.get_cell(i)
        f = [c.get_fluid(k) for k in range(3)]
        m = [x.mass for x in f]
        v = [x.vol for x in f]
        vsum = sum(v)
        out.append(dict(i=i, x=c.pos[0], T=c.get_attr(tid),
                        p=c.pre if hasattr(c, 'pre') else None,
                        mh=m[2], mw=m[1], mg=m[0],
                        sh=v[2] / vsum if vsum > 0 else 0,
                        sw=v[1] / vsum if vsum > 0 else 0,
                        sg=v[0] / vsum if vsum > 0 else 0))
    return out


def run(model, time_max=T_END, dt_max=100.0, record=True):
    """推进并记录时间序列（分段到给定时刻）。"""
    ts = []
    times = np.linspace(0.01, 1.0, 40) ** 1.0 * time_max
    hyd_id = 2
    init_hyd = 0.0
    for i in range(1, model.cell_number):
        init_hyd += model.get_cell(i).get_fluid(hyd_id).mass
    mg = 16.0 / (18.0 * 6.0 + 16.0)
    def rec():
        hyd = 0.0
        gas = 0.0
        for i in range(1, model.cell_number):
            c = model.get_cell(i)
            hyd += c.get_fluid(hyd_id).mass
            gas += c.get_fluid(0).mass
        ts.append((tfc.get_time(model), (init_hyd - hyd) * mg, hyd))
    for t in times:
        tfc.iterate_until(model, target_time=float(t), dt_max=dt_max)
        if record:
            rec()
        if tfc.get_time(model) >= time_max - 1e-6:
            break
    return np.array(ts)


if __name__ == '__main__':
    import sys, time
    kw = {}
    if len(sys.argv) > 1:
        for a in sys.argv[1:]:
            k, v = a.split('=', 1)
            kw[k] = eval(v)
    model = build(**kw)
    print('cells', model.cell_number, 'check', tfc.check_seepage(model))
    t0 = time.time()
    ts = run(model, dt_max=kw.get('dt_max', 100.0))
    print('elapsed %.1fs step=%d' % (time.time() - t0, tfc.get_step(model)))
    pr = profile(model)
    for r in pr:
        print('%2d x=%.3f T=%6.2fC sh=%.4f sw=%.4f sg=%.4f mh=%.3f mg=%.3f' % (
            r['i'], r['x'], r['T'] - 273.15, r['sh'], r['sw'], r['sg'], r['mh'], r['mg']))
    print('last ts:', ts[-1] if len(ts) else None)
