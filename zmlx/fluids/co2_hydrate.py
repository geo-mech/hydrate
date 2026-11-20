"""
定义二氧化碳水合物的基本参数

CO₂ 水合物（固相）：常数密度 1112 kg/m³、粘度 1e30 Pa·s（视为不可流动）、
比热 2190 J/(kg·K)。没有温度/压力参数 —— 与 P、T 无关，因此也没有插值表。

数值来源：密度 1112 kg/m³ 与比热 2190 J/(kg·K) 都来自
*Long-term viability of carbon sequestration in deep-sea sediments*,
Science Advances（doi 10.1126/sciadv.aao6588），见 :func:`create` 的 docstring。
早期版本这两个数是从甲烷水合物抄来的（919.7 / 2100），现已改掉。

``vis = 1e30`` 是“不可流动”的约定写法，正好等于内核粘度上限 ``ZML_VIS_MAX``
（``zml/fluid.h``）；内核 ``transport()`` 把 ``vis >= _VisMax`` 的组分当固体。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有 CO₂ 或 CO₂ 水合物的物性；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis`` 表和 ``specific_heat``
常数消费它。

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补相态与常数属性的默认取值。

Modified by DeepSeek, 2026-11-20: 补数值来源（Science Advances aao6588）、
C++ 无对应实现的说明与 ``vis=1e30`` 的内核含义。
"""


from zmlx.system import warn
from zmlx.exts import FluDef


def create(name=None, den=1112.0, specific_heat=2190.0):
    """
    密度：
        1112kg/m^3
        参考 https://www.science.org/doi/10.1126/sciadv.aao6588
            Long-term viability of carbon sequestration in deep-sea sediments
        注：
        之前的版本，拷贝自甲烷水合物，为919.7

    比热：
        默认2190
        参考 https://www.science.org/doi/10.1126/sciadv.aao6588
            Long-term viability of carbon sequestration in deep-sea sediments
        注：
        之前的版本，拷贝自甲烷水合物，为2100

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。
        den: 密度 [kg/m³]，默认 1112.0（早期版本沿用甲烷水合物的 919.7）。
        specific_heat: 比热 [J/(kg·K)]，默认 2190.0（早期版本沿用 2100）。

    Returns:
        FluDef: CO₂ 水合物定义 —— 三个属性都是常数、任意 P、T 下相同，其中
        ``vis`` 固定为 1.0e30 Pa·s（不可流动）。

    Notes:
        ``den`` / ``specific_heat`` 都是 ``float``，会被 :class:`FluDef` 包成常数
        插值场（``Interp2.create_const``）：任意 P、T 返回同一值，域外也不报错。
        ``den`` 的可行范围受 FluDef 断言限制（``1e-3 < den <= 1e7``）；``vis``
        固定 1e30，正好等于内核粘度上限 ``ZML_VIS_MAX``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（默认值、单位、常数性质）。

    Modified by DeepSeek, 2026-11-20: 补常数插值场、den 的可行范围与 vis 的内核上限。
    """
    return FluDef(
        den=den,  # 之前的版本，拷贝自甲烷水合物，为919.7
        vis=1.0e30,
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    flu = create()
    print(flu)
