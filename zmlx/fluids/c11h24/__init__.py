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
  粘度式（与 :mod:`zmlx.fluids.oil` 同一个式子），``b3=0.00511938`` 保留压力项。

**有效范围**：重新生成的 ``vis.txt`` 是 (1.0e6, 4.0e7) Pa × (280, 600) K；
``den.txt`` 仍是旧内核生成的 (1.0e6, 4.1e7) Pa × (280, 601) K（比生成器参数
多一步）。两者对域外查询都夹到最近的边界值，不报错、不外推。

**实现说明**：**内核无对应实现**。内核只有水与甲烷的关联式
（内核），没有十一烷的任何模型；内核只通过 ``FluDef``
的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费这张表。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补数据表来源/采样范围与默认比热。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询由插值器外推”，
实际是夹到边界值；同时补相态、两个关联式的文献出处、实测有效域、粘度与压力无关
的已知缺陷，以及内核无对应实现的说明。

Modified by DeepSeek, 2026-12-22: **修正错误** —— 恢复粘度关联式 ``b3`` 的浮点
系数并重新生成 ``vis.txt``，压力依赖不再丢失；有效范围与生成器参数一致。
"""
import os

from zmlx.exts import FluDef, Interp2
from zmlx.system import warn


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
        ``den`` / ``vis`` 均随 P、T 变化，由 ``create_data.py`` 的关联式生成；
        本函数只加载数据、不重算。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/Returns。

    Modified by DeepSeek, 2026-11-20: **修正错误** —— “域外由插值器外推”改为
        “夹到边界值”；补粘度表与压力无关的提示。

    Modified by DeepSeek, 2026-12-22: 删除粘度与压力无关的旧说明，默认表已用修正
        后的关联式重新生成。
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
