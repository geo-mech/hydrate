"""从 run_all.py 的明细绘制六个算例的累计曲线和代表性剖面。

Created by Codex, 2026-12-26
Modified by Codex, 2026-12-26: 增加冰例步长敏感性图与原始、加密参考的误差表。
"""
import json

import matplotlib as mpl
import numpy as np
from z_common import ROOT

from zmlx.ui import gui, plot

RESULTS = ROOT / 'results'
PANELS = {
    'VB': ('变边界降压', 'sh', '水合物饱和度'),
    '1TbS': ('含盐生成', 'xinh', '液相盐质量分数'),
    '3T': ('径向热激', 'T', '温度 (°C)'),
    '1T': ('热激', 'sg', '气相饱和度'),
    '1P': ('降压', 'sh', '水合物饱和度'),
    '1P_ice': ('降压结冰', 'si', '冰饱和度'),
}


def draw(fig, cases):
    """上排在相同的参考时刻绘图，下排按活动单元序号比较终态。

    Created by Codex, 2026-12-26
    """
    if not gui.exists():
        fig.set_size_inches(13, 7.5)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.81, bottom=0.09, hspace=0.59, wspace=0.31)
    fig.text(0.07, 0.93, '甲烷累计量与终态剖面', fontsize=19, weight='bold', color='#142d42')
    fig.text(0.07, 0.885, '按 TOUGH 输出时刻采样，时间轴为对数刻度。下排横轴为网格编号，径向网格间距不等。',
             fontsize=10, color='#4c6071')
    axes = fig.subplots(2, 3)
    for col, case in enumerate(cases):
        data = json.loads((RESULTS / f'Test_{case}.json').read_text(encoding='utf-8'))
        label, key, field = PANELS[case]
        top, bottom = axes[:, col]
        hist = data['history']
        scale = -1 if case == '1TbS' else (0.001 if case == '3T' else 1)
        unit = 't' if case == '3T' else 'kg'
        action = '消耗' if case == '1TbS' else '释放'
        top.set_title(f'{case}   {label} · 甲烷{action}量 ({unit})', loc='left', pad=10)
        top.set_xlabel('时间 (s)')
        top.set_xscale('log')
        top.tick_params(axis='x', labelfontfamily='DejaVu Sans')
        bottom.set_title(f'终态{field}', loc='left', pad=10)
        bottom.set_xlabel('活动单元编号')
        for side, series, style in (
                ('reference', 'th_kg', dict(label='TOUGH+HYDRATE', color='#0c7493', lw=2.4)),
                ('actual', 'z_kg', dict(label='zmlx', color='#c44f24', lw=1.6, ls='--',
                                        marker='o', markersize=4, markerfacecolor='white'))):
            top.plot([r['t_s'] for r in hist], [scale * r[series] for r in hist],
                     markevery=max(1, len(hist) // 18), **style)
            rows = data[side]
            bottom.plot(range(1, len(rows) + 1), [r[key] for r in rows], **style)
        bottom.set_xticks([1, 5, 10, 15, 20, 25, 31] if case == '3T' else [1, 2, 4, 6, 8, 10])
        for ax in (top, bottom):
            ax.spines[['top', 'right']].set_visible(False)
            ax.spines[['left', 'bottom']].set_color('#b6c7d0')
            ax.tick_params(colors='#344d5e', labelsize=9)
            ax.grid(axis='y', color='#e2eaed')
            ax.set_axisbelow(True)
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc='upper right',
               bbox_to_anchor=(0.988, 0.976), frameon=False, ncol=2, handlelength=3)


def draw_ice(fig):
    """对比原随包参考、最细步长参考和 zmlx，并保留每档的同点误差。

    Created by Codex, 2026-12-26
    """
    data = json.loads((RESULTS / 'Test_1P_ice.json').read_text(encoding='utf-8'))
    steps = json.loads((ROOT / 'ice_steps.json').read_text(encoding='utf-8'))
    early = [row for row in data['history'] if row['t_s'] <= steps['split_s']]
    time = [row['t_s'] for row in early]
    if time != steps['early_times_s'] or data['summary']['time_s'] != steps['end_s']:
        raise ValueError('冰例采样时刻不匹配')
    mass = np.array([row['z_kg'] for row in early])
    ice = np.array([row['si'] for row in data['actual']])
    reference = dict(early_ch4_kg=[row['th_kg'] for row in early],
                     final_si=[row['si'] for row in data['reference']])
    metrics = []
    for trial in [reference, *steps['trials']]:
        metrics.append(dict(
            early_dt_max_s=trial.get('dt_max_s', 'original'),
            early_ch4_rmse_kg=float(np.sqrt(np.mean((mass - trial['early_ch4_kg']) ** 2))),
            final_si_rmse=float(np.sqrt(np.mean((ice - trial['final_si']) ** 2)))))
    (RESULTS / 'ice_comparison.json').write_text(
        json.dumps(metrics, indent=2, allow_nan=False), encoding='utf-8')

    if not gui.exists():
        fig.set_size_inches(12, 4.9)
    fig.subplots_adjust(left=0.066, right=0.97, bottom=0.14, top=0.74, wspace=0.23)
    fig.text(0.066, 0.90, '降压结冰  /  早期步长的影响', fontsize=17, weight='bold', color='#142d42')
    fig.text(0.066, 0.825, '加密组在前 1200 秒限制步长，之后以 1000 秒为上限续算至第 10 天。',
             color='#4c6071')
    left, right = fig.subplots(1, 2)
    for trial, style in (
            (reference, dict(label='TOUGH 原算例', color='#678096', lw=2, ls=':')),
            (steps['trials'][-1], dict(label='TOUGH 加密 (0.0625 s)', color='#007c83', lw=2.6)),
            (dict(early_ch4_kg=mass, final_si=ice), dict(label='zmlx', color='#c44f24', lw=1.5,
                                                       ls='--', marker='o', ms=4, mfc='white'))):
        left.plot(time, trial['early_ch4_kg'], **style)
        right.plot(range(1, 11), trial['final_si'], **style)
    left.set(xlabel='时间 (s)', ylabel='累计释放甲烷 (kg)')
    right.set(xlabel='活动单元编号', ylabel='第 10 天冰饱和度', xticks=range(1, 11))
    for ax in (left, right):
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', color='#e2eaed')
        ax.set_axisbelow(True)
    fig.legend(*left.get_legend_handles_labels(), loc='upper right',
               bbox_to_anchor=(0.98, 0.98), frameon=False, ncol=3)


if __name__ == '__main__':
    with mpl.rc_context({'font.sans-serif': ['Microsoft YaHei', 'Noto Sans CJK SC', 'SimHei',
                                             'DejaVu Sans'], 'axes.unicode_minus': False}):
        for group in (('VB', '1TbS', '3T'), ('1T', '1P', '1P_ice')):
            path = RESULTS / ('_'.join(group) + '.png')
            plot(draw, group, fname=str(path), dpi=135, tight_layout=False)
        plot(draw_ice, fname=str(RESULTS / 'ice_comparison.png'), dpi=135, tight_layout=False)
