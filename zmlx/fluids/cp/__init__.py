"""基于 CoolProp 的纯流体物性计算.

使用 Helmholtz 能量状态方程，对标 NIST REFPROP，误差 < 0.1%。
覆盖 8 种流体，每种提供密度、粘度、比热三个函数。

    导入:   from zmlx.fluids.cp import h2o_density
    调用:   rho = h2o_density(P=10e6, T=300)   # P(Pa), T(K) → kg/m³
    绘图:   python -m zmlx.fluids.cp._ch4
    对比:   python -m zmlx.fluids.rkt._compare_rkt_and_cp

流体列表
--------
    H₂O     Water        h2o_density / h2o_viscosity / h2o_specific_heat
    H₂      Hydrogen     h2_density  / h2_viscosity  / h2_specific_heat
    He      Helium       he_density  / he_viscosity  / he_specific_heat
    CH₄     Methane      ch4_density / ch4_viscosity / ch4_specific_heat
    C₂H₆    Ethane       c2h6_density/ c2h6_viscosity/ c2h6_specific_heat
    N₂      Nitrogen     n2_density  / n2_viscosity  / n2_specific_heat
    O₂      Oxygen       o2_density  / o2_viscosity  / o2_specific_heat
    CO₂     CO2          co2_density / co2_viscosity / co2_specific_heat

绘图
----
    from zmlx.fluids.cp._plot import plot_contours
    plot_contours("CH4", ch4_density, ch4_viscosity, ch4_specific_heat)

C++ 对应
--------
    **内核无对应实现** —— C++ 侧不认识 CoolProp，``zml/data/`` 里只硬编码了水与
    甲烷两条 Sanchez et al. (2018) 关联式（``h2o.h`` / ``ch4.h``）。

    本子包只提供 ``fn(P, T)`` 形式的物性函数（返回 float），**不是** ``FluDef``；
    要交给内核，得先转成 p-T 表：用 :func:`zmlx.fluids.cp.create_fludef` 采样成
    ``FluDef``（``den`` / ``vis`` 是 ``linterp2d``、``specific_heat`` 取范围内均值
    常数），或自己在自己的模型里采样。内核只消费 ``zml/fluid.h`` 里 ``fludef_ty``
    的这三项，不会去调用 CoolProp。

    依赖第三方库 ``CoolProp``：未安装时本子包 ``import`` 即抛
    ``ModuleNotFoundError``（带安装提示）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」小节（内核无对应实现、需先转成
FluDef 的 p-T 表、CoolProp 是外部依赖），原有流体清单与用法保留。
"""

try:
    from zmlx.fluids.cp._c2h6 import c2h6_density, c2h6_specific_heat, c2h6_viscosity
    from zmlx.fluids.cp._co2 import co2_density, co2_specific_heat, co2_viscosity
    from zmlx.fluids.cp._h2 import h2_density, h2_specific_heat, h2_viscosity
    from zmlx.fluids.cp._h2o import h2o_density, h2o_specific_heat, h2o_viscosity
    from zmlx.fluids.cp._he import he_density, he_specific_heat, he_viscosity
    from zmlx.fluids.cp._ch4 import ch4_density, ch4_specific_heat, ch4_viscosity
    from zmlx.fluids.cp._n2 import n2_density, n2_specific_heat, n2_viscosity
    from zmlx.fluids.cp._o2 import o2_density, o2_specific_heat, o2_viscosity
except ModuleNotFoundError as e:
    raise ModuleNotFoundError(
        f"{e}\n\nCoolProp 未安装，请运行:  pip install CoolProp\n"
        f"CoolProp is not installed. Run: pip install CoolProp"
    ) from e

from zmlx.fluids.cp._create_fludef import create_fludef
