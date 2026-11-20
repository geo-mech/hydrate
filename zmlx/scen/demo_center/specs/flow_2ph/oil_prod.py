"""flow_2ph/oil_prod.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '水平井剖面产油产水'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////z5///18/Ly8PDw8PDy7+/u9fXt7e3X19f2zc31xcXrurqMi4uBp89jIlbttlXqAAAAiElEQVR42mNgGAVDCJw9ewC/gv//PxBScIFCBff//72LC9x/AFTAdKlzJi6QD1LAcsEAl+EK/BAFHbhAmzxEQWsoDhAMNoH1QjkywFTAfmvXKiSATcHp3UgAmwJk+d2lowoGtQKCsUkgPRBMUQTTJBGpWgF/vmD9MRN/zmK4exd/3hwFo4CaAADR67wCXAkMDgAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：近井高温区 + 各向异性渗透率下的油水两相产液'


OPTIONS = {
    'jx': dict(label='水平网格数', group='网格', range=(10, 300)),
    'jz': dict(label='垂直网格数', group='网格', range=(10, 200)),
    'porosity': dict(label='孔隙度', group='物性', range=(0.01, 0.6)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性', range=(10000000.0, 10000000000.0), style='log'),
    'perm_h': dict(label='水平渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'perm_v': dict(label='垂直渗透率', unit='m²', group='物性', range=(1e-18, 1e-12), style='log'),
    'p_res': dict(label='储层压力', unit='Pa', group='压力与温度', range=(100000.0, 100000000.0), style='log'),
    'p_well': dict(label='井底压力', unit='Pa', group='压力与温度', range=(100000.0, 100000000.0), style='log'),
    't_hot': dict(label='近井温度', unit='K', group='压力与温度', range=(280, 600)),
    't_far': dict(label='远井温度', unit='K', group='压力与温度', range=(280, 600)),
    'hot_x': dict(label='高温区 x 范围', unit='m', group='压力与温度', range=(0, 20)),
    'hot_half_z': dict(label='高温区半高', unit='m', group='压力与温度', range=(0, 5)),
    's_oil': dict(label='初始油饱和度', group='初始条件', range=(0, 1)),
    's_water': dict(label='初始水饱和度', group='初始条件', range=(0, 1)),
    'well_area': dict(label='井筒连接面积', unit='m²', group='井与边界', range=(0.0001, 100)),
    'v_well': dict(label='井筒单元体积', unit='m³', group='井与边界', range=(1000.0, 100000000000000.0), style='log'),
    'v_out': dict(label='出口单元体积', unit='m³', group='井与边界', range=(1000.0, 1000000000000.0), style='log'),
    'boundary_denc': dict(label='边界体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 10000000000.0), style='log'),
    'inner_denc': dict(label='内部体积热容', unit='J/(m³·K)', group='物性', range=(10000.0, 100000000.0), style='log'),
    'dt_max': dict(label='最大步长', unit='s', group='时间推进', range=(1000.0, 1000000000.0), style='log'),
    'time_days': dict(label='模拟时长', unit='天', group='时间推进', range=(1, 10000)),
    'gravity_z': dict(label='重力加速度 (z)', unit='m/s²', group='初始条件', range=(-100, 100)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：垂直剖面 + 左侧水平井 + 近井高温区 + 右侧定压.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``p_res`` / ``p_well`` / ``t_hot`` /
            ``t_far`` / ``hot_x`` / ``hot_half_z``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看产液过程）')
        ax.axis('off')

        # 储层剖面：x 0~20 m，z -5~5 m（按比例画成 2:1）
        ax.add_patch(Rectangle((0, -5), 20, 10, facecolor='#f2f2f2',
                               edgecolor='gray', lw=1.2))
        hx = min(float(options['hot_x']), 20.0)
        hz = min(float(options['hot_half_z']), 5.0)
        ax.add_patch(Rectangle((0, -hz), hx, 2 * hz, facecolor='#f6d5d5',
                               edgecolor='none', alpha=0.9))
        ax.text(hx / 2, 0, f'近井高温\n{float(options["t_hot"]):g} K',
                ha='center', va='center', fontsize=9, color='#a03030')
        ax.text((hx + 20) / 2, 0, f'远井 {float(options["t_far"]):g} K',
                ha='center', va='center', fontsize=9, color='#555555')
        # 井筒
        ax.plot([0], [5.8], marker='s', markersize=9, color='#e05555')
        ax.text(0, 6.2, f'井底 {float(options["p_well"]) / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        # 右侧定压边界
        ax.plot([20, 20], [-5, 5], color='#4575b4', lw=3)
        ax.text(19.8, 5.4, f'定压 {float(options["p_res"]) / 1e6:g} MPa',
                ha='right', va='bottom', fontsize=9, color='#4575b4')
        ax.text(10, -6.5, f'20 m × 10 m；{int(options["jx"])} × {int(options["jz"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-1, 21)
        ax.set_ylim(-8, 8)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数给出生产压差与各向异性比.

    Args:
        options: 参数字典（至少含 ``p_res`` / ``p_well`` / ``perm_h`` / ``perm_v``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        p_res = float(options['p_res'])
        p_well = float(options['p_well'])
        perm_h = float(options['perm_h'])
        perm_v = float(options['perm_v'])
    except (KeyError, TypeError, ValueError):
        return ''
    if p_res <= 0 or p_well <= 0 or perm_h <= 0 or perm_v <= 0:
        return ''
    return (f'生产压差 {abs(p_res - p_well) / 1e6:.2f} MPa；'
            f'各向异性比 K_h/K_v = {perm_h / perm_v:.1f}')
