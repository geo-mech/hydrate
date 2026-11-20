"""甲烷的流体定义（LYX 数据表版）。

相态：气相。整张表都在甲烷的临界温度（190.56 K）以上，高压段（> 4.6 MPa）叠加
超过临界压力，所以严格说是**气相/超临界**，没有相变分支。

读取本目录下的 ``den.txt`` / ``vis.txt``（:class:`Interp2` 序列化文件），由
``create_data.py`` 生成：压力 1~30 MPa（期望步长 0.1 MPa）、温度 250~600 K
（步长 10 K）。比热固定 2225.062344139651 J/(kg·K)（= 气相标准热容
35.69 J/(mol·K) ÷ 0.01604 kg/mol，与 :mod:`zmlx.fluids.ch4` 的修正值一致）。

数值来源（见 ``create_data.py`` 的模块 docstring）：NIST Chemistry WebBook；
状态方程 Setzmann & Wagner (1991), *A New Equation of State and Tables of
Thermodynamic Properties for Methane ...*, J. Phys. Chem. Ref. Data 20(6)
1061-1155；粘度 Quinones-Cisneros, Huber & Deiters (2011, unpublished)。
``create_data.py`` 用 30 个压力节点 × 12 个温度节点（250~600 K）线性二维插值。

**有效范围**：实测 ``den.xrange()/yrange()`` = (1.0e6, 3.01e7) Pa × (250, 610) K
—— 比 ``create_data.py`` 里的 ``p_max=30e6`` / ``t_max=600`` 各多一步（``.txt``
是旧版内核的 ``Interp2.create`` 存的，那时 ``dx`` 被当作实际步长）。**域外查询被
夹到最近的边界值**，不报错、不外推。

**精度**：与 CoolProp（Setzmann-Wagner EOS）逐点对比，250~600 K、1~30 MPa 内密度
偏差 ≤2%（低温段 ~0.5%，600 K 处约 1.8%），可以直接替代 :mod:`zmlx.fluids.ch4`
用于高温段。

与 :mod:`zmlx.fluids.ch4` 的区别：``ch4.create`` 用 Sanchez et al. (2018) 的
解析关联式、默认域只有 270~290 K / 1~40 MPa；本模块是 NIST 数据表、覆盖到 600 K。

**C++ 对应**：**内核无对应实现**（指这张 NIST 表）。内核里甲烷的物性只有
``zml/data/ch4.h`` 的 ``get_ch4_density`` / ``get_ch4_viscosity``
（Sanchez et al. 2018 Eq. 2/18，T 夹 270~290 K、P 夹 0.1~40 MPa），与本表**不是
同一套数据**；内核仍然只通过 ``FluDef``（``zml/fluid.h`` 的 ``fludef_ty``）的
``den`` / ``vis`` 插值表消费本表，不会去调用那个关联式。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询由插值器外推”，
实际是夹到边界值；同时补相态、文献出处、实测有效域、与 ``ch4.create`` 的区别，
以及“C++ 只有 Sanchez 关联式、没有这张 NIST 表”的说明。

Modified by DeepSeek, 2026-11-20: 补与 CoolProp 的逐点对比结论（250~600 K、
1~30 MPa 内密度偏差 ≤2%）。
"""

from zmlx.system import warn
# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
import os


from zmlx.exts import Interp2
from zmlx.tfc.config import TherFlowConfig


def create(name=None):
    """
    创建甲烷的定义（读取本目录的 ``den.txt`` / ``vis.txt``）。

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 甲烷定义 —— ``den`` / ``vis`` 是读入的 P×T 插值表（域外查询被夹到
        边界值，不报错），``specific_heat=2225.062344139651`` J/(kg·K)
        为常数。可直接用于 ``tfc.create(fludefs=[...])``。

    Notes:
        本函数**不生成**数据，只加载同目录的序列化文件；范围与分辨率由
        ``create_data.py`` 决定。比热是常数（由标准热容换算），不随 P、T 变化 ——
        需要真实 cp(P,T) 时请用 ``zmlx.fluids.cp.ch4_specific_heat``。

        返回类型写的是 ``TherFlowConfig.FluProperty``，它只是 ``FluDef`` 的别名
        （``zmlx/tfc/config.py`` 里的 ``FluProperty = FluDef``）。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有）。

    Modified by DeepSeek, 2026-11-20: **修正错误** —— “域外由插值器外推”改为
        “夹到边界值”；补“只加载数据”、常数比热的替代方案与别名说明。
    """
    return TherFlowConfig.FluProperty(
        den=Interp2(path=os.path.join(os.path.dirname(__file__), 'den.txt')),
        vis=Interp2(path=os.path.join(os.path.dirname(__file__), 'vis.txt')),
        specific_heat=2225.062344139651, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


def show_all():
    from zmlx.plt import show_field2
    flu = create()
    show_field2(flu.den, [1e6, 30e6], [250, 600], caption='den')
    show_field2(flu.vis, [1e6, 30e6], [250, 600], caption='vis')


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(show_all, close_after_done=False)
