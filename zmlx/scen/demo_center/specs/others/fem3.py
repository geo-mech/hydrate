"""others/fem3.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '三维有限元：中心圆柱力偶'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////0///s9/zr8vnr8vjp7vbp6vPj6vPZ4u/G2e7d1OC4pr1mkchljsM9X6ApP4jv8kq1AAAA2ElEQVR42mNgoAvg/I8DTIAq4H0wowML6OS7AFXAc0AAm8GMPAdgCi6UhmIB4bwIBSUuWID7qIJBrsAtFb+CUEWhUHwKXAWldwmF4FEQtH71rl2ieBQY7hYU3L8oBLcCaUW3NKmFuBUE5QONT9ymilNB4GoxoILdojgVOKmJABXswm2Cs3xSipvSRtxucJPeKGwovTEFty+UshdKrRbCF5LSv/cvNMEXF4ZChqp4I8stWDVkNFUPdwXt5VhABULBAezVBKIw//fvHRbw/j1c40wcgGEU0BMAADiHrYQaYPRSAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：薄块体中心圆柱区域内施加垂直力偶，共轭梯度法求位移场'

OPTIONS = {
    'n_div': dict(label='y / z 方向剖分数', group='网格', range=(4, 80)),
    'load': dict(label='力偶幅值', unit='N', group='载荷',
                 style='log', range=(1e-4, 1e4)),
    'load_radius': dict(label='加载圆柱半径', unit='m', group='载荷',
                        range=(1.0, 45.0)),
    'tolerance': dict(label='共轭梯度容差', group='求解',
                      style='log', range=(1e-30, 1e-6)),
    'dt': dict(label='时间步长', unit='s', group='求解',
               style='log', range=(1e-2, 1e6)),
    'n_step': dict(label='求解步数', group='求解', range=(1, 20)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：薄块体的 y-z 剖面 + 中心圆柱加载区.

    Args:
        options: 参数字典（至少含 ``n_div`` / ``load`` / ``load_radius``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意：y-z 剖面（点「开始计算」查看位移场）')
        ax.axis('off')

        ax.add_patch(Rectangle((-50, -50), 100, 100, facecolor='#eef2f6',
                               edgecolor='#4575b4', lw=1.6))
        radius = float(options['load_radius'])
        ax.add_patch(Circle((0, 0), radius, fill=False, edgecolor='#e05555',
                            lw=1.4, ls='--'))
        ax.text(radius * 0.7, radius * 0.7, f'r = {radius:g} m',
                ha='left', va='bottom', fontsize=8, color='#e05555')
        # 力偶：下端向下、上端向上
        ax.annotate('', xy=(0, -30), xytext=(0, -6),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555',
                                'lw': 1.8})
        ax.annotate('', xy=(0, 30), xytext=(0, 6),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555',
                                'lw': 1.8})
        ax.text(4, 0, f'力偶 ±{float(options["load"]):g} N（垂直方向）',
                ha='left', va='center', fontsize=8, color='#e05555')
        n_div = int(options['n_div'])
        ax.text(0, -58,
                f'100 m × 100 m × 1 m（x 方向 1 m 厚）；'
                f'{n_div + 1} × {n_div + 1} 节点/层 × 2 层',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_xlim(-55, 55)
        ax.set_ylim(-72, 55)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出节点数 / 自由度数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_div`` / ``load`` / ``load_radius`` /
            ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n_div = int(options['n_div'])
        load = float(options['load'])
        load_radius = float(options['load_radius'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n_div < 2 or load == 0 or load_radius <= 0 or n_step < 1:
        return ''
    n_layer = n_div + 1
    n_node = 2 * n_layer * n_layer
    return (f'{n_layer} × {n_layer} 节点/层 × 2 层 = {n_node} 个节点，'
            f'{3 * n_node} 个自由度；力偶 ±{load:g} N（r = {load_radius:g} m），'
            f'共求解 {n_step} 步')
