"""溶解反应（固体/气体溶质 ⇌ 溶液中的溶质）.

提供 :func:`create`：构造一个**可逆**的溶解反应 —— 「自由溶质 ⇌ 已溶解的溶质」，
溶解度由 Cell 属性 ``ca_sol`` 给出（质量浓度、0~1、与温度压力无关）。反应热为 0，
速率通过 ``idt``/``wdt`` 把浓度差折成温度差来驱动，因此实际上是在刻画
「溶液对某组分的溶解上限」。盐、CO₂ 等在水中的溶解都用它。

反应类型与符号：**溶解 / 析出（可逆，无热效应）** —— ``heat=0``，所以内核里
``dheat = 0``，反应不改变温度；两个方向都开（``t2q`` 是一条跨越 ±1e8 K 的直线，
正负都非零）。"平衡"不是靠 ``p2t``，而是靠 ``idt``（= 溶解度 Cell 属性）+
``wdt = -1e8`` 和抑制剂的 ``c2t`` 这两条"温度折算式"实现的。

**C++ 对应**：内核里只有通用 ``reaction_ty``（``zml/seepage/reaction.h``），本反应
恰好把它的三个"非曲线"字段都用上了 —— ``na_dtemp`` / ``dtemp_weight``（= ``idt`` /
``wdt``，逐 Cell 温度修正）、``inhibitors[0].c2t``（浓度 → 温度修正）、``p2t``（常数
280 K）。**溶解动力学/溶解度本身 C++ 里没有对应实现**：溶解度是 Python 侧挂上去的
Cell 属性（``ca_sol``），内核只是把它当 ``na_dtemp`` 读出来折算成 dT。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块说明（反应方向、ca_sol 的含义与量纲），
    并补齐 create / test 的 Args、Returns 与实际速率含义。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 本反应无热效应（dheat = 0），
    平衡靠 ``na_dtemp``/``dtemp_weight`` 与 ``inhibitor_ty.c2t`` 折算，溶解度本身
    C++ 无对应实现；并补模块级参数单位约定。
"""

from zmlx.system import warn
from zmlx.exts import Seepage
from zmlx.reactions.alg import add_reaction


def create(*, sol=None, sol_in_liq=None, liq=None, ca_sol=None, rate=1.0,
           fa_t=None, fa_c=None,
           gas=None, gas_in_liq=None):
    """
    创建物质（比如盐或者气体）在液体中的溶解反应（**可逆**过程）。

    溶解度由 Cell 属性 ``ca_sol`` 指定，且**与温度、压力无关**；实现上把
    「浓度 − 溶解度」映射成温度偏离量来驱动反应，因此：浓度低于溶解度时溶解、
    高于溶解度时析出，速率约 ``rate * (ca_sol − 浓度)``（单位 1/s），
    相当于迅速达到溶解度上限。

    Args:
        sol (int, optional): 溶质（尚未溶解的自由部分）的流体/组分 ID。
        sol_in_liq (int, optional): 溶解在液体中的溶质的组分 ID。
        liq (int, optional): 液体的流体 ID。
        ca_sol (int|str, optional): 溶解度的 Cell 属性 ID（给 ``str`` 时在添加
            时自动 ``reg_cell_key``）。按**质量浓度**计，取值 0~1、无量纲。
        rate (float, optional): 速率系数，单位 **1/s**（最终速率 ≈
            ``rate * (ca_sol − 浓度)``，见 Notes），须 > 0，默认 1.0。
        fa_t (int|str, optional): 温度属性 ID，默认 ``'temperature'``。
        fa_c (int|str, optional): 比热属性 ID，默认 ``'specific_heat'``。
        gas (int, optional): ``sol`` 的旧名字，**已弃用**（2025-4-14 之后删除）。
        gas_in_liq (int, optional): ``sol_in_liq`` 的旧名字，**已弃用**。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 反应热为 0（``heat=0``），参考温度 280 K；
        * ``p2t`` 取常数 280 K，即基准温度与压力无关；
        * 通过 ``idt=ca_sol`` 与 ``wdt=-1e8`` 把溶解度属性折成基准温度：
          溶解度增大 → 基准温度降低 → 更利于溶解；
        * ``t2q`` 的 x 轴取 ``±1e8`` K 只是换算尺度，配合抑制剂
          ``c2t=[[0,1],[0,1e8]]``（浓度 0~1 → 温度修正 0~1e8 K）后，
          实际速率 ≈ ``rate * (ca_sol − 浓度)``，浓度按
          ``sol_in_liq / liq`` 计算；
        * 要求流体温度在几百 K 量级，否则 ``c2t`` 换算会略微影响定义的溶解度；
        * 用法示例见本模块 :func:`test`；
        * 落到内核就是一条通用 ``reaction_ty``：``components`` 两项（``sol`` −1、
          ``sol_in_liq`` +1，后者可以是混合物的某个组分 ``(liq, i)``）、
          ``dheat = 0``、``p2t`` = 常数 280 K、``t2q`` = 跨 ±1e8 K 的直线、
          ``na_dtemp = ca_sol``（Cell 属性）、``dtemp_weight = −1e8``、
          ``inhibitors[0].c2t`` = 浓度 → 1e8 K。C++ 只把这些当"温度修正"来算，
          并不知道"溶解度"这个概念。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（单位、弃用参数、
        速率与平衡的实际含义）。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（idt/wdt + inhibitor.c2t 的折算技巧）。
    """

    # 这个模块，最初是模拟气体的溶解。现在推广到一般的溶解过程，因此，修改参数的名字.
    if sol is None:
        if gas is not None:
            warn('The argument "gas" will be removed after 2025-4-14',
                          DeprecationWarning, stacklevel=2)
            sol = gas

    if sol_in_liq is None:
        if gas_in_liq is not None:
            warn(
                'The argument "gas_in_liq" will be removed after 2025-4-14',
                DeprecationWarning, stacklevel=2)
            sol_in_liq = gas_in_liq

    assert 0 < rate

    if fa_t is None:
        fa_t = 'temperature'

    if not isinstance(fa_t, str):
        if fa_t > 9999:
            fa_t = 'temperature'

    if fa_c is None:
        fa_c = 'specific_heat'

    if not isinstance(fa_c, str):
        if fa_c > 9999:
            fa_c = 'specific_heat'

    assert sol is not None
    assert sol_in_liq is not None
    assert liq is not None

    # 溶解量增大1，则teq增加1e8，则T-teq减小1e8，q减小，不利于溶解
    # 溶解度增大1，则teq降低1e8，则T-teq升高1e8，q增大，促进溶解
    # 设置当<虚拟>温度升高的时候，促进溶解
    return {'components': [dict(kind=sol, weight=-1.0, fa_t=fa_t, fa_c=fa_c),
                           dict(kind=sol_in_liq, weight=1.0, fa_t=fa_t,
                                fa_c=fa_c)], 'temp': 280, 'heat': 0,
            'p2t': ([0, 1e8], [280, 280]),
            'inhibitors': [
                dict(sol=sol_in_liq, liq=liq, c2t=[[0, 1], [0, 1e8]])
            ],
            'idt': ca_sol,  # 可以是一个属性字符串，后续添加的时候去注册
            'wdt': -1.0e8,
            't2q': ([-1e8, 1e8], [-rate, rate])
            }


def test():
    """
    自检：在单 Cell 模型上演示溶解反应。

    构造 1 个 Cell（1 种自由溶质 + 1 种含两个组分的液体），把 ``ca_sol``
    设为 0，然后调用 ``react(model, dt=0.1)`` 迭代 20 次并打印各相质量，
    用于观察「溶质 → 溶液中的溶质」的转化过程。

    Modified by DeepSeek, 2026-11-20: 补说明（此前无 docstring）。
    """
    model = Seepage()

    c = model.add_cell()
    assert isinstance(c, Seepage.Cell)

    fa_c = 0
    fa_t = 1

    c.fluid_number = 2
    f0 = c.get_fluid(0)
    f0.mass = 1
    f0.set_attr(fa_t, 280).set_attr(fa_c, 1000)

    f1 = c.get_fluid(1)
    f1.component_number = 2
    f1.get_component(0).mass = 1
    f1.get_component(1).mass = 1
    f1.set_attr(fa_t, 280).set_attr(fa_c, 1000)

    c.set_attr(0, 0.1)

    print(c.get_fluid(0).mass, c.get_fluid(1).get_component(0).mass,
          c.get_fluid(1).get_component(1).mass)
    r = add_reaction(model, create(sol=0, sol_in_liq=(1, 1), liq=1, ca_sol=0,
                                   fa_c=fa_c, fa_t=fa_t))
    for step in range(20):
        r.react(model, dt=0.1)
        print(c.get_fluid(0).mass, c.get_fluid(1).get_component(0).mass,
              c.get_fluid(1).get_component(1).mass)


if __name__ == '__main__':
    test()
