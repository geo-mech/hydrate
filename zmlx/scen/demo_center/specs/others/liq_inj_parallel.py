"""others/liq_inj_parallel.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。
"""

# ** caption = '多模型并行：两相驱替敏感性分析'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX////o///s9v7g7frc8P3e6/na6ffZ5fXG2O+0xuGIpc5jj8ZefLM3bbJsM2AAKIzDts1FAAABaklEQVR42mNgGAWjgDQwc+bMGZVAoh2Ip4MYFUA8GSHP9Wv37r2/d+/edX/37t3rgZxd/1fv3n0XScEEBgbWD0DGeiDmuQAkfgGxDpKCBeXlmp/NywvWs5eX814oLy/4zV5e1IusINmM45OqccF6ZmNz3gvJxgG/2Y2NCCkIGnoKSsM4PqmXFqxnDQ/nvZBaClQQiqpAUITjk6JgwnoWQXHeC46CCb9ZBJ1QFPQt5Pgs+VJgPeO6Et4Lck8cfrO8E0JRsO4hx2e5d0AF7xbyXvB7KfCb810gigK/Ro7P4s8d1jP2ifBekFwY8JtxJqoJjmIcn1QEgY4UdOe9kCgS8JsNzQ3pcF8AvZkajOmLQRHU4Ryf1UKBjgwFBnVpaALQkUkoCpSUOD4wKSmsZ1JS4r2gpKTwG8iJRVKwqaMj6kdFR9N+i44O3U8dHU1/NTra5yIUcNy5e/fMmbt375w5i2DcuTVaoIyCIQsAMtfwR5DklLYAAAAASUVORK5CYII='
# ** tip = '填参数后计算：多个随机两相驱替模型用线程池并行推进，逐时间点输出压力/饱和度场'

OPTIONS = {
    'n_model': dict(label='并行模型个数', group='并行', range=(1, 20)),
    'n': dict(label='每方向网格数', group='网格', range=(10, 200)),
    'q_inj': dict(label='单井注入速率', unit='m³/s', group='注入',
                  style='log', range=(1e-10, 0.1)),
    'dt_max': dict(label='最大时间步长', unit='s', group='时间推进',
                   style='log', range=(1000.0, 1000000000.0)),
    'n_time': dict(label='时间点个数', group='时间推进', range=(2, 50)),
    'time_days': dict(label='总模拟时长', unit='天', group='时间推进',
                      range=(0.1, 10000.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：多个并列的驱替模型 + 共享线程池.

    Args:
        options: 参数字典（至少含 ``n_model`` / ``n``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」并行推进多个模型）')
        ax.axis('off')

        n_model = max(1, int(options['n_model']))
        shown = min(n_model, 6)  # 只画前 6 个，其余用文字概括
        x0, width, gap = 0.04, 0.13, 0.015
        for i in range(shown):
            left = x0 + i * (width + gap)
            ax.add_patch(Rectangle((left, 0.3), width, 0.4,
                                   facecolor='#e8f0f8', edgecolor='#4575b4',
                                   lw=1.2))
            # 注入井（liq_inj.create 默认在 (40, 40) 附近随机偏移）
            ax.plot([left + 0.45 * width], [0.3 + 0.45 * 0.4], marker='o',
                    ms=4, color='#e05555')
            ax.text(left + 0.5 * width, 0.22, f'模型 {i + 1}', ha='center',
                    va='top', fontsize=7, color='gray')
        if n_model > shown:
            ax.text(0.5, 0.14, f'…… 共 {n_model} 个模型（只画前 {shown} 个）',
                    ha='center', va='top', fontsize=8, color='gray')
        ax.text(0.5, 0.78,
                f'共享线程池（ThreadPool）并行推进；每个模型 {int(options["n"])} '
                f'× {int(options["n"])} 网格',
                ha='center', va='bottom', fontsize=9, color='#4575b4')
        ax.set_xlim(0, 1)
        ax.set_ylim(0.02, 0.92)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出并行规模与注入孔隙体积倍数（纯提示，不参与计算）.

    ``liq_inj.create`` 的区域固定为 100 m × 100 m（本 demo 未参数化），
    这里按它估算孔隙体积。

    Args:
        options: 参数字典（至少含 ``n_model`` / ``n`` / ``q_inj`` /
            ``n_time`` / ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        n_model = int(options['n_model'])
        n = int(options['n'])
        q_inj = float(options['q_inj'])
        n_time = int(options['n_time'])
        days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if n_model < 1 or n < 3 or q_inj <= 0 or n_time < 2 or days <= 0:
        return ''
    pore_volume = 100.0 * 100.0 * 0.2  # create() 默认区域 100×100 m、孔隙度 0.2
    injected = q_inj * days * 86400
    return (f'{n_model} 个模型 × {n}×{n} 网格并行推进；{n_time} 个时间点'
            f'（0 → {days:g} 天）；单模型累计注入 ≈ {injected:.3g} m³'
            f' ≈ {injected / pore_volume:.2f} 倍孔隙体积')
