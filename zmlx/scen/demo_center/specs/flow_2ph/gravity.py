"""flow_2ph/gravity.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '气-水重力分异'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////7///z+/7s9Pvr8/zp8ffo8Pvo8Pfn8Pfr6urf3tvByNGmpaWNlJ2FjJKAg4O4EwJnAAAAZUlEQVR42mNgoBKQf/8fBbyfgKZgPpsLMnDjW4CmYB6zEjJQ5sVQwIFiggemAnZjZGA+qmBUwaiCUQWjCkamAlYUBaZYKpTwciQQgaFgLiMKl5EHXcH81btRwHp0BTxn0ADD8AIAck4GUiIywYYAAAAASUVORK5CYII='
# ** tip = '填参数后计算：初始均匀混合的气与水在重力下分离，看 100 年后的分层'


OPTIONS = {
    'jx': dict(label='水平网格数', group='网格', range=(5, 200)),
    'jz': dict(label='垂直网格数', group='网格', range=(5, 300)),
    'length': dict(label='水平长度', unit='m', group='几何', range=(10, 2000)),
    'height': dict(label='垂直高度', unit='m', group='几何', range=(10, 3000)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'p_init': dict(label='初始压力', unit='Pa', group='物性', range=(100000.0, 100000000.0), style='log'),
    'temperature': dict(label='温度', unit='K', group='物性', range=(250, 400)),
    'heat_cond': dict(label='热传导系数', unit='W/(m·K)', group='物性', range=(0.1, 10)),
    'denc': dict(label='体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    's_ch4': dict(label='初始 CH4 饱和度', group='初始条件', range=(0, 1)),
    'time_years': dict(label='模拟时长', unit='年', group='时间推进', range=(0.1, 1000)),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 初始气/水分布 + 重力方向.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``height`` / ``s_ch4`` / ``gravity_z``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看重力分异）')
        ax.axis('off')

        length = float(options['length'])
        height = float(options['height'])
        s_ch4 = float(options['s_ch4'])
        gz = float(options['gravity_z'])
        ax.add_patch(Rectangle((0, 0), length, height, fill=False,
                               edgecolor='gray', lw=1.5))
        # 初始：上下同色（均匀混合），用一条标注说明
        ax.add_patch(Rectangle((0, 0), length, height, facecolor='#e8f0f8',
                               edgecolor='none', alpha=0.6))
        ax.text(length / 2, height * 0.5,
                f'初始：CH4 = {s_ch4:g}，H2O = {1 - s_ch4:g}\n（均匀混合）',
                ha='center', va='center', fontsize=10, color='#333333')
        if gz != 0:
            ax.annotate('', xy=(length * 0.9, height * 0.12),
                        xytext=(length * 0.9, height * 0.88),
                        arrowprops={'arrowstyle': '->', 'color': '#555555',
                                    'lw': 2.0})
            ax.text(length * 0.94, height * 0.5, f'g = {gz:g}\n' +
                    r'$\mathrm{m/s^2}$', ha='left', va='center', fontsize=9,
                    color='#555555')
        ax.text(length / 2, -height * 0.04,
                f'{length:g} m × {height:g} m；{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.05, length * 1.18)
        ax.set_ylim(-height * 0.1, height * 1.02)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出网格分辨率与初始气水体积比.

    Args:
        options: 参数字典（至少含 ``jx`` / ``jz`` / ``length`` / ``height`` /
            ``s_ch4``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        jx = float(options['jx'])
        jz = float(options['jz'])
        length = float(options['length'])
        height = float(options['height'])
        s_ch4 = float(options['s_ch4'])
    except (KeyError, TypeError, ValueError):
        return ''
    if jx <= 0 or jz <= 0 or length <= 0 or height <= 0 or not 0 <= s_ch4 <= 1:
        return ''
    return (f'水平单元 {length / jx:.1f} m，垂直单元 {height / jz:.1f} m；'
            f'初始气体占孔隙体积 {s_ch4 * 100:.1f}%')
