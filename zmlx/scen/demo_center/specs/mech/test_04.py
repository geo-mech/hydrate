"""mech/test_04.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '有限元：顶部局部分布载荷'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左右铰支、底部滑动，顶部中间一段受均布压力'


OPTIONS = {
    'x_max': dict(label='矩形长度', unit='m', group='几何', range=(0.1, 100)),
    'y_max': dict(label='矩形高度', unit='m', group='几何', range=(0.1, 100)),
    'nx': dict(label='x 网格数', group='网格', range=(5, 400)),
    'ny': dict(label='y 网格数', group='网格', range=(5, 200)),
    'ym': dict(label='杨氏模量', unit='Pa', group='材料', range=(100000.0, 1000000000000.0), style='log'),
    'mu': dict(label='泊松比', group='材料', range=(0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料', range=(100, 10000)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10)),
    'load_x0': dict(label='加载起点 x', unit='m', group='载荷', range=(0, 100)),
    'load_x1': dict(label='加载终点 x', unit='m', group='载荷', range=(0, 100)),
    'pressure': dict(label='顶部压力', unit='Pa', group='载荷', range=(1, 1000000000.0), style='log'),
    'tol': dict(label='求解容差', group='求解', range=(1e-30, 1e-06), style='log'),
}


def hint(options):
    """给出网格尺寸与顶部加载范围（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``nx`` / ``load_x0`` /
            ``load_x1`` / ``pressure``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x_max = float(options['x_max'])
        nx = int(options['nx'])
        x0 = float(options['load_x0'])
        x1 = float(options['load_x1'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or nx <= 0 or x1 <= x0:
        return ''
    return (f'单元宽度约 {x_max / nx:.3g} m；顶部加载 x ∈ [{x0:g}, {x1:g}] m '
            f'（{x1 - x0:g} m），压强 {float(options["pressure"]):g} Pa')
