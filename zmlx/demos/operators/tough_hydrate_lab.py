# ** desc = '实验室尺度CH4水合物降压分解（lab_diss case_1/2/3）：ToughHydrateOperator（th.dll 全耦合）版本，并可与 zmlx 原版对照结果与耗时'
"""ToughHydrateOperator 实验室尺度算例（zmlx 原版 lab_diss case_1/2/3 的 th.dll 版本）。

三个算例取自 ``zmlx/demos/hydrate/lab_diss/case_{1,2,3}.py``（圆柱岩心 0.5 m × r 0.1 m，
初始水合物饱和度 0.4，一端恒定背压降压分解 3 天）：

======== =========== ========== ========== =====================================
算例     初始 T [K]   初始 p     背压 p     初始饱和度
======== =========== ========== ========== =====================================
case_1   285.15      10 MPa     3 MPa      h2o 0.6 + ch4_hydrate 0.4
case_2   276.15      4 MPa      0.3 MPa    h2o 0.6 + ch4_hydrate 0.4
case_3   276.15      4 MPa      0.3 MPa    ch4 0.6 + ch4_hydrate 0.4（无自由水，见下）
======== =========== ========== ========== =====================================

与 zmlx 原版**相同**的部分
----------------------------
- 网格：``create_cylinder`` + ``swap_yz``（49 轴向 × 9 径向 = 441 单元），并按原版
  ``add_cell_face`` 在 x=0 端面中心加一个虚拟井单元（vol=1000 m³、area=5 m²、length=1 m，
  连到端面最内环单元），共 442 单元；
- 物性：φ=0.3、k=1e-14 m²、孔隙模量 100 MPa、denc=5e6 J/(m³·K)（最外环 1e20 近似定温）、
  ``heat_cond``=1.0（井单元 0）；
- 初态与模拟时长（3 天 = 259200 s）。

与 zmlx 原版**不同**的部分（TH 算子的边界，差异见下）
------------------------------------------------------
1. **背压边界**：zmlx 原版用 ``prods`` 把虚拟井单元定为 BHP（3 MPa / 0.3 MPa）；
   TH 算子的 ``wells=`` 只写 T+H ``GENER`` 的 ``COM1``(H2O) 定质量流率 / ``HEAT``，
   尚无定压井（DELV），所以把同一个井单元改写成**非活动定态边界单元**
   （``inactive_cells=[well]``）：INCON 取 P=p_prod、T=初温、纯水。井单元与岩心之间
   的导热用 ``cell_media`` 截断（thr_w/thr_d=1e-6，对齐原版井侧 heat_cond=0）；
   岩心导热系数取 ``thr_w=thr_d=1.0`` 对齐原版 ``heat_cond``=1.0。
   （原版井单元的初始压力是 p_init，由 ``prods`` 压到 p_prod；这里直接给 p_prod。）
2. **相变模型**：T+H 平衡 EOS（同一 Newton 系统内相平衡闭合）；原版是 zmlx 自己的
   CH4 水合物反应曲线（默认速率曲线、近平衡快速反应）。
3. **case_3 种子水**：初态无自由水（ch4 0.6 + ch4_hydrate 0.4）。T+H v1.5 没有
   「气 + 水合物」两相态（``AGH`` 的 Sw=0 落在相边界上，Newton 不收敛、步长缩到 1e-9 s）：
   直接映射成 AGH(Sw=0) 时 1337 步只推进到 t=2e-4 s。TH 版因此给 1e-4 的种子水
   （ch4 0.5999 + h2o 1e-4 + ch4_hydrate 0.4），其余与 case_2 相同。

用法::

    python zmlx/demos/operators/tough_hydrate_lab.py --no-gui     # 只跑 TH 版（约 30 s）
    python -c "from zmlx.demos.operators.tough_hydrate_lab import compare; compare()"
                                                                  # 同时跑 zmlx 原版对照

依赖：用户自行编译的 ``zmlx/operators/th.dll``。TOUGH+HYDRATE 是商业软件，本仓库/
发布包不随包分发该 DLL；请联系作者并按作者指定方式用授权源码自行编译，见
``zmlx/operators/th_dll/build_dll.sh``。

编程调用::

    from zmlx.demos.operators.tough_hydrate_lab import run_th, run_zmlx, compare
    r = run_th('case_1')          # dict：耗时、步数、CH4 释放量、终态均值、轴向剖面
    rows = compare(['case_1'])    # [dict(case=, zmlx=..., th=...), ...]

结果对照（2026-12-27 实测；WinPython 3.15，OMP_NUM_THREADS=1；TH = ``run_th``，原版 =
``lab_diss/case_*.create()`` + ``tfc.solve()``）：**两者都 3 天内水合物全部分解**，
CH4 释放量都是 0.2240 kg（统一按水合数 6 的 CH4 质量分数换算；zmlx 内部取 16/124 则为
0.2237 kg）

- case_1：原版 91222 步 / 334.7 s；TH 144 步 / 839 Newton / 4.70 s。终态 p 3.000 vs
  3.009 MPa，T 285.00 K，岩心平均含气饱和度 sg 0.342 vs 0.230。
- case_2：原版 205884 步 / 738.3 s；TH 276 步 / 1550 Newton / 13.36 s。终态 p 0.300 vs
  0.308 MPa，T 276.15 K，sg 0.322 vs 0.272。
- case_3：原版 323664 步 / 1173.6 s；TH 220 步 / 1412 Newton / 8.49 s。终态 p 0.300 vs
  0.307 MPa，T 276.15 K，sg 0.638 vs 0.548。

要点：
- 耗时差（合计 2247 s vs 27 s，约 85 倍）来自**步长**而不是单步成本：单步原版约 3.6 ms、
  TH 约 33~48 ms（全耦合 Newton，5.6~6.4 次迭代/步）。原版平均步长只有 0.8~2.8 s
  （cfl=0.1 等步长控制；把 case_1 的 dt_max 从 10 s 放宽到 600 s 仍需 288.9 s / 66572 步，
  结果不变），T+H 自适应步长平均 0.9~1.8e3 s。
- 岩心内终态含气饱和度的差别来自**出口边界的写法**：原版 ``prods`` 的 300 m³ 大井单元把
  产出的 CH4 积存在模型内（终态 m_gas 总量 = 释放量）；TH 版的非活动定态边界把产出气排出
  模型（case_1 结束时岩心只剩 0.0223 kg 游离气，其余约 0.20 kg 经边界排出）。
- 终态压力：原版严格等于背压（3.000 / 0.300 MPa），TH 版高 0.3%~2.7%（气体-水毛细压差）。

Created by DeepSeek, 2026-12-27
Modified by DeepSeek, 2026-12-30: 补充 th.dll 不随包分发、须用授权 T+H 源码自行编译的说明。
"""
from __future__ import annotations

import shutil
import tempfile
import time

import numpy as np

from zmlx import add_cell_face, create_cylinder, gui, swap_yz, tfc
from zmlx.operators.tough_hydrate import ToughHydrateOperator
from zmlx.scen import hydrate

# 水合物中 CH4 的质量分数（统一口径：MW_CH4=16.043, MW_H2O=18.015268, 水合数 6）
MG = 16.043 / (16.043 + 6.0 * 18.015268)

# case_3 的种子水（见模块 docstring 第 3 条）
SEED_WATER = 1.0e-4

COMMON = dict(length=0.5, radius=0.1, jx=50, jr=10, porosity=0.3,
              perm=1.0e-14, time_s=3.0 * 24 * 3600)

CASES = {
    'case_1': dict(T=285.0, p_init=10.0e6, p_prod=3.0e6,
                   s0={'h2o': 0.6, 'ch4_hydrate': 0.4}),
    'case_2': dict(T=273.15 + 3.0, p_init=4.0e6, p_prod=0.3e6,
                   s0={'h2o': 0.6, 'ch4_hydrate': 0.4}),
    'case_3': dict(T=273.15 + 3.0, p_init=4.0e6, p_prod=0.3e6,
                   s0={'ch4': 0.6 - SEED_WATER, 'h2o': SEED_WATER, 'ch4_hydrate': 0.4}),
}


def build_model(case: str):
    """按 lab_diss 原版的网格/物性/初态建 Seepage 模型（**不**加 ``prods``）。

    与原版的唯一差别：虚拟井单元的初始压力直接给 ``p_prod``（原版给 p_init、由
    ``prods`` 压到 p_prod），供算子写成非活动定态边界的 INCON。
    """
    cfg = CASES[case]
    c = COMMON
    mesh = create_cylinder(x=np.linspace(0, c['length'], c['jx']),
                           r=np.linspace(0, c['radius'], c['jr']))
    swap_yz(mesh)
    add_cell_face(mesh, pos=[0, 0, 0], offset=[0, 10, 0], vol=1000, area=5, length=1)
    _, z_max = mesh.get_pos_range(2)

    def is_upper(x, y, z):
        return abs(z - z_max) < 0.0001

    def is_prod(x, y, z):
        return abs(y - 10) < 0.1

    def get_s(x, y, z):
        if is_prod(x, y, z):
            return {'h2o': 1.0}
        return dict(cfg['s0'])

    def denc(*pos):
        return 1.0e20 if is_upper(*pos) else 5.0e6

    def heat_cond(x, y, z):
        return 1.0 if abs(y) < 2 else 0.0

    def get_p(x, y, z):
        return cfg['p_prod'] if is_prod(x, y, z) else cfg['p_init']

    kw = hydrate.create_kwargs(
        gravity=[0, 0, 0], dt_min=1.0e-4, dt_max=10.0, cfl=0.1, mesh=mesh,
        porosity=c['porosity'], pore_modulus=100.0e6, denc=denc,
        temperature=cfg['T'], p=get_p, s=get_s, perm=c['perm'], dist=0.001,
        heat_cond=heat_cond)
    return tfc.create(**kw)


def build_operator(model):
    """井单元（最后一个单元）作非活动定态边界；岩心导热对齐原版 heat_cond=1.0。"""
    well = model.cell_number - 1
    return ToughHydrateOperator(
        inactive_cells=[well],
        cell_media={well: dict(thr_w=1.0e-6, thr_d=1.0e-6)},
        thr_w=1.0, thr_d=1.0)


def _fields(model):
    """当前状态场：水合物/气相质量、p、T、x、饱和度（体积分数）。"""
    an = tfc.as_numpy(model)
    n = model.cell_number
    well = n - 1
    m_hyd = np.array(an.fluids((2, 0)).mass, dtype=float)
    m_gas = np.array(an.fluids(0).mass, dtype=float)
    p = np.array(tfc.get_p(model), dtype=float)
    T = np.array(tfc.get_t(model), dtype=float)
    x = np.array(tfc.get_x(model), dtype=float)
    v_gas = np.array(an.fluids(0).vol)
    v_liq = np.array(an.fluids(1).vol)
    v_hyd = m_hyd / np.array(an.fluids((2, 0)).den)
    v_ice = np.array(an.fluids((2, 1)).vol)
    vtot = np.maximum(v_gas + v_liq + v_hyd + v_ice, 1e-300)
    act = np.ones(n, dtype=bool)
    act[well] = False
    return dict(n=n, well=well, act=act, m_hyd=m_hyd, m_gas=m_gas, p=p, T=T, x=x,
                sh=v_hyd / vtot, sg=v_gas / vtot, sa=v_liq / vtot)


def _axial_profile(f):
    """沿轴向（x）对径向环求平均的终态剖面（不含井单元）。"""
    act = f['act']
    x = f['x'][act]
    xs = np.unique(np.round(x, 6))
    rows = []
    for xv in xs:
        m = np.abs(x - xv) < 1e-6
        rows.append(dict(
            x=float(xv), p=float(f['p'][act][m].mean()), T=float(f['T'][act][m].mean()),
            sh=float(f['sh'][act][m].mean()), sg=float(f['sg'][act][m].mean()),
            sa=float(f['sa'][act][m].mean())))
    return rows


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


def _summary(f0, f1, mg):
    act = f1['act']
    return dict(
        m_hyd0=float(f0['m_hyd'].sum()), m_hyd1=float(f1['m_hyd'].sum()),
        ch4_released=float((f0['m_hyd'].sum() - f1['m_hyd'].sum()) * mg),
        m_gas1=float(f1['m_gas'][act].sum()),
        p_mean=float(f1['p'][act].mean()), p_min=float(f1['p'][act].min()),
        p_max=float(f1['p'][act].max()),
        T_mean=float(f1['T'][act].mean()), T_min=float(f1['T'][act].min()),
        T_max=float(f1['T'][act].max()),
        sh_mean=float(f1['sh'][act].mean()), sh_max=float(f1['sh'][act].max()),
        sg_mean=float(f1['sg'][act].mean()),
        profile=_axial_profile(f1),
    )


def run_th(case: str, logger=None) -> dict:
    """TH 算子版：建模型 → attach → advance 到 3 天，返回耗时/结果摘要。"""
    cfg = CASES[case]
    model = build_model(case)
    op = build_operator(model)
    work = tempfile.mkdtemp(prefix=f'th_lab_{case}_')
    try:
        op.work_dir = work
        f0 = _fields(model)
        t0 = time.perf_counter()
        op._check_model(model)
        t_attach = time.perf_counter() - t0
        res = op.advance(model, COMMON['time_s'])
        elapsed = time.perf_counter() - t0
        ctl = op.control()
        wb = _writeback_check(model, op)
        f1 = _fields(model)
        out = dict(case=case, kind='TH', accepted=bool(res.accepted), status=int(res.status),
                   finished=bool(res.finished), elapsed_s=elapsed, attach_s=t_attach,
                   steps=int(ctl['n_steps']), newton=int(ctl['n_newton_total']),
                   cuts=int(ctl['n_cuts']),
                   t_final=float(tfc.get_time(model)),
                   writeback_dp=wb['dp'], writeback_dT=wb['dT'],
                   writeback_dvol=wb['dvol'],
                   **_summary(f0, f1, MG))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if logger is not None:
        logger('%s TH   : %.2f s (attach %.2f s)  %d steps  %d Newton  '
               'CH4 released %.4f kg (hydrate %.4f -> %.3g kg)  '
               'sh mean %.4f  sg mean %.4f  T mean %.2f K  p mean %.4f MPa'
               % (case, out['elapsed_s'], out['attach_s'], out['steps'], out['newton'],
                  out['ch4_released'], out['m_hyd0'], out['m_hyd1'],
                  out['sh_mean'], out['sg_mean'], out['T_mean'], out['p_mean'] / 1e6))
    return out


def run_zmlx(case: str, logger=None) -> dict:
    """zmlx 原版：调 ``lab_diss/case_*.create()`` 建模型，``tfc.solve`` 推到 3 天。"""
    from zmlx.demos.hydrate.lab_diss import case_1, case_2, case_3
    mod = {'case_1': case_1, 'case_2': case_2, 'case_3': case_3}[case]
    model = mod.create()
    f0 = _fields(model)
    t0 = time.perf_counter()
    tfc.solve(model, show_state=False)
    elapsed = time.perf_counter() - t0
    f1 = _fields(model)
    out = dict(case=case, kind='zmlx', elapsed_s=elapsed,
               steps=int(tfc.get_step(model)), newton=None, cuts=None,
               t_final=float(tfc.get_time(model)),
               **_summary(f0, f1, MG))
    if logger is not None:
        logger('%s zmlx : %.2f s  %d steps  '
               'CH4 released %.4f kg (hydrate %.4f -> %.3g kg)  '
               'sh mean %.4f  sg mean %.4f  T mean %.2f K  p mean %.4f MPa'
               % (case, out['elapsed_s'], out['steps'],
                  out['ch4_released'], out['m_hyd0'], out['m_hyd1'],
                  out['sh_mean'], out['sg_mean'], out['T_mean'], out['p_mean'] / 1e6))
    return out


def compare(cases=None, logger=print):
    """逐例跑 zmlx 原版与 TH 版并打印对照（结果 + 耗时）；返回对照行列表。"""
    names = list(CASES) if cases is None else list(cases)
    rows = []
    for name in names:
        z = run_zmlx(name, logger=logger)
        t = run_th(name, logger=logger)
        rows.append(dict(case=name, zmlx=z, th=t))
        if logger is not None:
            logger('  => %s CH4 released: zmlx %.4f / TH %.4f kg (%+.2f%%) | '
                   'sh mean %.4f / %.4f | T mean %.2f / %.2f K | '
                   'p mean %.4f / %.4f MPa | time %.1f / %.1f s'
                   % (name, z['ch4_released'], t['ch4_released'],
                      (t['ch4_released'] / z['ch4_released'] - 1.0) * 100.0
                      if z['ch4_released'] else float('nan'),
                      z['sh_mean'], t['sh_mean'], z['T_mean'], t['T_mean'],
                      z['p_mean'] / 1e6, t['p_mean'] / 1e6, z['elapsed_s'], t['elapsed_s']))
    return rows


def main(cases=None, with_zmlx=False, logger=print):
    """缺省只跑三个 TH 版算例；``with_zmlx=True`` 时同时跑 zmlx 原版并对照。"""
    names = list(CASES) if cases is None else list(cases)
    if with_zmlx:
        return compare(names, logger=logger)
    return [run_th(n, logger=logger) for n in names]


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
