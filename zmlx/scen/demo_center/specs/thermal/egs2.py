"""thermal/egs2.py 的界面配置（从 demo 顶层迁出）。

参数默认值仍在 demo 的入口函数签名里；本文件只描述「怎么显示」与可选钩子。

Created by DeepSeek, 2026-11-26.
"""

# ** caption = 'EGS 干热岩：裂隙网络注采换热'
# ** icon = 'base64:iVBORw0KGgoAAAANSUhEUgAAAEAAAABABAMAAABYR2ztAAAAMFBMVEX///////j5//H//vj/++z+9+n89uj47Nrp2r/hyanevZ3OsYjAlWOHg3uSdVODHBeAgPCbAAAE+UlEQVR42tWVUWwSdxzH/6Rwx3HIYCLUtg9727JliSZbTOYLjSBzXTaacOeW7eFquWsyjDkWnCAmvUYnBRq5ZbW5QmNviQZamnnGTigQiotpsZDWZM9OfZjawqwPS1xplZ213PGwxLcl++Vy////8rnf//f//b///w+A/8i8//q17YXURZodTWvzRuPpq6Gu0Wj8eXfb7r1qft8erjeBN0SgCOzbvyq2v6hY8aUfbAK7ABQP0DGIoqiD6toqF+wFv+DUAFLf2pl418lD6NKqDyIxrBNJV3PT01eSEEZE+TtN4BhuuXKmCowU1RFjGf80N9QB4eoNxW8SQBIpcOn2kBgvM7JGm0KpCQ8RZQnJg/cD+xT/fSCezq/HzlW8Lr3KXVJvwLQE6MfUtBAeqSV/npi+OGwkcVLJR3m7sAN8cyFbmAnGw56DCgFR+irnrBjWP16HYTlI/Ltl/0TVC6rG43bGD05iGH2VpcOsBLAgzIEFpbYWzxUSgcgNG67egs0ZGQgT/Akmr5xT80Dwz99S2hxRztPV3gR65rNPEj0L5fOMI7eydmpGQXW8XUfYOUTyoMvNrwWezPabrYMb4Yof3mNZ4fGkgDDSFEC7/OQBq3C35dgAd2liCN6EHRGoBYilhM8fVcd8KHNpVIGGitGktfsPEyoBurRFCGdmx5cX1TlmQEO/V0dZtNh3oiWTzi8v/7AKKt0H9GmzhhkUxvhwQp+SAS8RgYVkRTD6jZ8CZGArtpQSHqKXZcBlvmkSktmbhgiEPrZE+UhkcOJZBeil7aa/7sUUq6DMhCHH1cIWiYz6xsdrkblnTYBYhCwjTDsjAv2nVore7uVSvVYKynroZMi918V1d4cgff7vd01vFbpCGcbgkIA5CLPvplAPEVJ8tM7ud/ngYV3YSsoeaAxzYninlQip4xsQ7jy9XDydMWEycAwTrbvHdCRpiPIkRjkK7sd/gT0y8K3owOnyA3UCfqGyOQGY0WgKc17QAthd/eFKKvLrYALG2nNTF1JuXXB6VAZwhHVZuI9PVzZn1Az/4anPEuXy0nTlKS15MAskccMAVopLocW8z6f9MRNUUvqqDPReF5+j8OY7Je72SClWKdcSh/f578sxEAnTAQGfv6/i9UEwC9ByqY345FpLkEQIsp+Dty4irCegOo6rGqCvPUO3LtO92+iY5Nc0HqzTAAm6m2l4KsK3JgqFz8KbYDoLUZogVy6AgC87KuVBR5O4Jp2cXDAIZ5g2zepw/pFKWT6rlDNZJHHzkn+zsG8W5CIsH/A/3pMbUrZsVgbCDgmTCydujYVnFkGcT6eqQyqyZbN6rFhfqK6OPIpz+p5gBvWVYionRclAO0/Sk/zh+ItRYN9XsGS1jIYfAIoWPaTN4mHq4LvcGQuFPLS4ISKtSXIWGQgAUQeWjJY5MqVAAuw45OgK1Up6+VygA3UIc3Z5Vrk4dwYVbtiOqKt6t3w/uIgVUUj4/ltJ3zBXiVV4cq8wGQRyDC54CxJF19fDiTfxT0ArkI6pSCzdEsNg0iMCuDEPUUevUZqsCkeL1yKS7LVwHRbIly50LIlZewMaAT+Y7mpZ5j3ekTBaRVM8UFqtFg7EgU/7hSBN0XgOOW22l9In8gYM6z1vQ4Q3TeycYQdQP2/cbdq9ncKy/rKq3JU9SLUJ3ilOKrq1eL1/R+4rhdcVwK9eB0AW8P+zfwBHPlPDCjoKLQAAAABJRU5ErkJggg=='
# ** tip = '填参数后计算：冷水从注入井沿随机裂隙网络流向生产井，沿途被高温岩体加热'


OPTIONS = {
    'dx': dict(label='x 方向长度', unit='m', group='几何', range=(15.0, 200.0)),
    'dy': dict(label='y 方向长度', unit='m', group='几何', range=(15.0, 200.0)),
    'dz': dict(label='z 方向厚度', unit='m', group='几何', range=(15.0, 200.0)),
    'temp': dict(label='储层初始温度', unit='K', group='储层', range=(300.0, 700.0)),
    'pre': dict(label='储层初始压力', unit='Pa', group='储层',
                style='log', range=(1.0e6, 3.0e7)),
    'perm': dict(label='基质渗透率', unit='m²', group='储层',
                 style='log', range=(1.0e-16, 1.0e-12)),
    'porosity': dict(label='基质孔隙度', group='储层', range=(0.1, 0.6)),
    'denc': dict(label='体积热容 ρc', unit='J/(m³·K)', group='储层',
                 style='log', range=(1.0e6, 1.0e7)),
    'heat_cond': dict(label='导热系数', unit='W/(m·K)', group='储层',
                      range=(0.1, 10.0)),
    'vol_day': dict(label='日注入量', unit='m³/day', group='井',
                    style='log', range=(1.0, 1.0e4)),
    'p_prod': dict(label='生产井压力', unit='Pa', group='井',
                   style='log', range=(1.0e6, 3.0e7)),
    't_inj': dict(label='注入水温', unit='K', group='井', range=(280.0, 400.0)),
    'fl_min': dict(label='天然裂缝最小长度', unit='m', group='裂隙',
                   range=(1.0, 100.0)),
    'fl_max': dict(label='天然裂缝最大长度', unit='m', group='裂隙',
                   range=(1.0, 100.0)),
    'p21': dict(label='裂缝密度 P21', unit='m/m²', group='裂隙',
                style='log', range=(0.01, 2.0)),
    'f_perm': dict(label='裂缝渗透率', unit='m²', group='裂隙',
                   style='log', range=(1.0e-15, 1.0e-9)),
    'has_hf': dict(label='人工裂缝（连接注采井）', group='裂隙'),
    'heating_dist': dict(label='流固换热距离', unit='m', group='裂隙',
                         style='log', range=(0.01, 10.0)),
    'time_max': dict(label='求解总时长', unit='s', group='求解控制',
                     style='log', range=(3600.0, 100 * 365 * 24 * 3600.0)),
    'day_save': dict(label='保存间隔', unit='d', group='求解控制',
                     range=(1.0, 3650.0)),
}


def draw_sketch(options):
    """画出**模型设置示意图**：二维储层 + 随机裂隙 + 注入/生产井.

    裂缝按固定种子绘制，只是示意，**不是**计算时真正生成的 DFN。

    Args:
        options: 参数字典（至少含 ``dx`` / ``dy`` / ``fl_min`` / ``fl_max`` /
            ``p21`` / ``has_hf``）。

    Returns:
        callable: ``on_figure(fig)``。
    """
    def on_figure(fig):
        import numpy as np
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('EGS 模型示意（点「开始计算」查看温度场）')
        ax.axis('off')
        try:
            dx = float(options['dx'])
            dy = float(options['dy'])
            fl_min = float(options['fl_min'])
            fl_max = float(options['fl_max'])
            p21 = float(options['p21'])
            has_hf = bool(options['has_hf'])
        except (KeyError, TypeError, ValueError):
            dx, dy, fl_min, fl_max, p21, has_hf = 100.0, 100.0, 10.0, 40.0, 0.2, True
        dx, dy = max(dx, 1.0), max(dy, 1.0)
        fl_min = max(fl_min, 0.5)
        fl_max = max(fl_max, fl_min)
        ax.add_patch(Rectangle((0, 0), dx, dy, facecolor='#f7f3ea',
                               edgecolor='gray', lw=1.2))

        fl_avg = 0.5 * (fl_min + fl_max)
        n_frac = int(max(3, min(80, p21 * dx * dy / fl_avg)))
        rng = np.random.default_rng(0)
        for _ in range(n_frac):
            cx = rng.uniform(0.05, 0.95) * dx
            cy = rng.uniform(0.05, 0.95) * dy
            angle = rng.uniform(0.0, np.pi)
            half = 0.5 * rng.uniform(fl_min, fl_max)
            hx = half * np.cos(angle)
            hy = half * np.sin(angle)
            ax.plot([cx - hx, cx + hx], [cy - hy, cy + hy],
                    color='#8c510a', lw=0.7, alpha=0.65)
        if has_hf:
            ax.plot([0, dx], [0, dy], color='#c0392b', lw=1.8,
                    label='人工裂缝')
            ax.legend(loc='upper left', fontsize=7, frameon=False)

        ax.plot(0, 0, 'o', ms=8, color='#2166ac')
        ax.text(0.02 * dx, 0.05 * dy, '注入井', ha='left', va='bottom',
                fontsize=9, color='#2166ac')
        ax.plot(dx, dy, 'o', ms=8, color='#b2182b')
        ax.text(0.98 * dx, 0.95 * dy, '生产井', ha='right', va='top',
                fontsize=9, color='#b2182b')
        ax.text(0.5 * dx, -0.07 * dy,
                f'{dx:g} × {dy:g} m；裂缝 {fl_min:g}~{fl_max:g} m，P21={p21:g}',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-0.06 * dx, 1.06 * dx)
        ax.set_ylim(-0.16 * dy, 1.08 * dy)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """给出网格规模、井距与热扩散特征时间（纯提示，不参与计算）.

    Args:
        options: 参数字典（至少含 ``dx`` / ``dy`` / ``vol_day`` / ``denc`` /
            ``heat_cond``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        dx = float(options['dx'])
        dy = float(options['dy'])
        vol_day = float(options['vol_day'])
        denc = float(options['denc'])
        k = float(options['heat_cond'])
    except (KeyError, TypeError, ValueError):
        return ''
    if dx <= 0 or dy <= 0 or vol_day <= 0 or denc <= 0 or k <= 0:
        return ''
    jx, jy = int(round(dx)), int(round(dy))
    dist = (dx * dx + dy * dy) ** 0.5
    t = dist * dist * denc / k
    extra = '；网格偏大，计算较慢' if jx * jy > 40000 else ''
    return (f'{jx}×{jy} 网格（约 {jx * jy} 个单元）；井距 {dist:.1f} m；'
            f'注入 {vol_day:g} m³/d；纯导热特征时间 L²·ρc/K ≈ '
            f'{t / 86400 / 365:.1f} 年（裂缝才是主通道）{extra}')
