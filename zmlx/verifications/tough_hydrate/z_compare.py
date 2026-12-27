"""按 T+H 采样时刻和活动网格对照甲烷累计量与终态剖面。

Created by Codex, 2026-12-26
Modified by Codex, 2026-12-27: 独立核对定流量井的组分产出与流量。
"""
import csv
import json
import math

import numpy as np
from z_common import ROOT, refs

SATURATIONS = ('sh', 'sa', 'sg', 'si')


def refined_reference(case):
    """读取加密 T+H 参考（``refined_refs.json``，由本机 TH.exe 改 dt_max 重算）。

    没有该算例（或文件不存在）时返回 ``None``；有时返回 dict：
    ``time_s`` / ``th_value`` / ``dt_max_s`` / ``times`` / ``mass``。
    """
    path = ROOT / 'refined_refs.json'
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    item = data.get('cases', {}).get(case)
    if item is None:
        return None
    times = np.asarray(item['times_s'], dtype=float)
    mass = np.asarray(item['cum_mass_kg'], dtype=float)
    if (len(times) < 2 or len(times) != len(mass)
            or not np.isfinite(times).all() or not np.isfinite(mass).all()
            or times[0] <= 0 or np.any(np.diff(times) <= 0)):
        raise ValueError(f'{case} 加密参考时序非法')
    end = float(item['time_s'])
    if abs(times[-1] - end) > max(0.5, 1.0e-5 * end):
        raise ValueError(f'{case} 加密参考终点不一致')
    if abs(mass[-1] - float(item['th_value'])) > 1.0e-6 * max(1.0, abs(float(item['th_value']))):
        raise ValueError(f'{case} 加密参考终值与时序末行不一致')
    return dict(time_s=end, th_value=float(item['th_value']),
                dt_max_s=item.get('dt_max_s'), times=times, mass=mass)


def history(case, end_s, refined=False):
    """读取有符号甲烷累计量，校验终点与终态表一致。

    ``refined=True`` 时改用 :func:`refined_reference` 的加密 T+H 参考（没有该算例时抛
    ``ValueError``，由调用方决定是否回退到原参考）。

    Created by Codex, 2026-12-26
    Modified by DeepSeek, 2026-12-27: 支持 refined 切换。
    Modified by Codex, 2026-12-27: 按天数打印精度核对 SAVE 终点。
    """
    if refined:
        ref = refined_reference(case)
        if ref is None:
            raise ValueError(f'{case} 没有加密参考')
        if abs(ref['time_s'] - end_s) > max(0.5, 1.0e-5 * end_s):
            raise ValueError(f'{case} 终止时刻不一致，模型 {end_s} s，加密参考 {ref["time_s"]} s')
        return ref['times'].copy(), ref['mass'].copy()
    data = refs()['cases'][case]
    status = data['status_final']
    with (ROOT / 'history.csv').open(encoding='utf-8') as f:
        rows = [(float(r['time_d']), float(r['cum_mass_kg']))
                for r in csv.DictReader(f) if r['case'] == case]
    if not rows or rows[-1] != (status['time'], status['cum_mass']):
        raise ValueError(f'{case} 时序末行与终态标量不一致')
    days, mass = np.asarray(rows).T
    times = days * 86400
    # Hydrate_Status 的天数打印 8 位有效数字，允许半个末位的舍入。
    rounding_s = 0.5 * 10 ** (math.floor(math.log10(end_s / 86400)) - 7) * 86400
    if end_s != data['time_s'] or abs(times[-1] - end_s) > rounding_s + 1e-8:
        raise ValueError(f'{case} 终止时刻不一致，模型 {end_s} s，参考 {data["time_s"]} s')
    times[-1] = end_s
    if (not np.isfinite(rows).all() or times[0] <= 0 or np.any(np.diff(times) <= 0)):
        raise ValueError(f'{case} 参考时序有非有限值或时间不递增')
    return times, mass


def compare_profile(actual, reference):
    """按活动单元名核对同一剖面，返回均方根误差与绝对误差最大的单元。

    两侧温度为摄氏度，压力为 Pa，盐度为液相质量分数。

    Created by Codex, 2026-12-26
    """
    names = [r['name'] for r in reference]
    if not names or len(set(names)) != len(names) or names != [r['name'] for r in actual]:
        raise ValueError('活动网格缺失、重复或顺序不一致')
    fields = ['T', 'p', *SATURATIONS]
    if 'xinh' in actual[0] or 'xinh' in reference[0]:
        fields.append('xinh')
    for rows, tol in ((reference, 2e-5), (actual, 1e-8)):
        for r in rows:
            if not all(math.isfinite(r[k]) for k in fields) or r['p'] <= 0:
                raise ValueError(f'无效物性或压力 {r}')
            if (min(r[k] for k in SATURATIONS) < -tol
                    or abs(sum(r[k] for k in SATURATIONS) - 1) > tol
                    or not 0 <= r.get('xinh', 0) <= 1):
                raise ValueError(f'饱和度不闭合或盐度越界 {r}')
    metrics, worst = {}, {}
    for k in fields:
        err = np.array([a[k] - b[k] for a, b in zip(actual, reference)])
        i = int(np.argmax(abs(err)))
        key = k.upper() if k in SATURATIONS else k
        metrics['rmse_' + key] = float(np.sqrt(np.mean(err ** 2)))
        worst[key] = dict(name=names[i], error=float(err[i]),
                          z=actual[i][k], th=reference[i][k])
    return metrics, worst


def compare_well(case, rate, production):
    """对照原始 Wells_Time_Series 的甲烷与水，并按实际持续时间统计流量。

    Args:
        case: TOUGH 算例名。
        rate: 目标总质量流量，kg/s。
        production: 从零开始的每步终点 (秒, 累计甲烷 kg, 累计水 kg)。

    Returns:
        标量误差与按参考时刻插值的井口历史。热流只列参考原值。

    Created by Codex, 2026-12-27
    """
    with (ROOT / 'well_history.csv').open(encoding='utf-8') as f:
        rows = [r for r in csv.DictReader(f) if r['case'] == case]
    if not rows or not math.isfinite(rate) or rate <= 0:
        raise ValueError(f'{case} 井参考缺失或目标流量非法')
    data = np.array([[float(r[k]) for k in (
        'time_s', 'gas_ch4_kg', 'aqueous_ch4_kg', 'gas_h2o_kg',
        'aqueous_h2o_kg', 'heat_rate_W')] for r in rows])
    times, gas, dissolved, vapor, liquid, heat = data.T
    reference = np.column_stack((gas + dissolved, vapor + liquid))
    if (not np.isfinite(data).all() or np.any(data[:, 1:5] < 0)
            or not np.array_equal(times, history(case, refs()['cases'][case]['time_s'])[0])
            or not np.allclose(reference.sum(axis=1), times * rate, rtol=2e-5, atol=1e-8)):
        raise ValueError(f'{case} 井参考的时间或质量不闭合')
    actual = np.asarray(production, dtype=float)
    if (actual.ndim != 2 or actual.shape[1] != 3 or len(actual) < 2
            or not np.isfinite(actual).all() or np.any(actual[0] != 0)
            or actual[-1, 0] != times[-1] or np.any(np.diff(actual[:, 0]) <= 0)
            or np.any(np.diff(actual[:, 1:], axis=0) < -1e-10)):
        raise ValueError(f'{case} 井产出时序不完整、倒流或终点不一致')
    dt = np.diff(actual[:, 0])
    flux = np.diff(actual[:, 1:], axis=0).sum(axis=1) / dt
    err = flux / rate - 1
    metrics = dict(
        well_target_kg=float(times[-1] * rate),
        well_total_err_pct=float(100 * (actual[-1, 1:].sum() / (times[-1] * rate) - 1)),
        well_rate_rmse_pct=float(100 * np.sqrt(np.average(err ** 2, weights=dt))),
        well_rate_max_err_pct=float(100 * np.max(abs(err))),
        well_rate_over_10pct_s=float(dt[abs(err) > 0.1].sum()),
        th_dissolved_ch4_kg=float(dissolved[-1]))
    series = [dict(t_s=float(t), th_heat_W=float(q)) for t, q in zip(times, heat)]
    for j, component in enumerate(('ch4', 'water')):
        z = np.interp(times, actual[:, 0], actual[:, j + 1])
        th = reference[:, j]
        metrics[f'well_{component}_err_pct'] = float(100 * (z[-1] / th[-1] - 1))
        metrics[f'well_{component}_rmse_kg'] = float(np.sqrt(np.mean((z - th) ** 2)))
        for row, a, b in zip(series, z, th):
            row[f'z_{component}_kg'] = float(a)
            row[f'th_{component}_kg'] = float(b)
    return metrics, series
