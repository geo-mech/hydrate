"""``flow_2ph/capillary.py`` 的界面配置（从 demo 顶层迁出）.

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与两个可选钩子。
"""

# ** caption = '毛管压力渗吸（五种岩性）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+///w7e331dXWubmxsrL5q6v3pqb0pqaxq6vyn5+impqWl5fpgYF8cHCqKirQzD89AAABgElEQVR42mNgoAfg3H0GAXYjcU7vUQAr0IuciQDRU5E4cQcgCpCN40XmsGzAVMCGYjkhE1gPEDCBddQE3CYoEFDARMAElvtXBJgEcCuw/3/r//8fdxfhUsD/i4El2fZ/8t0FOBT8Z2C+VdVm+9fsrgJWBfwXGGzTOrqa7y/LuoBVwX8GhusdHR1dtp/b1mJTwPSBgeMaUEHH4v9WuQZYFABt4M0AKVi23qL9AjYFDAy2YAVd9teWXcKiwJ6BYRVUweflV7Ckan8GhlsdYAW2n5JbkE1IX3bt2rXLl6GeACn4e/duGVBsLTTjKBuBgMF9hILvd++CBK1Rc5Y+khvSFmP3hS+qLzgxwkEWbzgwf2DgWgYLSQf8cdGxFntsLgAFZdfi/mXtF7Gnh78MLLeqlgHTw1oFHCnqCwNbstX/xWsX4kqT/f+XvP//fe1i3Kla9/9fA2EF2uZNyhVwDQIT2AdbKcdJbI3jGooAsVOROH4QE7iRKr0zp5E5exQYhgkAACVLBQWpJkTjAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：中心泥岩含气、外围四种砂岩含水，看毛管力驱动的气-水渗吸'

import numpy as np

OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(10, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(10, 300)),
    'radius_mud': dict(label='泥岩半径', unit='m', group='几何', range=(0.0, 50.0)),
    'radius_gas': dict(label='含气区半径', unit='m', group='几何', range=(0.0, 50.0)),
    'gas_x': dict(label='含气区中心 x', unit='m', group='几何', range=(-50.0, 50.0)),
    's_gas': dict(label='含气区气饱和度', group='初始条件', range=(0.0, 1.0)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性',
                         style='log', range=(1.0e7, 1.0e10)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1.0e-18, 1.0e-12)),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250.0, 400.0)),
    'p_init': dict(label='初始压力', unit='Pa', group='物性',
                   style='log', range=(1.0e5, 1.0e8)),
    'gas_den': dict(label='气相密度', unit='kg/m³', group='流体', range=(1.0, 1000.0)),
    'gas_vis': dict(label='气相粘度', unit='Pa·s', group='流体',
                    style='log', range=(1.0e-6, 1.0)),
    'water_den': dict(label='水相密度', unit='kg/m³', group='流体', range=(500.0, 1500.0)),
    'water_vis': dict(label='水相粘度', unit='Pa·s', group='流体',
                      style='log', range=(1.0e-6, 1.0)),
    'step_max': dict(label='迭代步数', unit='步', group='时间推进', range=(1, 5000)),
    'dt': dict(label='时间步长', unit='s', group='时间推进',
               style='log', range=(1.0e2, 1.0e8)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 中心泥岩圆 + 四个砂岩象限.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius_mud`` /
            ``radius_gas`` / ``gas_x``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看毛管渗吸）')
        ax.axis('off')

        lx = 100.0  # 区域固定 100 m × 100 m（x/y 方向 -50~50）
        ax.add_patch(Rectangle((-lx / 2, -lx / 2), lx, lx, fill=False,
                               edgecolor='gray', lw=1.5))
        rm = float(options['radius_mud'])
        rg = float(options['radius_gas'])
        gx = float(options['gas_x'])
        ax.add_patch(Circle((0, 0), rm, fill=False, edgecolor='#a03030', lw=1.5))
        ax.text(0, 0, 'mud', ha='center', va='center', fontsize=9)
        if rg > 0:
            ax.add_patch(Circle((gx, 0), rg, facecolor='#e05555',
                                edgecolor='#a03030', lw=1.0, alpha=0.35))
        # 四个象限的分隔线
        for xs, ys in (([0, 0], [rm, lx / 2]), ([0, 0], [-rm, -lx / 2]),
                       ([rm, lx / 2], [0, 0]), ([-rm, -lx / 2], [0, 0])):
            ax.plot(xs, ys, 'r--', lw=0.8)
        for tx, ty, name in ((-30, -30, 'sand_J'), (-30, 30, 'sand_K'),
                             (30, -30, 'sand_P'), (30, 30, 'sand_T')):
            ax.text(tx, ty, name, ha='center', va='center', fontsize=9)
        ax.text(0, -lx * 0.55,
                f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                f'泥岩 r = {rm:g} m；含气区 r = {rg:g} m（中心 x = {gx:g} m）',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-lx * 0.55, lx * 0.55)
        ax.set_ylim(-lx * 0.6, lx * 0.55)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出网格分辨率与含气区占比.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jy`` / ``radius_gas``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jy = float(options['jy'])
        rg = float(options['radius_gas'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jy <= 0 or rg < 0:
        return ''
    dx, dy = 100.0 / jx, 100.0 / jy
    text = f'单元尺寸 {dx:g} × {dy:g} m；含气区半径 {rg:g} m ≈ {rg / dx:.1f} 个单元'
    if rg > 0:
        text += f'；含气区占面积 {np.pi * rg ** 2 / 10000 * 100:.1f}%'
    return text
