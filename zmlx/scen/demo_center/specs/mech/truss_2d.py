"""mech/truss_2d.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '二维桁架：静力与动力'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////z6///0+v3T3OajutiHrdt+lrZLfLkYU6AsN0QAMpICGYIBB2gAAGEAAACHXVHkAAABYklEQVR42u1TPUvDUBQ9tqlNmsTqP+hPyOIgInRxLHXwYwno0rcItpMgFdpFxMmAi8XBDu5msUWCNCAdhYDdNOgv0A7Sait93hejixRcXCQH3uW888593HsfD4gQ4V9iQoTpH2Tm9zdUDCDxQiRfAmJ9Iuk6Bf5t4EPfb/Er/+6L3D+/+/4Nz4bnccGmRGKLEuURkWJXyEZoUJkF7MwDku0Cmkr2631AYXZoWMAt0NE2oJZqQC1pY9LNhXKAYxwgaSdc5EgktQNtSS0F8mcJHnRDz6KNJpSqbKEME5IXyIFBsSBbZcCUPDKTqGfbQFOpihOBXVreRQzaXDWDxiZi8pGLjKnTSNpiqolXCltUcPyJiP4ouqU+lJ7oVswrnT9xLh+GjuNwWqcj2vE3IpxI/4wMa6k9xio9xhjfZqzYZ6zASVkfrLJCN0WGwWF93BtJg3MqYnbFGPuKi8vRX4gQ4U/wAZmMexb/emfUAAAAAElFTkSuQmCC'
# ** tip = '填参数后计算：Warren 桁架的轴力/变形，以及跨中脉冲下的位移与轴力时程'


OPTIONS = {
    'span': dict(label='跨度', unit='m', group='几何', range=(2.0, 100.0)),
    'height': dict(label='桁架高度', unit='m', group='几何', range=(0.2, 30.0)),
    'n_panel': dict(label='节间数', group='几何', range=(2, 20)),
    'e_mod': dict(label='弹性模量', unit='Pa', group='材料',
                  style='log', range=(1.0e9, 1.0e12)),
    'area': dict(label='杆件截面积', unit='m²', group='材料',
                 style='log', range=(1.0e-5, 0.1)),
    'density': dict(label='密度', unit='kg/m³', group='材料',
                    range=(1000.0, 20000.0)),
    'load': dict(label='桥面总载荷', unit='N', group='载荷',
                 style='log', range=(1.0e3, 1.0e7)),
    'dt': dict(label='时间步长', unit='s', group='动力',
               style='log', range=(1.0e-6, 1.0e-2)),
    'n_step': dict(label='动力步数', group='动力', range=(10, 20000)),
    'damping': dict(label='每步阻尼比例', group='动力', range=(0.0, 0.05)),
    'pulse_ratio': dict(label='脉冲幅值 / 总载荷', group='动力', range=(0.0, 5.0)),
    'pulse_time': dict(label='脉冲时长', unit='s', group='动力',
                       range=(0.0, 1.0)),
    'show_every': dict(label='绘图间隔', unit='步', group='输出',
                       range=(1, 5000)),
}


# ── 以下常量 / 辅助函数从 demo 复制，只供界面示意使用 ──
def _truss_nodes(span, height, n_panel):
    """Warren 桁架的节点坐标（与 demo 的 build_truss 一致，只是示意用）."""
    dx = span / n_panel
    nodes = [(i * dx, 0.0) for i in range(n_panel + 1)]
    nodes += [(dx * (i + 0.5), height) for i in range(n_panel)]
    return nodes, dx


def _truss_members(n_panel):
    """杆件连接表（下弦 → 上弦 → 斜杆）."""
    n_bot = n_panel + 1
    members = [(i, i + 1) for i in range(n_panel)]
    members += [(n_bot + i, n_bot + i + 1) for i in range(n_panel - 1)]
    for i in range(n_panel):
        members.append((i, n_bot + i))
        members.append((n_bot + i, i + 1))
    return members


def draw_sketch(options):
    """画出**模型示意图**：Warren 桁架 + 铰支/滚动 + 桥面载荷.

    Args:
        options: 参数字典（至少含 ``span`` / ``height`` / ``n_panel``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看结果）')
        ax.axis('off')

        span = float(options['span'])
        height = float(options['height'])
        n_panel = int(options['n_panel'])
        if span <= 0 or height <= 0 or n_panel < 2:
            return
        nodes, dx = _truss_nodes(span, height, n_panel)
        members = _truss_members(n_panel)

        for (i, j) in members:
            ax.plot([nodes[i][0], nodes[j][0]], [nodes[i][1], nodes[j][1]],
                    color='#4575b4', lw=2.2, zorder=2)
        ax.plot([p[0] for p in nodes], [p[1] for p in nodes], 'o',
                ms=4, color='k', zorder=3)

        # 支座
        ax.plot(nodes[0][0], nodes[0][1], marker='^', ms=9,
                mfc='white', mec='k', zorder=4)
        ax.plot(nodes[n_panel][0], nodes[n_panel][1], marker='^', ms=9,
                mfc='white', mec='k', zorder=4)
        ax.text(nodes[0][0], -0.22 * height, '铰支', ha='center', va='top',
                fontsize=8)
        ax.text(nodes[n_panel][0], -0.22 * height, '滚动', ha='center',
                va='top', fontsize=8)

        # 桥面载荷（向下箭头）
        for k in range(n_panel + 1):
            ax.annotate('', xy=(nodes[k][0], -0.10 * height),
                        xytext=(nodes[k][0], 0.12 * height),
                        arrowprops={'arrowstyle': '->', 'color': '#e05555',
                                    'lw': 1.0, 'shrinkA': 0, 'shrinkB': 0})

        ax.text(span / 2, -0.42 * height,
                f'{n_panel} 跨 / 跨度 {span:g} m / 高度 {height:g} m',
                ha='center', va='top', fontsize=8, color='gray')
        ax.set_aspect('equal')
        ax.set_xlim(-0.05 * span, 1.05 * span)
        ax.set_ylim(-0.6 * height, 1.3 * height)

    return on_figure


def hint(options):
    """给出「静定」判断与规模（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``span`` / ``n_panel`` / ``load``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        span = float(options['span'])
        n_panel = int(options['n_panel'])
        load = float(options['load'])
    except (KeyError, TypeError, ValueError):
        return ''
    if span <= 0 or n_panel < 2 or load <= 0:
        return ''
    n_node = 2 * n_panel + 1
    n_member = 4 * n_panel - 1
    return (f'{n_node} 节点 / {n_member} 杆件 / 3 个约束 → '
            f'静定（m+r=2j）；总载荷 {load / 1e3:g} kN')

