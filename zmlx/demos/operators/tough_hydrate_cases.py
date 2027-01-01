# ** desc = 'TOUGH+HYDRATE v1.5 随包 15 个算例：用 ToughHydrateOperator（th.dll 全耦合）复算并对照参考结果'
"""ToughHydrateOperator 事例：TOUGH+HYDRATE v1.5 随包 15 个算例的全耦合复算。

每个算例用 ``tfc.create`` 建 ``Seepage`` 模型，再交给
``zmlx.operators.tough_hydrate.ToughHydrateOperator``（th.dll）推进到 T+H 参考终点，
对照参考的累计释放 CH4 与终态剖面（p、T、各相饱和度；含盐算例另有液相盐质量分数）。

15 个算例（``CASES``）的配置逐项取自 TOUGH+HYDRATE v1.5 随包输入：

- 网格：一维柱（1T/1P/1P_ice/1Tk/1Pk/VB/VBk/1TbS/1TbSk/1TbSk2）用 ``create_cube``；
  径向 33 单元（3T/2Qp/3Qp/3Qpk）用 ELEME/CONNE 的单元位置/体积与面距离/面积表；
  2D 50×50（Test_2D）为单位网格（1×1×10 m），网格与单元名（``A00 0`` …）程序生成。
- 边界：``inactive_cells``（活动标记 ``I`` 的固定边界单元）、``cell_media``
  （1TbS 左边界 ``BOUND`` 材料：φ=0、k=0、只导热）、``transient_boundaries``
  （VB/VBk 的 ``V01`` + INCON ``>>>BOUNDARIES`` 时间表）。
- 界面距离：``face_d1`` 传 CONNE 的 d1（柱算例按单元边界位置，几何算例取面表）。
- 井：2Qp 1.0 kg/s；3Qp 0.3 kg/s + 6 kW；3Qpk 0.3 kg/s + 12 kW；2D 0.1 kg/s。
- EOS/盐/RPCAP/MOP/步长：与各输入一致（只把纯打印开关 MOP(1)、MOP(7) 置 0）。

参考数据（15 例的 T+H 参考终态/剖面与径向几何）在同目录
``tough_hydrate_cases_data.json``，取自 ``zmlx/verifications/tough_hydrate/refs.json``。

运行（无头，全部 15 例约 9 s；依赖用户自行编译的 ``zmlx/operators/th.dll``。
TOUGH+HYDRATE 是商业软件，本仓库/发布包不随包分发该 DLL；请联系作者并按作者指定
方式用授权源码自行编译，见 ``zmlx/operators/th_dll/build_dll.sh``。也可用环境变量
``ZMLX_TH_DLL`` 覆盖路径）::

    python zmlx/demos/operators/tough_hydrate_cases.py --no-gui

编程调用::

    from zmlx.demos.operators.tough_hydrate_cases import CASES, build_case, run_case
    summary, profile = run_case('Test_1T')          # 单例：返回指标与终态剖面
    summaries = main(['Test_1T', 'Test_1P'])        # 选例打表

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 明确 th.dll 不随包分发、须用授权 T+H 源码自行编译，
并统一 DLL 缺失时的提示。
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

from zmlx import create_cube, tfc
from zmlx.exts import SeepageMesh
from zmlx.operators.tough_hydrate import DEFAULT_TH_DLL, TH_DLL_MISSING_HINT, ToughHydrateOperator
from zmlx.scen import hydrate

_DATA_FILE = Path(__file__).resolve().with_name('tough_hydrate_cases_data.json')
_DATA = None

RPCAP_DEFAULT = ((9, 0.12, 0.02, 3.0), (7, 0.45, 0.11, 8.0e-5, 1.0e6, 1.0))
RPCAP_HI_CAP = ((9, 0.12, 0.02, 3.0), (7, 0.45, 0.11, 5.0e-5, 1.0e6, 1.0))  # 3T, 3Qpk
RPCAP_2QP = ((9, 0.08, 0.01, 4.0), (7, 0.45, 0.049, 5.0e-4, 1.0e6, 1.0))
RPCAP_3QP = ((9, 0.06, 0.01, 3.0), (7, 0.45, 0.05, 5.0e-4, 1.0e6, 1.0))

# 1TbS 左边界 BOUND 材料：φ=0, k=0, KThrW=KThrD=100, SpcHt=1000, Compr=0
_BOUND_MEDIA = dict(phi=0.0, perm=0.0, compr=0.0, spcht=1000.0, thr_w=100.0, thr_d=100.0)

# 盐：液相盐质量分数 1e-3；zmlx 液相组分 inh 以体积分数给初态（H2O 密度 ~1000、inh 2165）
X_INH = 1.0e-3
F_INH = X_INH / 2.165

# 水合物中 CH4 质量分数（T+H: GasMF = MW_CH4/(MW_CH4 + N*MW_H2O)，
# MW_CH4=16.043, MW_H2O=18.015268, 水合数 6 → 0.1292386）
MG = 16.043 / (16.043 + 6.0 * 18.015268)

# 2D 网格（Test_2D）：50×50 单元、1×1×10 m，单元名 A + 36 进制 2 位 ix + 2 位十进制 iy
_GRID_2D_N = 50
_B36 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def _name_2d(ix, iy):
    return 'A' + _B36[ix // 36] + _B36[ix % 36] + f'{iy:2d}'


def _mop(mop_str: str):
    """24 位 MOP 字符串 -> tuple；把纯打印开关 MOP(1)、MOP(7) 置 0。"""
    d = list(mop_str)
    if len(d) != 24:
        raise ValueError(f'MOP 串须为 24 位: {mop_str!r}')
    d[0] = '0'
    d[6] = '0'
    return tuple(int(c) for c in d)


# 各算例参数（PARAM/RPCAP/终点逐项取自随包输入与参考数据）
CASES = {
    'Test_1T': dict(kind='column', perm=2.96e-13, p_ini=4.0e6, t_ini=273.15 + 1.2,
                    p_b=4.0e6, t_b=273.15 + 45.0, sh=0.5, gear='equilibrium',
                    dt_init=100.0, dt_max=8.64e4, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                    mop=_mop('100030040020000400003111'), inactive=[0]),
    'Test_1P': dict(kind='column', perm=2.96e-13, p_ini=6.0e6, t_ini=273.15 + 7.2,
                    p_b=2.7e6, t_b=273.15 + 1.0, sh=0.5, gear='equilibrium',
                    dt_init=1.0, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                    mop=_mop('100030040020000400003000'), inactive=[0]),
    'Test_1P_ice': dict(kind='column', perm=2.96e-13, p_ini=6.0e6, t_ini=273.15 + 7.2,
                        p_b=0.5e6, t_b=273.15 + 1.0, sh=0.5, gear='equilibrium',
                        dt_init=1.0, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                        mop=_mop('100030040020000400003000'), inactive=[0]),
    'Test_1Tk': dict(kind='column', perm=2.96e-13, p_ini=4.0e6, t_ini=273.15 + 1.2,
                     p_b=4.0e6, t_b=273.15 + 45.0, sh=0.5, gear='kinetic',
                     dt_init=10.0, dt_max=8.64e4, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                     mop=_mop('100030140020000400003111'), inactive=[0]),
    'Test_1Pk': dict(kind='column', perm=2.96e-14, p_ini=6.0e6, t_ini=273.15 + 7.2,
                     p_b=2.7e6, t_b=273.15 + 1.0, sh=0.5, gear='kinetic',
                     dt_init=1.0, dt_max=8.64e6, dt_reducer=5.0, rpcap=RPCAP_DEFAULT,
                     mop=_mop('100030190020000400003000'), inactive=[0]),
    'Test_VB': dict(kind='column', perm=2.96e-13, p_ini=6.0e6, t_ini=273.15 + 7.2,
                    p_b=2.7e6, t_b=273.15 + 1.0, sh=0.5, gear='equilibrium',
                    dt_init=1.0, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                    mop=_mop('100030040020000500003000'), transient=True,
                    hydrate_density='ballard',
                    table=[(0.0, 3.50e6, 2.0), (4.32e5, 3.00e6, 1.5),
                           (8.64e5, 2.70e6, 1.0), (8.74e5, 2.70e6, 1.0)],
                    vary=('P', 'T')),
    'Test_VBk': dict(kind='column', perm=2.96e-14, p_ini=6.0e6, t_ini=273.15 + 7.2,
                     p_b=2.7e6, t_b=273.15 + 1.0, sh=0.5, gear='kinetic',
                     dt_init=1.0, dt_max=8.64e6, dt_reducer=5.0, rpcap=RPCAP_DEFAULT,
                     mop=_mop('100030190020000500003000'), transient=True,
                     hydrate_density='ballard',
                     table=[(0.0, 3.50e6, 2.0), (4.32e5, 3.00e6, 1.5),
                            (9.00e5, 2.70e6, 1.0)],
                     vary=('T',)),
    'Test_1TbS': dict(kind='salt_column', perm=2.96e-13, p_ini=4.0e6, t_ini=273.15 + 8.5,
                      t_b=273.15 + 1.2, gear='equilibrium', sh=0.0, sg=0.5,
                      dt_init=100.0, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                      mop=_mop('100030140020000500003111')),
    'Test_1TbSk': dict(kind='salt_column', perm=2.96e-13, p_ini=4.0e6, t_ini=273.15 + 8.5,
                       t_b=273.15 + 1.2, gear='kinetic', sh=0.0, sg=0.5,
                       dt_init=1.0, dt_max=8.64e4, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                       mop=_mop('100030140020000400003111')),
    'Test_1TbSk2': dict(kind='salt_column', perm=2.96e-13, p_ini=4.0e6, t_ini=273.15 + 4.5,
                        t_b=273.15 + 1.2, gear='kinetic', sh=0.0, sg=0.5,
                        dt_init=1.0, dt_max=8.64e4, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                        mop=_mop('100030140020000400003111')),
    'Test_3T': dict(kind='geometry', geom='radial', geom_order='3T', perm=2.96e-13,
                    p_ini=9.11e6, t_ini=273.15 + 12.0, p_inner=4.51e6, t_inner=273.15 + 45.0,
                    inactive_names=['A00 0', 'A0032'],
                    dt_init=0.03, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_HI_CAP,
                    mop=_mop('100030120020000400803000')),
    'Test_2Qp': dict(kind='geometry', geom='radial', geom_order='radial', perm=2.96e-13,
                     p_ini=9.8e6, t_ini=273.15 + 12.5, state='AqH', sw=0.5, sg=0.0, sh=0.5,
                     inactive_names=['A0032'],
                     dt_init=0.03, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_2QP,
                     mop=_mop('100030020220000400003000'),
                     wells=[dict(cell=0, mass_rate=1.0)]),
    'Test_3Qp': dict(kind='geometry', geom='radial', geom_order='radial', perm=2.96e-13,
                     p_ini=9.504e6, t_ini=273.15 + 12.5, state='AGH', sw=0.3, sg=0.3, sh=0.4,
                     inactive_names=['A0032'],
                     dt_init=0.03, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_3QP,
                     mop=_mop('100030140020000400003000'),
                     wells=[dict(cell=0, mass_rate=0.3, heat=6000.0)]),
    'Test_3Qpk': dict(kind='geometry', geom='radial', geom_order='radial', perm=2.96e-13,
                      p_ini=9.51e6, t_ini=273.15 + 12.5, state='AGH', sw=0.3, sg=0.3, sh=0.4,
                      gear='kinetic', inactive_names=['A0032'],
                      dt_init=1.0, dt_max=8.64e6, dt_reducer=4.0, rpcap=RPCAP_HI_CAP,
                      mop=_mop('100030040020000400003000'),
                      wells=[dict(cell=0, mass_rate=0.3, heat=12000.0)]),
    'Test_2D': dict(kind='geometry', geom='2d', perm=2.96e-13,
                    p_ini=9.504e6, t_ini=273.15 + 12.5, state='AGH', sw=0.3, sg=0.1, sh=0.6,
                    dt_init=10.0, dt_max=8.64e5, dt_reducer=4.0, rpcap=RPCAP_DEFAULT,
                    mop=_mop('100030020220000400803111'),
                    wells=[dict(cell=0, mass_rate=0.1)]),
}


def _data():
    """读取同目录的参考数据（15 例参考终态/剖面与径向几何），只在首次调用时加载。"""
    global _DATA
    if _DATA is None:
        _DATA = json.loads(_DATA_FILE.read_text(encoding='utf-8'))
    return _DATA


# ----------------------------------------------------------------------
# 模型构建
# ----------------------------------------------------------------------
def _face_d1_column(model, edges):
    """一维柱：面 cells[0] 一侧单元中心到界面的距离（单元 k 占 [edges[k], edges[k+1]]）。"""
    cen = 0.5 * (edges[:-1] + edges[1:])
    out = np.zeros(model.face_number)
    for k in range(model.face_number):
        a, b = model.get_face(k).cells[0].index, model.get_face(k).cells[1].index
        xf = edges[max(a, b)]
        out[k] = abs(xf - cen[a])
    return out


def _mesh_from_table(order, cells, faces):
    """按单元顺序 ``order``、单元表 ``cells``（name → (x, y, z, vol)）、面表 ``faces``
    （[(n1, n2, d1, d2, area)]）建 SeepageMesh；返回 (mesh, name→单元序号, 逐面 d1)。"""
    idx = {n: k for k, n in enumerate(order)}
    mesh = SeepageMesh()
    for n in order:
        x, y, z, vol = cells[n]
        c = mesh.add_cell()
        c.pos = (x, y, z)
        c.vol = vol
    for (n1, n2, d1, d2, area) in faces:
        f = mesh.add_face(idx[n1], idx[n2])
        f.area = area
        f.length = d1 + d2
    return mesh, idx, [d1 for (_, _, d1, _, _) in faces]


def _geometry_2d():
    """Test_2D 的 50×50 单位网格（1×1×10 m）的单元名顺序、单元表与面表。"""
    n = _GRID_2D_N
    order, cells, faces = [], {}, []
    for ix in range(n):
        for iy in range(n):
            name = _name_2d(ix, iy)
            order.append(name)
            cells[name] = (ix + 0.5, iy + 0.5, -5.0, 10.0)
    for ix in range(n):
        for iy in range(n):
            n1 = _name_2d(ix, iy)
            if ix < n - 1:
                faces.append((n1, _name_2d(ix + 1, iy), 0.5, 0.5, 10.0))
            if iy < n - 1:
                faces.append((n1, _name_2d(ix, iy + 1), 0.5, 0.5, 10.0))
    return order, cells, faces


def _build_simple_column(cfg):
    """1T/1P/1P_ice/1Tk/1Pk/VB/VBk：11 单元一维柱（左边界单元 0 + 10 个柱单元）。"""
    bc, dx, n_cells = 0.001, 0.1, 10
    edges = np.concatenate(([-bc], np.linspace(0.0, dx * n_cells, n_cells + 1)))
    mesh = create_cube(x=edges, y=(-0.5, 0.5), z=(-0.5, 0.5))

    def is_bc(x, y, z):
        return x < 0.0

    def get_s(x, y, z):
        if is_bc(x, y, z):
            return {'h2o': 1.0}
        return {'h2o': 1.0 - cfg['sh'], 'ch4_hydrate': cfg['sh']}

    def get_t(x, y, z):
        return cfg['t_b'] if is_bc(x, y, z) else cfg['t_ini']

    def get_p(x, y, z):
        return cfg['p_b'] if is_bc(x, y, z) else cfg['p_ini']

    kw = hydrate.create_kwargs(
        gravity=[0, 0, 0], dt_min=1e-6, dt_max=100.0, cfl=0.1, mesh=mesh,
        porosity=0.30, pore_modulus=1.0e8, denc=1.82e6, temperature=get_t, p=get_p,
        s=get_s, perm=cfg['perm'], dist=0.001, heat_cond=3.1)
    model = tfc.create(**kw)
    return model, edges, [0]


def _build_salt_column(cfg):
    """1TbS/1TbSk/1TbSk2：12 单元一维柱（左右各一个 BOUND/DIRT1 边界单元）。"""
    bc, dx, n_cells = 0.001, 0.1, 10
    edges = np.concatenate(([-bc], np.linspace(0.0, dx * n_cells, n_cells + 1),
                            [dx * n_cells + bc]))
    mesh = create_cube(x=edges, y=(-0.5, 0.5), z=(-0.5, 0.5))
    sg = cfg['sg']
    sh = cfg['sh']

    def is_l(x, y, z):
        return x < 0.0

    def get_s(x, y, z):
        if is_l(x, y, z):
            return {'h2o': 1.0 - F_INH, 'inh': F_INH}
        return {'h2o': (1.0 - F_INH) * (1.0 - sg - sh),
                'inh': F_INH * (1.0 - sg - sh),
                'ch4': sg, 'ch4_hydrate': sh}

    def get_t(x, y, z):
        return cfg['t_b'] if is_l(x, y, z) else cfg['t_ini']

    kw = hydrate.create_kwargs(
        gravity=[0, 0, 0], dt_min=1e-6, dt_max=100.0, cfl=0.1, mesh=mesh,
        porosity=0.30, pore_modulus=1.0e8, denc=1.82e6, temperature=get_t,
        p=cfg['p_ini'], s=get_s, perm=cfg['perm'], dist=0.001, heat_cond=3.1,
        has_inh=True)
    model = tfc.create(**kw)
    n = model.cell_number
    return model, edges, [0, n - 1], {0: dict(_BOUND_MEDIA)}


def _build_geometry(cfg, name):
    """3T/2Qp/3Qp/3Qpk（径向 33 单元）与 2D（50×50）：按参考几何表建网格。"""
    if cfg['geom'] == 'radial':
        g = _data()['geometry_radial']
        order = g['orders'][cfg['geom_order']]
        cells = {n: (g['cells'][n]['x'], 0.0, -5.0, g['cells'][n]['vol']) for n in order}
        faces = [(f['n1'], f['n2'], f['d1'], f['d2'], f['area']) for f in g['faces']]
    else:
        order, cells, faces = _geometry_2d()
    mesh, idx, face_d1 = _mesh_from_table(order, cells, faces)
    inactive = [idx[nm] for nm in cfg.get('inactive_names', ())]

    if name == 'Test_3T':
        def get_s(x, y, z):
            return {'h2o': 1.0} if abs(x) < 1e-9 else {'h2o': 0.5, 'ch4_hydrate': 0.5}

        def get_t(x, y, z):
            return cfg['t_inner'] if abs(x) < 1e-9 else cfg['t_ini']

        def get_p(x, y, z):
            return cfg['p_inner'] if abs(x) < 1e-9 else cfg['p_ini']
    else:
        s0 = {'h2o': cfg['sw'], 'ch4_hydrate': cfg['sh']}
        if cfg['sg'] > 0:
            s0['ch4'] = cfg['sg']

        def get_s(x, y, z):
            return dict(s0)

        def get_t(x, y, z):
            return cfg['t_ini']

        def get_p(x, y, z):
            return cfg['p_ini']

    kw = hydrate.create_kwargs(
        gravity=[0, 0, 0], dt_min=1e-6, dt_max=100.0, cfl=0.1, mesh=mesh,
        porosity=0.30, pore_modulus=1.0e8, denc=1.82e6, temperature=get_t, p=get_p,
        s=get_s, perm=cfg['perm'], dist=0.001, heat_cond=3.1)
    model = tfc.create(**kw)
    return model, order, idx, inactive, face_d1


def build_case(name):
    """构建算例的 Seepage 模型与（未 attach 的）ToughHydrateOperator。

    Returns:
        (model, op, meta)：``meta`` 含 ``order``（剖面单元名顺序）、``idx``（单元名 →
        Seepage 单元序号）、``active``（活动单元掩码）、``salt``、``t_end``（参考终点 [s]）。
    """
    cfg = CASES[name]
    kind = cfg['kind']
    if kind == 'column':
        model, edges, inactive = _build_simple_column(cfg)
        order = ['A00 %d' % k if k < 10 else 'A00%d' % k for k in range(1, 11)]
        idx = {nm: k for k, nm in enumerate(order, start=1)}
        face_d1 = _face_d1_column(model, edges)
        if cfg.get('transient'):
            extra = dict(transient_boundaries=[dict(
                cell=0, name='V01', table=cfg['table'], vary=cfg['vary'])])
        else:
            extra = dict(inactive_cells=inactive)
    elif kind == 'salt_column':
        model, edges, inactive, cell_media = _build_salt_column(cfg)
        order = ['A00 %d' % k if k < 10 else 'A00%d' % k for k in range(1, 11)]
        idx = {nm: k for k, nm in enumerate(order, start=1)}
        face_d1 = _face_d1_column(model, edges)
        extra = dict(inactive_cells=inactive, cell_media=cell_media)
    else:
        model, order, idx, inactive, face_d1 = _build_geometry(cfg, name)
        extra = dict(inactive_cells=inactive) if inactive else {}

    inact_set = set(int(c) for c in extra.get('inactive_cells', []))
    for b in extra.get('transient_boundaries', []):
        inact_set.add(int(b['cell']))
    active = np.array([k not in inact_set for k in range(model.cell_number)])

    op_kwargs = dict(rpcap=cfg['rpcap'], mop=cfg['mop'], dt_init=cfg['dt_init'],
                     dt_max=cfg['dt_max'], dt_reducer=cfg['dt_reducer'],
                     face_d1=face_d1, **extra)
    if cfg.get('gear') == 'kinetic':
        op_kwargs['eos'] = 'kinetic'
    if kind == 'salt_column':
        op_kwargs['inhibitor'] = True
    if cfg.get('hydrate_density'):
        op_kwargs['hydrate_density'] = cfg['hydrate_density']
    if cfg.get('wells'):
        op_kwargs['wells'] = cfg['wells']
    op = ToughHydrateOperator(**op_kwargs)
    meta = dict(order=order, idx=idx, active=active, salt=(kind == 'salt_column'),
                t_end=float(_data()['cases'][name]['time_s']), cfg=cfg)
    return model, op, meta


# ----------------------------------------------------------------------
# 复算与对照
# ----------------------------------------------------------------------
def _hydrate_inventory(model, active):
    an = tfc.as_numpy(model)
    m = np.asarray(an.fluids((2, 0)).mass, dtype=float)
    return float(m[active].sum())


def _hydrate_inventory_th(op, model, active):
    """由 T+H 状态算活动单元的水合物固相质量（初态用：Seepage 初态的水合物密度是
    zmlx 默认值，与 T+H 的 920 kg/m3 略有差别）。"""
    st = op._th.state()
    ce = op._cell_of_elem
    n = model.cell_number
    an = tfc.as_numpy(model)
    p = np.empty(n)
    p[ce] = np.asarray(st['p'])[:n]
    sat = np.empty((4, n))
    sat[:, ce] = np.asarray(st['sat'])[:, :n]
    den = np.empty((4, n))
    den[:, ce] = np.asarray(st['den'])[:, :n]
    V = np.asarray(an.cells.v0, dtype=float) + np.asarray(an.cells.k, dtype=float) * p
    return float((den[2] * sat[2] * V)[active].sum())


def _profile(model, names_cells, salt):
    """按 (name, cell) 列表输出终态剖面（T [C], p [Pa], sh/sa/sg/si, xinh）。"""
    an = tfc.as_numpy(model)
    p = np.asarray(tfc.get_p(model), dtype=float)
    T = np.asarray(tfc.get_t(model), dtype=float) - 273.15
    vols = np.stack([np.asarray(an.fluids(0).vol), np.asarray(an.fluids(1).vol),
                     np.asarray(an.fluids(2, 0).vol), np.asarray(an.fluids(2, 1).vol)])
    vtot = np.maximum(vols.sum(axis=0), 1e-300)
    rows = []
    if salt:
        ml = np.asarray(an.fluids((1, 0)).mass, dtype=float)
        mi = np.asarray(an.fluids((1, 1)).mass, dtype=float)
        xinh = mi / np.maximum(ml + mi, 1e-300)
    for name, c in names_cells:
        row = dict(name=name, p=float(p[c]), T=float(T[c]),
                   sh=float(vols[2, c] / vtot[c]), sa=float(vols[1, c] / vtot[c]),
                   sg=float(vols[0, c] / vtot[c]), si=float(vols[3, c] / vtot[c]))
        if salt:
            row['xinh'] = float(xinh[c])
        rows.append(row)
    return rows


def _writeback_check(model, op, meta):
    """写回一致性：tfc.get_p/T 对 T+H 状态（元素→单元映射后）、总流体体积 = v0+k*p。"""
    st = op._th.state()
    ce = op._cell_of_elem
    n = model.cell_number
    p_th = np.empty(n)
    p_th[ce] = np.asarray(st['p'])[:n]
    T_th = np.empty(n)
    T_th[ce] = np.asarray(st['t'])[:n] + 273.15
    an = tfc.as_numpy(model)
    p = np.asarray(tfc.get_p(model), dtype=float)
    T = np.asarray(tfc.get_t(model), dtype=float)
    vols = np.stack([np.asarray(an.fluids(0).vol), np.asarray(an.fluids(1).vol),
                     np.asarray(an.fluids(2, 0).vol), np.asarray(an.fluids(2, 1).vol)])
    V = np.asarray(an.cells.v0, dtype=float) + np.asarray(an.cells.k, dtype=float) * p
    return dict(dp=float(np.abs(p - p_th).max()),
                dT=float(np.abs(T - T_th).max()),
                dvol=float(np.abs(vols.sum(axis=0) - V).max()))


def run_case(name: str):
    """推进一个算例到参考终点并与参考对照；返回 (summary, profile)。"""
    ref = _data()['cases'][name]
    work = tempfile.mkdtemp(prefix=f'th_op_{name}_')
    try:
        model, op, meta = build_case(name)
        cfg = CASES[name]
        op.work_dir = work                # T+H 工作目录（首次 advance 时 attach 才用）
        active = meta['active']
        op._check_model(model)            # 仅 attach（初始化 T+H，不推进）
        mh0 = _hydrate_inventory_th(op, model, active)
        t0 = time.perf_counter()
        res = op.advance(model, meta['t_end'])
        elapsed = time.perf_counter() - t0
        ctl = op.control()
        mh1 = _hydrate_inventory(model, active)
        ch4 = (mh0 - mh1) * MG
        ch4_ref = float(ref['cum_mass'])

        names_cells = [(r['name'], meta['idx'][r['name']]) for r in ref['profile']]
        actual = _profile(model, names_cells, meta['salt'])
        prof = ref['profile']
        fields = ['p', 'T', 'sh', 'sa', 'sg', 'si']
        if meta['salt'] and 'xinh' in prof[0]:
            fields.append('xinh')
        diff = {k: np.asarray([a[k] - b[k] for a, b in zip(actual, prof)], dtype=float)
                for k in fields}
        rmse = {k: float(np.sqrt(np.mean(v ** 2))) for k, v in diff.items()}
        wb = _writeback_check(model, op, meta)
        summary = dict(
            case=name, eos=('kinetic' if cfg.get('gear') == 'kinetic' else 'equilibrium'),
            inhibitor=bool(meta['salt']), wells=bool(cfg.get('wells')),
            n_cells=int(model.cell_number), n_active=int(active.sum()),
            accepted=bool(res.accepted), status=int(res.status), finished=bool(res.finished),
            steps=int(ctl['n_steps']), newton=int(ctl['n_newton_total']),
            cuts=int(ctl['n_cuts']), t_final=float(ctl['time']),
            t_ref=float(ref.get('time_s', meta['t_end'])),
            ch4_released=float(ch4), ch4_ref=ch4_ref,
            ch4_rel_err_pct=float((ch4 / ch4_ref - 1.0) * 100.0) if ch4_ref else float('nan'),
            rmse_p=rmse['p'], rmse_T=rmse['T'], rmse_sh=rmse['sh'],
            rmse_sa=rmse['sa'], rmse_sg=rmse['sg'],
            rmse_xinh=rmse.get('xinh'), **{f'writeback_{k}': v for k, v in wb.items()},
            elapsed_s=float(elapsed),
        )
        return summary, actual
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(cases=None, folder=None):
    """跑指定算例（缺省全部 15 例）并打印对照表；返回指标列表。

    Args:
        cases: 算例名列表（``CASES`` 的键）；None 表示全部 15 例。
        folder: 非空时把每例 ``summary``/``profile`` 写成 ``<folder>/<算例>.json``，全部 15 例
            时另写 ``operator_summary.json``；缺省不写盘。
    """
    if not os.path.exists(DEFAULT_TH_DLL):
        raise FileNotFoundError(
            f'th.dll 不存在：{DEFAULT_TH_DLL}。{TH_DLL_MISSING_HINT}')
    names = list(CASES) if cases is None else list(cases)
    bad = [n for n in names if n not in CASES]
    if bad:
        raise ValueError(f'未知算例 {bad}；可选 {list(CASES)}')
    if folder is not None:
        os.makedirs(folder, exist_ok=True)
    summaries = []
    for name in names:
        summary, actual = run_case(name)
        summaries.append(summary)
        print('%-11s steps=%-4d t=%.4g/%.4g s  CH4=%9.3f (ref %9.3f, %+.3f%%)  '
              'RMSE T=%.4g K  p=%.3g Pa  sh=%.4g  sa=%.4g  sg=%.4g%s  wb dp=%.2e dvol=%.1e  %.1fs'
              % (name, summary['steps'], summary['t_final'], summary['t_ref'],
                 summary['ch4_released'], summary['ch4_ref'], summary['ch4_rel_err_pct'],
                 summary['rmse_T'], summary['rmse_p'], summary['rmse_sh'], summary['rmse_sa'],
                 summary['rmse_sg'],
                 ('  xinh=%.2e' % summary['rmse_xinh']) if summary['rmse_xinh'] is not None else '',
                 summary['writeback_dp'], summary['writeback_dvol'], summary['elapsed_s']),
              flush=True)
        if folder is not None:
            Path(folder, f'{name}.json').write_text(
                json.dumps(dict(summary=summary, profile=actual), indent=1, ensure_ascii=False,
                           allow_nan=False), encoding='utf-8')
    if folder is not None and len(names) == len(CASES):
        Path(folder, 'operator_summary.json').write_text(
            json.dumps(summaries, indent=1, ensure_ascii=False, allow_nan=False),
            encoding='utf-8')
    return summaries


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(main, close_after_done=False)
