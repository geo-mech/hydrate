"""汇总 results/Test_*.json 的 summary 字段，输出总表（JSON + Markdown）。

用法（在 projects/zml 下）::

    python zmlx/verifications/tough_hydrate/summarize_all.py

写给报告和交接用：把 15 个算例（6 平衡 + 5 动力学 + 4 定流量井）的终值偏差、
时序 RMSE、终态剖面 RMSE 汇总为 results/all_cases_summary.json，并打印 Markdown 表。
results/ 不入库（.gitignore），本脚本可随时重跑。

Created by DeepSeek, 2026-12-27
Modified by Codex, 2026-12-27: 井口与分解释放分表，拒绝缺失和混用参考的结果。
"""
import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = ['Test_1T', 'Test_1P', 'Test_1P_ice', 'Test_1TbS', 'Test_3T', 'Test_VB',
         'Test_1Tk', 'Test_1Pk', 'Test_1TbSk', 'Test_1TbSk2', 'Test_VBk',
         'Test_2Qp', 'Test_3Qp', 'Test_3Qpk', 'Test_2D']
KEYS = ['case', 'config', 'time_s', 'steps', 'dt_max_s', 'cells', 'quantity',
        'z_value', 'th_value', 'rel_err_pct', 'rmse_history_kg',
        'max_abs_history_kg', 'worst_time_s', 'rmse_T', 'rmse_p', 'rmse_SH',
        'rmse_SA', 'rmse_SG', 'rmse_SI', 'sec']
WELL_KEYS = ['well_total_err_pct', 'well_rate_rmse_pct', 'well_rate_max_err_pct',
             'well_rate_over_10pct_s', 'well_ch4_err_pct', 'well_water_err_pct',
             'well_ch4_rmse_kg', 'well_water_rmse_kg', 'th_dissolved_ch4_kg',
             'well_target_kg', 'well_produced_gas_kg', 'well_produced_water_kg',
             'heater_input_J', 'well_produced_sensible_J']


# 默认工况的数值回归上限，防止单一终值掩盖时序或局部退化。非工程精度承诺。
# 顺序为甲烷终值绝对相对误差 (%)、历史 RMSE (kg)、温度 RMSE (K)、S_H RMSE。
KINETIC_LIMITS = {
    'Test_1Tk': (6., .60, .70, .070),
    'Test_1Pk': (2.5, .20, .010, .035),
    'Test_1TbSk': (1.1, .18, .004, .012),
    'Test_1TbSk2': (1., .25, .003, .015),
    'Test_VBk': (.8, .17, .007, .020),
}


def check_regression(row):
    """检查动力学柱状算例的退化和井流量控制，井例物理精度仍单列。

    Created by Codex, 2026-12-27
    """
    case = row['case']
    if case in KINETIC_LIMITS:
        fields = ('rel_err_pct', 'rmse_history_kg', 'rmse_T', 'rmse_SH')
        limits = KINETIC_LIMITS[case]
    elif case in ORDER[-4:]:
        fields = ('well_total_err_pct', 'well_rate_rmse_pct')
        limits = (.1, 1.)
    else:
        return
    for field, limit in zip(fields, limits):
        if not math.isfinite(row[field]) or abs(row[field]) > limit:
            raise ValueError(f'{case} {field}={row[field]} 超过回归上限 {limit}')


def main(argv=None):
    """读取完整的默认复算结果。

    Modified by Codex, 2026-12-27: 缺文件或井口字段时明确失败，单列产气、产水与流量。
    """
    from z_common import refs

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-regression', action='store_true',
                        help='检查五个动力学柱的数值回归及四个井的总量和流量控制')
    args = parser.parse_args(argv)
    folder = ROOT / 'results'
    ordered = []
    for case in ORDER:
        path = folder / f'{case}.json'
        s = json.loads(path.read_text(encoding='utf-8'))['summary']
        ref = refs()['cases'][case]
        if (s['case'] != case or s['time_s'] != ref['time_s']
                or s.get('reference', 'original') != 'original'
                or s['th_value'] != (-1 if case == 'Test_1TbS' else 1) * ref['status_final']['cum_mass']):
            raise ValueError(f'{case} 的算例名、终点或参考值不一致')
        keys = KEYS + WELL_KEYS if case in ORDER[-4:] else KEYS
        if not set(keys).issubset(s):
            raise ValueError(f'{case} 结果缺少 {sorted(set(keys) - s.keys())}，请复算')
        ordered.append({k: s[k] for k in keys})
    (folder / 'all_cases_summary.json').write_text(
        json.dumps(ordered, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    print('| 算例 | 上限(s) | zmlx | T+H | 相对偏差 | 时序RMSE | 最大绝对差'
          ' | T RMSE(K) | p RMSE(kPa) | S_H RMSE |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for s in ordered:
        print('| {case} | {dt:g} | {z:.3f} | {th:.3f} | {e:+.2f}% | {rh:.3f} | {mh:.3f}'
              ' | {rt:.4f} | {rp:.2f} | {rsh:.4f} |'.format(
                  case=s['case'], dt=s.get('dt_max_s') or 0,
                  z=s.get('z_value', 0), th=s.get('th_value', 0),
                  e=s.get('rel_err_pct', 0),
                  rh=s.get('rmse_history_kg', 0), mh=s.get('max_abs_history_kg', 0),
                  rt=s.get('rmse_T', 0), rp=(s.get('rmse_p') or 0) / 1000.0,
                  rsh=s.get('rmse_SH', 0)))
    print('\n| 井例 | 总采出偏差 | 流量相对 RMSE | 甲烷偏差 | 水偏差 |')
    print('|---|---:|---:|---:|---:|')
    for s in ordered[-4:]:
        print('| {case} | {well_total_err_pct:+.4f}% | {well_rate_rmse_pct:.3f}% | '
              '{well_ch4_err_pct:+.2f}% | {well_water_err_pct:+.2f}% |'.format(**s))
    if args.check_regression:
        for row in ordered:
            check_regression(row)
        print('动力学柱回归及井流量控制通过。井口分相和分解释放量的物理偏差见表。')


if __name__ == '__main__':
    main()
