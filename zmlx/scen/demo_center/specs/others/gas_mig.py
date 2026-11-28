"""``others/gas_mig.py`` 的界面配置（纵向二维气体运移成藏）。

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = '气体运移成藏：深部气藏 + 高渗通道'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX//////9Tz///w9vjr9v/r9P/r9P7r9Pzp9P/28d/p8fv/7r/j7/ujpb1CTYlHK2xtO6UeAAAAz0lEQVR42mNgoBfgfYcBHqAoYL93FxW8vXsB1Qg+CMUoKABhPEC3Yx3PGRA4vXsPmD7wBl2BHU8aEKRW797eBmIceIWuoA6sIGNUwaiCUQXDVcFqwV14FSxRFBTywqMgS+n+/79Ky3ArSNL/f/f/Jy3cCoru3/1/9y9uBVk6f4FW3D+0DJeCHN2/////v3/pGB4FIBPwKsBvAkE3pC0C+eK/Oh5vEgoHSEiW4Y2L3bjiAlqY445NgtUBoQqFCaNKOnsAtVL7h16nvX/AMJIAAKvH6ORC9jMNAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：深部气藏在浮力下沿中心高渗通道向上运移，看聚集位置与饱和度'

import math

OPTIONS = {
    'jx': dict(label='x 方向网格节点数', group='网格', range=(10, 500)),
    'jz': dict(label='z 方向网格节点数', group='网格', range=(10, 800)),
    'length': dict(label='x 方向长度', unit='m', group='几何', range=(10, 2000)),
    'height': dict(label='z 方向高度', unit='m', group='几何', range=(10, 3000)),
    'source_x': dict(label='气藏中心 x', unit='m', group='气藏', range=(0, 2000)),
    'source_z': dict(label='气藏中心 z', unit='m', group='气藏', range=(-3000, 0)),
    'source_r': dict(label='气藏半径', unit='m', group='气藏', range=(1.0, 500.0)),
    'channel_x': dict(label='高渗通道中心 x', unit='m', group='高渗通道',
                      range=(0, 2000)),
    'channel_w': dict(label='高渗通道半宽', unit='m', group='高渗通道',
                      range=(0.0, 500.0)),
    'perm': dict(label='基质渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-12)),
    'channel_perm': dict(label='通道渗透率', unit='m²', group='物性',
                         style='log', range=(1.0e-18, 1.0e-11)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性',
                      range=(0.1, 10.0)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性',
                 style='log', range=(1.0e4, 1.0e8)),
    'denc_bound': dict(label='边界体积热容', unit='J/(m³·K)', group='物性',
                       style='log', range=(1.0e6, 1.0e24)),
    't_surface': dict(label='地表温度', unit='K', group='温压场',
                      range=(250.0, 350.0)),
    't_grad': dict(label='地温梯度', unit='K/m', group='温压场', range=(0.0, 0.2)),
    'p_surface': dict(label='地表压力', unit='Pa', group='温压场',
                      style='log', range=(1.0e5, 1.0e8)),
    'p_grad': dict(label='静水压力梯度', unit='Pa/m', group='温压场',
                   range=(1000.0, 20000.0)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进',
                   style='log', range=(1000.0, 1000000000.0)),
    'step_max': dict(label='最大步数', unit='步', group='时间推进',
                     range=(1, 100000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：300m×500m 纵向剖面 + 深部气藏 + 中心高渗通道.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``source_x`` /
            ``source_z`` / ``source_r`` / ``channel_x`` / ``channel_w``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看运移成藏）')
        ax.axis('off')

        length = float(options['length'])
        height = float(options['height'])
        sx = float(options['source_x'])
        sz = float(options['source_z']) + height  # 画图时把 z ∈ [-height, 0] 抬到 [0, height]
        sr = float(options['source_r'])
        cx = float(options['channel_x'])
        cw = float(options['channel_w'])

        ax.add_patch(Rectangle((0, 0), length, height, facecolor='#eef4fa',
                               edgecolor='#4575b4', lw=1.5))
        # 中心高渗通道（总宽 2 × channel_w）
        if cw > 0:
            ax.add_patch(Rectangle((cx - cw, 0), 2 * cw, height,
                                   facecolor='#fdf1d6', edgecolor='none',
                                   alpha=0.9))
            ax.text(cx, height * 0.5, f'高渗通道\n半宽 {cw:g} m', ha='center',
                    va='center', fontsize=8, color='#a06a10')
        # 深部气藏
        ax.add_patch(Circle((sx, sz), sr, facecolor='#e05555', edgecolor='#a03030',
                            lw=1.0, alpha=0.65))
        ax.text(sx, sz, 'CH4 气藏', ha='center', va='center', fontsize=8,
                color='white')
        # 浮力方向
        ax.annotate('', xy=(length * 0.93, height * 0.82),
                    xytext=(length * 0.93, height * 0.22),
                    arrowprops={'arrowstyle': '->', 'color': '#555555', 'lw': 2.0})
        ax.text(length * 0.95, height * 0.5, '浮力', ha='left', va='center',
                fontsize=9, color='#555555')
        # 顶 / 底边界（大热容 = 定温）
        ax.axhline(height, color='#2b6cb0', lw=2)
        ax.axhline(0, color='#2b6cb0', lw=2)

        ax.text(length / 2, -height * 0.04,
                f'{length:g} m × {height:g} m；{int(options["jx"])} × '
                f'{int(options["jz"])} 网格节点；气藏 r = {sr:g} m',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-length * 0.05, length * 1.12)
        ax.set_ylim(-height * 0.12, height * 1.04)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出单元尺寸、通道宽度与气藏体积占比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``length`` / ``height`` /
            ``source_r`` / ``channel_w`` / ``channel_perm`` / ``perm``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = int(options['jx'])
        jz = int(options['jz'])
        length = float(options['length'])
        height = float(options['height'])
        sr = float(options['source_r'])
        cw = float(options['channel_w'])
        perm = float(options['perm'])
        channel_perm = float(options['channel_perm'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx < 2 or jz < 2 or length <= 0 or height <= 0 or sr <= 0:
        return ''
    dx, dz = length / (jx - 1), height / (jz - 1)
    text = (f'单元 {dx:.1f} × {dz:.1f} m；气藏半径 ≈ {sr / dx:.0f} 个单元；'
            f'气藏占剖面面积 {min(math.pi * sr ** 2 / (length * height), 1.0) * 100:.2f}%')
    if perm > 0:
        text += f'；通道 / 基质渗透率比 = {channel_perm / perm:.3g}'
    if cw > 0:
        text += f'；通道宽 {2 * cw:g} m ≈ {2 * cw / dx:.1f} 个单元'
    return text
