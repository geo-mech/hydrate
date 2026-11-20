"""

@author: Maryelin

氧化钙（CaO，固体）：常数密度 3340 kg/m³、粘度 1e30 Pa·s（视为不可流动）、
比热 946.51 J/(kg·K)。没有温度/压力参数 —— 与 P、T 无关，因此也没有插值表。

数值来源（见 :func:`create` 的 docstring）：密度与分子量取 PubChem 的
Calcium oxide 条目；比热取 NIST WebBook 的 **Shomate 方程在 900 K 处的液态
Cp = 53.08 J/(mol·K)** 除以摩尔质量 56.08 g/mol（53.08 / 0.05608 ≈ 946.5
J/(kg·K)）。⚠ 所以这个比热是**单点的、高温液态值**，当成常数用在常温下会偏大；
需要真实 cp(T) 时请自行按温度分段。

``vis = 1e30`` 是“不可流动”的约定写法，正好等于内核粘度上限 ``ZML_VIS_MAX``
（``zml/fluid.h``）。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有 CaO 的物性；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的常数 ``den`` / ``vis`` 表和
``specific_heat`` 消费它。

Modified by DeepSeek, 2026-11-20: 补物质/相态与常数取值。

Modified by DeepSeek, 2026-11-20: 补数值来源（PubChem / NIST Shomate 900 K 值
除以摩尔质量）、比热的单点性质与 C++ 无对应实现的说明。
"""

from zmlx.exts import FluDef


def create(name=None):
    """
    Calcium oxide appears as an odorless, white or gray-white solid in the form of hard lumps
    Density, MW = https://pubchem.ncbi.nlm.nih.gov/compound/Calcium-oxide
    Specific Heat = https://webbook.nist.gov/cgi/cbook.cgi?ID=C1305788&Mask=2
    liquid Phase Capacity (Shomate equation)
    Cp = 53.08 J/mol*K @ 900K
    MW = 56.08 

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: CaO 定义 —— ``den=3340`` kg/m³、``vis=1.0e30`` Pa·s（不可流动）、
        ``specific_heat=946.51`` J/(kg·K)；三者都是常数，任意 P、T 下相同。

    Notes:
        三个数都以 ``float`` 传入 :class:`FluDef`，内部被包成常数插值场
        （``Interp2.create_const``）：任意 P、T 返回同一值，域外也不报错。
        ``specific_heat`` 是 NIST Shomate 方程 900 K 液态值 53.08 J/(mol·K) 除以
        摩尔质量 56.08 g/mol 的结果（≈946.5），**不是**温度相关的 cp(T)。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（常数取值与单位）。

    Modified by DeepSeek, 2026-11-20: 补常数插值场与比热的推算方式。
    """

    den = 3340
    vis = 1.0e30
    specific_heat = 946.51
    return FluDef(
        den=den, vis=vis, specific_heat=specific_heat,
        name=name)


if __name__ == '__main__':
    print(create())
