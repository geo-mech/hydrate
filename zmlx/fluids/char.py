
"""焦炭（char，固相）的流体定义。

相态：固相（不可流动）。常数属性：密度默认 1100 kg/m³（数据给出的范围是
1100~1800）、粘度 1e30 Pa·s（视为不可流动）、比热 1380 J/(kg·K)。没有温度/
压力参数 —— 与 P、T 无关，因此也没有插值表。

数值来源：代码里只写了 “Data from Maryelin”、密度“在 1100 到 1800 之间”，
**没有给文献**；比热 1380 J/(kg·K) 同样没有出处。要引用请自行补文献。密度由
``create`` 的参数给定，实现里**没有断言**（给到 1100~1800 之外也不会报错）。

``vis = 1e30`` 是“不可流动”的约定写法，正好等于内核粘度上限 ``ZML_VIS_MAX``
（``zml/fluid.h``）。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有焦炭的物性；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的常数 ``den`` / ``vis`` 表和
``specific_heat`` 消费它。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: 补相态、数值出处缺失的说明（密度/比热都无
文献）、无断言，以及 C++ 无对应实现。
"""

from zmlx.system import warn
# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
from zmlx.exts import FluDef


def create(den=1100, name=None):
    """
    Data from Maryelin.
        密度在1100到1800之间

    Args:
        den: 密度 [kg/m³]，默认 1100。实现里**没有断言**；数据给出的范围是
            1100~1800。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 焦炭定义 —— 使用给定密度、``vis=1.0e30`` Pa·s（不可流动）、
        ``specific_heat=1380`` J/(kg·K)；三者都是常数。

    Notes:
        三个数都以 ``float`` 传入 :class:`FluDef`，内部被包成常数插值场
        （``Interp2.create_const``）：任意 P、T 返回同一值，域外也不报错。
        ``den`` 仍受 :class:`FluDef` 自身的断言约束（``1e-3 < den <= 1e7``），
        1100~1800 之间当然没问题。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（默认值、单位、无断言）。

    Modified by DeepSeek, 2026-11-20: 补常数插值场与 FluDef 侧的断言边界。
    """
    vis = 1.0e30
    specific_heat = 1380
    return FluDef(
        den=den, vis=vis, specific_heat=specific_heat,
        name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    print(create())
