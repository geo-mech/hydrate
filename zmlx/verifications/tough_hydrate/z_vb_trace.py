"""Test_VB 逐时刻单元表对照（诊断工具；不参与 run_all，也不改默认结果）。

终态剖面残差（第 2 格 SH +0.033、p +8.7 kPa）要判断来自哪一阶段，需要看时间演化。
T+H 随包输出 ``Test_VB.out`` 在 26 个打印时刻给出全部单元表（Pressure/Temperature/
S_Hydrate/... 与 C-CH4inAqu/PC_w/Krel 等）；抽取结果存在 ``vb_ref_trace.json``
（P/PC_w 单位 Pa，T 单位 ℃，浓度与密度单位 kg/m³）。

本文件在同样的 26 个参考时刻采样 zmlx 状态（步进规则与 ``run_all.advance`` 相同：
模型建议步长、算例上限与 ``max(1 s, 0.001 × t)`` 的最小值，不在步间插值），
打印逐时刻对照和终态剖面 RMSE。诊断结论见 README「步长复核与剩余偏差」VB 条。

用法（在 projects/zml 下）::

    python zmlx/verifications/tough_hydrate/z_vb_trace.py                # 默认 dt_max=15 s
    python zmlx/verifications/tough_hydrate/z_vb_trace.py --dt-max 5     # 步长复核
    python zmlx/verifications/tough_hydrate/z_vb_trace.py --cells 2 --no-final

Created by DeepSeek, 2026-12-27
"""
import argparse
import json
import math
import time

import numpy as np
import run_all
from z_compare import compare_profile
from z_common import ROOT, refs
from zmlx import tfc

TRACE_FILE = 'vb_ref_trace.json'
_FIELDS = ('P', 'T', 'SH', 'SA', 'SG', 'PC_w', 'krG', 'krA',
           'C_CH4_G', 'C_CH4_A', 'rho_G', 'rho_A', 'rho_H')


def load_reference(path=None):
    """读取并校验 ``vb_ref_trace.json``。

    Returns:
        dict: ``times``（秒，递增）与 ``cells``（单元名 → 各场数组的 list）。
    """
    path = ROOT / TRACE_FILE if path is None else path
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('case') != 'Test_VB':
        raise ValueError('vb_ref_trace.json 不是 Test_VB')
    times = [float(t) for t in data['times_s']]
    if len(times) < 2 or times[0] <= 0 or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError('参考时刻不递增')
    cells = {}
    for name, rec in data['cells'].items():
        if any(k not in rec or len(rec[k]) != len(times) for k in _FIELDS):
            raise ValueError(f'{name} 缺少字段或长度不符')
        cells[name] = {k: [float(v) for v in rec[k]] for k in _FIELDS}
    if {'A00 1', 'A0010'} - set(cells):
        raise ValueError('参考表缺少内部单元')
    return dict(times=times, cells=cells)


def _profile(model, active):
    """复用 run_all.profile 的字段，按活动单元名索引。"""
    return {r['name']: r for r in run_all.profile(model, active, False)}


def trace(dt_max=15.0, limit_startup=True, ref=None):
    """推进 zmlx 的 Test_VB，并在每个参考时刻后采样一次状态。

    Returns:
        list[dict]: 每项 ``time``（参考时刻）、``ztime``（实际步结束时刻，≥ time）、
        ``cells``（单元名 → run_all.profile 字段 dict）。
    """
    ref = load_reference() if ref is None else ref
    times = ref['times']
    end = times[-1]
    model, opts, active = run_all.build_case('VB', dt_max)
    out, k = [], 0
    t = tfc.get_time(model)
    while t < end:
        dt = min(tfc.get_dt(model), dt_max, end - t)
        if limit_startup:
            dt = min(dt, max(1.0, 0.001 * t))
        if not math.isfinite(dt) or t + dt <= t:
            raise RuntimeError(f'时间不再前进，t={t}, dt={dt}')
        tfc.iterate(model, dt=dt, strict=True, **opts)
        t = tfc.get_time(model)
        while k < len(times) and times[k] <= t:
            out.append(dict(time=times[k], ztime=t, cells=_profile(model, active)))
            k += 1
    if k != len(times) or t != end:
        raise RuntimeError('采样不完整或终点不符')
    return out


def final_metrics(last, reference=None):
    """把最后一次采样与 refs.json 的终态剖面比较（经 z_compare.compare_profile）。"""
    reference = refs()['cases']['Test_VB']['profile'] if reference is None else reference
    actual = [dict(last['cells'][r['name']], name=r['name']) for r in reference]
    for row in actual:
        row['si'] = 0.0
    return compare_profile(actual, reference)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--dt-max', type=float, default=15.0, help='步长上限（秒）')
    parser.add_argument('--cells', type=int, nargs='+', default=[1, 2, 3],
                        help='逐时刻打印的单元编号（1~10）')
    parser.add_argument('--no-startup-limit', action='store_true', help='取消初期步长约束')
    parser.add_argument('--no-final', action='store_true', help='不打印终态 RMSE')
    args = parser.parse_args(argv)
    if not math.isfinite(args.dt_max) or args.dt_max <= 0:
        parser.error('--dt-max 必须是正的有限秒数')
    ref = load_reference()
    times = ref['times']
    t0 = time.perf_counter()
    rows = trace(args.dt_max, not args.no_startup_limit, ref)
    print(f'zmlx VB: dt_max={args.dt_max:g} s, 用时 {time.perf_counter() - t0:.1f} s,'
          f' 采样 {len(rows)} 个参考时刻')
    names = [f'A00{c:2d}' if c < 10 else 'A0010' for c in args.cells]
    for name in names:
        print(f'== {name}  (T ℃ / SH / SA / SG / P MPa)')
        print(f'{"t_s":>9s} | {"T_TH":>6s} {"T_z":>6s} | {"SH_TH":>6s} {"SH_z":>6s} |'
              f' {"SA_TH":>6s} {"SA_z":>6s} | {"SG_TH":>6s} {"SG_z":>6s} |'
              f' {"P_TH":>7s} {"P_z":>7s}')
        c = ref['cells'][name]
        for i, row in enumerate(rows):
            a = row['cells'][name]
            print(f'{times[i]:9.0f} | {c["T"][i]:6.3f} {a["T"]:6.3f} |'
                  f' {c["SH"][i]:6.4f} {a["sh"]:6.4f} | {c["SA"][i]:6.4f} {a["sa"]:6.4f} |'
                  f' {c["SG"][i]:6.4f} {a["sg"]:6.4f} |'
                  f' {c["P"][i] / 1e6:7.4f} {a["p"] / 1e6:7.4f}')
    if not args.no_final:
        metrics, worst = final_metrics(rows[-1])
        print('终态剖面 RMSE:', {k: round(v, 4) for k, v in metrics.items()})
        print('最差单元:', {k: (v['name'], round(v['error'], 4)) for k, v in worst.items()})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
