"""熔化反应（固体 → 液体/气体，含凝固/凝结的逆过程）.

提供 :func:`create`：一种物质从「固/液」相变成「液/气」相，默认按**平衡态**
处理（速率给得很大）。冰融化、水汽化、干冰升华等都用它；更具体的工厂见
:mod:`zmlx.reactions.h2o_ice`、:mod:`zmlx.reactions.vapor`、
:mod:`zmlx.reactions.freeze`。

反应类型与符号：**相变（熔化 / 汽化 / 升华）**，**可逆** —— 温度高于相平衡温度时
左 → 右（吸热），低于时右 → 左（放热，即凝固/凝结）。``heat`` 是**吸收**的热量
（J/kg，> 0），由 :func:`zmlx.reactions.endothermic.create` 取负写入 ``Reaction.heat``，
所以内核里 ``dheat < 0``。

**C++ 对应**：本模块产出的 dict 就是一条通用 ``reaction_ty``
（``zml/seepage/reaction.h``）：``components`` 两项（``sol`` −1、``flu`` +1）、
``p2t``（给了 ``vp``/``vt`` 才是曲线，否则是常数 ``temp``）、``t2q``、``dheat``、
``t0``。**"熔化 / 凝固"这个语义 C++ 里没有对应实现** —— 内核只按 ``dheat`` 改温度、
按 ``t2q`` 算速率，相变发生在哪个温度完全由 ``p2t`` 曲线决定。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（适用场景、与 freeze/vapor/h2o_ice 的关系），
    并补齐 create 的 Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 相变只是一条 ``reaction_ty``，
    内核没有"熔化/凝固"语义，相变温度只由 ``p2t`` 决定；另补模块级参数单位约定。
"""
from zmlx.reactions import endothermic


def create(sol, flu, temp, heat, fa_t=None, fa_c=None, vp=None, vt=None,
           t2q=None, l2r=True, r2l=True):
    """
    创建一个物质熔化（或者气化、升华）的反应，以及其逆过程（凝固/凝结）。

    Args:
        sol: 低温相（固相或液相）的组分 ID，作为左侧物质。
        flu: 高温相（液相或气相）的组分 ID，作为右侧物质。
        temp (float): 相变参考温度，单位 **K**，须 > 0。
        heat (float): 参考温度下 1 kg 物质相变**吸收**的热量，单位 **J/kg**，
            须 > 0。
        fa_t (int|str, optional): 温度属性 ID，默认按 ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。
        vp (list, optional): 相平衡曲线上的压力，单位 **Pa**；须与 ``vt``
            同时给才生效，否则相变温度与压力无关。
        vt (list, optional): 与 ``vp`` 对应的温度，单位 **K**。
        t2q (tuple, optional): ``(t, q)`` 自定义速率曲线（x 为 dT、单位 K，
            y 为速率、单位 1/s）；不给时用 ``rate=1.0`` 的线性曲线。
        l2r (bool, optional): 是否允许熔化/汽化（左 → 右），默认 ``True``。
        r2l (bool, optional): 是否允许凝固/凝结（右 → 左），默认 ``True``。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        左右两侧权重都是 1.0（1 kg 对 1 kg）；速率固定传 ``rate=1.0``，
        即偏离平衡 1 K 时速率约 1 s⁻¹（平衡态处理）。

        C++ 侧只会看到一条 ``reaction_ty``：``components`` 两项（±1，由
        ``adjust_weights`` 归一）、``p2t``（``vp``/``vt`` 给了才是曲线，否则是常数
        ``temp``）、``t2q``（``rate=1.0`` 造的三点线性曲线，给了 ``t2q`` 则覆盖）、
        ``dheat = −heat``、``t0 = temp``。内核不做"是否熔化"的判断。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（单位、vp/vt 成对要求与速率）。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（dheat 取负、p2t 常数兜底、t2q 覆盖 rate）。
    """
    if vt is None or vp is None:
        p2t = None
    else:
        p2t = [vp, vt]
    return endothermic.create(
        left=[(sol, 1), ],
        right=[(flu, 1), ],
        temp=temp,
        heat=heat,
        rate=1.0,
        fa_t=fa_t,
        fa_c=fa_c,
        l2r=l2r, r2l=r2l, p2t=p2t, t2q=t2q)
