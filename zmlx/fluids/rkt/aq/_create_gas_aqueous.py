"""基于 Reaktoro 溶解度自动创建水溶液 FluDef.

把 :mod:`zmlx.fluids.rkt.aq` 的气体溶解度/溶液密度换算成
:func:`zmlx.fluids._aqueous.create_aqueous` 需要的溶质参数：基准浓度取溶解度的一半、
密度倍率由 Reaktoro 算出的溶液密度与纯水密度之比给出、粘度倍率固定 1.0。

**C++ 对应**：**内核无对应实现**（内核没有气-液平衡求解，也没有水溶液密度模型）；
本模块的输出是 ``zml/fluid.h`` 里的 ``fludef_ty`` 组分树（水 + 各 ``<Gas>(aq)``
溶质），内核之后按 ``fluid_ty`` 的混合规则（密度体积可加、粘度体积加权、比热质量
加权）算整体物性。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有），补“溶解度 → 溶质
参数”的换算关系与 C++ 对应。
"""


def create_gas_aqueous(gas, P=10.0e6, T=300.0, h2o=None, name=None):
    """基于气体溶解度创建水溶液 FluDef.

    利用 Reaktoro 计算的气体溶解度和溶液密度，自动确定 create_aqueous
    所需的参数：参考浓度取溶解度的一半，密度倍率由 Reaktoro 计算，
    粘度倍率设为 1.0。

    Args:
        gas: 气体名称（str）或多个气体列表，如 'ch4' 或 ['ch4', 'co2']；
            可用名：``ch4`` / ``co2`` / ``n2`` / ``o2`` / ``h2`` / ``he``
            （大小写不敏感）。
        P: 压力 (Pa)，默认 10 MPa。**只在这一个压力点上**算溶解度与密度，
            所以返回的 FluDef 的密度倍率是“该 (P, T) 处”的快照值。
        T: 温度 (K)，默认 300 K。同上。
        h2o: 纯水 FluDef（None 则用 :func:`zmlx.fluids.h2o.create`，名字给成
            ``'H2O(aq)'`）。
        name: 溶液名称（None 则自动生成 ``'aq_' + 各气体名``）。

    Returns:
        FluDef: 多组分水溶液定义（组分 0 是水，其后每个气体一个 ``<Gas>(aq)``
        溶质），可直接用于 ``tfc.create(fludefs=[...])``。

    Raises:
        ValueError: ``gas``（或列表中的某一项）不在 ``_gases`` 里。

    Notes:
        两步近似值得知道：

        1. 线性化 —— Reaktoro 给的 ``den_times`` 是浓度 ``c_ref = w_sat/2`` 处的
           值，代码把浓度统一缩放到 **0.05**（``scale = 0.05 / c_ref``）后再传给
           :func:`zmlx.fluids.solution.create_solute`，前提是“密度随浓度线性变化”
           （依据见 ``zmlx/fluids/aqueous_density_linearity.md``）；
        2. 粘度 —— ``vis_times`` 固定 1.0，即假设溶解气体不改变溶液粘度（没有
           用 Reaktoro 的粘度，因为 Reaktoro 不提供输运属性）。

        因为只有单个 (P, T) 点的数据，溶质的密度倍数是一个常数、乘在水表上：
        所以这份溶液定义只在**接近该 (P, T)** 时可信。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises 的细节（可用气体、
        P/T 只是单点快照、name 的自动命名），以及 Notes —— 浓度线性化的缩放、
        粘度倍率固定 1.0 的原因与适用边界。
    """
    if h2o is None:
        from zmlx.fluids.h2o import create as create_h2o
        h2o = create_h2o(name='H2O(aq)')

    from zmlx.fluids import create_aqueous
    from zmlx.fluids.rkt.aq import (h2o_ch4_density, h2o_ch4_solubility,
                                    h2o_co2_density, h2o_co2_solubility,
                                    h2o_h2_density, h2o_h2_solubility,
                                    h2o_he_density, h2o_he_solubility,
                                    h2o_n2_density, h2o_n2_solubility,
                                    h2o_o2_density, h2o_o2_solubility)

    _gases = {
        'ch4': (h2o_ch4_density, h2o_ch4_solubility),
        'co2': (h2o_co2_density, h2o_co2_solubility),
        'n2': (h2o_n2_density, h2o_n2_solubility),
        'o2': (h2o_o2_density, h2o_o2_solubility),
        'h2': (h2o_h2_density, h2o_h2_solubility),
        'he': (h2o_he_density, h2o_he_solubility),
    }

    if isinstance(gas, str):
        gases = [gas]
    else:
        gases = list(gas)

    solutes = []
    for g in gases:
        g = g.lower()
        if g not in _gases:
            raise ValueError(f"Unknown gas '{g}'. Valid: {list(_gases.keys())}")

        fn_density, fn_solubility = _gases[g]

        w_sat = fn_solubility(P=P, T=T)
        c_ref = w_sat / 2.0

        rho0 = fn_density(0.0, P=P, T=T)
        rho_ref = fn_density(c_ref, P=P, T=T)
        den_times = rho_ref / rho0

        # 线性缩放至 0.05，保证 create_solute 二分搜索收敛
        # 假设密度与浓度线性：(den-1)/c = const
        scale = 0.05 / c_ref
        den_times = 1.0 + (den_times - 1.0) * scale

        sol_name = g.capitalize() if g.isalpha() else g.upper()
        solutes.append([f'{sol_name}(aq)', 0.05, den_times, 1.0])

    if name is None:
        name = 'aq_' + '_'.join(gases)

    return create_aqueous(name=name, h2o=h2o, solutes=solutes)


if __name__ == '__main__':
    print('=== 单气体 ===')
    for gas in ['ch4', 'co2', 'n2', 'o2', 'h2', 'he']:
        flu = create_gas_aqueous(gas, P=10e6, T=300)
        print(f'{gas:4s}  {flu.name:12s}  components: {[c.name for c in flu.components]}')

    print()
    print('=== 多气体 ===')
    flu = create_gas_aqueous(['ch4', 'co2'], P=10e6, T=300)
    print(f'{flu.name}: {[c.name for c in flu.components]}')
