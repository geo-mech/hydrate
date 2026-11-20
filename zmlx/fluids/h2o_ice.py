
"""冰（固态水）的流体定义。

相态：固相（不可流动）。常数属性：密度 917 kg/m³、粘度 1e30 Pa·s（固体，
视为不可流动）、比热 2100 J/(kg·K)。没有温度/压力参数 —— 固相按常数处理，
与 P、T 无关，因此也**没有插值表**、不存在采样域与有效性边界。

**C++ 对应**：**内核无对应实现** —— ``zml/data/`` 下只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有冰的密度/比热模型。内核只消费 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）里已算好的 p-T 表：``den`` / ``vis`` 是
``linterp2d``，``specific_heat`` 是常数。这里的三个数就是 Python 侧的全部
“物理”，内核不认识“冰”这个物种。

``vis = 1e30`` 恰好是内核的粘度上限 ``ZML_VIS_MAX``（``zml/fluid.h``）；
``transport()`` 把 ``vis >= _VisMax`` 的组分视作固体、不参与输运，所以这是
“不可流动”的约定写法（``h2o_ice`` / ``ch4_hydrate`` / ``kerogen`` / ``char``
/ ``CaO`` / ``CaOH`` 一致）。

密度/比热的参考来源见 :func:`create` 的 docstring。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: 补相态、C++ 无对应实现的说明，以及
    ``vis=1e30`` 与内核 ``ZML_VIS_MAX`` / ``transport()`` 的关系。
"""

from zmlx.system import warn
# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
from zmlx.exts import FluDef


def create(name=None):
    """
    冰的密度：https://zhidao.baidu.com/question/327692583825967245.html
    https://baike.baidu.com/item/%E5%86%B0/84742

    冰在0℃下密度为0.917 g/cm³。
    在常压环境下，冰的熔点为0℃。0℃水冻结成冰时，体积会增大约1/9（水体积最小时为4℃）。据观测，封闭条件下水冻结时，体积增加所产生的压强可达2500大气压。


    冰的比热：
    https://zhidao.baidu.com/question/919092470639544179.html

    冰的比热容是：2100J/(KG.℃)
    比热容的单位：J/(kg•°C)

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 冰的定义 —— ``den=917.0`` kg/m³、``vis=1.0e30`` Pa·s（不可流动）、
        ``specific_heat=2100`` J/(kg·K)；三者都是常数，任意 P、T 下相同。

    Notes:
        三个数都直接以 ``float`` 传给 :class:`FluDef`，因此内部被包成**常数
        插值场**（``Interp2.create_const``，有效域是 double 的整个范围）：查表
        不报错、也不会外推。``vis=1.0e30`` 正好等于内核粘度上限
        ``ZML_VIS_MAX``（``zml/fluid.h``），再大也会被内核夹回 1e30。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（常数取值与单位）。

    Modified by DeepSeek, 2026-11-20: 补“常数被包成常数插值场”与 C++ 粘度上限
        的说明。
    """
    den = 917.0
    specific_heat = 2100.0
    return FluDef(
        den=den,
        vis=1.0e30,
        specific_heat=specific_heat, name=name)


def create_flu(*args, **kwargs):
    warn('use function <create> instead', DeprecationWarning,
                  stacklevel=2)
    return create(*args, **kwargs)


if __name__ == '__main__':
    flu = create()
    print(flu)
