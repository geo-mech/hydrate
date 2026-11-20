"""mech/test_03b.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '有限元动态（高级 API）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：xy.create_dyn 建模型，小步长动态推进看应力波'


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
    'dt': dict(label='时间步长', unit='s', group='时间推进', range=(1e-08, 1), style='log'),
    'n_step': dict(label='总步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def hint(options):
    """给出网格尺寸与载荷（纯提示，不参与计算）.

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
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or y_max <= 0 or nx <= 0 or ny <= 0:
        return ''
    return (f'单元尺寸约 {x_max / nx:.3g} × {y_max / ny:.3g} m；'
            f'右侧载荷 {float(options["load"]):g} N（{options["load_dir"]}）')
