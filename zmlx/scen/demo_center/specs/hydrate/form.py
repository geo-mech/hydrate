"""hydrate/form.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水合物成藏：高渗通道'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////7m///7+/v19fXs+P7g7PjI3vLL0Ny5u7yVt9q5r7CYq8KAho2mZGjMKC6NFrsqAAAAoUlEQVR42mNgoBbgvYsGGtAU+DIbgwDP8ppGMIN7A7oCCMWVypUAZnDiUlAWVTCqYFTBqIJRBTRSUERIwewu/GVU////D/Ap4P7///8/fAr8gQr+b8CjYD9IwQc8Ct5TrICgFQQdSdCbBAOKgWv3nAQKI4tQdPOURTXgNyGVKwDM4EBXYNc5EwTmruo5CWb0oivg3g0Ge86cgTB2OzAMJwAAWn3E5rCx2AIAAAAASUVORK5CYII='
# ** tip = '填参数后计算：气源在浮力下向上运移，中部高渗通道成为优先通道'


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(20, 400)),
    'jz': dict(label='z 方向网格数', group='网格', range=(20, 600)),
    'length': dict(label='模型长度', unit='m', group='几何', range=(10, 2000)),
    'height': dict(label='模型高度', unit='m', group='几何', range=(10, 3000)),
    'source_x': dict(label='气源中心 x', unit='m', group='气源', range=(0, 2000)),
    'source_z': dict(label='气源中心 z', unit='m', group='气源', range=(0, 3000)),
    'source_r': dict(label='气源半径', unit='m', group='气源', range=(1, 500)),
    'channel_x': dict(label='通道中心 x', unit='m', group='通道', range=(0, 2000)),
    'channel_width': dict(label='通道宽度', unit='m', group='通道', range=(1, 500)),
    'perm_channel': dict(label='通道渗透率', unit='m²', group='物性', range=(1e-18, 1e-11), style='log'),
    'perm_matrix': dict(label='围岩渗透率', unit='m²', group='物性', range=(1e-18, 1e-11), style='log'),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(1000000.0, 1e+24), style='log'),
    't_surface': dict(label='地表温度', unit='K', group='温压场', range=(250, 350)),
    't_grad': dict(label='地温梯度', unit='K/m', group='温压场', range=(0, 0.2)),
    'p_surface': dict(label='地表压力', unit='Pa', group='温压场', range=(100000.0, 100000000.0), style='log'),
    'p_grad': dict(label='静水压力梯度', unit='Pa/m', group='温压场', range=(1000, 20000)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 10)),
    'step_max': dict(label='最大步数', group='求解', range=(1, 100000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：纵向剖面 + 气源 + 高渗通道.

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``source_x`` /
            ``source_z`` / ``source_r`` / ``channel_x`` / ``channel_width``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')
        L, H = float(options['length']), float(options['height'])
        ax.add_patch(Rectangle((0, 0), L, H, fill=False, edgecolor='gray', lw=1.2))
        cx = float(options['channel_x'])
        cw = float(options['channel_width'])
        ax.add_patch(Rectangle((cx - cw / 2, 0), cw, H, facecolor='#d9e8f5',
                               edgecolor='#4575b4', lw=1.0, alpha=0.7))
        ax.text(cx, H * 0.04, '高渗通道', ha='center', va='bottom', fontsize=8,
                color='#4575b4')
        ax.add_patch(Circle((float(options['source_x']), float(options['source_z'])),
                            float(options['source_r']), facecolor='#e05555',
                            edgecolor='none', alpha=0.7))
        ax.text(float(options['source_x']), float(options['source_z']), '气源',
                ha='center', va='center', fontsize=9, color='white')
        ax.text(L / 2, -H * 0.04, f'{L:g} m × {H:g} m；{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-L * 0.05, L * 1.05)
        ax.set_ylim(-H * 0.1, H * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格分辨率与气源/通道尺度对比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``jx`` / ``jz`` /
            ``source_r`` / ``channel_width``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        L = float(options['length'])
        H = float(options['height'])
        jx = float(options['jx'])
        jz = float(options['jz'])
        sr = float(options['source_r'])
        cw = float(options['channel_width'])
    except (KeyError, TypeError, ValueError):
        return ''
    if L <= 0 or H <= 0 or jx <= 0 or jz <= 0:
        return ''
    return (f'单元 {L / jx:.2f} × {H / jz:.2f} m；气源半径 {sr:g} m '
            f'≈ {sr / (L / jx):.0f} 个单元；通道宽 {cw:g} m')
