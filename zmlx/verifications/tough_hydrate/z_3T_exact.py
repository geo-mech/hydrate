"""Test_3T（径向一维、热激、平衡）——使用 T+H 输入文件解析出的精确几何。"""
import sys
import time
import numpy as np
from z_common import th_status, parse_th_final_1d, get_geometry
from zmlx import hydrate, tfc
from zmlx.fluids import create_ch4, create_h2o
from z_1T import th_kr
from z_fluid import create_ch4_th, create_h2o_th
from z_th import patch_reaction, teq_th
from z_mesh import build_mesh

CASE = 'Test_3T'
P_INI = 9.11e6
T_INI = 273.15 + 12.0
P_B = 4.51e6
T_B = 273.15 + 45.0
T_END = 4.065e5
PHI = 0.3
PERM = 2.96e-13
SA = 0.5
SH = 1.0 - SA
DENC = 1.82e6
KT = 3.1
PORE_MOD = 1.0e8
F_BC = 1.0e10
MG = 16.0 / (18.0 * 6.0 + 16.0)


def build(dt_max=1e5, dt_min=1e-6, cfl=10.0, dist=0.01, rate=None,
          use_th_curve=True, use_cap=False, cap_nsub=2,
          gr_crit=None, gr_n=None, th_fluid=False, no_gr=False):
    geom = get_geometry(CASE)
    mesh, idx = build_mesh(geom)
    names = geom['order']
    i_inner = idx['A00 0']
    i_outer = idx['A0032']

    def get_s(x, y, z, _i=None):
        # 用位置区分：内边界中心在 x=0 附近；外边界 x>150
        pass

    # 采用按 cell 序号写初始值（创建后统一设置更可靠）：先用统一函数根据坐标近似
    # inner: x=0; outer: x=223.63; active: 0.059..91.24
    def is_inner(x, y, z):
        return abs(x) < 1e-9

    def is_outer(x, y, z):
        return x > 150.0

    def get_s(x, y, z):
        if is_inner(x, y, z):
            return {'h2o': 1.0}
        return {'h2o': SA, 'ch4_hydrate': SH}

    def get_fai(x, y, z):
        return F_BC if (is_inner(x, y, z) or is_outer(x, y, z)) else PHI

    def get_t(x, y, z):
        return T_B if is_inner(x, y, z) else T_INI

    def get_p(x, y, z):
        return P_B if is_inner(x, y, z) else P_INI

    def get_denc(x, y, z):
        return 1e20 if (is_inner(x, y, z) or is_outer(x, y, z)) else DENC

    kw = dict(
        gravity=[0, 0, 0], dt_min=dt_min, dt_max=dt_max, cfl=cfl,
        mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
        denc=get_denc, temperature=get_t, p=get_p, s=get_s,
        perm=PERM, dist=dist, heat_cond=KT,
        ch4_def=(create_ch4_th(t_min=270.0, t_max=350.0, p_min=5e5, p_max=20e6)
                 if th_fluid else create_ch4(t_min=270, t_max=350, p_min=1e5, p_max=45e6)),
        h2o_def=(create_h2o_th(t_min=273.17, t_max=350.0, p_min=5e5, p_max=20e6)
                 if th_fluid else create_h2o(t_min=270, t_max=330, p_min=1e5, p_max=45e6)),
    )
    kwargs = hydrate.create_kwargs(**kw)
    if rate is not None:
        kwargs['reactions'][0]['t2q'] = ([-1000.0, 0.0, 1000.0],
                                         [-1000.0 * rate, 0.0, 1000.0 * rate])
    if use_th_curve:
        patch_reaction(kwargs, t_ref=280.0)
    if gr_crit is not None or gr_n is not None:
        from zmlx.krs.base import create_krf
        kwargs['gr'] = create_krf(faic=gr_crit if gr_crit is not None else 0.05,
                                  n=gr_n if gr_n is not None else 3.0,
                                  as_interp=True)
    vs, kg, kwr = th_kr()
    kwargs['kr'] = [(0, vs, kg), (1, vs, kwr)]
    if no_gr:
        kwargs['gr'] = None
    model = tfc.create(**kwargs)
    # T+H 的界面调和加权系数：wt1=d2/(d1+d2) 乘 cells[0]，wt2=d1/(d1+d2) 乘 cells[1]
    model.temps['face_weights'] = [
        (f['d2'] / (f['d1'] + f['d2']), f['d1'] / (f['d1'] + f['d2']))
        for f in geom['faces']
    ]
    return model, (geom, idx, i_inner, i_outer)


def profile(model, meta):
    geom, idx, i_inner, i_outer = meta
    tid = model.get_cell_key('temperature')
    out = []
    for n in geom['order']:
        if geom['cells'][n]['inactive'] or n in ('A00 0', 'A0032'):
            continue
        i = idx[n]
        c = model.get_cell(i)
        f = [c.get_fluid(k) for k in range(3)]
        v = [x.vol for x in f]
        sol = f[2]
        mh = sol.get_component(0).mass if sol.component_number >= 1 else 0.0
        out.append(dict(name=n, i=i, r=c.pos[0], T=c.get_attr(tid), p=c.pre,
                        sh=v[2] / sum(v), sw=v[1] / sum(v), sg=v[0] / sum(v),
                        mh=mh))
    return out


if __name__ == '__main__':
    kw = {}
    for a in sys.argv[1:]:
        k, v = a.split('=', 1)
        kw[k] = eval(v)
    m, meta = build(**kw)
    pr0 = profile(m, meta)
    mh0 = sum(x['mh'] for x in pr0)
    t0 = time.time()
    n = 0
    cfl = kw.get('cfl', 10.0)
    while tfc.get_time(m) < T_END - 1e-6:
        tfc.iterate(m)
        n += 1
        if n % 5000 == 0:
            s = tfc.summary(m)
            print('n=%d t=%.3fd dt=%.3g p[%.3g,%.3g] T[%.1f,%.1f] %.1fs' % (
                n, tfc.get_time(m) / 86400, tfc.get_dt(m), s['p_min'], s['p_max'],
                s['t_min'] - 273.15, s['t_max'] - 273.15, time.time() - t0), flush=True)
    pr = profile(m, meta)
    mh = sum(x['mh'] for x in pr)
    ts = th_status(CASE)
    print('elapsed %.1fs steps=%d' % (time.time() - t0, n))
    print('initial hydrate %.4g remaining %.4g (TH %.4g)' % (mh0, mh, ts['remain'][-1]))
    print('released CH4 %.4g (TH %.4g)' % ((mh0 - mh) * MG, ts['cum_mass'][-1]))
    for x in pr:
        print('%2d r=%7.3f T=%6.2fC p=%6.3f sh=%.4f sw=%.4f sg=%.4f' % (
            x['i'], x['r'], x['T'] - 273.15, x['p'] / 1e6, x['sh'], x['sw'], x['sg']))
