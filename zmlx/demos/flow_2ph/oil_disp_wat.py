# ** desc = '油驱水两相流（注油采水）：30×30区域初始充满水，右下角恒定流量注油驱替，油从右上角流出，模拟100天驱替过程'
# ** highlight = '#d73027'
# ** has_option = True
# ** caption = '油驱水（注油采水）'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：左下角注油、右上角定压出口，看油如何驱替水'
#
# 物理问题描述：
#   本模型模拟油驱替水的两相流动过程（即注油采水）。
#   模型采用二维平面网格，区域范围0~30m x 0~30m。
#   初始时模型内部充满水（Water饱和度=1），
#   在左下角以恒定流量注入油（流体ID=0），油逐渐驱替孔隙中的水，
#   最终在右上角（x最大，y最大）流出。
#   这是水驱油（二次采油）的逆向过程。
#
# 建模技术要点：
#   1. 复用 wat_disp_oil.py 中的 create 和 show 函数
#   2. 仅改变初始饱和度 s=(0,1)（即Water饱和，Oil=0）和注入流体ID fid_inj=0
#   3. 通过一个文件验证了同一套代码可以模拟驱替和被驱替的双向过程
#   4. 总模拟时长100天
#
# 可调参数：
#   全部参数都是 main 的命名参数，默认值只此一份（见下面的 docstring；参数界面由它
#   自动生成）。常用的是：jx / jy（网格）、q_inj（注油流量）、perm（渗透率）、
#   time_days（模拟时长）。

import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from wat_disp_oil import create, show
from zmlx import *


def draw_sketch(options):
    """画出**模型设置示意图**：正方形区域 + 左下角注油 + 右上角定压出口.

    只画模型长什么样，**不做任何计算**。

    Args:
        options: 参数字典（至少含 ``length`` / ``q_inj`` / ``jx`` / ``jy``）。

    Returns:
        callable: ``on_figure(fig)``，可直接交给 ``MatplotWidget.plot_on_figure``。
    """
    def on_figure(fig):
        from matplotlib.patches import Rectangle

        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看油驱水）')
        ax.axis('off')

        length = float(options['length'])
        ax.add_patch(Rectangle((0, 0), length, length, fill=False,
                               edgecolor='gray', lw=1.5))
        ax.add_patch(Rectangle((0, 0), length, length, facecolor='#d5e3f6',
                               edgecolor='none', alpha=0.6))
        ax.text(length / 2, length / 2, '初始充满水', ha='center', va='center',
                fontsize=10, color='#4575b4')
        # 注油井（左下）
        ax.plot([0], [0], marker='o', markersize=10, color='#e05555')
        ax.text(0, 0, ' 注油', ha='left', va='bottom', fontsize=9,
                color='#e05555')
        # 出口（右上）
        ax.plot([length], [length], marker='s', markersize=9, color='#4575b4')
        ax.text(length, length, '定压出口 ', ha='right', va='bottom',
                fontsize=9, color='#4575b4')
        ax.annotate('', xy=(length * 0.85, length * 0.85),
                    xytext=(length * 0.15, length * 0.15),
                    arrowprops={'arrowstyle': '->', 'color': '#888888',
                                'lw': 1.6})
        ax.text(length / 2, -length * 0.06,
                f'{length:g} m × {length:g} m；q = {float(options["q_inj"]):g} m³/s；'
                f'{int(options["jx"])} × {int(options["jy"])} 网格',
                ha='center', va='top', fontsize=9, color='gray')
        ax.set_xlim(-length * 0.08, length * 1.08)
        ax.set_ylim(-length * 0.14, length * 1.08)
        ax.set_aspect('equal')

    return on_figure


def hint(options):
    """按当前参数估计注入孔隙体积倍数.

    Args:
        options: 参数字典（至少含 ``length`` / ``porosity`` / ``q_inj`` /
            ``time_days``）。

    Returns:
        str: 一行提示；参数不合法时返回空串。
    """
    try:
        length = float(options['length'])
        porosity = float(options['porosity'])
        q_inj = float(options['q_inj'])
        time_days = float(options['time_days'])
    except (KeyError, TypeError, ValueError):
        return ''
    if length <= 0 or porosity <= 0 or time_days <= 0:
        return ''
    pore_volume = length * length * porosity
    injected = q_inj * time_days * 86400.0
    return (f'孔隙体积 ≈ {pore_volume:.3g} m³；模拟 {time_days:g} 天注入 '
            f'{injected:.3g} m³ ≈ {injected / pore_volume:.2f} 倍孔隙体积')


def main(jx=30, jy=30,
         length=30.0, porosity=0.2, pore_modulus=100e6,
         p_init=1e6, temperature=280.0, perm=1.0e-14,
         q_inj=1.0e-5, time_days=100.0, dt_max=3600 * 24 * 7.0, v_out=1.0e8,
         oil_den=50.0, oil_vis=1.0e-2,
         water_den=1000.0, water_vis=1.0e-3, logger=print):
    """
    主函数：创建油驱水模型（初始纯水），模拟指定天数的驱替过程。
    通过设置 fid_inj=0 实现注油驱水，s=(0,1) 使模型初始充满水。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        length: 区域边长，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注入流量，m³/s。
        time_days: 模拟时长，天。
        dt_max: 最大时间步长，s。
        v_out: 右上角定压出口单元体积，m³。
        oil_den / oil_vis: 油相密度（kg/m³）和粘度（Pa·s）。
        water_den / water_vis: 水相密度和粘度。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 方向网格数; group=网格; range=5~300
        jy: label=y 方向网格数; group=网格; range=5~300
        length: label=区域边长; unit=m; group=几何; range=1~1000
        porosity: label=孔隙度; group=物性; range=0.01~0.6
        pore_modulus: label=孔隙模量; unit=Pa; group=物性; style=log; range=1e7~1e10
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        p_init: label=初始压力; unit=Pa; group=物性; style=log; range=1e5~1e8
        temperature: label=温度; unit=K; group=物性; range=250~400
        q_inj: label=注油流量; unit=m³/s; group=注入; style=log; range=1e-10~1e-1
        time_days: label=模拟时长; unit=天; group=时间推进; range=0.1~10000
        dt_max: label=最大步长; unit=s; group=时间推进; style=log; range=1e3~1e9
        v_out: label=出口单元体积; unit=m³; group=注入; style=log; range=1e3~1e12
        oil_den: label=油相密度; unit=kg/m³; group=流体; range=1~2000
        oil_vis: label=油相粘度; unit=Pa·s; group=流体; style=log; range=1e-5~10
        water_den: label=水相密度; unit=kg/m³; group=流体; range=500~1500
        water_vis: label=水相粘度; unit=Pa·s; group=流体; style=log; range=1e-6~1

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if length <= 0:
        raise ValueError(f'区域边长必须为正，实际 {length}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0 or perm <= 0 or p_init <= 0 or temperature <= 0:
        raise ValueError('孔隙模量 / 渗透率 / 压力 / 温度必须为正')
    if q_inj <= 0:
        raise ValueError(f'注入流量必须为正，实际 {q_inj}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')
    if dt_max <= 0 or v_out <= 0:
        raise ValueError(f'最大步长 / 出口体积必须为正，实际 {dt_max}, {v_out}')
    if oil_den <= 0 or oil_vis <= 0 or water_den <= 0 or water_vis <= 0:
        raise ValueError('流体密度和粘度必须为正')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, s=(0, 1), fid_inj=0,
                   length=length, porosity=porosity, pore_modulus=pore_modulus,
                   p_init=p_init, temperature=temperature, perm=perm,
                   q_inj=q_inj, dt_max=dt_max, v_out=v_out,
                   oil_den=oil_den, oil_vis=oil_vis,
                   water_den=water_den, water_vis=water_vis)

    if logger is not None:
        logger(f'{jx} × {jy} 网格（{length:g} m 见方），注油 {q_inj:g} m³/s，'
               f'模拟 {time_days:g} 天。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jy),
              time_forward=time_days * 24 * 3600)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
