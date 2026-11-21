"""CO₂ 的流体定义（数据表版，**全相态**：气相、液相、超临界）。

读取本目录下的 ``den.txt`` / ``vis.txt``（:class:`Interp2` 序列化文件），由
``create_data.py`` 从 NIST Chemistry WebBook 的等温线数据生成：

- 状态方程 Span & Wagner (1996), *A New Equation of State for Carbon Dioxide
  Covering the Fluid Region ...*, J. Phys. Chem. Ref. Data 25(6) 1509-1596；
- 粘度 Laesecke & Muzny (2017), *Reference Correlation for the Viscosity of
  Carbon Dioxide*, J. Phys. Chem. Ref. Data 46(1) 013107。

网格：压力 0.1~60 MPa、步长 0.1 MPa（600 个节点）；温度 250~380 K、步长 1 K
（131 个节点）；节点值就是 NIST 在该 (P, T) 下的**稳定相**数值，节点之间双线性插值。
因此在 T < 304.13 K 的饱和线处，密度与粘度有真实的气-液跳变（例如 280 K：4.1 MPa
气相 118 kg/m³，4.2 MPa 液相 884 kg/m³），插值表在跳变两侧的两个节点之间线性过渡
（宽度 0.1 MPa 或 1 K）。比热固定 2844.8 J/(kg·K)（FluDef 只支持常数比热）。

校核（2026-11-20）：

- 与 CoolProp（Span-Wagner）一致：250 K/5 MPa 1058.9、270 K/10 MPa 989.5、
  300 K/30 MPa 959.7 kg/m³；
- 与 :mod:`zmlx.fluids.nist.co2` 的 ``data.txt``（独立的 2024 年 NIST 导出）在
  2954 个共同节点上，密度中位差 0.0004%、粘度中位差 0.09%；唯一大于 1% 的一点是
  ``data.txt`` 把 284 K 的饱和气相行按三位有效数字写成 4.60 MPa 造成的；
- 每条等温线上密度都随压力单调增加。

**域外查询被夹到最近的边界值**，不报错、不外推。

2026-11-20 之前的 ``den.txt`` / ``vis.txt`` 只有**气相支**（1~30 MPa、250~301 K）：
在 CO₂ 实际为液态/密相的地方，它给出的密度比真实值低很多（250 K/5 MPa 227 kg/m³，
参考 1059；281.5 K/18.5 MPa 469，参考 980；300 K/30 MPa 662，参考 960），粘度低
约 2~4 倍。气相区（低于饱和压力）两张表一致。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有 CO₂ 的密度/粘度；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费这张表。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有），说明数据表来源与范围。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询由插值器外推”，
实际 ``Interp2.get`` 默认 ``no_external=True``（夹到边界值）；同时补相态、文献出处、
实测有效域与 C++ 无对应实现的说明。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 相态原写“随 P、T 变、高压段进入
密相”，实测该表全程是**气相支**：在 CO₂ 实际为液态/密相处比 CoolProp 的参考值低
0.21~0.69 倍（数据见上表）。补“密相 CO₂ 请改用 cp/ 或 nist.co2”的指引，并记录
高压段网格值近似线性这一旁证。

Modified by Claude, 2026-11-20: **替换数据** —— ``den.txt`` / ``vis.txt`` 改为
NIST（Span-Wagner + Laesecke-Muzny）全相态稳定相数据，范围扩大到 0.1~60 MPa、
250~380 K，并新增生成脚本 ``create_data.py``；docstring 改写为新数据的来源、网格、
饱和线处理与校核结果，旧表的偏差保留在最后一段备查。
"""

from zmlx.system import warn
# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
import os


from zmlx.exts import Interp2
from zmlx.tfc.config import TherFlowConfig


def create(name=None):
    """
    创建CO2数据（全相态）；压力范围：0.1MPa到60MPa；温度范围250K到380K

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

        表格是**全相态**的稳定相数据（气相、液相、超临界，见模块 docstring）：
        液态/密相 CO₂ 也可以直接用本函数，例如 250 K/5 MPa 给 1058.9 kg/m³，
        300 K/30 MPa 给 959.7 kg/m³，与 Span-Wagner 状态方程一致。饱和线处的
        气-液跳变在相邻两个网格节点之间线性过渡。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（单位、默认值、表来源、别名说明）。

    Modified by DeepSeek, 2026-11-20: **修正错误** —— “域外由插值器外推”改为
        “夹到边界值”；补“不生成数据、只加载”与常数比热的替代方案。

    Modified by DeepSeek, 2026-11-20: 补“本表是气相侧、密相区偏低”的警告与替代模块。

    Modified by Claude, 2026-11-20: 加载的 ``den.txt`` / ``vis.txt`` 换成全相态 NIST
        数据（0.1~60 MPa、250~380 K）；首行范围与“气相侧”警告改为新数据的说明。
        函数代码未改。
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
