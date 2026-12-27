"""TOUGH+HYDRATE 动力学算例（1Tk/1Pk/1TbSk/1TbSk2/VBk）复刻入口。

每个算例 = 已有的 1D 平衡基座（z_1T / z_1P / z_1TbS / z_VB）+ 静态关闭内置水合物
反应（``z_kinetic.disable_builtin_reaction``，``irate=0`` 只设一次）+ 每步在
``tfc.iterate`` 之后调用 ``z_kinetic.THKineticOperator``（逐格隐式二分求解，按 T+H
``Kinetic_Dissociation_Rate`` 的公式：PR 逸度、Peq+盐温降、Koarea、S_H^(2/3)、y_CH4、
解离热）。参考时序与终态剖面来自 refs.json / history.csv。

用法（在 projects/zml 下）::

    python zmlx/verifications/tough_hydrate/run_kinetic.py            # 全部 5 个
    python zmlx/verifications/tough_hydrate/run_kinetic.py 1Tk 1Pk
    python zmlx/verifications/tough_hydrate/run_kinetic.py 1Tk --dt-max 5
    python zmlx/verifications/tough_hydrate/run_kinetic.py 1Tk --refined   # 对加密 T+H 参考

Created by DeepSeek, 2026-12-26
Modified by Codex, 2026-12-27: 含盐算例用 SAVE 的精确终止秒数。
"""
import argparse
import json
import math
import time

import numpy as np

from z_common import ROOT, refs
from z_compare import compare_profile, history, refined_reference

import z_1P
import z_1T
import z_1TbS
import z_VB
import z_drive
import z_kinetic as zk
from z_column import add_column_transport
from zmlx import tfc

MG = zk.MG

# 配置：dt=初期步长上限；t_switch 之后步长上限改为 dt_late；
# relief=反应子步内的线性化流动泄压（1Tk 早期需要；低渗 1Pk 用 False 更稳且更准）。
CASES = {
    '1Tk': dict(case='Test_1Tk', kind='column', perm=2.96e-13, dt=10.0,
                relief=True, config='T+H kinetic 1D thermal (dt<=10 s)'),
    '1Pk': dict(case='Test_1Pk', kind='column', perm=2.96e-14, dt=20.0,
                relief=False, config='T+H kinetic 1D depressurization (dt<=20 s)'),
    '1TbSk': dict(case='Test_1TbSk', kind='salt', perm=2.96e-13, dt=60.0,
                  dt_late=600.0, t_switch=3.5e5, t_ini=8.5, relief=True,
                  config='T+H kinetic 1D cooling/saline (dt 60 s, then 600 s)'),
    '1TbSk2': dict(case='Test_1TbSk2', kind='salt', perm=2.96e-13, dt=30.0,
                   dt_late=600.0, t_switch=3.5e5, t_ini=4.5, relief=True,
                   config='T+H kinetic 1D cooling/saline 4.5 C (dt 30 s, then 600 s)'),
    'VBk': dict(case='Test_VBk', kind='vb', perm=2.96e-14, dt=15.0,
                relief=False, config='T+H kinetic 1D fixed P/T boundary (dt<=15 s)'),
}
TIME_S = {
    'Test_1Tk': 2.2e5, 'Test_1Pk': 8.64e5, 'Test_1TbSk': 19006535.0,
    'Test_1TbSk2': 17418047.0, 'Test_VBk': 9.84e5,
}


def build_case(name, dt):
    """返回 (model, opts, active, mask, op)。"""
    cfg = CASES[name]
    kind = cfg['kind']
    perm = cfg['perm']
    if kind == 'column':
        if name == '1Tk':
            model = z_1T.build(dt_max=dt, gr_crit=0.05, gr_n=3.0, th_fluid=True)
        else:
            model = z_1P.build(perm=perm, dt_max=dt, gr_crit=0.05, gr_n=3.0,
                               th_fluid=True)
        opts = z_drive.make_opts(cap_kw=dict(kr_g_denom=0.88), therm_kw={})
        add_column_transport(model, opts)
    elif kind == 'salt':
        model = z_1TbS.build(dt_max=dt, gr_crit=0.05, gr_n=3.0, th_fluid=True,
                             t_ini=273.15 + cfg['t_ini'])
        opts = z_drive.make_opts(cap_kw={}, therm_kw={})
    elif kind == 'vb':
        # VBk 的边界格(0) 是常数 Dirichlet：P=2.7 MPa、T=1.0 C（见 z_VB._TAB_K 注释）。
        model = z_VB.build(perm=perm, dt_max=dt, th_fluid=True,
                           gr_crit=0.05, gr_n=3.0,
                           p_b0=2.70e6, t_b0=273.15 + 1.0)
        opts = z_drive.make_opts(cap_kw=dict(kr_g_denom=0.88), therm_kw={})
        opts['cond_updaters'].insert(0, z_VB.boundary_updater(model, tab=z_VB._TAB_K))
        add_column_transport(model, opts)
    else:
        raise ValueError(kind)

    n = model.cell_number
    stop = n - 1 if kind == 'salt' else n
    active = {f'A00{i:2d}': i for i in range(1, stop)}
    mask = np.zeros(n, bool)
    for i in active.values():
        mask[i] = True
    zk.disable_builtin_reaction(model)
    op = zk.THKineticOperator(phi=0.30, perm=perm, cells=mask,
                              flow_relief=cfg.get('relief', False))
    return model, opts, active, mask, op


def profile(model, active):
    tid = model.get_cell_key('temperature')
    rows = []
    for name, index in active.items():
        cell = model.get_cell(index)
        gas, liq, solid = (cell.get_fluid(i) for i in range(3))
        hyd = solid.get_component(0)
        total = cell.fluid_vol
        row = dict(name=name, T=cell.get_attr(tid) - 273.15, p=cell.pre,
                   sh=hyd.vol / total, si=0.0, sg=gas.vol / total,
                   sa=liq.vol / total, mh=hyd.mass)
        row['xinh'] = (liq.get_component(1).mass / liq.mass
                       if liq.component_number >= 2 else 0.0)
        rows.append(row)
    return rows


def _dt_cap(cfg, t):
    cap = cfg['dt']
    if 'dt_late' in cfg and t >= cfg.get('t_switch', 0.0):
        cap = cfg['dt_late']
    return cap


def advance(model, opts, active, mask, op, case, cfg, dt_override=None, times=None):
    """推进到参考终点，按参考采样时刻线性插值水合物库存。

    Returns:
        (initial_mass, sampled_mass, peak_dt)
    """
    if times is None:
        times, _ = history(case, TIME_S[case])

    idx = np.asarray(list(active.values()), dtype=np.int64)

    def inventory():
        # 批量读取固体组分质量（math.fsum 保持精确舍入）
        return math.fsum(np.asarray(
            tfc.as_numpy(model).fluids(2, 0).mass)[idx].tolist())

    initial = inventory()
    end_s = float(times[-1])
    sampled = []
    peak = 0.0
    t = tfc.get_time(model)
    prev_t = t
    prev_inv = initial
    dt_cur = 1.0
    while t < end_s:
        cap = _dt_cap(cfg, t)
        if dt_override is not None:
            cap = dt_override
        dt = min(end_s - t, cap, dt_cur)
        if not math.isfinite(dt) or dt <= 0 or t + dt <= t:
            raise RuntimeError(f'时间不再前进: t={t}, dt={dt}')
        peak = max(peak, dt)
        tfc.iterate(model, dt=dt, strict=True, **opts)
        res = op(model, dt)
        if not res.accepted:
            raise RuntimeError(f'{case} 动力学算子未接受: t={tfc.get_time(model)},'
                               f' res={res.max_residual}')
        t = tfc.get_time(model)
        now = inventory()
        while len(sampled) < len(times) and times[len(sampled)] <= t + 1e-9:
            frac = (times[len(sampled)] - prev_t) / (t - prev_t)
            sampled.append(prev_inv + frac * (now - prev_inv))
        prev_t, prev_inv = t, now
        dt_cur = min(dt_cur * 1.5, cap)
    if len(sampled) != len(times) or not np.isfinite(sampled).all():
        raise RuntimeError('时序采样不完整或含非有限值')
    return initial, np.asarray(sampled), peak


def run_case(name, dt_override=None, refined=False):
    cfg = CASES[name]
    case = cfg['case']
    dt = cfg['dt'] if dt_override is None else dt_override
    times, target = history(case, TIME_S[case])
    reference_tag, refined_dt = 'original', None
    if refined:
        rr = refined_reference(case)
        if rr is not None:
            times, target = history(case, TIME_S[case], refined=True)
            reference_tag, refined_dt = 'refined', rr['dt_max_s']
    model, opts, active, mask, op = build_case(name, dt)
    start = time.perf_counter()
    initial, sampled, peak = advance(model, opts, active, mask, op, case, cfg,
                                     dt_override=dt_override, times=times)
    actual = profile(model, active)
    reference = refs()['cases'][case]['profile']
    metrics, worst = compare_profile(actual, reference)
    mass = (initial - sampled) * MG          # TOUGH 符号：生成水合物为负
    error = mass - target
    i = int(np.argmax(abs(error)))
    summary = dict(
        case=case, config=cfg['config'], time_s=tfc.get_time(model),
        steps=tfc.get_step(model), dt_max_s=dt, peak_dt_s=peak,
        cells=len(active),
        quantity='CH4 consumed (kg)' if mass[-1] < 0 else 'CH4 released (kg)',
        z_value=float(mass[-1]), th_value=float(target[-1]),
        rel_err_pct=float((mass[-1] / target[-1] - 1) * 100),
        initial_hydrate_kg=initial, final_hydrate_kg=float(sampled[-1]),
        th_final_hydrate_kg=refs()['cases'][case]['status_final']['remain'],
        samples=len(times), rmse_history_kg=float(np.sqrt(np.mean(error ** 2))),
        max_abs_history_kg=float(abs(error[i])), worst_time_s=float(times[i]),
        reference=reference_tag, refined_dt_max_s=refined_dt,
        **metrics)
    series = [dict(t_s=float(t), z_kg=float(a), th_kg=float(b))
              for t, a, b in zip(times, mass, target)]
    return dict(summary=summary, worst=worst, actual=actual, reference=reference,
                history=series)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='*')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--dt-max', type=float, help='覆盖步长上限（秒）')
    parser.add_argument('--refined', action='store_true',
                        help='终值/时序改用 refined_refs.json 的加密 T+H 参考（剖面仍用原参考）')
    args = parser.parse_args(argv)
    if args.list:
        print('\n'.join(CASES))
        return 0
    names = args.cases or list(CASES)
    if any(n not in CASES for n in names):
        parser.error(f'可选算例 {list(CASES)}')
    folder = ROOT / 'results'
    if args.refined:
        folder /= 'refined'
    if args.dt_max is not None:
        folder /= f'dt_{args.dt_max:g}'
    folder.mkdir(parents=True, exist_ok=True)
    summaries = []
    for name in names:
        start = time.perf_counter()
        result = run_case(name, args.dt_max, refined=args.refined)
        summary = result['summary']
        summary['sec'] = round(time.perf_counter() - start, 1)
        summaries.append(summary)
        (folder / f'Test_{name}.json').write_text(
            json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
        print(json.dumps(summary, allow_nan=False), flush=True)
    filename = ('kinetic_summary.json' if set(names) == set(CASES)
                else 'kinetic_summary_' + '_'.join(names) + '.json')
    (folder / filename).write_text(
        json.dumps(summaries, indent=2, allow_nan=False), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
