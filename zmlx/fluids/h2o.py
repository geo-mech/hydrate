"""
定义水的参数   by 张召彬

液态水（近似不可压缩）：密度/粘度用内置关联式（密度随压力线性增大、随温度
二次变化；粘度只随温度变化），在 ``create`` 给出的采样域上预先生成 P×T
插值表；比热取常数。默认域为 272~300 K、1~40 MPa（约 −1~27 ℃；272 K 已略低于
冰点，属模型的过冷液态域）。

**C++ 对应**：``zml/data/h2o.h`` 的 ``get_h2o_density`` / ``get_h2o_viscosity``
（Sanchez et al., 2018, JGR-Solid Earth, Eq. 1 / Eq. 17）用的就是本模块这两个公式；
内核把 T 夹到 272~300 K（密度）/ 270~350 K（粘度），P 不夹。Python 侧把 T 夹到
``[t_min, t_max]``。两边默认域一致；把 ``t_min/t_max`` 开到 C++ 夹取范围之外时，
数值会与内核的 ``data::get_h2o_*`` 不同（以各自的夹取为准）。

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补相态/模型类型/默认采样范围。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应（``zml/data/h2o.h``、Sanchez 2018
Eq. 1/17）与两边夹取范围的差异。
"""

from zmlx.system import warn
import math


from zmlx.exts import Interp2, FluDef


def create(t_min=272.0, t_max=300.0, p_min=1e6, p_max=40e6,
           name=None,
           density=None, viscosity=None,
           specific_heat=4200.0):
    """
    创建液体水的参数

    水的比热：参考：
    https://zhidao.baidu.com/question/2159847.html

    水的比热容在25℃时，大约是4.2×10³ J/（kg℃)，比其它液体普遍较高。

    比热容（Specific Heat Capacity，符号c），简称比热，亦称比热容量，
    是热力学中常用的一个物理量，表示物体吸热或散热能力。比热容越大，
    物体的吸热或散热能力越强。它指单位质量的某种物质升高或下降单位
    温度所吸收或放出的热量。其国际单位制中的单位是焦耳每千克开尔文[J/(
    kg · K )]，即令1公斤的物质的温度上升1开尔文所需的能量。

    内置公式（与 C++ ``zml/data/h2o.h`` 一致，Sanchez et al. 2018 Eq. 1/17）::

        ρ = 999.8 * (1 + P / 2000MPa) * (1 - 2e-4 * ((T - 277) / 5.6) ** 2)
        μ = 2.0e-6 * exp(1808.5 / T)

    C++ 侧把 T 夹在 272~300 K（密度）/ 270~350 K（粘度）；本函数把 T 夹到
    ``[t_min, t_max]``（默认 272~300），P 不夹。

    Args:
        t_min / t_max: 温度采样范围 [K]，默认 272 / 300；断言
            ``269 < t_min < t_max < 350``。
        p_min / p_max: 压力采样范围 [Pa]，默认 1e6 / 40e6；断言
            ``0.01e6 < p_min < p_max < 50e6``（即 10 kPa ~ 50 MPa）。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。
        density: 可选常数密度 [kg/m³]。给定时**不再建插值表**，各 P、T 下都返回
            这个值；断言 ``900 <= density <= 1100``。None（默认）则用内置公式。
        viscosity: 可选常数粘度 [Pa·s]。给定时**不再建插值表**；断言
            ``1e-5 <= viscosity <= 1e-2``。None（默认）则用内置公式。
        specific_heat: 比热 [J/(kg·K)]，默认 4200。

    Returns:
        FluDef: 液态水定义。``den`` / ``vis`` 是 P×T 插值表（p 步长 0.1 MPa、
        T 步长 1 K；给了 density/viscosity 时退化为常数），``specific_heat``
        为常数。可直接用于 ``tfc.create(fludefs=[...])``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns —— 采样范围的断言、默认值、
    单位，并写明 density/viscosity 是**常数**（不是插值体）、给了就不建表。

    Modified by DeepSeek, 2026-11-20: 补内置公式与 C++ ``zml/data/h2o.h`` 的对应，
    以及 C++ 与 Python 各自夹取 T 的范围差异。
    """

    assert 269 < t_min < t_max < 350
    assert 0.01e6 < p_min < p_max < 50e6

    def get_density(P, T):
        T = max(t_min, min(t_max, T))
        return 999.8 * (1.0 + (P / 2000.0E6)) * (
                1.0 - 0.0002 * math.pow((T - 277.0) / 5.6, 2))

    def get_viscosity(P, T):
        T = max(t_min, min(t_max, T))
        return 2.0E-6 * math.exp(1808.5 / T)

    def create_density():
        den = Interp2()
        den.create(p_min, 0.1e6, p_max, t_min, 1, t_max, get_density)
        return den

    def create_viscosity():
        vis = Interp2()
        vis.create(p_min, 0.1e6, p_max, t_min, 1, t_max, get_viscosity)
        return vis

    if density is not None:
        assert 900.0 <= density <= 1100.0

    if viscosity is not None:
        assert 1.0e-5 <= viscosity <= 1.0e-2

    return FluDef(
        den=create_density() if density is None else density,
        vis=create_viscosity() if viscosity is None else viscosity,
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


def show_all():
    from zmlx.plt import show_flu_def
    show_flu_def(create(name='h2o'), [4e6, 15e6], [274, 290])


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(show_all, close_after_done=False)
