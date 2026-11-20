"""
定义甲烷气体的参数

by 张召彬

甲烷（CH₄，气相）：密度用理想气体 + 压力二次修正，粘度用温度/压力经验式，
在 ``create`` 的采样域上预先生成 P×T 插值表；比热取常数（修正值
2225.06 J/(kg·K)）。默认域 270~290 K、1~40 MPa。

**C++ 对应**：``zml/data/ch4.h`` 的 ``get_ch4_density`` / ``get_ch4_viscosity``
（Sanchez et al., 2018, JGR-Solid Earth, Eq. 2 / Eq. 18）用的是同两个公式；内核把
T 夹到 270~290 K、P 夹到 0.1~40 MPa。Python 侧把 T、P 分别夹到
``[t_min, t_max]`` / ``[p_min, p_max]``。默认域与 C++ 完全一致。

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补相态/模型类型/默认采样范围与比热版本说明。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应（``zml/data/ch4.h``、Sanchez 2018
Eq. 2/18）与两边的夹取范围。
"""

from zmlx.system import warn
import math


from zmlx.exts import Interp2, FluDef, data_version


def create(t_min=270, t_max=290, p_min=1e6, p_max=40e6, name=None):
    """
    参考：http://www.basechem.org/chemical/434

    气相标准热熔(J·mol-1·K-1)：35.69
    分子量	16.04
    比热： 35.69 * 1000 / 16.04 = 2225.062344139651  (J·KG-1·K-1)

    内置公式（与 C++ ``zml/data/ch4.h`` 一致，Sanchez et al. 2018 Eq. 2/18）::

        ρ = 0.016042 * P / (8.314 * T)
            * (1 + 0.025 * P/1MPa - 0.000645 * (P/1MPa) ** 2)
        μ = 10.3e-6 * (1 + 0.053 * (P/1MPa) * (280 / T) ** 3)

    两边都把 T 夹到 ``[t_min, t_max]``、P 夹到 ``[p_min, p_max]``。

    Args:
        t_min / t_max: 温度采样范围 [K]，默认 270 / 290；断言
            ``250 < t_min < t_max < 500``。
        p_min / p_max: 压力采样范围 [Pa]，默认 1e6 / 40e6；断言
            ``0.01e6 < p_min < p_max < 50e6``。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 甲烷定义。``den`` / ``vis`` 是 P×T 插值表（p 步长 0.1 MPa、
        T 步长 1 K），``specific_heat`` 为常数：``data_version.ch4 >= 221024``
        （数据版本不早于 2022-10-24）时是 2225.062344139651 J/(kg·K)，更早的
        数据版本退回旧值 1000。可直接用于 ``tfc.create(fludefs=[...])``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（范围断言、默认值、单位、
    比热的版本条件）。

    Modified by DeepSeek, 2026-11-20: 补内置公式与 C++ ``zml/data/ch4.h`` 的对应。
    """

    assert 250 < t_min < t_max < 500
    assert 0.01e6 < p_min < p_max < 50e6

    def get_density(P, T):
        T = max(t_min, min(t_max, T))
        P = max(p_min, min(p_max, P))
        return (0.016042 * P / (8.314 * T)) * (
                1.0 + 0.025 * P / 1.0E6 - 0.000645 * math.pow(P / 1.0E6, 2))

    def get_viscosity(P, T):
        T = max(t_min, min(t_max, T))
        P = max(p_min, min(p_max, P))
        return 10.3E-6 * (1.0 + 0.053 * (P / 1.0E6) * math.pow(280.0 / T, 3))

    def create_density():
        den = Interp2()
        den.create(p_min, 0.1e6, p_max, t_min, 1, t_max, get_density)
        return den

    def create_viscosity():
        vis = Interp2()
        vis.create(p_min, 0.1e6, p_max, t_min, 1, t_max, get_viscosity)
        return vis

    if data_version.ch4 >= 221024:
        specific_heat = 2225.062344139651
    else:
        # 之前随手写的，错了
        specific_heat = 1000.0
    return FluDef(
        den=create_density(), vis=create_viscosity(),
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


def show_all():
    from zmlx.plt import show_flu_def
    show_flu_def(create(name='ch4'), [4e6, 15e6], [274, 290])


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(show_all, close_after_done=False)
