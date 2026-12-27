"""Test_2D（二维平面、定质量流量井、平衡）的复刻。

网格与连接取自 T+H 输入文件的 ELEME/CONNE（2500 个 1 m × 1 m × 10 m 的单元、
4900 个连接）；初始 P=Peq(12.5 ℃)=9.504 MPa、SG=0.1、SA=0.3、SH=0.6；
井位于 A00 0（角部），总质量流量 0.1 kg/s，10 天；RPCAP 为 9/.120/.02/3 与
7/0.45/0.11/8e-5/1e6/1.0；EPM#2 gr 折减（crit_sat=0.05, n=3）、饱和导热系数、
毛管交换与 T+H 物性同其它算例。井用 ``z_well.RateWell`` 施加。

Created by DeepSeek, 2026-12-26
"""
import numpy as np

from z_common import refs
from zmlx import hydrate, tfc
from zmlx.krs.base import create_krf
from z_fluid import create_ch4_th, create_h2o_th
from z_mesh import build_mesh
from z_th import patch_reaction

CASE = 'Test_2D'
P0 = 9.504e6
T0 = 273.15 + 12.5
PHI = 0.30
PERM = 2.96e-13
DENC = 1.82e6
KT = 3.1
PORE_MOD = 1.0e8
SIR_A, SIR_G, N_KR = 0.12, 0.02, 3.0
T_END = 8.64e5


def build(dt_max=100.0):
    """返回 (model, geom, idx)；几何来自 refs.json 的 geometry_Test_2D。"""
    geom = refs()['geometry_' + CASE]
    mesh, idx = build_mesh(geom)
    s0 = {'h2o': 0.3, 'ch4': 0.1, 'ch4_hydrate': 0.6}

    kw = dict(
        gravity=[0, 0, 0], dt_min=1e-8, dt_max=dt_max, cfl=0.1,
        mesh=mesh, porosity=PHI, pore_modulus=PORE_MOD,
        denc=DENC, temperature=T0, p=P0, s=s0,
        perm=PERM, dist=0.001, heat_cond=KT,
        ch4_def=create_ch4_th(t_min=270.0, t_max=350.0, p_min=5e5, p_max=20e6),
        h2o_def=create_h2o_th(t_min=273.17, t_max=350.0, p_min=5e5, p_max=20e6),
    )
    kwargs = hydrate.create_kwargs(**kw)
    patch_reaction(kwargs, t_ref=T0)
    kwargs['gr'] = create_krf(faic=0.05, n=3.0, as_interp=True)
    vs = np.linspace(0.0, 1.0, 201)
    kg = [max(0.0, min((s - SIR_G) / (1.0 - SIR_A), 1.0)) ** N_KR for s in vs]
    kwr = [max(0.0, min((s - SIR_A) / (1.0 - SIR_A), 1.0)) ** N_KR for s in vs]
    kwargs['kr'] = [(0, vs.tolist(), kg), (1, vs.tolist(), kwr)]
    model = tfc.create(**kwargs)
    return model, geom, idx
