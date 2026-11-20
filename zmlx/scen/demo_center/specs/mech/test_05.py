"""mech/test_05.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '有限元：中心挖空前后位移差'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心区域刚度折减前后各算一次，看位移场的变化量'


OPTIONS = {
    'x_max': dict(label='矩形长度', unit='m', group='几何', range=(0.1, 100)),
    'y_max': dict(label='矩形高度', unit='m', group='几何', range=(0.1, 100)),
    'nx': dict(label='x 网格数', group='网格', range=(5, 400)),
    'ny': dict(label='y 网格数', group='网格', range=(5, 200)),
    'ym': dict(label='原始杨氏模量', unit='Pa', group='材料', range=(100000.0, 1000000000000.0), style='log'),
    'ym_weak': dict(label='弱化区杨氏模量', unit='Pa', group='材料', range=(10000.0, 1000000000000.0), style='log'),
    'mu': dict(label='泊松比', group='材料', range=(0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料', range=(100, 10000)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10)),
    'weak_x0': dict(label='弱化区 x 起点', unit='m', group='弱化区', range=(0, 100)),
    'weak_x1': dict(label='弱化区 x 终点', unit='m', group='弱化区', range=(0, 100)),
    'weak_y0': dict(label='弱化区 y 起点', unit='m', group='弱化区', range=(0, 100)),
    'weak_y1': dict(label='弱化区 y 终点', unit='m', group='弱化区', range=(0, 100)),
    'load': dict(label='节点向下集中力', unit='N', group='载荷', range=(0.001, 1000000000.0), style='log'),
    'tol': dict(label='求解容差', group='求解', range=(1e-30, 1e-06), style='log'),
}


def hint(options):
    """给出弱化区尺寸与刚度折减倍数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``weak_x0`` / ``weak_x1`` / ``weak_y0`` /
            ``weak_y1`` / ``ym`` / ``ym_weak``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        x0 = float(options['weak_x0'])
        x1 = float(options['weak_x1'])
        y0 = float(options['weak_y0'])
        y1 = float(options['weak_y1'])
        ym = float(options['ym'])
        ymw = float(options['ym_weak'])
    except (KeyError, TypeError, ValueError):
        return ''
    if x1 <= x0 or y1 <= y0 or ym <= 0 or ymw <= 0:
        return ''
    return (f'弱化区 {x1 - x0:g} × {y1 - y0:g} m；'
            f'E {ym:g} → {ymw:g} Pa（折减 {ym / ymw:.0f} 倍）')
