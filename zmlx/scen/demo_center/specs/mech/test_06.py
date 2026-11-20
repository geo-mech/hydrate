"""mech/test_06.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '有限元：中心流体压力'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心小区域施加流体压力，看弹性体膨胀变形'


OPTIONS = {
    'x_max': dict(label='半宽 x', unit='m', group='几何', range=(0.05, 50)),
    'y_max': dict(label='半高 y', unit='m', group='几何', range=(0.05, 50)),
    'nx': dict(label='x 网格数', group='网格', range=(5, 300)),
    'ny': dict(label='y 网格数', group='网格', range=(5, 300)),
    'ym': dict(label='杨氏模量', unit='Pa', group='材料', range=(100000.0, 1000000000000.0), style='log'),
    'mu': dict(label='泊松比', group='材料', range=(0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料', range=(100, 10000)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10)),
    'zone': dict(label='加压区半宽', unit='m', group='载荷', range=(0.01, 50)),
    'pressure': dict(label='流体压力', unit='Pa', group='载荷', range=(1, 1000000000.0), style='log'),
    'tol': dict(label='求解容差', group='求解', range=(1e-30, 1e-06), style='log'),
}


def hint(options):
    """给出网格尺寸与加压区占比（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``x_max`` / ``nx`` / ``zone`` / ``pressure``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x_max = float(options['x_max'])
        nx = int(options['nx'])
        zone = float(options['zone'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x_max <= 0 or nx <= 0 or zone <= 0:
        return ''
    return (f'单元尺寸约 {2 * x_max / nx:.3g} m；加压区 |x|,|y| < {zone:g} m，'
            f'压力 {float(options["pressure"]):g} Pa')
