"""绘制 15 个 TOUGH+HYDRATE 算例的 zmlx vs T+H 验证图。

输出（results/，已被 .gitignore 忽略）：
- all_cases_curves.png     15 个算例的累计甲烷曲线（T+H 实线 vs zmlx 虚线+圆点）
- kinetic_curves.png       5 个动力学算例放大版
- well_curves.png          4 个定流量井算例放大版
- validation_errors.png    终值相对偏差 + 时序相对 RMSE 条形图
- final_profiles.png       终态水合物饱和度剖面（动力学 5 + 径向井 3 + 2D 散点）

用法（在 projects/zml 下）::

    python zmlx/verifications/tough_hydrate/plot_validation.py

Created by DeepSeek, 2026-12-27
Modified by Codex, 2026-12-27: 保留净生成段，修正 VBk 固定边界标注。
"""
import json
from pathlib import Path

import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / 'results'

# (case, 标题, 类别, 以消耗为正?, 放大图分组)
CASES = [
    ('Test_1T', '1T 热激（平衡）', 'eq', False, None),
    ('Test_1P', '1P 降压（平衡）', 'eq', False, None),
    ('Test_1P_ice', '1P_ice 降压结冰（平衡）', 'eq', False, None),
    ('Test_1TbS', '1TbS 含盐生成（平衡）', 'eq', True, None),
    ('Test_3T', '3T 径向热激（平衡）', 'eq', False, None),
    ('Test_VB', 'VB 变边界（平衡）', 'eq', False, None),
    ('Test_1Tk', '1Tk 热激（动力学）', 'kin', False, 'kin'),
    ('Test_1Pk', '1Pk 降压（动力学）', 'kin', False, 'kin'),
    ('Test_1TbSk', '1TbSk 含盐生成（动力学）', 'kin', True, 'kin'),
    ('Test_1TbSk2', '1TbSk2 含盐生成 4.5 ℃（动力学）', 'kin', True, 'kin'),
    ('Test_VBk', 'VBk 恒压恒温边界（动力学）', 'kin', False, 'kin'),
    ('Test_2Qp', '2Qp 径向单井（平衡）', 'well', False, 'well'),
    ('Test_3Qp', '3Qp 径向单井+6 kW（平衡）', 'well', False, 'well'),
    ('Test_3Qpk', '3Qpk 径向单井+12 kW（动力学）', 'well', False, 'well'),
    ('Test_2D', '2D 50×50 平面单井（平衡）', 'well', False, 'well'),
]
CAT_COLOR = {'eq': '#5b7f95', 'kin': '#0c7493', 'well': '#c44f24'}
CAT_NAME = {'eq': '平衡', 'kin': '动力学', 'well': '定流量井'}


def load(case):
    return json.loads((RESULTS / f'{case}.json').read_text(encoding='utf-8'))


def clean_xy(hist, abs_value):
    """按生成或分解的主方向定符号。

    Modified by Codex, 2026-12-27: 不截断 3Qpk 等算例中与主方向相反的累计量。
    """
    xs, zv, tv = [], [], []
    sign = -1.0 if abs_value else 1.0
    for row in hist:
        t = float(row['t_s'])
        if not np.isfinite(t) or t <= 0:
            continue
        xs.append(t)
        zv.append(sign * float(row['z_kg']))
        tv.append(sign * float(row['th_kg']))
    return np.asarray(xs), np.asarray(zv), np.asarray(tv)


def draw_curve(ax, case, title, abs_value=False, big=False):
    d = load(case)
    s = d['summary']
    x, z, th = clean_xy(d['history'], abs_value)
    ax.plot(x, th, color='#0c7493', lw=2.2 if big else 1.6, ls='-', label='TOUGH+HYDRATE')
    ax.plot(x, z, color='#c44f24', lw=2.0 if big else 1.4, ls='--', label='zmlx', marker='o',
            markersize=4.5 if big else 3.2, markevery=max(1, len(x) // (14 if big else 9)),
            markerfacecolor='white', markeredgewidth=1.2)
    ax.set_xscale('log')
    ax.set_xlim(x[0] * 0.75, x[-1] * 1.35)
    ax.set_title(title, loc='left', fontsize=11.5 if big else 9.5, pad=7)
    label = '累计消耗甲烷 (kg)' if abs_value else '累计释放甲烷 (kg)'
    ax.set_ylabel(label if big else '', fontsize=9.5)
    ax.set_xlabel('时间 (s)', fontsize=9.5 if big else 8.5)
    err = s['rel_err_pct']
    ax.text(0.03, 0.95, f"终值偏差 {err:+.2f}%", transform=ax.transAxes, va='top', ha='left',
            fontsize=9.5 if big else 8, color='#142d42',
            bbox=dict(boxstyle='round,pad=0.25', fc='#f3f7f9', ec='#c9d8df', lw=0.7))
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['left', 'bottom']].set_color('#b6c7d0')
    ax.tick_params(colors='#344d5e', labelsize=8.5 if big else 7.5)
    ax.grid(axis='y', color='#e2eaed')
    ax.set_axisbelow(True)
    return d


def fig_all_cases():
    """Modified by Codex, 2026-12-27: 标注含盐生成算例的正方向。"""
    fig, axes = plt.subplots(4, 4, figsize=(19.5, 15.5))
    fig.subplots_adjust(left=0.055, right=0.985, top=0.90, bottom=0.06, hspace=0.45, wspace=0.24)
    fig.text(0.055, 0.955, 'TOUGH+HYDRATE v1.5 × zmlx：15 个随包算例累积甲烷对照',
             fontsize=20, weight='bold', color='#142d42')
    fig.text(0.055, 0.927, '实线 = TOUGH+HYDRATE（参考输出），虚线 + 空心圆 = zmlx；'
                           '横轴对数刻度，标注终值相对偏差。含盐生成例以消耗为正，其余以释放为正。',
             fontsize=10.5, color='#4c6071')
    flat = axes.ravel()
    for ax, (case, title, cat, abs_value, _) in zip(flat, CASES):
        draw_curve(ax, case, title, abs_value)
    # 第 16 格：综合误差摘要 + 图例
    ax = flat[15]
    ax.axis('off')
    summ = []
    for case, title, cat, abs_value, _ in CASES:
        d = load(case)
        s = d['summary']
        summ.append((s['case'], cat, s['rel_err_pct'],
                     s['rmse_history_kg'] / max(abs(s['th_value']), 1e-12) * 100.0))
    lines = ['15 例终值偏差 / 时序相对 RMSE', '']
    for c, cat, e, r in summ:
        name = c.replace('Test_', '')
        lines.append(f'{name:<9s} {e:+7.2f}%   RMSE {r:6.2f}%')
    ax.text(0.03, 0.97, '\n'.join(lines), transform=ax.transAxes, va='top', ha='left',
            fontsize=9.3, color='#1e3a4b', linespacing=1.35)
    fig.savefig(RESULTS / 'all_cases_curves.png', dpi=125, facecolor='white')
    plt.close(fig)


def fig_group(name, title):
    """Modified by Codex, 2026-12-27: 两列布局并标明负值的物理含义。"""
    rows = [c for c in CASES if c[4] == name]
    n = len(rows)
    cols = 2
    nrows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(nrows, cols, figsize=(6.2 * cols, 4.8 * nrows))
    axes = np.atleast_1d(axes).ravel()
    fig.subplots_adjust(left=0.075, right=0.98, top=0.86, bottom=0.11, hspace=0.45, wspace=0.25)
    fig.text(0.06, 0.955, title, fontsize=17, weight='bold', color='#142d42')
    fig.text(0.06, 0.92, '含盐生成例以消耗为正，其余以释放为正。横轴为对数时间。',
             color='#4c6071', fontsize=11)
    for ax, (case, t, cat, abs_value, _) in zip(axes, rows):
        draw_curve(ax, case, t, abs_value, big=True)
    for ax in axes[len(rows):]:
        ax.axis('off')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper right', bbox_to_anchor=(0.975, 0.965), frameon=False,
               ncol=2, fontsize=11)
    fname = 'kinetic_curves.png' if name == 'kin' else 'well_curves.png'
    fig.savefig(RESULTS / fname, dpi=150, facecolor='white')
    plt.close(fig)


def fig_error_summary():
    names, errs, rel_rmse, cats, maxrel = [], [], [], [], []
    for case, title, cat, abs_value, _ in CASES:
        s = load(case)['summary']
        denom = max(abs(s['th_value']), 1e-12)
        names.append(case.replace('Test_', ''))
        errs.append(s['rel_err_pct'])
        rel_rmse.append(s['rmse_history_kg'] / denom * 100.0)
        maxrel.append(s['max_abs_history_kg'] / denom * 100.0)
        cats.append(cat)
    x = np.arange(len(names))
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.6))
    fig.subplots_adjust(left=0.06, right=0.985, top=0.80, bottom=0.17, wspace=0.22)
    fig.text(0.06, 0.935, '验证误差汇总：15 个算例', fontsize=18, weight='bold', color='#142d42')
    fig.text(0.06, 0.885, '左：终值相对偏差 (zmlx−T+H)/T+H；右：时序相对 RMSE（各参考时刻等权）/ 终值 T+H。'
                           '颜色：蓝灰=平衡，青=动力学，橙红=定流量井。',
             fontsize=10, color='#4c6071')
    for ax, vals, ylab, ttl in (
            (axes[0], errs, '终值相对偏差 (%)', '终值相对偏差'),
            (axes[1], rel_rmse, '时序相对 RMSE (%)', '时序相对 RMSE')):
        colors = [CAT_COLOR[c] for c in cats]
        ax.bar(x, vals, color=colors, width=0.72, alpha=0.92)
        ax.axhline(0, color='#4c6071', lw=0.9)
        ax.set_xticks(x)
        ax.set_xticklabels(names, rotation=55, ha='right', fontsize=8.5)
        ax.set_ylabel(ylab)
        ax.set_title(ttl, loc='left', fontsize=12.5, pad=8)
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', color='#e2eaed')
        ax.set_axisbelow(True)
        for xi, v in zip(x, vals):
            ax.text(xi, v + (0.35 if v >= 0 else -0.35), f'{v:+.1f}' if ttl.startswith('终值') else f'{v:.1f}',
                    ha='center', va='bottom' if v >= 0 else 'top', fontsize=7.3, color='#142d42')
        lo, hi = min(vals), max(vals)
        pad = max(0.18 * (hi - lo), 1.0)
        ax.set_ylim(lo - pad * 0.8, hi + pad * 0.9)
    fig.savefig(RESULTS / 'validation_errors.png', dpi=150, facecolor='white')
    plt.close(fig)


def fig_profiles():
    """并排显示终态剖面和二维散点。

    Modified by Codex, 2026-12-27: 报告改用三列，预留图内标注空间以免挡住近井峰值。
    """
    show = [c for c in CASES if c[2] in ('kin', 'well') and c[0] != 'Test_2D']
    fig, axes = plt.subplots(3, 3, figsize=(14, 12))
    axes = axes.ravel()
    fig.subplots_adjust(left=0.06, right=0.98, top=0.86, bottom=0.055, hspace=0.42, wspace=0.25)
    fig.text(0.05, 0.94, '终态水合物饱和度剖面：zmlx vs TOUGH+HYDRATE', fontsize=18, weight='bold',
             color='#142d42')
    fig.text(0.05, 0.905, '实线 = TOUGH+HYDRATE，虚线 + 空心圆 = zmlx；横轴为网格顺序（径向网格间距不等）。'
                          '2D 算例以 2500 格散点对照。', fontsize=10, color='#4c6071')
    for ax, (case, title, cat, abs_value, _) in zip(axes[:8], show):
        d = load(case)
        a = d['actual']
        b = d['reference']
        n = len(a)
        idx = np.arange(n)
        th = [r['sh'] for r in b]
        z = [r['sh'] for r in a]
        ax.plot(idx, th, color='#0c7493', lw=2.0, label='TOUGH+HYDRATE')
        ax.plot(idx, z, color='#c44f24', lw=1.6, ls='--', marker='o', ms=3.0,
                markevery=max(1, n // 14), mfc='white', label='zmlx')
        rmse = d['summary']['rmse_SH']
        ax.text(0.03, 0.95, f"S_H RMSE = {rmse:.4f}", transform=ax.transAxes, va='top',
                fontsize=8.5, color='#142d42', bbox=dict(boxstyle='round,pad=0.25', fc='#f3f7f9',
                                                        ec='#c9d8df', lw=0.7))
        ax.set_title(title, loc='left', fontsize=10.5, pad=7)
        ax.set_xlabel('网格编号', fontsize=8.5)
        ax.set_ylabel('水合物饱和度 S_H', fontsize=8.5)
        ax.set_ylim(-0.02, max(max(th), max(z), 0.1) * 1.23)
        ax.spines[['top', 'right']].set_visible(False)
        ax.spines[['left', 'bottom']].set_color('#b6c7d0')
        ax.tick_params(colors='#344d5e', labelsize=8)
        ax.grid(axis='y', color='#e2eaed')
        ax.set_axisbelow(True)
    ax = axes[8]
    d = load('Test_2D')
    th = np.array([r['sh'] for r in d['reference']])
    z = np.array([r['sh'] for r in d['actual']])
    ax.plot([0, 0.7], [0, 0.7], color='#0c7493', lw=1.4, ls='-')
    ax.scatter(th, z, s=3.5, color='#c44f24', alpha=0.35, edgecolors='none')
    ax.set_xlabel('TOUGH+HYDRATE S_H', fontsize=8.5)
    ax.set_ylabel('zmlx S_H', fontsize=8.5)
    ax.set_title('2D 50×50（2500 格）S_H 散点', loc='left', fontsize=10.5, pad=7)
    ax.text(0.04, 0.95, f"S_H RMSE = {d['summary']['rmse_SH']:.4f}", transform=ax.transAxes,
            va='top', fontsize=8.5, color='#142d42',
            bbox=dict(boxstyle='round,pad=0.25', fc='#f3f7f9', ec='#c9d8df', lw=0.7))
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(color='#e2eaed')
    ax.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper right', bbox_to_anchor=(0.98, 0.955), frameon=False, ncol=2,
               fontsize=11)
    fig.savefig(RESULTS / 'final_profiles.png', dpi=140, facecolor='white')
    plt.close(fig)


def main():
    with mpl.rc_context({'font.sans-serif': ['Microsoft YaHei', 'Noto Sans CJK SC', 'SimHei',
                                             'DejaVu Sans'],
                         'axes.unicode_minus': False}):
        fig_all_cases()
        fig_group('kin', '动力学算例（5）：zmlx vs TOUGH+HYDRATE')
        fig_group('well', '定流量井算例（4）：zmlx vs TOUGH+HYDRATE')
        fig_error_summary()
        fig_profiles()
    for f in ('all_cases_curves.png', 'kinetic_curves.png', 'well_curves.png',
              'validation_errors.png', 'final_profiles.png'):
        p = RESULTS / f
        print(f, p.stat().st_size if p.exists() else 'MISSING')


if __name__ == '__main__':
    main()
