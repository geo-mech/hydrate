"""C11H24（十一烷）流体属性.

相态：液相（压缩液体）。密度/粘度都是 P×T 插值表。

读取本目录的 ``den.txt`` / ``vis.txt``（:class:`Interp2` 序列化文件），由
``create_data.py`` 生成：压力 1~40 MPa（期望步长 1 MPa）、温度 280~600 K
（步长 1 K）。比热默认 2157.82 J/(kg·K)（常数，代码里未给文献）。

数值来源：``create_data.py`` 调用的是 ``zmlx/fluids/conf/`` 里的两个关联式 ——

- 密度：``conf/liqu_density/c11h24.py``，COSTALD 压缩液体密度关联式
  （Thomson, Brobst & Hankinson 1982, AIChE J. 28(4) 671-676），饱和体积取自
  ``chemicals`` 包（Antoine 蒸气压 → 饱和液相体积）；原文标注 ``TEMP = (100-600)K``；
- 粘度：``conf/liqu_viscosity/c11h24.py``，Mehrotra & Svrcek (1986) 的压缩沥青
  粘度式（与 :mod:`zmlx.fluids.oil` 同一个式子）。

⚠ **已知缺陷（数据侧，本模块改不了）**：那个粘度关联式里 ``b3 = int(0.00511938)``
被截断成 ``0``，压力项因此消失，生成的 ``vis.txt`` **与压力无关**（实测固定
``T=400 K`` 时，``P=1 MPa`` 与 ``P=40 MPa`` 的 ``vis`` 完全相同）。密度仍有正常的
压力依赖。要修得改 ``conf/liqu_viscosity/c11h24.py`` 并重新生成 ``vis.txt``。

**有效范围**：实测 ``xrange()/yrange()`` = (1.0e6, 4.1e7) Pa × (280, 601) K ——
比 ``create_data.py`` 里的 ``p_max=40e6`` / ``t_max=600`` 各多一步（``.txt`` 是
旧版内核的 ``Interp2.create`` 存的，那时 ``dx`` 被当作实际步长）。**域外查询被夹到
最近的边界值**，不报错、不外推。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有十一烷的任何模型；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费这张表。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补数据表来源/采样范围与默认比热。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询由插值器外推”，
实际是夹到边界值；同时补相态、两个关联式的文献出处、实测有效域、粘度与压力无关
的已知缺陷，以及 C++ 无对应实现的说明。
"""
from zmlx.system import warn
import os

from zmlx.exts import Interp2, FluDef


def create(name=None, specific_heat=None):
    """
    创建十一烷（C11H24，液态）的定义。

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。
        specific_heat: 比热 [J/(kg·K)]；None（默认）则取 2157.82。

    Returns:
        FluDef: 十一烷定义 —— ``den`` / ``vis`` 是读入的 P×T 插值表（域外查询被夹到
        边界值，不报错），``specific_heat`` 为常数。可直接用于
        ``tfc.create(fludefs=[...])``。

    Notes:
        ``vis`` 表与压力无关（见模块 docstring 的已知缺陷），所以它实际只是
        ``T`` 的函数；``den`` 随 P、T 都变。本函数只加载数据、不重算。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/Returns。

    Modified by DeepSeek, 2026-11-20: **修正错误** —— “域外由插值器外推”改为
        “夹到边界值”；补粘度表与压力无关的提示。
    """
    if specific_heat is None:
        specific_heat = 2157.82  # J/kg K
    return FluDef(
        den=Interp2(path=os.path.join(os.path.dirname(__file__), 'den.txt')),
        vis=Interp2(path=os.path.join(os.path.dirname(__file__), 'vis.txt')),
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    import zmlx.algs.sys as warnings
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


def show_all():
    from zmlx.plt import show_field2
    flu = create()
    show_field2(flu.den, [1e6, 40e6], [280, 1000], caption='den.txt')
    show_field2(flu.vis, [1e6, 40e6], [280, 1000], caption='vis.txt')


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(show_all, close_after_done=False)
