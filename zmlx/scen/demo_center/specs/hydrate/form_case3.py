"""``hydrate/form_case3.py`` 的界面配置。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '水合物成藏：顶部余弦盖层'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////29vbp6enj4+Pi4uLf3d3d2NjFxsa4uLi0s7PAo6Obm5t/f3/lSkqVUFBwFBRkXd8lAAABE0lEQVR42mNgoBbg2TETBdQkoCmQYQtFBmHSE9AVsBojAxPOBgwTXJCBqyS5CkLT0kLwKUhVYGAQTcWtIIlB89zpBMZUXAqCGM7/B4JvjClYFZiEMvz/DWSx/f/GFIJNgZvA+Y8Q9vsPbNgUBPB/h3H+N5hhUcD9H87h/seEqYDhPZIQ/wdudAXS/B+Quf/V0BXw/Efl/ilAV4AWvTkFGG5ABewTCCjgGFUwqmBUwfBSwLhqGX4Fa+/evYBPAdddIMCnQBekYAEeBWtBCi5gVSANJu/CFWCUUXLlIABWcB3EqkFXwDlz9u6dO98D5e/f2Dl79+zZAlhrT16QCQl4qlc2oPwtvBUw0J8F+KtoJgEGagMAnoCd0t+hDjAAAAAASUVORK5CYII='
# ** tip = '填参数后计算：气体向上运移被拱形盖层阻挡，在盖层下方聚集成藏'

OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(10, 400)),
    'jz': dict(label='z 方向网格数', group='网格', range=(10, 600)),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进',
                       range=(1.0, 1000.0)),
    'dt_max_days': dict(label='最大时间步长', unit='天', group='时间推进',
                        range=(0.1, 3650.0)),
    'source_r': dict(label='气源半径', unit='m', group='气源',
                     range=(1.0, 300.0)),
    'cap_amp': dict(label='盖层振幅', unit='m', group='盖层',
                    range=(1.0, 300.0)),
    'cap_z': dict(label='盖层基准高度', unit='m', group='盖层',
                  range=(50.0, 1000.0)),
    'perm': dict(label='盖层以下渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-11)),
    'porosity_source': dict(label='气源区孔隙度', group='物性',
                            range=(0.01, 0.9)),
    'porosity_matrix': dict(label='围岩孔隙度', group='物性',
                            range=(0.01, 0.9)),
}


# ── 以下常量从 demo 复制，只供界面示意使用 ────────────────────────────
LENGTH = 300.0
HEIGHT = 500.0
SOURCE_X = 150.0
SOURCE_Z = 10.0


def draw_sketch(options):
    """画出**模型设置示意图**：纵向剖面 + 底部气源 + 拱形盖层.

    Args:
        options: 参数字典（至少含 ``source_r`` / ``cap_amp`` / ``cap_z`` /
            ``jx`` / ``jz``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        import numpy as np
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看成藏）')
        ax.axis('off')
        try:
            source_r = float(options['source_r'])
            cap_amp = float(options['cap_amp'])
            cap_z = float(options['cap_z'])
            jx = int(options['jx'])
            jz = int(options['jz'])
        except (KeyError, TypeError, ValueError):
            source_r, cap_amp, cap_z, jx, jz = 50.0, 80.0, 350.0, 50, 100
        ax.add_patch(Rectangle((0, 0), LENGTH, HEIGHT, fill=False,
                               edgecolor='gray', lw=1.2))

        # 余弦盖层：中央最高、两端最低
        vx = np.linspace(LENGTH / 30.0, LENGTH * 29.0 / 30.0, 100)
        vy = np.cos((vx - LENGTH / 2) * np.pi * 0.5 / (LENGTH / 2)) * cap_amp + cap_z
        ax.plot(vx, vy, color='#333333', lw=1.8)
        ax.fill_between(vx, vy, HEIGHT, color='#dddddd', alpha=0.6)
        ax.text(LENGTH / 2, cap_z + cap_amp * 0.45, '盖层（不渗透）',
                ha='center', va='bottom', fontsize=8, color='#333333')

        ax.add_patch(Circle((SOURCE_X, SOURCE_Z), source_r,
                            facecolor='#e05555', edgecolor='none', alpha=0.7))
        ax.text(SOURCE_X, SOURCE_Z, '气源', ha='center', va='center',
                fontsize=9, color='white')
        ax.text(LENGTH / 2, -HEIGHT * 0.03,
                f'{LENGTH:g} m × {HEIGHT:g} m；{jx} × {jz} 网格\n'
                f'盖层 {cap_z:g} ~ {cap_z + cap_amp:g} m',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-LENGTH * 0.05, LENGTH * 1.05)
        ax.set_ylim(-HEIGHT * 0.1, HEIGHT * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出盖层高度范围与网格分辨率（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``cap_amp`` / ``cap_z`` /
            ``source_r``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jz = float(options['jz'])
        cap_amp = float(options['cap_amp'])
        cap_z = float(options['cap_z'])
        source_r = float(options['source_r'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or cap_amp <= 0 or cap_z <= 0 or source_r <= 0:
        return ''
    dx = LENGTH / jx
    dz = HEIGHT / jz
    return (f'盖层高度 {cap_z:g} ~ {cap_z + cap_amp:g} m；'
            f'单元 {dx:.2f} × {dz:.2f} m；气源半径 {source_r:g} m')
