"""
Define the property of oil.

data From Maryelin. 2022.11.16

by 张召彬

注意，此处定义的oil为重油，粘度非常大，如下所示，可见在温度低于350K的时候，它的粘性比水大了
将近3个数量级，因此几乎是很难流动的。

这个油必须加热，才能具有有效的流动性

p = 10000000.0Pa, T = 280K, vis = 5251.493255037484Pa.s, den = 1021.593999kg/m^3
p = 10000000.0Pa, T = 300K, vis = 177.86679222419696Pa.s, den = 1010.364799kg/m^3
p = 10000000.0Pa, T = 350K, vis = 1.0572068369257646Pa.s, den = 982.291799kg/m^3
p = 10000000.0Pa, T = 400K, vis = 0.07505289708588177Pa.s, den = 954.218799kg/m^3
p = 10000000.0Pa, T = 500K, vis = 0.006981110014281144Pa.s, den = 898.072799kg/m^3

NOTE (2026-10-09): the five lines above are the values of the CORRELATIONS
themselves (with `b3 = 0.00511938` and the 273.15 K offset), i.e. what
get_viscosity() / get_density() return. NOTE (2026-10-10): `__main__` prints the
values of the built Interp2 table instead -- that table is sampled on a uniform
grid, so for a steep function such as the viscosity its numbers differ slightly
from the correlation (density, being linear in P and T, matches exactly). The
values that used to be here came from `b3 = int(0.00511938)` (truncated to 0,
which annihilated the pressure term) and from the `(temp - 273.5)` typo in
get_density; in particular the old T=300K entry (vis=97.294) was WRONG --
the correlation gives ~177.87.

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

本模块的密度/粘度都是关联式，在 :func:`create` 的采样域上生成 P×T 插值表
（p 步长 1 MPa、T 步长 10 K）；比热默认 1800 J/(kg·K)。默认采样域是
270~1000 K、1~40 MPa，但关联式原文的适用范围只到 200 ℃（约 473 K）与
10 MPa，再往上属于**外推** —— 这里说的是**关联式本身**超出原文的验证范围，
不是插值查表的行为（查表在域外是夹到边界值，不外推）。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有油的密度/粘度模型；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费本模块生成的表。

Modified by DeepSeek, 2026-11-20: 补模型类型/采样分辨率/默认采样域，并标出关联式
原文的适用范围（超出即外推）。

Modified by DeepSeek, 2026-11-20: 区分“关联式外推”与“查表域外夹取”，并补
C++ 无对应实现的说明。
"""

from zmlx.system import warn
from math import log, exp


from zmlx.exts import Interp2, FluDef


def create(t_min=270, t_max=1000, p_min=1e6, p_max=40e6, name=None,
           specific_heat=None):
    """
    创建重油的流体定义。

    Args:
        t_min / t_max: 温度采样范围 [K]，默认 270 / 1000。实现里**没有断言**；
            473 K（200 ℃）以上是关联式原文范围之外（外推）。
        p_min / p_max: 压力采样范围 [Pa]，默认 1e6 / 40e6（同样没有断言；
            关联式原文只到 10 MPa，更高为外推）。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。
        specific_heat: 比热 [J/(kg·K)]；None（默认）则取 1800。

    Returns:
        FluDef: 重油定义。``den`` / ``vis`` 是 P×T 插值表（p 步长 1 MPa、
        T 步长 10 K），``specific_heat`` 为常数。可直接用于
        ``tfc.create(fludefs=[...])``。

    Notes:
        密度关联式（Nourozieh 2015）对 P、T 都线性，插值表与关联式一致；粘度
        关联式（Mehrotra & Svrcek 1986）随温度近似指数下降，低温段很陡，
        均匀网格采样出的表与关联式有微小差异（见模块 docstring 的参考值）。

        表域外查询被夹到边界值（``Interp2.get`` 默认 ``no_external=True``），
        不报错、不外推；有效域实测就是 ``[p_min, p_max] × [t_min, t_max]``
        （内核采样把两端对齐到整数步，个别参数下上界会多出至多一步）。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/Returns
    （默认值、单位、采样分辨率、关联式适用范围、表与关联式的差异）。

    Modified by DeepSeek, 2026-11-20: 补表域外夹取行为与有效域范围。
    """
    def get_density(pressure, temp):
        """
        Nourozieh, H., et al. (2015). "Density and Viscosity of Athabasca Bitumen Samples at Temperatures up to 200° C and Pressures up to 10 MPa." SPE Reservoir Evaluation & Engineering 18(03): 375-386.
        """
        a1 = 1021.62  # kg*m^-3
        a2 = - 0.58976  # kg*m^-3 * C^-1
        a4 = 0.382  # 1/MPa
        a5 = 0.00283  # C^-1
        # ⚠️ 两处的 Kelvin->Celsius 偏移必须一致，且只能是 273.15：
        #    这里曾把 alpha 写成 (temp - 273.5)（全仓库唯一一处 273.5），
        #    与下面 density 的 273.15 自相矛盾 —— 273.15 才是精确的换算常数。
        alpha = a4 + a5 * (temp - 273.15)  # temp = Kelvin to Celsius
        den_o = a1 + a2 * (temp - 273.15)  # temp = Kelvin to Celsius
        den = den_o + alpha * (pressure * 0.000001)  # Pressure Mpa
        return den

    def get_viscosity(pressure, temp):  # Mehrotra and Svrcek, 1986
        """
        Mehrotra, A. K. and W. Y. Svrcek (1986).
        "Viscosity of compressed athabasca bitumen." The Canadian Journal of Chemical Engineering 64(5): 844-847.
        """
        b1 = 22.8515
        b2 = -3.5784
        # ⚠️ 必须保留小数：这里曾经误写成 int(0.00511938)，被截断成 0，
        #    于是压力项整个消失 —— 粘度退化成只与温度有关（40MPa 下比真值
        #    小 13.6 倍）。见本模块 docstring 的参考值。
        b3 = 0.00511938
        A = (b1 + (b2 * log(temp))) + (b3 * (pressure * 0.000001))
        vis_oil = 0.001 * (exp(exp(A)))
        return vis_oil

    def create_density():
        den = Interp2()
        den.create(p_min, 1e6, p_max, t_min, 10, t_max, get_density)
        return den

    def create_viscosity():
        vis = Interp2()
        vis.create(p_min, 1e6, p_max, t_min, 10, t_max, get_viscosity)
        return vis

    if specific_heat is None:
        specific_heat = 1800

    return FluDef(den=create_density(), vis=create_viscosity(),
                  specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    flu = create()
    print(flu)
    for p, T in [(10e6, 280), (10e6, 300), (10e6, 350), (10e6, 400),
                 (10e6, 500)]:
        vis = flu.vis(p, T)
        den = flu.den(p, T)
        print(f'p = {p}Pa, T = {T}K, vis = {vis}Pa.s, den = {den}kg/m^3')
    try:
        from zmlx.plt import show_field2

        show_field2(flu.vis, [1e6, 40e6], [300, 1000])
        show_field2(flu.den, [1e6, 40e6], [300, 1000])
    except Exception:
        pass

    """
p = 10000000.0Pa, T = 280K, vis = 5251.493255037484Pa.s, den = 1021.593999kg/m^3
p = 10000000.0Pa, T = 300K, vis = 177.86679222419696Pa.s, den = 1010.364799kg/m^3
p = 10000000.0Pa, T = 350K, vis = 1.0572068369257646Pa.s, den = 982.291799kg/m^3
p = 10000000.0Pa, T = 400K, vis = 0.07505289708588177Pa.s, den = 954.218799kg/m^3
p = 10000000.0Pa, T = 500K, vis = 0.006981110014281144Pa.s, den = 898.072799kg/m^3

NOTE (2026-10-09): the five lines above are the values of the CORRELATIONS
themselves (with `b3 = 0.00511938` and the 273.15 K offset), i.e. what
get_viscosity() / get_density() return. NOTE (2026-10-10): `__main__` prints the
values of the built Interp2 table instead -- that table is sampled on a uniform
grid, so for a steep function such as the viscosity its numbers differ slightly
from the correlation (density, being linear in P and T, matches exactly). The
values that used to be here came from `b3 = int(0.00511938)` (truncated to 0,
which annihilated the pressure term) and from the `(temp - 273.5)` typo in
get_density; in particular the old T=300K entry (vis=97.294) was WRONG --
the correlation gives ~177.87.
    """
