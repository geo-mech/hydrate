"""TOUGH+HYDRATE 定质量流量井算例（2Qp/3Qp/3Qpk/2D）复刻入口。

- 网格/连接由 ``z_2Qp``（径向 2Qp/3Qp/3Qpk）与 ``z_2D``（50×50 平面）从 ELEME/CONNE 解析；
- 井由 ``z_well.RateWell`` 外部算子施加（恒定总质量流量，相分配由上游流度决定，
  3Qp 6 kW / 3Qpk 12 kW 点加热由 add_injector 恒功率注入）；
- 3Qpk 用 ``z_kinetic`` 动力学算子并静态关闭内置水合物反应；
- 其余物理（T+H 物性、EPM#2 gr、饱和导热、毛管交换）与平衡算例一致。

与 T+H 的参考比较：``history.csv`` 里的 ``Hydrate_Status`` 曲线与终态剖面。
2Qp/3Qp/3Qpk 的原始参考是 T+H 自适应步长（最大步长到 86400 s）的粗时间解；
``refined_refs.json`` 收录了本机 TH.exe 重算的加密参考（2Qp dt≤500 s、3Qp/3Qpk dt≤200 s
等六例），``--refined`` 把终值/时序比较切换到它（剖面仍对原参考）；README 中列出两者的对照。

用法（在 projects/zml 下）::

    python zmlx/verifications/tough_hydrate/run_wells.py
    python zmlx/verifications/tough_hydrate/run_wells.py 2Qp 3Qp
    python zmlx/verifications/tough_hydrate/run_wells.py 2Qp --dt-max 50
    python zmlx/verifications/tough_hydrate/run_wells.py 2Qp --refined      # 对加密 T+H 参考

Created by DeepSeek, 2026-12-26
Modified by Codex, 2026-12-27: 核对每步流量与井口组分累计量，3Qp 上限改为 25 s。
"""
import argparse
import json
import math
import time

import numpy as np

from z_common import ROOT, refs
from z_compare import compare_profile, compare_well, history, refined_reference

import z_2D
import z_2Qp
import z_drive
import z_kinetic as zk
import z_well
from zmlx import tfc

MG = zk.MG

CASES = {
    '2Qp': dict(case='Test_2Qp', kind='radial', dt=100.0, init_dt=0.03,
                t_end=3.64e6, rate=1.0, heat=0.0, kinetic=False,
                config='radial well 1.0 kg/s + T+H fluids + EPM2 + therm + cap'),
    '3Qp': dict(case='Test_3Qp', kind='radial', dt=25.0, init_dt=0.03,
                t_end=2.592e5, rate=0.3, heat=6000.0, heat_mode='injector',
                kinetic=False,
                config='radial well 0.3 kg/s + 6 kW injector on well cell'),
    '3Qpk': dict(case='Test_3Qpk', kind='radial', dt=20.0, init_dt=0.03,
                 t_end=2.592e5, rate=0.3, heat=12000.0, heat_mode='injector',
                 kinetic=True,
                 config='radial well 0.3 kg/s + 12 kW, T+H kinetics'),
    # 2D 2500 格；T+H 原参考自身步长自适应到
    # 8.64e5 s 量级（输出时刻按 ×2 对数间隔），zmlx 取 dt<=1000 s 仍远细于参考。
    '2D': dict(case='Test_2D', kind='2d', dt=1000.0, init_dt=10.0,
               t_end=8.64e5, rate=0.1, heat=0.0, kinetic=False,
               config='50x50 2D, well 0.1 kg/s, T+H fluids + EPM2 + therm + cap'),
}
TIME_S = {'Test_2Qp': 3.64e6, 'Test_3Qp': 2.592e5, 'Test_3Qpk': 2.592e5,
          'Test_2D': 8.64e5}


def build_case(name, dt):
    """返回 (model, opts, geom, outside_idx, well, op)。"""
    cfg = CASES[name]
    if cfg['kind'] == 'radial':
        model, geom, idx, outside = z_2Qp.build(name, dt_max=dt)
        out_names = {n for n in geom['order']
                     if geom['cells'][n]['inactive']}
        cc = z_2Qp.CASES[name]
        cap_kw = dict(cc['cap'], kr_sirA=cc['sirA'], kr_sirG=cc['sirG'],
                      kr_n=cc['n'], kr_g_denom=1.0 - cc['sirA'])
        sir_a, sir_g, n_kr = cc['sirA'], cc['sirG'], cc['n']
    else:
        model, geom, idx = z_2D.build(dt_max=dt)
        outside = []
        out_names = set()
        cap_kw = dict(lam=0.45, sirA=0.11, inv_p0=8.0e-5, p_max=1.0e6,
                      kr_sirA=0.12, kr_sirG=0.02, kr_n=3.0, kr_g_denom=0.88)
        sir_a, sir_g, n_kr = 0.12, 0.02, 3.0

    # 井单元是产出节点：不让毛管交换改动它的质量/压力（保持井单元状态稳定）
    cap_kw = dict(cap_kw, skip_cells={0})
    if cfg.get('heat', 0.0) and cfg.get('heat_mode', 'none') == 'injector':
        heat = cfg['heat']
    else:
        heat = 0.0
    opts = z_drive.make_opts(cap_kw=cap_kw, therm_kw=dict(phi=0.30))
    well = z_well.RateWell(model, cell=0, rate=cfg['rate'],
                           kr_sirA=sir_a, kr_sirG=sir_g, kr_n=n_kr,
                           heat=heat)
    well.attach(opts)

    if cfg['kinetic']:
        zk.disable_builtin_reaction(model)
        n = model.cell_number
        mask = np.ones(n, bool)
        for i in outside:
            mask[i] = False
        op = zk.THKineticOperator(phi=0.30, perm=z_2Qp.PERM, cells=mask,
                                  kr_sirA=sir_a, kr_sirG=sir_g, kr_n=n_kr)
    else:
        op = None
    return model, opts, geom, outside, out_names, well, op


def profile(model, geom, out_names):
    tid = model.get_cell_key('temperature')
    rows = []
    # geom['order'] 与 build_mesh 的建单元顺序一致
    idx = {n: k for k, n in enumerate(geom['order'])}
    for name in geom['order']:
        if name in out_names:
            continue
        cell = model.get_cell(idx[name])
        gas, liq, solid = (cell.get_fluid(i) for i in range(3))
        hyd = solid.get_component(0)
        total = cell.fluid_vol
        rows.append(dict(name=name, T=cell.get_attr(tid) - 273.15, p=cell.pre,
                         sh=hyd.vol / total, si=0.0, sg=gas.vol / total,
                         sa=liq.vol / total, mh=hyd.mass, xinh=0.0))
    return rows


def run_case(name, dt_override=None, refined=False):
    """复算并分别比较分解释放、井口采出和目标流量。

    Modified by Codex, 2026-12-27: 检查步长，保留井口逐时刻原参考与能量诊断。
    """
    cfg = CASES[name]
    case = cfg['case']
    dt_cap = cfg['dt'] if dt_override is None else dt_override
    if not math.isfinite(dt_cap) or dt_cap <= 0:
        raise ValueError('井例步长上限必须为有限正数')
    times, target = history(case, TIME_S[case])
    reference_tag, refined_dt = 'original', None
    if refined:
        rr = refined_reference(case)
        if rr is not None:
            times, target = history(case, TIME_S[case], refined=True)
            reference_tag, refined_dt = 'refined', rr['dt_max_s']
    model, opts, geom, outside, out_names, well, op = build_case(name, dt_cap)
    idx_active = [k for k, n in enumerate(geom['order'])
                  if n not in out_names and geom['cells'][n]['name'] is not None]

    idx_inv = np.asarray(idx_active, dtype=np.int64)

    def inventory():
        return math.fsum(np.asarray(
            tfc.as_numpy(model).fluids(2, 0).mass)[idx_inv].tolist())

    start = time.perf_counter()
    initial = inventory()
    end_s = float(times[-1])
    sampled = []
    t = tfc.get_time(model)
    prev_t, prev_inv = t, initial
    cap = dt_cap
    dt_cur = cfg['init_dt']
    peak = 0.0
    nstep = 0
    production = [(0.0, 0.0, 0.0)]
    while t < end_s:
        dt = min(dt_cur, cap, end_s - t)
        if t + dt <= t:
            raise RuntimeError(f'时间不再前进 t={t}, dt={dt}')
        peak = max(peak, dt)
        tfc.iterate(model, dt=dt, strict=True, **opts)
        if op is not None:
            res = op(model, dt)
            if not res.accepted:
                raise RuntimeError(f'{case} 动力学算子未接受: t={tfc.get_time(model)}')
        t = tfc.get_time(model)
        production.append((t, well.produced_gas, well.produced_water))
        nstep += 1
        now = inventory()
        while len(sampled) < len(times) and times[len(sampled)] <= t + 1e-9:
            frac = (times[len(sampled)] - prev_t) / (t - prev_t)
            sampled.append(prev_inv + frac * (now - prev_inv))
        prev_t, prev_inv = t, now
        dt_cur = min(dt_cur * 1.5, cap)
        if nstep % 500 == 0:
            print(f'  {name} n={nstep} t={t:.4g} s dt={dt:.3g} '
                  f'elapsed={time.perf_counter() - start:.0f}s', flush=True)
    sampled = np.asarray(sampled)
    actual = profile(model, geom, out_names)
    reference = refs()['cases'][case]['profile']
    metrics, worst = compare_profile(actual, reference)
    well_metrics, well_history = compare_well(case, cfg['rate'], production)
    mass = (initial - sampled) * MG
    error = mass - target
    i = int(np.argmax(abs(error)))
    summary = dict(
        case=case, config=cfg['config'], time_s=tfc.get_time(model),
        steps=tfc.get_step(model), dt_max_s=dt_cap, peak_dt_s=peak,
        cells=len(actual), quantity='CH4 released (kg)',
        z_value=float(mass[-1]), th_value=float(target[-1]),
        rel_err_pct=float((mass[-1] / target[-1] - 1) * 100),
        initial_hydrate_kg=initial, final_hydrate_kg=float(sampled[-1]),
        th_final_hydrate_kg=refs()['cases'][case]['status_final']['remain'],
        samples=len(times), rmse_history_kg=float(np.sqrt(np.mean(error ** 2))),
        max_abs_history_kg=float(abs(error[i])), worst_time_s=float(times[i]),
        well_produced_gas_kg=float(well.produced_gas),
        well_produced_water_kg=float(well.produced_water),
        heater_input_J=well.heat * end_s,
        well_produced_sensible_J=well.produced_sensible_j,
        well_reference='original',
        **well_metrics,
        reference=reference_tag, refined_dt_max_s=refined_dt,
        **metrics)
    series = [dict(t_s=float(t), z_kg=float(a), th_kg=float(b))
              for t, a, b in zip(times, mass, target)]
    return dict(summary=summary, worst=worst, actual=actual, reference=reference,
                history=series, well_history=well_history)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='*')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--dt-max', type=float)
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
    filename = ('wells_summary.json' if set(names) == set(CASES)
                else 'wells_summary_' + '_'.join(names) + '.json')
    (folder / filename).write_text(
        json.dumps(summaries, indent=2, allow_nan=False), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
