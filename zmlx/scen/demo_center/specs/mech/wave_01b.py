"""mech/wave_01b.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '有限元应力波（圆盘，高级 API）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：xy.create_dyn 建模型，速度冲击看应力波'


OPTIONS = {
    'xx': dict(label='冲击带中心 x', unit='m', group='初始条件', range=(-0.4, 0.4)),
    'half_w': dict(label='冲击带半宽', unit='m', group='初始条件', range=(0.005, 0.2)),
    'y_half': dict(label='冲击带 y 半宽', unit='m', group='初始条件', range=(0.01, 0.5)),
    'v0': dict(label='初速度', group='初始条件', range=(0, 10)),
    'ym': dict(label='杨氏模量', unit='Pa', group='材料', range=(100000.0, 1000000000000.0), style='log'),
    'mu': dict(label='泊松比', group='材料', range=(0, 0.49)),
    'den': dict(label='密度', unit='kg/m³', group='材料', range=(100, 10000)),
    'thickness': dict(label='厚度', unit='m', group='材料', range=(0.01, 10)),
    'dt': dict(label='时间步长', unit='s', group='时间推进', range=(1e-09, 0.001), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def hint(options):
    """给出冲击带范围与总推进时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``xx`` / ``half_w`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        xx = float(options['xx'])
        hw = float(options['half_w'])
        dt = float(options['dt'])
        n = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'冲击带 x ∈ [{xx - hw:.3g}, {xx + hw:.3g}] m；'
            f'总推进 {dt * n:.3g}（{n} × {dt:g}）')
