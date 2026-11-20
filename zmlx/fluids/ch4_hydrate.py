"""
定义甲烷水合物的基本参数

甲烷水合物（固相）：常数密度 919.7 kg/m³、粘度 1e30 Pa·s（视为不可流动）、
比热 2100 J/(kg·K)。没有温度/压力参数 —— 与 P、T 无关，因此也没有插值表。

数值来源：比热 2100 J/(kg·K) 来自 USGS FS-2007-3041（“比热随 P、T 略变，但幅度
很小，可视为常数，大约 2100”，见下面那段模块级字符串）；**密度 919.7 kg/m³ 在
代码里没有给出来源**（既不是文献引用也不是公式），只能按“约 0.92 g/cm³ 的水合物
骨架密度”这一常用取值来理解 —— 要引用请自行补文献。

``vis = 1e30`` 是“不可流动”的约定写法，正好等于内核粘度上限 ``ZML_VIS_MAX``
（``zml/fluid.h``）；内核 ``transport()`` 把 ``vis >= _VisMax`` 的组分当固体。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水和甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有水合物的密度/比热模型；当前内核也没有活跃的
水合物物性导出（``zml/dll/exports/update_hyd.h`` 引用的
``zml/alpha/hyd_base/`` 已不存在，Python 侧也没有绑定）。因此本模块的三个数
就是水合物的全部“物理”，内核只通过 ``FluDef``（``fludef_ty``）的
``den`` / ``vis`` 表和 ``specific_heat`` 常数消费它。

注意：下面 import 之后还留着一段**模块级字符串**（早期写在这里的参考说明，
它不是 docstring，也不是注释）；内容是“比热≈2100、随 T/P 变化很小”，与本模块
docstring 的比热说明一致，保留原样。

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补相态/常数取值/比热版本说明。

Modified by DeepSeek, 2026-11-20: 补数值来源（比热有出处、密度无出处）与
C++ 无对应实现的说明，以及 ``vis=1e30`` 与内核 ``ZML_VIS_MAX`` 的关系。
"""


from zmlx.system import warn
from zmlx.exts import data_version, FluDef

"""
甲烷水合物的比热随着温度和压力略有变化，但是变化的幅度很小，所以可以视为常数:
参考：
https://pubs.usgs.gov/fs/2007/3041/pdf/FS-2007-3041.pdf

大约2100左右

by 张召彬 
"""


def create(name=None):
    """
    创建甲烷水合物的定义（常数属性，任意 P、T 下相同）。

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 甲烷水合物定义 —— ``den=919.7`` kg/m³、``vis=1.0e30`` Pa·s
        （不可流动）、``specific_heat`` 为常数：``data_version.ch4_hydrate >=
        221024``（数据版本不早于 2022-10-24）时是 2100 J/(kg·K)，更早的数据
        版本退回旧值 1000。

    Notes:
        三个数都以 ``float`` 传入 :class:`FluDef`，内部被包成常数插值场
        （``Interp2.create_const``）：任意 P、T 下返回同一值，域外也不报错。
        ``vis=1.0e30`` 正好压在内核粘度上限 ``ZML_VIS_MAX`` 上（``zml/fluid.h``）。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/Returns、
    常数取值与比热的版本条件。

    Modified by DeepSeek, 2026-11-20: 补“常数插值场”与内核粘度上限的说明。
    """
    if data_version.ch4_hydrate >= 221024:
        specific_heat = 2100.0
    else:
        # 之前随手写的，错了
        specific_heat = 1000.0
    return FluDef(
        den=919.7,
        vis=1.0e30,
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    flu = create()
    print(flu)
