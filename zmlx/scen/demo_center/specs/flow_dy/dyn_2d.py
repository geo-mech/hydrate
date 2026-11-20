"""flow_dy/dyn_2d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '二维压力波扩散（2D）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////zs///q9/rY9P/V5frS5frS5fnJ5frR4/bO4vXr0tr9tbW8pal+aGt0TFEX6K9eAAABQklEQVR42mNgoAu4iwtcgCr4i0vBB4g84wMl7EDhIVTBp1XYwaKPMAXLy7GCUQVDWsGsVdPxKahc6uLithyPgiUqa+8uUVmOU8E0rff///9/oYlLQaXL+zu7d+95fyUdh4JS/997zpw5s+efGw4FU/6B5M+c2f9kOlYFVbq/wfJnTv/1xKqgxP8MFJx3x6pg0b09UAX7r0zHpmDJH5gJex8tx6YgBK7gzBdsJlR6/UYoCCdHQbkHkhVYfTEFrmDPF6yOXPQO7s1LWBVMWQ9TcN4Ve1DrvYYFtRb2yEr5AzFi75d0HLHZfxtswHsX7LFZXuXx//Tu3bvPf/HEleSW+P5/e/b9X4QB6AoqJ3nde3cLSR4jVVdNcVJymYUv41SuWrVy6Gb/RyEuWEEQrDr4jKM6WAw1geHff+zg3weGUUA0AABWsxPvCeFG8AAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左下角圆形高压区向四周扩散，看压力波的环状传播与震荡'


import numpy as np


OPTIONS = {
    'jx': dict(label='x 方向网格数', group='网格', range=(5, 300)),
    'jy': dict(label='y 方向网格数', group='网格', range=(5, 300)),
    'p_high': dict(label='高压区压力', group='初始条件'),
    'p_low': dict(label='背景压力', group='初始条件'),
    'cx': dict(label='高压区中心 x', group='初始条件', range=(0, 1)),
    'cy': dict(label='高压区中心 y', group='初始条件', range=(0, 1)),
    'radius': dict(label='高压区半径', group='初始条件', range=(0, 1)),
    'v': dict(label='单元参考体积', group='孔隙', range=(0.01, 1000)),
    'dv': dict(label='体积变化量', group='孔隙', range=(1e-06, 10)),
    'cond': dict(label='传导系数', group='连接面', range=(0.0001, 10000.0), style='log'),
    'k': dict(label='弹性系数', group='连接面', range=(0.0001, 10000.0), style='log'),
    's': dict(label='惯性系数', group='连接面', range=(0.0001, 10000.0), style='log'),
    'dt': dict(label='时间步长', group='时间推进', range=(0.0001, 10), style='log'),
    'n_step': dict(label='迭代步数', group='时间推进', range=(1, 100000)),
    'show_every': dict(label='绘图间隔', unit='步', group='时间推进', range=(1, 1000)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：单位正方形 + 左下角的圆形高压区.

    Args:
        options: 参数字典（至少含 ``cx`` / ``cy`` / ``radius`` / ``p_high`` / ``p_low``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力波扩散）')
        ax.axis('off')
        ax.add_patch(Rectangle((0, 0), 1, 1, facecolor='#dbe7f3',
                               edgecolor='gray', lw=1.5))
        cx, cy = float(options['cx']), float(options['cy'])
        r = float(options['radius'])
        if r > 0:
            ax.add_patch(Circle((cx, cy), r, facecolor='#f6c9c9',
                                edgecolor='#a03030', lw=1.0))
            ax.text(cx, cy, f'{float(options["p_high"]):g}', ha='center',
                    va='center', fontsize=10, color='#a03030')
        ax.text(0.95, 0.95, f'背景 {float(options["p_low"]):g}', ha='right',
                va='top', fontsize=9, color='#4575b4')
        ax.text(0.5, -0.06, f'{int(options["jx"])} × {int(options["jy"])} 网格；'
                            f'dt = {float(options["dt"]):g}，{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.05, 1.05)
        ax.set_ylim(-0.16, 1.05)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出高压区占面积比与总模拟时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``radius`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        r = float(options['radius'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    if r < 0:
        return ''
    return (f'高压区占面积 {np.pi * r * r * 100:.1f}%；'
            f'总模拟时间 {dt * n_step:g}')
