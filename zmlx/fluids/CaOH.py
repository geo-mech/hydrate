"""

@author: Maryelin

氢氧化钙（Ca(OH)₂，固体）：常数密度 2240 kg/m³、粘度 1e30 Pa·s（视为不可流动）、
比热 1565.66 J/(kg·K)。没有温度/压力参数 —— 与 P、T 无关，因此也没有插值表。

数值来源（见 :func:`create` 的 docstring）：密度与分子量取 kemicalinfo 的
Calcium hydroxide 条目；比热取 NIST WebBook 的 **Shomate 方程在 900 K 处的
液态 Cp = 116.0 J/(mol·K)** 除以摩尔质量 74.09 g/mol（116.0 / 0.07409 ≈ 1565.7
J/(kg·K)）。⚠ 与 CaO 一样，这是**单点、高温液态**的 cp，当常数用在常温会偏大。

``vis = 1e30`` 是“不可流动”的约定写法，正好等于内核粘度上限 ``ZML_VIS_MAX``
（``zml/fluid.h``）。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有 Ca(OH)₂ 的物性；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的常数 ``den`` / ``vis`` 表和
``specific_heat`` 消费它。

Modified by DeepSeek, 2026-11-20: 补物质/相态与常数取值。

Modified by DeepSeek, 2026-11-20: 补数值来源（kemicalinfo / NIST Shomate 900 K
值除以摩尔质量）、比热的单点性质与 C++ 无对应实现的说明。
"""
from zmlx.exts import FluDef


def create(name=None):
    """
    Density, MW = https://kemicalinfo.com/chemicals/calcium-hydroxide-caoh2/
    Specific Heat = https://webbook.nist.gov/cgi/cbook.cgi?ID=C1305620&Mask=FFF&Type=JANAFS&Plot=on#JANAFS
    liquid Phase Capacity (Shomate equation)
    Cp = 116.0 J/mol*K @ 900K
    MW = 74.09 g/mol 

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: Ca(OH)₂ 定义 —— ``den=2240`` kg/m³、``vis=1.0e30`` Pa·s
        （不可流动）、``specific_heat=1565.66`` J/(kg·K)；三者都是常数，
        任意 P、T 下相同。

    Notes:
        三个数都以 ``float`` 传入 :class:`FluDef`，内部被包成常数插值场
        （``Interp2.create_const``）：任意 P、T 返回同一值，域外也不报错。
        ``specific_heat`` 是 Shomate 方程 900 K 液态值 116.0 J/(mol·K) 除以
        摩尔质量 74.09 g/mol 的结果（≈1565.7），不是温度相关的 cp(T)。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（常数取值与单位）。

    Modified by DeepSeek, 2026-11-20: 补常数插值场与比热的推算方式。
    """

    den = 2240
    vis = 1.0e30
    specific_heat = 1565.66
    return FluDef(
        den=den, vis=vis, specific_heat=specific_heat,
        name=name)


if __name__ == '__main__':
    print(create())
