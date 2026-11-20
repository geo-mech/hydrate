
"""干酪根（kerogen，固相有机质）的流体定义。

相态：固相（不可流动）。常数属性：密度 2590 kg/m³、粘度 1e30 Pa·s（视为不可
流动）、比热 829 J/(kg·K)。没有温度/压力参数 —— 与 P、T 无关，因此也没有插值表
和采样域。

:func:`create` 是当前采用的版本（龙马溪组数据）：密度 2590 kg/m³ 出处
“Longmaxi FM (Baoyun Zhao 2021)”、比热 829 J/(kg·K) 出处 “Longmaxi Fm.
Xiang et al, 2020”（均见函数内注释）。:func:`create_flu_v0` 是早期版本
（密度 1500 kg/m³、比热 2000 J/(kg·K)，出处 Dang 2016 / Waples 2004），仅为
兼容保留 —— 两个版本都只是“整块有机质”的等效常数，不是随成熟度变化的模型。

``vis = 1e30`` 是“不可流动”的约定写法，正好等于内核粘度上限 ``ZML_VIS_MAX``
（``zml/fluid.h``）；内核 ``transport()`` 把 ``vis >= _VisMax`` 的组分当固体。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有干酪根的密度/比热；内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的常数 ``den`` / ``vis`` 表和
``specific_heat`` 消费它。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: 补相态、数值出处、两个版本的定位、C++ 无对应
实现的说明，以及 ``vis=1e30`` 与内核 ``ZML_VIS_MAX`` 的关系。
"""

from zmlx.system import warn
# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
from zmlx.exts import FluDef


def create_flu_v0():
    """
    Maryelin: for kerogen density:
        Dang, S. (2016). "A new approach to measure organic density." PETROPHYSICS.


    Maryelin: For the specific heat it was a little more difficult,
            usually the specific heat of the rock shale is assumed,
            so I followed this reference that studies the specific heat of the rock with TOC

            Waples, D. W. and J. S. Waples (2004).
            "A Review and Evaluation of Specific Heat Capacities of Rocks, Minerals, and Subsurface Fluids.
            Part 1: Minerals and Nonporous Rocks." Natural Resources Research 13(2): 97-122.

    Returns:
        FluDef: 早期版本的干酪根定义 —— ``den=1500`` kg/m³、``vis=1.0e30`` Pa·s、
        ``specific_heat=2000`` J/(kg·K)；本函数没有 name 参数，名字为空串。

    Modified by DeepSeek, 2026-11-20: 补 Returns（常数取值与单位）。
    """
    den = 1500
    specific_heat = 2000
    return FluDef(
        den=den,
        vis=1.0e30,
        specific_heat=specific_heat)


def create(name=None):
    """
    Data from Maryelin.

    Maryelin:
        This professor, because this time I made sure to look for more references that were more accurate for kerogen.
        It does not mean that the previous one are wrong, but with those articles I have better justification.

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 干酪根定义 —— ``den=2590`` kg/m³（龙马溪组，Baoyun Zhao 2021）、
        ``vis=1.0e30`` Pa·s（不可流动）、``specific_heat=829`` J/(kg·K)
        （Xiang et al. 2020）；三者都是常数，任意 P、T 下相同。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（常数取值与单位）。
    """

    den = 2590  # kg/m3 Longmaxi FM (Baoyun Zhao 2021)
    vis = 1.0e30
    specific_heat = 829  # J/ Kg K # Longmaxi Fm. Xiang etal, 2020
    return FluDef(
        den=den, vis=vis, specific_heat=specific_heat,
        name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    print(create())
