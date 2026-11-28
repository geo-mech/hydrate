"""others/sand.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '含砂流体流动（出砂）'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX//////+b/+ur99OH68dz57dj36tP1587y5Mvv48nt38Ps3L/p2brn07PEs5JNR3hD0yvuAAACiUlEQVR42mNgGBLg3zvs4AFUnu8/DvABpuCCgJEgM6OAgaAymGRmVDIAkXxwBY+OHl+VU7Xs2I4aELkzJ7v9GFAgxw+hYMvWDu+oli3Lo70jWrasiPZOAwl4y8EVPJg0pdzKPHnxVC9L8+LFbVaWIYsXl1tZIRQ8vn5jd2339uuneiFkzUyQQC3CigdFRa7qak5FyerqKkFFKerqRkVFLuqaeggTroFMWI4wYQa6CYuXlFtZFAPdYOUOdcMSFDc8Wry0wzuyBOgLL6Avpkd7paL54hHI29XLj+0Eh8Oumhz0cAA6MhTqSFWYI0OQHfnk+o09vT07bpya29t94sbp3t6V10EkkgmTmtM0zIOaWiw0zJKaSi00nJuaUzU0kdxw5NismKypR3fkxGQuPboyJ7r8KFAgxg41LiJboXGxHNMXgykupkHiwououGinelzsru3Zcf3UXKAjgbFQC4yL3b216HERPBkcF82QuEiztESJi5mwuJh6dAU4LmaixsW2WdFZU7fuyI7OXLp1RXZ02dZtK6ORFDxoKg7VUHNqKtEAOhJEGjc1hSJH95PrN4EJZueN03N7e06AyJU30BJMUzPUBA2gCSmYJjw+dnw1KKBOggLqOJaAerQZmD48S7Ys8/b2AAa1NzCot6AlmMlpmubBk1osNc2SJpVaajiDBDAcCU7VIEf29oBTNZYEU4wrLh7D4qIXEhc1K9ETzKTmdA3zZNS40CQpLo6QERchVI6Lo5C4wJloEXHhhSMuisBpchJy+YAcF7z/PG6dmTtn583ba3vXnLx5e27vrhtAgd44uIL/CxQYmBgYgASMVACRfAgF2MF7hIJHzsbYAAO8xiFQZTFfYBgBAABB3Z90BfTtgwAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：左下角 3 MPa 注入水携砂运移，压力梯度控制固砂→悬浮砂转化'

OPTIONS = {
    'n': dict(label='每方向网格数', group='网格', range=(10, 300)),
    'size': dict(label='区域边长', unit='m', group='几何', range=(1.0, 500.0)),
    'porosity': dict(label='内部孔隙度', group='物性', range=(0.01, 0.6)),
    'perm': dict(label='渗透率', unit='m²', group='物性',
                 style='log', range=(1e-18, 1e-12)),
    'p_init': dict(label='初始压力', unit='Pa', group='压力',
                   style='log', range=(100000.0, 100000000.0)),
    'p_inj': dict(label='注入井压力', unit='Pa', group='压力',
                  style='log', range=(100000.0, 100000000.0)),
    'cfl': dict(label='CFL 数', group='求解控制', range=(0.01, 1.0)),
    'pore_modulus': dict(label='孔隙模量', unit='Pa', group='物性',
                         style='log', range=(10000000.0, 10000000000.0)),
    's_sol': dict(label='初始固体砂饱和度', group='初始饱和度',
                  range=(0.0, 0.5)),
    'time_years': dict(label='模拟时长', unit='年', group='求解控制',
                       range=(0.001, 1000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 左下角注入井 + 上/右定压边界.

    Args:
        options: 参数字典（至少含 ``n`` / ``size`` / ``p_inj`` /
            ``p_init`` / ``s_sol``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看压力梯度与出砂）')
        ax.axis('off')

        ax.add_patch(Rectangle((0, 0), 1, 1, facecolor='#f6efe2',
                               edgecolor='#b08a4a', lw=1.8))
        # 内部网格线（最多画 20 条）
        n = min(int(options['n']), 20)
        for i in range(1, n):
            ax.plot([i / n, i / n], [0, 1], color='#e0d3b8', lw=0.5)
            ax.plot([0, 1], [i / n, i / n], color='#e0d3b8', lw=0.5)
        # 上 / 右边界：大孔隙定压
        ax.plot([0, 1], [1, 1], color='#4575b4', lw=3)
        ax.plot([1, 1], [0, 1], color='#4575b4', lw=3)
        ax.text(0.5, 1.04, '上边界：大孔隙定压', ha='center', va='bottom',
                fontsize=8, color='#4575b4')
        ax.text(1.04, 0.5, '右边界：大孔隙定压', ha='left', va='center',
                rotation=90, fontsize=8, color='#4575b4')
        # 左下角注入井
        ax.plot([0], [0], marker='o', ms=11, color='#e05555')
        ax.text(0.04, 0.04,
                f'注入井 p = {float(options["p_inj"]) / 1e6:g} MPa',
                ha='left', va='bottom', fontsize=9, color='#e05555')
        ax.text(0.5, -0.06,
                f'{float(options["size"]):g} m × {float(options["size"]):g} m；'
                f'{int(options["n"])} × {int(options["n"])} 网格；'
                f'初始固体砂 {float(options["s_sol"]):g}',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(0, 1.25)
        ax.set_ylim(-0.14, 1.1)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出孔隙体积、注入压差下的达西速度与出砂判据（纯提示，不参与计算）.

    模型里的水粘度固定为 1e-3 Pa·s；达西速度按
    ``q = k Δp / (μ L)`` 估计，并与砂启动曲线的第一个阈值 0.01 MPa/m 比较。

    Args:
        options: 参数字典（至少含 ``size`` / ``porosity`` / ``perm`` /
            ``p_init`` / ``p_inj`` / ``time_years``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        size = float(options['size'])
        porosity = float(options['porosity'])
        perm = float(options['perm'])
        p_init = float(options['p_init'])
        p_inj = float(options['p_inj'])
        years = float(options['time_years'])
    except (KeyError, TypeError, ValueError):
        return ''
    if size <= 0 or porosity <= 0 or perm <= 0 or years <= 0:
        return ''
    pore_volume = size * size * 1.0 * porosity
    # 砂启动曲线的第一个压力梯度阈值是 0.01 MPa/m（见 demo 的 Interp1）
    grad = abs(p_inj - p_init) / size
    q = perm * grad / 1.0e-3  # 水粘度 1e-3 Pa·s
    return (f'孔隙体积 ≈ {pore_volume:.3g} m³；注入压差梯度 ≈ {grad:.3g} Pa/m'
            f'（砂启动阈值 1e4 Pa/m）；达西速度 ≈ {q:.2e} m/s'
            f'（≈ {q * 365 * 86400:.2e} m/年），模拟 {years:g} 年')
