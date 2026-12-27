"""Test_1TbS（1D 冷却生成水合物、平衡、含 NaCl）在 zmlx 中的复刻。

Modified by Codex, 2026-12-26: 对齐含盐相平衡及参考终止秒数。
"""
import sys
import time
import numpy as np
from z_common import ROOT, th_status, parse_th_final_1d
from zmlx import create_cube, hydrate, tfc
from zmlx.fluids import create_ch4, create_h2o
from z_1T import th_kr

P_INI = 4.0e6
T_INI = 273.15 + 8.5
T_B = 273.15 + 1.2
P_B = 4.0e6
T_END = 8.64e7
T_CMP = 28453200.0  # 第 235 步 SAVE 的秒数，避免从舍入的天数反算
PHI = 0.3
PERM = 2.96e-13
SG = 0.5
DENC = 1.82e6
KT = 3.1
PORE_MOD = 1.0e8
F_BC = 1.0e10
X_INH = 1.0e-3
F_INH = X_INH / 2.165  # 体积分数（与 demo co2_disp.py 的写法一致）
MG = 16.0 / (18.0 * 6.0 + 16.0)


def salt_shift(x):
    """从液相盐质量分数算平衡温度降低量（K），忽略溶解甲烷。

    Test_1TbS HYDRATE 指定盐摩尔质量 58.448、摩尔分数 0.01 时下降 5 K。
    对数关系见 T_Hydrate_EOS.f90 中 TemperatureShift 的计算。

    Created by Codex, 2026-12-26
    """
    x = np.asarray(x, dtype=float)
    if not np.all((0 <= x) & (x < 1)):
        raise ValueError('盐质量分数应在 [0, 1) 内')
    y = (x / 58.448) / (x / 58.448 + (1 - x) / 18.01528)
    return 5.0 * np.log1p(-y) / np.log(0.99 + 1e-10)


def build(dt_min=1e-6, dt_max=3600.0, cfl=0.1, dist=0.001,
          use_th_kr=True, kt=KT, denc=DENC, perm=PERM, bc_width=0.001,
          wide_fluid=True, cap=None, n_cells=10, sol_dt=0.0, time_inh=True,
          use_th_curve=True, left_impermeable=True, gr_crit=None, gr_n=None,
          th_fluid=False, no_gr=False, th_salt=True, t_ini=None):
    """构建含盐平衡算例，th_salt=False 保留旧抑制曲线以便对照。

    Modified by Codex, 2026-12-26: 仅在本算例用盐度温降替代默认盐表和固相抑制。
    """
    t_ini = T_INI if t_ini is None else float(t_ini)
    edges = np.concatenate(([-bc_width],
                            np.linspace(0.0, 0.1 * n_cells, n_cells + 1),
                            [0.1 * n_cells + bc_width]))
    mesh = create_cube(x=edges, y=(-0.5, 0.5), z=(-0.5, 0.5))
    caps = None
    if cap:
        from z_cap import make_caps
        caps = make_caps(**cap)

    def is_left(x, y, z):
        return x < 0.0

    def is_right(x, y, z):
        return x > 0.1 * n_cells

    def get_s(x, y, z):
        if is_left(x, y, z):
            return {'h2o': 1.0 - F_INH, 'inh': F_INH}
        if is_right(x, y, z):
            return {'h2o': (1.0 - F_INH) * (1.0 - SG), 'inh': F_INH * (1.0 - SG),
                    'ch4': SG}
        return {'h2o': (1.0 - F_INH) * (1.0 - SG), 'inh': F_INH * (1.0 - SG),
                'ch4': SG}

    def get_fai(x, y, z):
        return F_BC if (is_left(x, y, z) or is_right(x, y, z)) else PHI

    def get_t(x, y, z):
        if is_left(x, y, z):
            return T_B
        if is_right(x, y, z):
            return t_ini
        return t_ini

    def get_p(x, y, z):
        return P_B

    def get_denc(x, y, z):
        return 1e20 if (is_left(x, y, z) or is_right(x, y, z)) else denc

    kw = dict(
        gravity=[0, 0, 0], dt_min=dt_min, dt_max=dt_max, cfl=cfl,
        mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
        denc=get_denc, temperature=get_t, p=get_p, s=get_s,
        perm=perm, dist=dist, heat_cond=kt, has_inh=True, sol_dt=sol_dt,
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
    if use_th_curve:
        from z_th import patch_reaction
        patch_reaction(kwargs, t_ref=t_ini)
    if th_salt:
        reaction = kwargs['reactions'][0]
        # 默认 sol 抑制在 S_solid > 0.8 后仍生效，即使 sol_dt=0。
        # 本算例的相平衡仅有液相盐度造成的温降。
        salt, = (r for r in reaction['inhibitors'] if r['sol'] == 'inh')
        x = np.linspace(0.0, 0.30, 601)
        salt['c2t'] = (x.tolist(), (-salt_shift(x)).tolist())
        reaction['inhibitors'] = [salt]
    if gr_crit is not None or gr_n is not None:
        from zmlx.krs.base import create_krf
        kwargs['gr'] = create_krf(faic=gr_crit if gr_crit is not None else 0.05,
                                  n=gr_n if gr_n is not None else 3.0,
                                  as_interp=True)
    if use_th_kr:
        vs, kg, kwr = th_kr()
        kwargs['kr'] = [(0, vs, kg), (1, vs, kwr)]
    if no_gr:
        kwargs['gr'] = None
    model = tfc.create(**kwargs)
    # T+H 的 Test_1TbS：左边界 A00 0 使用 BOUND 材料（perm=0，不透水、只导热）
    # 右边界 A0011 使用 DIRT1（恒压补水/补气）
    if left_impermeable:
        for k in range(model.face_number):
            f = model.get_face(k)
            c0, c1 = f.cells
            if {c0.index, c1.index} == {0, 1}:
                tfc.set_face(f, perm=0.0)
    if caps is not None:
        from zmlx.tfc import _cap
        for c in caps:
            _cap.add_setting(model, **c)
    return model


def profile(model):
    tid = model.get_cell_key('temperature')
    out = []
    for i in range(1, model.cell_number - 1):
        c = model.get_cell(i)
        gas = c.get_fluid(0)
        liq = c.get_fluid(1)
        sol = c.get_fluid(2)
        v = [gas.vol, liq.vol, sol.vol]
        mh = sol.get_component(0).mass if sol.component_number >= 1 else 0.0
        ml = liq.mass
        mi = liq.get_component(1).mass if liq.component_number >= 2 else 0.0
        out.append(dict(i=i, T=c.get_attr(tid), p=c.pre,
                        sh=v[2] / sum(v), sw=v[1] / sum(v), sg=v[0] / sum(v),
                        mh=mh, xinh=mi / ml if ml > 0 else 0.0))
    return out


def run(case='Test_1TbS', **kw):
    """运行单独的含盐试验。

    Modified by Codex, 2026-12-26: 以甲烷质量分数换算消耗量。
    """
    m = build(**kw)
    t0 = time.time()
    tfc.solve(m, time_max=T_CMP, dt_max=kw.get('dt_max', 3600.0), show_state=False)
    pr = profile(m)
    mh = sum(r['mh'] for r in pr)
    ts = th_status(case)
    return dict(model=m, profile=pr, hydrate=mh,
                th_hydrate=float(ts['remain'][-1]),
                th_cons=float(-ts['cum_mass'][-1]),
                th_time=float(ts['time'][-1]),
                z_time=tfc.get_time(m) / 86400.0,
                z_cons=mh * MG, elapsed=time.time() - t0)


if __name__ == '__main__':
    import json
    kw = {}
    for a in sys.argv[1:]:
        k, v = a.split('=', 1)
        kw[k] = eval(v)
    r = run(**kw)
    print('elapsed %.1fs steps=%d time=%.2f d (TH %.2f d)' % (
        r['elapsed'], tfc.get_step(r['model']), r['z_time'], r['th_time']))
    for x in r['profile']:
        print('%2d T=%6.2fC sh=%.4f sw=%.4f sg=%.4f mh=%.3f xinh=%.5f' % (
            x['i'], x['T'] - 273.15, x['sh'], x['sw'], x['sg'], x['mh'], x['xinh']))
    print('z hydrate %.2f kg vs TH %.2f kg' % (r['hydrate'], r['th_hydrate']))
    print('z consumed CH4 %.2f kg vs TH %.2f kg' % (r['hydrate'] * MG, r['th_cons']))
