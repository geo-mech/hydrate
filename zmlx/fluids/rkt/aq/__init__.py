"""基于 Reaktoro 的气体-水溶液密度计算.

气-液两相平衡下的水溶液密度。通过 EquilibriumSolver 自动将气体
在气相和水相之间分配，低于饱和溶解度时全部溶解，超过时水相为饱和态。

    导入:   from zmlx.fluids.rkt.aq import h2o_ch4_density
    调用:   rho = h2o_ch4_density(w=0.001, P=10e6, T=300)  # → kg/m³
    溶解度: w_sat = h2o_ch4_solubility(P=10e6, T=300)
    绘图:   python -m zmlx.fluids.rkt.aq._ch4

气体列表（溶解度从低到高）
--------------------------
    H2      h2o_h2_density / h2o_h2_solubility         极低
    He      h2o_he_density / h2o_he_solubility         极低
    CH4     h2o_ch4_density / h2o_ch4_solubility       低
    N2      h2o_n2_density / h2o_n2_solubility         低
    O2      h2o_o2_density / h2o_o2_solubility         中
    CO2     h2o_co2_density / h2o_co2_solubility       高（化学反应增溶）

绘图
----
    from zmlx.fluids.rkt.aq._plot import plot_density_ratio
    plot_density_ratio("CH4", h2o_ch4_density, w_max=0.003, fn_solubility=h2o_ch4_solubility)

C++ 对应
--------
    **内核无对应实现** —— 内核没有气-液平衡求解，也没有水溶液密度模型；它只按
    ``FluDef``（``zml/fluid.h`` 的 ``fludef_ty``）的 p-T 表取密度/粘度，并按
    ``fluid_ty`` 的体积可加规则混合组分。

    这里每个 ``h2o_<gas>_density(w, P, T)`` 里的 ``w`` 是**气体质量分数**（kg 气体 /
    kg 溶液），返回 kg/m³。要把它用到内核里，得走
    :func:`zmlx.fluids.rkt.aq.create_gas_aqueous`：它在给定 (P, T) 处算溶解度与
    密度倍率，反推出 ``create_aqueous`` 需要的溶质参数，最终产出多组分 ``FluDef``。

    依赖第三方库 ``Reaktoro``（+ ``phreeqc.dat``）：未安装时本子包 ``import`` 即抛
    ``ModuleNotFoundError``。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」小节（内核无气液平衡/水溶液密度、
需经 create_gas_aqueous 转成多组分 FluDef、Reaktoro 是外部依赖），原有气体清单与
绘图示例保留。
"""

try:
    from zmlx.fluids.rkt.aq._ch4 import h2o_ch4_density, h2o_ch4_solubility
    from zmlx.fluids.rkt.aq._co2 import h2o_co2_density, h2o_co2_solubility
    from zmlx.fluids.rkt.aq._h2 import h2o_h2_density, h2o_h2_solubility
    from zmlx.fluids.rkt.aq._he import h2o_he_density, h2o_he_solubility
    from zmlx.fluids.rkt.aq._n2 import h2o_n2_density, h2o_n2_solubility
    from zmlx.fluids.rkt.aq._o2 import h2o_o2_density, h2o_o2_solubility
except ModuleNotFoundError as e:
    raise ModuleNotFoundError(
        f"{e}\n\nReaktoro 未安装，请运行:  conda install -c conda-forge reaktoro"
    ) from e


from zmlx.fluids.rkt.aq._create_gas_aqueous import create_gas_aqueous