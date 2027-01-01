# ** desc = '竖直二维水合物降压开采（hydrate/prod_v2：上覆层-水合物层-下伏层，3 年）：ToughHydrateOperator（th.dll 全耦合）版本，并可与 zmlx 原版对照结果与耗时'
"""ToughHydrateOperator 算例：zmlx 原版 ``hydrate/prod_v2.py`` 的 th.dll 版本。

原版（``zmlx/demos/hydrate/prod_v2.py``）：50 m × 100 m 竖直剖面（x 0~50、z −100~0），
上覆层 30 m / 水合物层 30 m（z −70~−30）/ 下伏层 30 m；水合物层 φ=0.3、k=1e-14 m²、
s_hyd=0.4，隔层 k=1e-15；初始 p = 10 MPa − 1e4·z（静水），T = 285 K − 0.04·z；
x=0 侧中部（z=−50）一个虚拟井单元（vol=1000、area=5、length=1）定井底流压 3 MPa
（``prods``）；上边界一排 50 个“大孔隙”单元（φ=1e10、denc=1e20）定压定温、
下边界一排 50 个单元（denc=1e20）定温；模拟 3 年（9.4608e7 s）。网格 3101 单元
（3100 + 1 虚拟井）、6089 面。

TH 版与原版的差异（都是 T+H 平衡 EOS / 算子能力的硬约束，逐条见下）
---------------------------------------------------------------------
1. **初始地温梯度 0.04 → 0.01 K/m**（其余初态不动：p 场、饱和度和 285 K 参考温度不变）。
   原版初态整层落在水合物稳定区之外（水合物层 40 层全部 T > Teq(P)：顶部 z=−30.5 m
   高 0.19 K，底部 z=−69.5 m 高 1.43 K），T+H 平衡 EOS 的初态检查会 STOP（且 T+H 的
   FORMAT 6056 少了 A8 字段，gfortran 下表现为 `Fortran runtime error: Expected REAL
   ..., got CHARACTER`，看不出是哪个单元）。改 0.01 K/m 后全层过冷度均匀 0.65~0.73 K。
   原版（zmlx 速率型反应）初态超温时 t=0 就自发分解（原参数下 30 步/4.4 h 已损失 1.6%
   水合物），所以对比也必须用同一初态：``run_zmlx`` 用 ``prod_v2.create(t_grad=0.01)``。
2. **``prods`` 定压井 → 非活动定态边界**。算子不支持 ``prods``（``prod_settings`` 文本会
   被 ``_reject_unsupported`` 拒绝）；TH 版建模型时不传 ``prods``、把井单元初压直接给
   ``p_well``（3 MPa），用 ``inactive_cells=[well]`` 作固定状态边界；井侧导热用
   ``cell_media`` 截断（thr=1e-6，对齐原版井侧 ``heat_cond=0``）；岩心 ``thr_w=thr_d=1.0``
   对齐原版 ``heat_cond=1.0``。
3. **逐单元渗透率直接给**。原版的 ``perm=get_k`` 经 ``get_average_perm`` 取面中点采样：
   跨层 100 个界面面全被赋成隔层的 1e-15（既非储层 1e-14 也非调和 1.82e-15），算子
   ``_fit_element_perm`` 反演逐单元 k 的拟合残差 0.68、储层靠界面单元被拉到
   3.1e-15~2.6e-13，还炸出 205 个介质分组。TH 版用 ``cell_media`` 按原意覆盖逐单元 k
   （储层 1e-14、隔层 1e-15）→ 5 个介质分组、k 精确（``op.info['perm_fit_max_rel']``
   记录的仍是覆盖前的拟合残差 0.68）。
4. **上边界 50 个大孔隙单元并入 ``inactive_cells``**（固定初始 P/T、纯水）：否则算子会把
   它们当活动单元映射成 φ=1、体积≈9e9 m³ 的巨体积单元。下边界 50 个单元只有 denc=1e20
   （定温），保留活动——算子自动把 denc 转成 spcht≈5.5e16 J/(kg·K) 起定温作用。

用法::

    python zmlx/demos/operators/tough_hydrate_prod_v2.py --no-gui   # 只跑 TH 版（约 2 min）
    python -c "from zmlx.demos.operators.tough_hydrate_prod_v2 import compare; compare()"
                                                                    # 同时跑 zmlx 原版对照（约 12 min）

依赖：用户自行编译的 ``zmlx/operators/th.dll``。TOUGH+HYDRATE 是商业软件，本仓库/
发布包不随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
``zmlx/operators/th_dll/build_dll.sh``。

编程调用::

    from zmlx.demos.operators.tough_hydrate_prod_v2 import run_th, run_zmlx, compare
    r = run_th()                  # dict：耗时、步数、CH4 释放量、终态统计、写回
    rows = compare()              # [dict(case='prod_v2', zmlx=..., th=...)]

结果对照（2026-12-28 实测；WinPython 3.15，OMP_NUM_THREADS=1；**同一初态 t_grad=0.01**）：

- zmlx 原版：570.6 s，36976 步（约 15.4 ms/步）；水合物 220728 -> 70333 kg（分解 68.1%），
  CH4 释放 19437 kg；终态 p 均值 6.254 MPa [3.390, 10.014]，T 均值 282.60 K [279.46, 285.99]；
  sh 均值 0.086（最大 0.248），sg 均值 0.116。
- TH 版：124.0 s（attach 1.0 s），1107 步 / 3893 Newton；水合物 220728 -> 39441 kg（分解 82.1%），
  CH4 释放 23429 kg；p 均值 5.611 MPa [3.305, 10.014]，T 均值 282.26 K [278.93, 285.99]；
  sh 均值 0.049（最大 0.175），sg 均值 0.051。
- 对照：耗时 570.6 vs 124.0 s（4.6×）；两者都把井附近压力降到 3.3~3.4 MPa、整体降温约 2.5 K、
  水合物明显分解。TH 分解更彻底（82% vs 68%，CH4 +20.5%）、平均压力略低；且 TH 的定态边界让
  产出气排出模型（岩心 sg 均值 0.051），zmlx 原版的 300 m³ 大井单元把产出气积存在模型内
  （井单元终态 sg≈0.49，m_gas 总量≈CH4 释放量）。差异来自 T+H 平衡 EOS（瞬时相平衡）与
  zmlx 速率型反应、以及两边各自的相渗/毛管模型不同。
- 参照（demo 原参数 t_grad=0.04，初态超稳、t=0 即自发分解；不是同初态）：zmlx 原版 3 年
  604.2 s / 41641 步，水合物剩 34184 kg（分解 84.5%），CH4 释放 24109 kg。
- 写回一致性（10 天回归测试实测）：dp 2.8e-8 Pa、dT=0、dvol=0；介质分组 5 个。

Created by DeepSeek, 2026-12-28
Modified by DeepSeek, 2026-12-30: 补充 th.dll 不随包分发、须用授权 T+H 源码自行编译的说明。
"""
from __future__ import annotations

import shutil
import tempfile
import time

import numpy as np

from zmlx import add_cell_face, gui, tfc
from zmlx.operators.tough_hydrate import ToughHydrateOperator
from zmlx.scen import hydrate
from zmlx.seepage_meshes.hydrate import create_xz

# 水合物中 CH4 的质量分数（统一口径：MW_CH4=16.043, MW_H2O=18.015268, 水合数 6）
MG = 16.043 / (16.043 + 6.0 * 18.015268)

# 除 t_grad 外与 prod_v2.create 的默认参数一致；t_grad=0.01 是 TH 版的初态修正（见 docstring 1）
PARAMS = dict(x_max=50.0, z_min=-100.0, z_max=0.0, dx=1.0, dz=1.0,
              upper=30.0, lower=30.0, s_hyd=0.4,
              p_well=3e6, p_ref=10e6, p_grad=1.0e4,
              t_ref=285.0, t_grad=0.01,
              perm_res=1.0e-14, perm_seal=1.0e-15,
              porosity=0.3, denc=5.0e6, denc_bound=1.0e20,
              dt_min=1.0, dt_max=24 * 3600.0, cfl=0.1, gravity_z=-10.0,
              time_s=3.0 * 365 * 24 * 3600.0)


def build_model(params=None):
    """按 prod_v2.create 建 Seepage 模型（**不**传 prods；井单元初压直接给 p_well）。

    与 ``prod_v2.create(t_grad=...)`` 逐项一致，差别只有：不含 ``prods``/solve 文本，
    井单元（is_prod）的初始压力取 ``p_well``（原版取静水压力、由 prods 压到 p_well）。
    """
    c = dict(PARAMS, **(params or {}))
    dx, dz, upper, lower = c['dx'], c['dz'], c['upper'], c['lower']
    s_hyd = c['s_hyd']
    mesh = create_xz(x_max=c['x_max'], z_min=c['z_min'], z_max=c['z_max'],
                     dx=dx, dz=dz, upper=upper, lower=lower)
    add_cell_face(mesh, pos=[0, 0, (c['z_min'] + c['z_max']) / 2], offset=[0, 10, 0],
                  vol=1000, area=5, length=1)
    z0, z1 = mesh.get_pos_range(2)
    layer_top = c['z_max'] - upper
    layer_bottom = c['z_min'] + lower

    def is_upper(x, y, z):
        return abs(z - z1) < 0.01

    def is_lower(x, y, z):
        return abs(z - z0) < 0.01

    def is_prod(x, y, z):
        return abs(y - 10) < 0.1

    def in_reservoir(x, y, z):
        return layer_bottom <= z <= layer_top

    def get_s(x, y, z):
        if is_prod(x, y, z) or not in_reservoir(x, y, z):
            return {'h2o': 1}
        return {'h2o': 1.0 - s_hyd, 'ch4_hydrate': s_hyd}

    def get_k(x, y, z):
        return c['perm_res'] if in_reservoir(x, y, z) else c['perm_seal']

    def get_p(x, y, z):
        if is_prod(x, y, z):
            return c['p_well']
        return c['p_ref'] - z * c['p_grad']

    def get_t(x, y, z):
        return c['t_ref'] - z * c['t_grad']

    def denc_fn(*pos):
        return c['denc_bound'] if is_upper(*pos) or is_lower(*pos) else c['denc']

    def get_fai(x, y, z):
        if is_upper(x, y, z):
            return 1.0e10
        return c['porosity']

    def heat_cond(x, y, z):
        return 1.0 if abs(y) < 2 else 0.0

    kw = hydrate.create_kwargs(
        gravity=[0, 0, c['gravity_z']], dt_min=c['dt_min'], dt_max=c['dt_max'],
        cfl=c['cfl'], mesh=mesh, porosity=get_fai, pore_modulus=100e6, denc=denc_fn,
        temperature=get_t, p=get_p, s=get_s, perm=get_k, heat_cond=heat_cond)
    return tfc.create(**kw)


def build_operator(model, params=None):
    """井单元 + 上边界大孔隙单元作非活动定态边界；逐单元 k 按原意覆盖。"""
    c = dict(PARAMS, **(params or {}))
    y = np.array(tfc.get_y(model), dtype=float)
    z = np.array(tfc.get_z(model), dtype=float)
    up = np.abs(z - z.max()) < 0.01
    prod = np.abs(y - 10) < 0.1
    in_res = (c['z_min'] + c['lower'] <= z) & (z <= c['z_max'] - c['upper'])
    well = int(np.nonzero(prod)[0][0])
    inactive = [well] + [int(i) for i in np.nonzero(up)[0]]
    cell_media = {i: dict(perm=float(c['perm_res'] if in_res[i] else c['perm_seal']))
                  for i in range(model.cell_number)}
    cell_media[well].update(thr_w=1.0e-6, thr_d=1.0e-6)
    return ToughHydrateOperator(inactive_cells=inactive, cell_media=cell_media,
                                thr_w=1.0, thr_d=1.0)


def _fields(model):
    """当前状态场：水合物/气相质量、p、T、饱和度（体积分数）。"""
    an = tfc.as_numpy(model)
    n = model.cell_number
    well = n - 1
    m_hyd = np.array(an.fluids((2, 0)).mass, dtype=float)
    m_gas = np.array(an.fluids(0).mass, dtype=float)
    p = np.array(tfc.get_p(model), dtype=float)
    T = np.array(tfc.get_t(model), dtype=float)
    v_gas = np.array(an.fluids(0).vol)
    v_liq = np.array(an.fluids(1).vol)
    v_hyd = m_hyd / np.array(an.fluids((2, 0)).den)
    v_ice = np.array(an.fluids((2, 1)).vol)
    vtot = np.maximum(v_gas + v_liq + v_hyd + v_ice, 1e-300)
    core = np.arange(n) != well
    return dict(n=n, well=well, core=core, m_hyd=m_hyd, m_gas=m_gas, p=p, T=T,
                sh=v_hyd / vtot, sg=v_gas / vtot)


def _writeback_check(model, op):
    """写回一致性：tfc.get_p/T 对 T+H 状态，总流体体积 = v0 + k*p。"""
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


def _summary(f0, f1):
    """终态统计（核心单元 = 除井单元外的 3100 个）。"""
    core = f1['core']
    return dict(
        m_hyd0=float(f0['m_hyd'].sum()), m_hyd1=float(f1['m_hyd'].sum()),
        ch4_released=float((f0['m_hyd'].sum() - f1['m_hyd'].sum()) * MG),
        m_gas1=float(f1['m_gas'][core].sum()),
        n_hydrate_cells=int((f1['sh'][core] > 1e-3).sum()),
        p_mean=float(f1['p'][core].mean()), p_min=float(f1['p'][core].min()),
        p_max=float(f1['p'][core].max()),
        T_mean=float(f1['T'][core].mean()), T_min=float(f1['T'][core].min()),
        T_max=float(f1['T'][core].max()),
        sh_mean=float(f1['sh'][core].mean()), sh_max=float(f1['sh'][core].max()),
        sg_mean=float(f1['sg'][core].mean()), sg_max=float(f1['sg'][core].max()),
        well_p=float(f1['p'][f1['well']]))


def run_th(params=None, logger=None) -> dict:
    """TH 版：建模型（t_grad=0.01）→ attach → advance 3 年，返回耗时/结果摘要。"""
    c = dict(PARAMS, **(params or {}))
    model = build_model(c)
    op = build_operator(model, c)
    work = tempfile.mkdtemp(prefix='th_prod_v2_')
    try:
        op.work_dir = work
        f0 = _fields(model)
        t0 = time.perf_counter()
        op._check_model(model)
        t_attach = time.perf_counter() - t0
        res = op.advance(model, c['time_s'])
        elapsed = time.perf_counter() - t0
        ctl = op.control()
        wb = _writeback_check(model, op)
        f1 = _fields(model)
        out = dict(kind='TH', accepted=bool(res.accepted), status=int(res.status),
                   finished=bool(res.finished), elapsed_s=elapsed, attach_s=t_attach,
                   steps=int(ctl['n_steps']), newton=int(ctl['n_newton_total']),
                   cuts=int(ctl['n_cuts']), t_final=float(tfc.get_time(model)),
                   writeback_dp=wb['dp'], writeback_dT=wb['dT'], writeback_dvol=wb['dvol'],
                   n_cells=model.cell_number, n_media=int(op.info['n_media']),
                   perm_fit_max_rel=float(op.info['perm_fit_max_rel']),
                   **_summary(f0, f1))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if logger is not None:
        logger('TH   : %.1f s (attach %.2f s)  %d steps  %d Newton  '
               'hydrate %.1f -> %.1f kg (CH4 released %.1f kg)  '
               'sh mean %.4f max %.4f  sg mean %.4f  '
               'p mean %.3f [%.3f, %.3f] MPa  T mean %.2f [%.2f, %.2f] K'
               % (out['elapsed_s'], out['attach_s'], out['steps'], out['newton'],
                  out['m_hyd0'], out['m_hyd1'], out['ch4_released'],
                  out['sh_mean'], out['sh_max'], out['sg_mean'],
                  out['p_mean'] / 1e6, out['p_min'] / 1e6, out['p_max'] / 1e6,
                  out['T_mean'], out['T_min'], out['T_max']))
    return out


def run_zmlx(params=None, logger=None) -> dict:
    """zmlx 原版：``prod_v2.create(t_grad=同一初态)`` + ``tfc.solve``（3 年）。"""
    from zmlx.demos.hydrate import prod_v2
    c = dict(PARAMS, **(params or {}))
    if c['time_s'] != PARAMS['time_s']:
        raise ValueError('run_zmlx 只支持 prod_v2 默认的 3 年时长')
    model = prod_v2.create(t_grad=c['t_grad'])
    f0 = _fields(model)
    t0 = time.perf_counter()
    tfc.solve(model, show_state=False)
    elapsed = time.perf_counter() - t0
    f1 = _fields(model)
    out = dict(kind='zmlx', elapsed_s=elapsed, steps=int(tfc.get_step(model)),
               t_final=float(tfc.get_time(model)),
               n_cells=model.cell_number, **_summary(f0, f1))
    if logger is not None:
        logger('zmlx : %.1f s  %d steps  '
               'hydrate %.1f -> %.1f kg (CH4 released %.1f kg)  '
               'sh mean %.4f max %.4f  sg mean %.4f  '
               'p mean %.3f [%.3f, %.3f] MPa  T mean %.2f [%.2f, %.2f] K'
               % (out['elapsed_s'], out['steps'],
                  out['m_hyd0'], out['m_hyd1'], out['ch4_released'],
                  out['sh_mean'], out['sh_max'], out['sg_mean'],
                  out['p_mean'] / 1e6, out['p_min'] / 1e6, out['p_max'] / 1e6,
                  out['T_mean'], out['T_min'], out['T_max']))
    return out


def compare(logger=print):
    """跑 zmlx 原版（同初态 t_grad=0.01）与 TH 版并打印对照；返回 dict(zmlx=, th=)。"""
    z = run_zmlx(logger=logger)
    t = run_th(logger=logger)
    if logger is not None:
        logger('  => prod_v2: TH/原版 耗时 %.1f / %.1f s（%.1f×）  '
               'CH4 释放 %.1f / %.1f kg  sh_mean %.4f / %.4f  sg_mean %.4f / %.4f  '
               'p_mean %.3f / %.3f MPa  T_mean %.2f / %.2f K'
               % (t['elapsed_s'], z['elapsed_s'], z['elapsed_s'] / t['elapsed_s'],
                  t['ch4_released'], z['ch4_released'], t['sh_mean'], z['sh_mean'],
                  t['sg_mean'], z['sg_mean'], t['p_mean'] / 1e6, z['p_mean'] / 1e6,
                  t['T_mean'], z['T_mean']))
    return dict(zmlx=z, th=t)


def main(with_zmlx=False, logger=print):
    """缺省只跑 TH 版；``with_zmlx=True`` 时同时跑 zmlx 原版并对照。"""
    if with_zmlx:
        return compare(logger=logger)
    return run_th(logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
