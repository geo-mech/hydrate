"""Test_2Qp / Test_3Qp / Test_3Qpk（径向一维、定质量流量井）的复刻。

网格与连接直接取自 T+H 输入文件的 ELEME/CONNE（``z_mesh``），初始状态、相渗、
毛管、岩石/水合物物性按 T+H 输入设置；井用 ``z_well.RateWell`` 外部算子施加：
总质量流量 1.0 kg/s（2Qp，42.12 天）、0.3 kg/s（3Qp/3Qpk，3 天），3Qp 另加
6 kW、3Qpk 加 12 kW 点加热（输入 ``GENER`` 的 HEAT 行）；3Qpk 用 ``z_kinetic``
的动力学算子并静态关闭内置反应。

注（2026-12-27）：
- 径向网格活动区为 A00 0..A0031（33 格中 A0032 是 ELEME 末尾的 not-in-domain 格，
  体积 7.543e6 m3 不计入水合物库存），活动区总体积 314159.5 m3 = pi*100^2*10。
- 井格 A00 0 在现版 z_well.RateWell 下每步恢复初态质量，平衡反应在井格生成的气体
  会滞留：2Qp 末态井格 S_G=0.57（T+H 0.14），整场 S_A/S_G 的等权 RMSE（0.077）
  几乎全部来自这一格；水合物/温度 RMSE 为 0.017 / 0.22 K。

Created by DeepSeek, 2026-12-26
"""
import os
from pathlib import Path

import numpy as np

from z_common import refs
from zmlx import hydrate, tfc
from zmlx.krs.base import create_krf
from z_fluid import create_ch4_th, create_h2o_th
from z_mesh import build_mesh, read_geometry
from z_th import patch_reaction

DENC = 1.82e6
KT = 3.1
PORE_MOD = 1.0e8
PHI = 0.30
PERM = 2.96e-13
T_INI = 273.15 + 12.5

CASES = {
    '2Qp': dict(case='Test_2Qp', geom='Test_2Qp', p0=9.8e6, s={'h2o': 0.5, 'ch4_hydrate': 0.5},
                rate=1.0, heat=0.0, t_end=3.64e6,
                sirA=0.08, sirG=0.01, n=4.0,
                cap=dict(lam=0.45, sirA=0.049, inv_p0=5.0e-4, p_max=1.0e6)),
    '3Qp': dict(case='Test_3Qp', geom='Test_3Qp', p0=9.504e6,
                s={'h2o': 0.3, 'ch4': 0.3, 'ch4_hydrate': 0.4},
                rate=0.3, heat=6000.0, t_end=2.592e5,
                sirA=0.06, sirG=0.01, n=3.0,
                cap=dict(lam=0.45, sirA=0.050, inv_p0=5.0e-4, p_max=1.0e6)),
    '3Qpk': dict(case='Test_3Qpk', geom='Test_3Qp', p0=9.51e6,
                 s={'h2o': 0.3, 'ch4': 0.3, 'ch4_hydrate': 0.4},
                 rate=0.3, heat=12000.0, t_end=2.592e5,
                 sirA=0.12, sirG=0.02, n=3.0,
                 cap=dict(lam=0.45, sirA=0.11, inv_p0=5.0e-5, p_max=1.0e6)),
}


def load_geometry(case):
    """优先读 refs.json；开发期可回退到本机外部参考目录的输入文件。"""
    key = 'geometry_' + case
    if key not in refs() and case == 'Test_3Qpk':
        case, key = 'Test_3Qp', 'geometry_Test_3Qp'
    r = refs()
    if key in r:
        return r[key]
    base = os.environ.get('HYDRATE_REF_INPUTS',
                          r'D:/AI_Workspace/zml/hydrate_bench/ref/inputs')
    path = Path(base) / case
    if not path.exists():
        raise FileNotFoundError(f'缺少 {key}，且找不到 {path}')
    return read_geometry(path)


def build(name='2Qp', dt_max=100.0):
    """建立 2Qp/3Qp/3Qpk 模型；返回 (model, geom, idx, outside_idx)。"""
    cfg = CASES[name]
    geom = load_geometry(cfg.get('geom', cfg['case']))
    mesh, idx = build_mesh(geom)
    names = geom['order']
    outside = [n for n in names if geom['cells'][n]['inactive']]

    # 2Qp/3Qp 的外边界单元 A0032 在 ELEME 中 x=223.63（内部单元最大 x=91.24）
    def is_out(x, y, z):
        return x > 150.0

    def get_s(x, y, z):
        return dict(cfg['s'])

    def get_fai(x, y, z):
        return PHI

    def get_t(x, y, z):
        return T_INI

    def get_p(x, y, z):
        return cfg['p0']

    def get_denc(x, y, z):
        return 1.0e20 if is_out(x, y, z) else DENC

    kw = dict(
        gravity=[0, 0, 0], dt_min=1e-8, dt_max=dt_max, cfl=0.1,
        mesh=mesh, porosity=get_fai, pore_modulus=PORE_MOD,
        denc=get_denc, temperature=get_t, p=get_p, s=get_s,
        perm=PERM, dist=0.001, heat_cond=KT,
        ch4_def=create_ch4_th(t_min=270.0, t_max=350.0, p_min=5e5, p_max=20e6),
        h2o_def=create_h2o_th(t_min=273.17, t_max=350.0, p_min=5e5, p_max=20e6),
    )
    kwargs = hydrate.create_kwargs(**kw)
    patch_reaction(kwargs, t_ref=T_INI)
    kwargs['gr'] = create_krf(faic=0.05, n=3.0, as_interp=True)
    vs = np.linspace(0.0, 1.0, 201)
    kg = [max(0.0, min((s - cfg['sirG']) / (1.0 - cfg['sirA']), 1.0)) ** cfg['n'] for s in vs]
    kw_ = [max(0.0, min((s - cfg['sirA']) / (1.0 - cfg['sirA']), 1.0)) ** cfg['n'] for s in vs]
    kwargs['kr'] = [(0, vs.tolist(), kg), (1, vs.tolist(), kw_)]
    model = tfc.create(**kwargs)

    outside_idx = [idx[n] for n in outside]
    # 边界单元不参与水合物反应（静态掩码，与 T+H 的 inactive 单元一致）
    if outside_idx and model.reaction_number > 0:
        key = model.reg_cell_key('hyd_rate')
        r = model.get_reaction(0)
        r.irate = key
        arr = np.ones(model.cell_number)
        arr[outside_idx] = 0.0
        tfc.as_numpy(model).cells.set(key, arr)
    return model, geom, idx, outside_idx
