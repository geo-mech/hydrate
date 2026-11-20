"""flow_1ph/diffusion2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '盐度扩散：双高盐斑块'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////8///v8fHX19fKwcGvr6+6q6uoqKiin5+Xl5emk5OUlJRycnLoMzOsNDSuBgaXMgx3AAAA00lEQVR42mNgGCpAe/ZuLGC2AlzBHvdQTBDuswGuYApWc1kmwJnTGbHIM7IjKcBqwhBXwJRMQMH7/x/xKuD7e/cfXgX8d+/eV8CnQB6owIGQCQL4FLD9vfsLrxuM8v8vwKeA0ZFAQHEQCEmmAAIKVBQIKAggEFkaBGKT2YGAAoQLcChoIJBg1PGmKOYUJke8Ct7//4o3TcISEk4F8nfv31fAr+DufQN8CmAJCacClv/3f+HPOH7/E4ZT9idHAaFykmBJ23MGK0CkP2ZjrIBhFAwuAAC984wmZkf2JQAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：两个高盐斑块同时向外扩散，可调网格 / 斑块位置 / 扩散系数与步长'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(2, 200)),
    'jy': dict(label='y 方向网格数', group='网格', range=(2, 200)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'diff': dict(label='扩散系数', unit='m²/s', group='物性', range=(1e-12, 1e-06), style='log'),
    'dv_ratio': dict(label='孔隙刚度系数', group='物性', range=(0.001, 1)),
    'vis': dict(label='流体粘性', unit='Pa·s', group='物性', range=(1e-05, 0.1), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='初始条件', range=(100000.0, 10000000.0), style='line'),
    's0': dict(label='初始盐度', group='初始条件', range=(0, 1)),
    'fx0': dict(label='斑块1 x 比例', group='初始条件', range=(0, 1)),
    'fy0': dict(label='斑块1 y 比例', group='初始条件', range=(0, 1)),
    'fx1': dict(label='斑块2 x 比例', group='初始条件', range=(0, 1)),
    'fy1': dict(label='斑块2 y 比例', group='初始条件', range=(0, 1)),
    'radius': dict(label='斑块半径', unit='m', group='初始条件', range=(0, 50)),
    'step_max': dict(label='总步数', group='求解控制', range=(1, 10000)),
    'dt': dict(label='初始步长', unit='s', group='求解控制', range=(0.001, 1000000.0), style='log'),
    'cfl_flow': dict(label='渗流 CFL 数', group='求解控制', range=(0.01, 2)),
    'cfl_diff': dict(label='扩散 CFL 数', group='求解控制', range=(0.01, 2)),
    'dt_max': dict(label='步长上限', unit='s', group='求解控制', range=(1, 1000000000000.0), style='log'),
    'show_every': dict(label='绘图间隔', unit='步', group='求解控制', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形区域 + 两个高盐斑块 + 扩散方向.

    只画模型长什么样（区域尺寸、两个斑块的位置与初始盐度），**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius`` / ``s0`` /
            ``fx0`` / ``fy0`` / ``fx1`` / ``fy1``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看盐度分布）')
        ax.axis('off')

        lx = float(options['jx'])  # 区域边长 = 网格数（单元边长恒为 1 m）
        ly = float(options['jy'])
        r0 = float(options['radius'])
        s0 = float(options['s0'])

        ax.add_patch(Rectangle((0, 0), lx, ly, fill=False,
                               edgecolor='gray', lw=1.5, zorder=1))

        centers = (
            (float(options['fx0']) * lx, float(options['fy0']) * ly, '斑块 1'),
            (float(options['fx1']) * lx, float(options['fy1']) * ly, '斑块 2'),
        )
        for idx, (cx, cy, _label) in enumerate(centers, start=1):
            if r0 <= 0:
                continue
            ax.add_patch(Circle((cx, cy), r0, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.2, alpha=0.8,
                                zorder=2))
            # 斑块半径只有 3 m（区域的 7.5%），园内塞不下整句说明 —— 只标编号，
            # 完整的「初始盐度 / 半径」放到图下方。
            ax.text(cx, cy, str(idx), ha='center', va='center',
                    fontsize=8, color='white', fontweight='bold', zorder=3)
            # 扩散方向：从斑块中心指向四个方向的箭头
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ax.annotate(
                    '', xy=(cx + dx * (r0 + lx * 0.06),
                            cy + dy * (r0 + ly * 0.06)),
                    xytext=(cx + dx * r0, cy + dy * r0),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.2})

        # 两个斑块中心之间画一条虚线，标出中心距
        if r0 > 0:
            (x0, y0, _), (x1, y1, _) = centers
            ax.plot([x0, x1], [y0, y1], ls='--', lw=0.8, color='gray', zorder=0)
            dist = np.hypot(x1 - x0, y1 - y0)
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 + ly * 0.06,
                    f'中心距 = {dist:.1f} m', ha='center', va='bottom',
                    fontsize=8, color='gray')

        ax.text(lx / 2, -ly * 0.06,
                f'jx = {options["jx"]}，jy = {options["jy"]}'
                f'（区域 {lx:g} × {ly:g} m，单元边长 1 m）',
                ha='center', va='top', fontsize=9, color='gray')
        if r0 > 0:
            ax.text(lx / 2, -ly * 0.17,
                    f'高盐斑块 1 / 2：s = {s0:g}，半径 r = {r0:g} m',
                    ha='center', va='top', fontsize=9, color='#a03030')

        ax.set_xlim(-lx * 0.12, lx * 1.12)
        ax.set_ylim(-ly * 0.26, ly * 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出区域尺度、斑块占比、中心距、特征扩散时间与 Fourier 数.

    只做量级提示，**不参与计算**。特征扩散时间按 ``t ≈ r²/d`` 估算；网格 Fourier
    数 ``d·dt/dx²``（单元边长 1 m）用来判断当前步长是否足够分辨扩散。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``diff`` / ``radius`` /
            ``dt`` / ``fx0`` / ``fy0`` / ``fx1`` / ``fy1``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        lx = float(options['jx'])
        ly = float(options['jy'])
        diff = float(options['diff'])
        r0 = float(options['radius'])
        dt = float(options['dt'])
        fx0 = float(options['fx0'])
        fy0 = float(options['fy0'])
        fx1 = float(options['fx1'])
        fy1 = float(options['fy1'])
    except (KeyError, TypeError, ValueError):
        return ''
    if lx <= 0 or ly <= 0 or diff <= 0 or dt <= 0 or r0 < 0:
        return ''
    if not (0.0 <= fx0 <= 1.0 and 0.0 <= fy0 <= 1.0
            and 0.0 <= fx1 <= 1.0 and 0.0 <= fy1 <= 1.0):
        return ''

    centers_dist = np.hypot((fx1 - fx0) * lx, (fy1 - fy0) * ly)
    area_ratio = 2 * np.pi * r0 ** 2 / (lx * ly)
    text = (f'区域 {lx:g} × {ly:g} m（单元 1 m）；'
            f'两斑块占面积 ≈ {area_ratio * 100:.1f}%'
            f'（中心距 {centers_dist:.1f} m）')
    if r0 > 0:
        t_char = r0 ** 2 / diff
        text += f'；特征扩散时间 r²/d ≈ {t_char:.2e} s（{t_char / 86400:.2f} 天）'
    if 0 < centers_dist < 2 * r0:
        text += '；⚠️ 两斑块重叠（面积占比会高估）'
    text += f'；dt = {dt:g} s 时网格 Fourier 数 d·dt/dx² ≈ {diff * dt:.1e}'
    return text
