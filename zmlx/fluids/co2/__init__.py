"""CO₂ 的流体定义（数据表版，**气相侧**）。

相态：**气相/蒸气支**（不是“随 P、T 自动切换相态”的通用 CO₂ 表）。在 CO₂ 确实是
气体的地方，它与参考状态方程一致（1 MPa 各温度、5 MPa 且 T≥290 K，与 CoolProp
的偏差 ≲1%）；但在 CO₂ 实际为液态/密相的地方（压力高于饱和线），整张表仍给出
**蒸气支**的数值，比真实密度低很多（实测对比，参考值由
:func:`zmlx.fluids.cp.co2_density` 给出，即 Span-Wagner 状态方程）：

- 250 K / 5 MPa：本表 227.4 kg/m³，参考 1058.9（比值 0.21）
- 270 K / 10 MPa：本表 322.5 kg/m³，参考 989.5（比值 0.33）
- 300 K / 30 MPa：本表 662.3 kg/m³，参考 959.7（比值 0.69）

所以要算**液态/密相/超临界** CO₂ 的密度，请用 :func:`zmlx.fluids.cp.co2_density`
或 :mod:`zmlx.fluids.co2_lyx`（全相态、0.1 MPa 网格，节点取 NIST 稳定相），
**不要**用本模块。:mod:`zmlx.fluids.nist.co2` 是 1 MPa 网格的 NIST 表，单相区
与 CoolProp 吻合，但近饱和区受 1 MPa 网格限制只是气液两相的线性过渡。高压段（≥6 MPa）的网格值几乎是严格线性的
（每加 1 MPa 密度 +20 kg/m³、每升 10 K 密度 −20 kg/m³），这也说明它不是高保真的
稠密相数据。

读取本目录下的 ``den.txt`` / ``vis.txt``（:class:`Interp2` 序列化文件），由
``create_data.py`` 生成：压力 1~30 MPa（期望步长 0.1 MPa）、温度 250~300 K
（步长 1 K）。比热固定 2844.8 J/(kg·K)。

数值来源（见 ``create_data.py`` 的模块 docstring）：NIST Chemistry WebBook；
状态方程 Span & Wagner (1996), *A New Equation of State for Carbon Dioxide
Covering the Fluid Region ...*, J. Phys. Chem. Ref. Data 25(6) 1509-1596；
粘度 Laesecke & Muzny (2017), *Reference Correlation for the Viscosity of
Carbon Dioxide*, J. Phys. Chem. Ref. Data 46(1) 013107。``create_data.py`` 用的是
30 个压力节点 × 6 个温度节点（250~300 K）的线性二维插值。

**有效范围**：实测 ``den.xrange()/yrange()`` = (1.0e6, 3.01e7) Pa × (250, 301) K
—— 比 ``create_data.py`` 里的 ``p_max=30e6`` / ``t_max=300`` 各多一步，因为这些
``.txt`` 是用旧版内核的 ``Interp2.create`` 存下来的（那时 ``dx`` 被当作实际步长）。
**域外查询被夹到最近的边界值**，不报错、不外推。

**实现说明**：**内核无对应实现**。内核只有水与甲烷的关联式
（内核），没有 CO₂ 的密度/粘度；内核只通过 ``FluDef``
的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费这张表。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有），说明数据表来源与范围。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询由插值器外推”，
实际 ``Interp2.get`` 默认 ``no_external=True``（夹到边界值）；同时补相态、文献出处、
实测有效域与内核无对应实现的说明。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 相态原写“随 P、T 变、高压段进入
密相”，实测该表全程是**气相支**：在 CO₂ 实际为液态/密相处比 CoolProp 的参考值低
0.21~0.69 倍（数据见上表）。补“密相 CO₂ 请改用 cp/ 或 nist.co2”的指引，并记录
高压段网格值近似线性这一旁证。

Modified by WorkBuddy, 2026-12-21: 订正密相 CO₂ 的推荐模块 —— ``nist.co2`` 近饱和区
受 1 MPa 网格限制，改为推荐全相态的 ``co2_lyx``。
"""

# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
import os

from zmlx.exts import Interp2
from zmlx.system import warn
from zmlx.tfc.config import TherFlowConfig


def create(name=None):
    """
    创建CO2数据；压力范围：1MPa到30MPa；温度范围250K到300K

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: CO₂ 定义 —— ``den`` / ``vis`` 是读入的 P×T 插值表（域外查询被夹到
        边界值，不报错），``specific_heat=2844.8`` J/(kg·K) 为常数。
        可直接用于 ``tfc.create(fludefs=[...])``。

    Notes:
        本函数**不生成**数据，只加载同目录的序列化文件；范围/分辨率由
        ``create_data.py`` 决定（要改就改它并重新生成两个 ``.txt``）。
        比热 2844.8 是常数（参考百度百科的 CO₂ 条目，见函数内注释），不随
        P、T 变化 —— 需要真实 cp(P,T) 时请用 ``zmlx.fluids.cp.co2_specific_heat``。

        返回类型写的是 ``TherFlowConfig.FluProperty``，它只是 ``FluDef`` 的别名
        （``zmlx/tfc/config.py`` 里的 ``FluProperty = FluDef``），两者没有区别。

        ⚠ **这是气相侧的表**：CO₂ 实际为液态/密相时（压力高于饱和线），它给出的
        密度远低于真实值（如 250 K/5 MPa 给 227 kg/m³，参考 EOS 是 1059；300 K/
        30 MPa 给 662，参考是 960）。建稠密相 CO₂ 模型请改用
        :func:`zmlx.fluids.cp.co2_density` 或 :mod:`zmlx.fluids.co2_lyx`。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（单位、默认值、表来源、别名说明）。

    Modified by DeepSeek, 2026-11-20: **修正错误** —— “域外由插值器外推”改为
        “夹到边界值”；补“不生成数据、只加载”与常数比热的替代方案。

    Modified by DeepSeek, 2026-11-20: 补“本表是气相侧、密相区偏低”的警告与替代模块。
    """
    # Co2的比热:
    # 参考：https://baike.baidu.com/item/%E4%BA%8C%E6%B0%A7%E5%8C%96%E7%A2%B3/349143
    #
    specific_heat = 2844.8
    return TherFlowConfig.FluProperty(
        den=Interp2(path=os.path.join(os.path.dirname(__file__), 'den.txt')),
        vis=Interp2(path=os.path.join(os.path.dirname(__file__), 'vis.txt')),
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    flu = create()
    print(flu)
    try:
        from zmlx.plt import show_field2

        show_field2(flu.den, [1e6, 20e6], [270, 290])
        show_field2(flu.vis, [1e6, 20e6], [270, 290])
    except Exception:
        pass
