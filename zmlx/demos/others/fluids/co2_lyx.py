# ** desc = 'CO2 全相态物性表 co2_lyx 与默认气相侧表 co2 的对比：沿等温线画密度、粘度随压力的变化'
"""
物理问题描述：海底 CO2 封存、CO2 水合物等条件下（压力高于饱和压力、温度低于约 304 K），
CO2 是液态，密度约 900~1100 kg/m3。zmlx.fluids.co2 的默认表整张是气相支，液态区密度偏低
（如 281.5 K、18.5 MPa 时给出 469 kg/m3，NIST 值 980）；zmlx.fluids.co2_lyx 取 NIST 的
稳定相（0.1~60 MPa、250~380 K）。两者的 create(name) 签名与比热相同，可以直接互换，例如
hydrate.create(..., co2_def=co2_lyx.create(name='co2'))。
建模方法：不建模型，只读两张物性表，沿几条等温线取值并画图，同时打印几个状态点的数值。
关键参数：temperatures（等温线温度，K）、p_min / p_max（压力范围，Pa）、n（每条线的取点数）。
注意：默认表只覆盖 1~30 MPa、250~301 K，范围外的查询被夹到边界值。

Created by Claude, 2026-11-27
"""

from zmlx import *
from zmlx.fluids.co2_lyx import create as create_co2_lyx


def main(temperatures=(260.0, 280.0, 300.0), p_min=1.0e6, p_max=30.0e6, n=300):
    """对比两张 CO2 物性表：打印典型状态点，并沿等温线画密度、粘度随压力的变化。

    Args:
        temperatures: 等温线的温度 [K]。
        p_min: 压力下限 [Pa]。
        p_max: 压力上限 [Pa]。
        n: 每条等温线的取点数。

    Created by Claude, 2026-11-27
    """
    full = create_co2_lyx(name='co2')  # 全相态（NIST 稳定相）
    gas_side = create_co2(name='co2')  # 默认表（整张为气相支）
    pressures = linspace(p_min, p_max, n)

    # 典型状态点：液态区两张表相差一倍左右
    for p, t in ((5.0e6, 250.0), (10.0e6, 270.0), (18.5e6, 281.5), (30.0e6, 300.0)):
        print(f'{p / 1e6:5.1f} MPa {t:6.1f} K: density co2_lyx {full.den(p, t):7.1f} / co2 {gas_side.den(p, t):7.1f} kg/m3, '
              f'viscosity co2_lyx {full.vis(p, t):.3e} / co2 {gas_side.vis(p, t):.3e} Pa.s')

    def on_figure(fig):
        x = [p / 1.0e6 for p in pressures]
        ax1 = fig.add_subplot(1, 2, 1)
        ax2 = fig.add_subplot(1, 2, 2)
        for i, t in enumerate(temperatures):
            color = f'C{i}'
            ax1.plot(x, [full.den(p, t) for p in pressures], color=color, linewidth=1.5, label=f'{t:.0f} K co2_lyx')
            ax1.plot(x, [gas_side.den(p, t) for p in pressures], color=color, linewidth=1.5, linestyle='--',
                     label=f'{t:.0f} K co2')
            ax2.plot(x, [full.vis(p, t) * 1.0e6 for p in pressures], color=color, linewidth=1.5)
            ax2.plot(x, [gas_side.vis(p, t) * 1.0e6 for p in pressures], color=color, linewidth=1.5,
                     linestyle='--')
        ax1.set_xlabel('压力 (MPa)')
        ax1.set_ylabel('密度 (kg/m$^3$)')
        ax1.set_title('实线 co2_lyx（全相态），虚线 co2（默认表）', fontsize=9)
        ax1.legend(fontsize=8)
        ax2.set_xlabel('压力 (MPa)')
        ax2.set_ylabel('粘度 ($\\mu$Pa s)')

    plot(on_figure, caption='CO2 物性表对比', tight_layout=True)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
