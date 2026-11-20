"""flow_dy/dyn_1d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '一维压力波传递（1D）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////+///S5/zL3vLK4PjJ3O/J3O7C5Pruubnzra31rK30rKz6pqa7jo5/g4d6gIWLphLqAAAAWElEQVR42mNgGAWjYBRgAYyEFFh2QMH8d+jgH1hBzxkoWO6CDvQhCmZCwOzpxuhAD6Jg9m4w2DM9FA2E6RNQEDoUFIQRGw5rCIRk/zuc4N9oUh4Fo4A2AAAewLPZsnlAVwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左侧一段高压、右侧低压，看压力波如何传播并震荡'


OPTIONS = {
    'n_cell': dict(label='单元数', group='网格', range=(3, 500)),
    'n_high': dict(label='左侧高压单元数', group='初始条件', range=(0, 500)),
    'p_high': dict(label='高压段压力', group='初始条件'),
    'p_low': dict(label='低压段压力', group='初始条件'),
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
    """画出**模型设置示意图**：一维链 + 左侧高压段.

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``n_high`` / ``p_high`` / ``p_low``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力波传播）')
        ax.axis('off')
        n = max(int(options['n_cell']), 2)
        n_high = max(0, min(int(options['n_high']), n))
        frac = n_high / n
        ax.add_patch(Rectangle((0.05, 0.4), 0.9, 0.2, facecolor='#dbe7f3',
                               edgecolor='gray'))
        if frac > 0:
            ax.add_patch(Rectangle((0.05, 0.4), 0.9 * frac, 0.2,
                                   facecolor='#f6c9c9', edgecolor='none'))
        ax.text(0.05 + 0.9 * frac / 2, 0.5, f'{n_high} 个\n{float(options["p_high"]):g}',
                ha='center', va='center', fontsize=9, color='#a03030')
        ax.text(0.05 + 0.9 * (frac + 1) / 2, 0.5, f'{n - n_high} 个\n{float(options["p_low"]):g}',
                ha='center', va='center', fontsize=9, color='#4575b4')
        ax.annotate('', xy=(0.92, 0.3), xytext=(0.08, 0.3),
                    arrowprops={'arrowstyle': '->', 'color': '#888888'})
        ax.text(0.5, 0.22, '压力波向右传播并震荡', ha='center', va='top',
                fontsize=9, color='gray')
        ax.text(0.5, 0.1, f'{n} 个单元，dt = {float(options["dt"]):g}，'
                          f'{int(options["n_step"])} 步',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

    return on_figure


def hint(options):
    """给出总模拟时间与总单元数（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``n_cell`` / ``dt`` / ``n_step``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n_cell = int(options['n_cell'])
        dt = float(options['dt'])
        n_step = int(options['n_step'])
    except (KeyError, TypeError, ValueError):
        return ''
    return (f'{n_cell} 个单元、{n_cell - 1} 个连接面；'
            f'总模拟时间 {dt * n_step:g}（{n_step} 步 × {dt:g}）')
