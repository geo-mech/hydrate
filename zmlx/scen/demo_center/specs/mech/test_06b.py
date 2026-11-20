"""``mech/test_06b.py`` 的界面配置（从 demo 顶层迁出）.

参数默认值仍在 demo 的 ``main`` 签名里；本文件只描述「怎么显示」与 ``hint`` 钩子。
"""

# ** caption = '有限元：中心流体压力（高级 API）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：xy.create_dyn 建模型，中心区域加压看膨胀变形'

OPTIONS = {
    'x_max': dict(label='半宽 x', unit='m', group='几何', range=(0.05, 50.0)),
    'y_max': dict(label='半高 y', unit='m', group='几何', range=(0.05, 50.0)),
    'nx': dict(label='x 网格数', group='网格', range=(5, 300)),
    'ny': dict(label='y 网格数', group='网格', range=(5, 300)),
    'ym': dict(label='杨氏模量', unit='Pa', group='材料',
               style='log', range=(1.0e5, 1.0e12)),
    'mu': dict(label='泊松比', group='材料', range=(0.0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料', range=(100.0, 10000.0)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10.0)),
    'zone': dict(label='加压区半宽', unit='m', group='载荷', range=(0.01, 50.0)),
    'pressure': dict(label='流体压力', unit='Pa', group='载荷',
                     style='log', range=(1.0, 1.0e9)),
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
