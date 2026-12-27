"""TOUGH+HYDRATE 平衡验证，运行方式见 README.md。

Modified by Codex, 2026-12-26: 统一按活动单元库存、参考时序和终态剖面对照，
截断最后一步，输出逐格和逐时刻的双侧数值。
Modified by Codex, 2026-12-26: 淡水柱统一毛管驱动及水相携热，冰例加密初期步长。
"""
import argparse
import json
import math
import time

import numpy as np
from z_common import ROOT, refs
from z_compare import compare_profile, history

import z_1P
import z_1T
import z_1TbS
import z_3T_exact
import z_drive
import z_VB
from z_column import add_column_transport
from zmlx import tfc
from zmlx.reactions.ch4_hydrate import get_mg_vs_mh

COLUMN = 'EPM2 + capillary drive and exchange + therm + net water heat'
CASES = {
    '1T': (z_1T, 10, COLUMN + ' + TH fluids'),
    '1P': (z_1P, 15, COLUMN + ' + TH fluids'),
    '1P_ice': (z_1P, 120, COLUMN + ' + ice at 273.16 K'),
    '1TbS': (z_1TbS, 1200, 'TH fluids + EPM2 + brine cap + therm + salt shift'),
    '3T': (z_3T_exact, 5, 'CONNE + EPM2 + dist=0.001 m'),
    'VB': (z_VB, 15, COLUMN + ' + TH fluids + transient P/T'),
}
MG = get_mg_vs_mh(nh=6.0)


def build_case(name, dt):
    """返回模型、迭代选项和从活动单元名到模型索引的映射。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 四个淡水柱共用流动、毛管交换及显热更新。
    """
    module = CASES[name][0]
    kw = dict(dt_max=dt, gr_crit=0.05, gr_n=3.0)
    if name in ('1T', '1P', '1TbS', 'VB'):
        kw['th_fluid'] = True
    if name == '1P_ice':
        kw.update(p_b=0.5e6, th_ice=True)
    if name == '3T':
        model, (geom, idx, inner, outer) = module.build(dist=0.001, **kw)
        active = {n: idx[n] for n in geom['order']
                  if idx[n] not in (inner, outer) and not geom['cells'][n]['inactive']}
    else:
        model = module.build(**kw)
        stop = model.cell_number - int(name == '1TbS')
        active = {f'A00{i:2d}': i for i in range(1, stop)}
    if name == '3T':
        opts = {}
    elif name == '1TbS':
        opts = z_drive.make_opts(cap_kw={}, therm_kw={})
    else:
        opts = z_drive.make_opts(cap_kw=dict(kr_g_denom=0.88), therm_kw={})
        if name == 'VB':
            opts['cond_updaters'].insert(0, z_VB.boundary_updater(model))
        add_column_transport(model, opts)
    return model, opts, active


def profile(model, active, saline):
    """提取活动单元的基质温度、压力、各相饱和度和液相盐质量分数。

    Created by Codex, 2026-12-26
    """
    tid = model.get_cell_key('temperature')
    rows = []
    for name, index in active.items():
        cell = model.get_cell(index)
        gas, liq, solid = (cell.get_fluid(i) for i in range(3))
        hyd, ice = (solid.get_component(i) for i in range(2))
        total = cell.fluid_vol
        row = dict(name=name, T=cell.get_attr(tid) - 273.15, p=cell.pre,
                   sh=hyd.vol / total, si=ice.vol / total, sg=gas.vol / total,
                   sa=liq.vol / total, mh=hyd.mass)
        if saline:
            row['xinh'] = liq.get_component(1).mass / liq.mass
        rows.append(row)
    return rows


def advance(model, opts, active, times, dt_max, *, limit_startup=True, ice=False):
    """在参考时刻插值水合物库存，避免让输出频率改变求解步长。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 冻结期限制步长，覆盖前 1200 秒。
    """
    idx = np.asarray(list(active.values()), dtype=np.int64)

    def inventory():
        """排除边界热库及冰的质量（批量读固体组分质量，math.fsum 保持精确舍入）。

        Created by Codex, 2026-12-26
        Modified by DeepSeek, 2026-12-26: 向量化批量读，避免逐格 ctypes 调用。
        """
        return math.fsum(np.asarray(
            tfc.as_numpy(model).fluids(2, 0).mass)[idx].tolist())

    if not math.isfinite(dt_max) or dt_max <= 0:
        raise ValueError('dt_max 必须是正的有限秒数')
    initial = inventory()
    end_s = float(times[-1])
    sampled = []
    peak = 0.0
    t = tfc.get_time(model)
    while t < end_s:
        # 限制初期分裂误差。约束不依赖 T+H 的采样点或累计量。
        dt = min(tfc.get_dt(model), dt_max, end_s - t)
        if limit_startup:
            dt = min(dt, max(1.0, 0.001 * t))
            if ice and t < 1200:
                dt = min(dt, 0.125)
        if not math.isfinite(dt) or t + dt <= t:
            raise RuntimeError(f'时间不再前进，t={t}, dt={dt}')
        peak = max(peak, dt)
        crossing = t + dt >= times[len(sampled)]
        if crossing:
            before = inventory()
        tfc.iterate(model, dt=dt, strict=True, **opts)
        now = tfc.get_time(model)
        if now != t + dt:
            raise RuntimeError(f'实际步长不符，t={t}, dt={dt}, now={now}')
        if crossing:
            after = inventory()
            while len(sampled) < len(times) and times[len(sampled)] <= now:
                fraction = (times[len(sampled)] - t) / dt
                sampled.append(before + fraction * (after - before))
        t = now
    if len(sampled) != len(times) or not np.isfinite(sampled).all() or t != end_s:
        raise RuntimeError('时序采样不完整或含非有限值')
    return initial, np.asarray(sampled), peak


def run_case(name, dt_max=None, *, limit_startup=True):
    """对照一个算例，输出单位统一为 s、Pa、K 温差及 kg 甲烷。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 单列带冰算例初期步长限制。
    """
    case = 'Test_' + name
    module, default_dt, config = CASES[name]
    dt = default_dt if dt_max is None else dt_max
    saline = name == '1TbS'
    times, target = history(case, module.T_CMP if saline else module.T_END)
    model, opts, active = build_case(name, dt)
    ice = name == '1P_ice'
    initial, sampled, peak = advance(model, opts, active, times, dt,
                                     limit_startup=limit_startup, ice=ice)
    actual = profile(model, active, saline)
    reference = refs()['cases'][case]['profile']
    metrics, worst = compare_profile(actual, reference)
    # 时序采用 TOUGH 符号（生成水合物为负），汇总把消耗量记为正。
    mass = (initial - sampled) * MG
    sign = -1 if saline else 1
    error = mass - target
    i = int(np.argmax(abs(error)))
    summary = dict(
        case=case, config=config, time_s=tfc.get_time(model), steps=tfc.get_step(model),
        dt_max_s=dt, peak_dt_s=peak, cells=len(active),
        startup_limit=(('0.125 s until 1200 s, then ' if ice else '') +
                       'max(1 s, 0.001 * t)') if limit_startup else None,
        quantity='CH4 consumed (kg)' if saline else 'CH4 released (kg)',
        z_value=float(sign * mass[-1]), th_value=float(sign * target[-1]),
        rel_err_pct=float((mass[-1] / target[-1] - 1) * 100),
        initial_hydrate_kg=initial, final_hydrate_kg=float(sampled[-1]),
        th_final_hydrate_kg=refs()['cases'][case]['status_final']['remain'],
        samples=len(times), rmse_history_kg=float(np.sqrt(np.mean(error ** 2))),
        max_abs_history_kg=float(abs(error[i])), worst_time_s=float(times[i]),
        **metrics)
    series = [dict(t_s=float(t), z_kg=float(a), th_kg=float(b))
              for t, a, b in zip(times, mass, target)]
    return dict(summary=summary, worst=worst, actual=actual, reference=reference,
                history=series)


def main(argv=None):
    """运行全套或指定子集，步长试验分目录保存。

    Modified by Codex, 2026-12-26: 加入步长覆盖和逐算例明细，拒绝非有限输出。
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='*')
    parser.add_argument('--list', action='store_true')
    parser.add_argument('--dt-max', type=float, help='覆盖步长上限（秒）')
    parser.add_argument('--no-startup-limit', action='store_true', help='取消额外的初期步长约束')
    args = parser.parse_args(argv)
    if args.list:
        print('\n'.join(CASES))
        return 0
    names = args.cases or list(CASES)
    if any(n not in CASES for n in names):
        parser.error(f'可选算例 {list(CASES)}')
    folder = ROOT / 'results'
    if args.no_startup_limit:
        folder /= 'constant_caps'
    if args.dt_max is not None:
        if not math.isfinite(args.dt_max) or args.dt_max <= 0:
            parser.error('--dt-max 必须是正的有限秒数')
        folder /= f'dt_{args.dt_max:g}'
    folder.mkdir(parents=True, exist_ok=True)
    summaries = []
    for name in names:
        start = time.perf_counter()
        result = run_case(name, args.dt_max, limit_startup=not args.no_startup_limit)
        summary = result['summary']
        summary['sec'] = round(time.perf_counter() - start, 1)
        summaries.append(summary)
        (folder / f'Test_{name}.json').write_text(
            json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
        print(json.dumps(summary, allow_nan=False), flush=True)
    filename = ('summary.json' if set(names) == set(CASES)
                else 'summary_' + '_'.join(names) + '.json')
    (folder / filename).write_text(
        json.dumps(summaries, indent=2, allow_nan=False), encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
