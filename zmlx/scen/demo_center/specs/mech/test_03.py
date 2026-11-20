"""mech/test_03.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '有限元动态：应力波传播'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////n+///+/Prz8/Pt7+/t7e3t7ezk7e3r6+zo6Ojk6eva29uIiYpzdHYSMoXA52FbAAAAZklEQVR42mNgGAWjYPABJYpNOENAXuH/O6zgLRNcQWNqKCaYcBahIDDEBRMEIClo3j4TA0xbhKxgWhomGFUAAQuQFGxZhQUsRlKggDWWkRTcxQrg0c1w/wxWcID4JMc0mm9HwcgCAJsh2Bbif1w4AAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：小步长动态推进，看应力波从右侧向固定端传播与反射'


OPTIONS = {
    'x_max': dict(label='矩形长度', unit='m', group='几何', range=(0.1, 100)),
    'y_max': dict(label='矩形高度', unit='m', group='几何', range=(0.1, 100)),
    'nx': dict(label='x 网格数', group='网格', range=(2, 300)),
    'ny': dict(label='y 网格数', group='网格', range=(2, 300)),
    'ym': dict(label='杨氏模量', unit='Pa', group='材料', range=(100000.0, 1000000000000.0), style='log'),
    'mu': dict(label='泊松比', group='材料', range=(0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料', range=(100, 10000)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10)),
    'load': dict(label='右侧载荷', unit='N', group='载荷', range=(1, 1000000000.0), style='log'),
    'load_dir': dict(label='载荷方向', group='载荷'),
    'tol': dict(label='求解容差', group='求解', range=(1e-30, 1e-06), style='log'),
    'dt': dict(label='时间步长', unit='s', group='时间推进', range=(1e-08, 1), style='log'),
    'n_step': dict(label='总步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：矩形 + 左侧固定 + 右侧载荷.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``y_max`` / ``load`` / ``load_dir``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看位移场）')
        ax.axis('off')
        x_max, y_max = float(options['x_max']), float(options['y_max'])
        ax.add_patch(Rectangle((0, 0), x_max, y_max, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        ax.plot([0, 0], [0, y_max], color='#4575b4', lw=4)
        ax.text(0, y_max * 1.04, '左侧固定', ha='left', va='bottom',
                fontsize=9, color='#4575b4')
        direction = str(options['load_dir'])
        dx, dy = {'down': (0, -1), 'up': (0, 1),
                  'left': (-1, 0), 'right': (1, 0)}.get(direction, (0, -1))
        ax.annotate('', xy=(x_max + dx * x_max * 0.1, y_max / 2 + dy * y_max * 0.3),
                    xytext=(x_max, y_max / 2),
                    arrowprops={'arrowstyle': '->', 'color': '#e05555', 'lw': 2})
        ax.text(x_max, y_max * 1.04, f'载荷 {float(options["load"]):g} N',
                ha='right', va='bottom', fontsize=9, color='#e05555')
        ax.text(x_max / 2, -y_max * 0.12,
                f'{x_max:g} m × {y_max:g} m；{int(options["nx"])} × {int(options["ny"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-x_max * 0.12, x_max * 1.2)
        ax.set_ylim(-y_max * 0.3, y_max * 1.2)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格尺寸与载荷方向（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``y_max`` / ``nx`` / ``ny`` /
            ``load`` / ``load_dir``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x_max = float(options['x_max'])
        y_max = float(options['y_max'])
        nx = int(options['nx'])
        ny = int(options['ny'])
        load = float(options['load'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or y_max <= 0 or nx <= 0 or ny <= 0:
        return ''
    return (f'单元尺寸约 {x_max / nx:.3g} × {y_max / ny:.3g} m；'
            f'右侧总载荷 {load:g} N（方向 {options["load_dir"]}）')
