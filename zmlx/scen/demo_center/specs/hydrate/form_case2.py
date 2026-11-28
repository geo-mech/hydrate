"""``hydrate/form_case2.py`` 的界面配置。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '水合物成藏：均匀渗透率地层'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+///+/v76+vr39/f09PTu3t7FwMC3t7eutLSwsLCynJx9fX18fHzSTU3QJCQtQ0JGAAAAtklEQVR42mNgoBbgPXsXBZxNQFMQy2KMDEy4F6ApiEHjs6MriEXjcxAyYVTBqIJRBaMKRhXQSoGSAoUmsFZvw69g////j/Ep4Pv37t0/PAoU8t+9e/d+A1YFsUwgBftBCh4AmUwYCnzA5HuggncfsFZJvuUg8P4/EHwHsWrRFXCt3r17906wgp9A1u7VAVhrT36QGxKwSjEpgQDb/3fvfzOCmTgq4Lz//wrwV9FqAQRrcQUSq30AZHiFcinFfuAAAAAASUVORK5CYII='
# ** tip = '填参数后计算：底部圆形气源在浮力下向上运移，均匀低渗地层中的水合物成藏'

OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(10, 400)),
    'jz': dict(label='z 方向网格数', group='网格', range=(10, 600)),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进',
                       range=(1.0, 1000.0)),
    'dt_max_days': dict(label='最大时间步长', unit='天', group='时间推进',
                        range=(0.1, 3650.0)),
    'source_r': dict(label='气源半径', unit='m', group='气源',
                     range=(1.0, 300.0)),
    'perm': dict(label='地层渗透率', unit='m²', group='物性',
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
    """画出**模型设置示意图**：纵向剖面 + 底部圆形气源.

    Args:
        options: 参数字典（至少含 ``source_r`` / ``jx`` / ``jz``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')
        try:
            source_r = float(options['source_r'])
            perm = float(options['perm'])
            jx = int(options['jx'])
            jz = int(options['jz'])
        except (KeyError, TypeError, ValueError):
            source_r, perm, jx, jz = 50.0, 1.0e-15, 50, 100
        ax.add_patch(Rectangle((0, 0), LENGTH, HEIGHT, fill=False,
                               edgecolor='gray', lw=1.2))
        ax.add_patch(Circle((SOURCE_X, SOURCE_Z), source_r,
                            facecolor='#e05555', edgecolor='none', alpha=0.7))
        ax.text(SOURCE_X, SOURCE_Z, '气源', ha='center', va='center',
                fontsize=9, color='white')
        ax.text(LENGTH / 2, -HEIGHT * 0.03,
                f'{LENGTH:g} m × {HEIGHT:g} m；{jx} × {jz} 网格\n'
                f'均匀渗透率 {perm:.2g} m²',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-LENGTH * 0.05, LENGTH * 1.05)
        ax.set_ylim(-HEIGHT * 0.1, HEIGHT * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格分辨率与气源尺度对比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``source_r`` / ``perm``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jz = float(options['jz'])
        source_r = float(options['source_r'])
        perm = float(options['perm'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or source_r <= 0 or perm <= 0:
        return ''
    dx = LENGTH / jx
    dz = HEIGHT / jz
    return (f'单元 {dx:.2f} × {dz:.2f} m；气源半径 {source_r:g} m '
            f'≈ {source_r / dx:.0f} 个单元；渗透率 {perm:.2g} m²')
