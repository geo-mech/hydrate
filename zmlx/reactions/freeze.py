"""凝固反应（液体 → 固体，或气体 → 液体）.

提供 :func:`create`：:mod:`zmlx.reactions.melt` 的**方向相反**的封装 ——
``flu``（高温相）→ ``sol``（低温相），因此 ``t2q`` 会被取反。低气压下的
水气-液、液-固相变见 :mod:`zmlx.reactions.h2o_gl_kpa` /
:mod:`zmlx.reactions.h2o_ls_kpa`。

反应类型与符号：**相变（凝固 / 凝结）**，**可逆**；相对
:func:`zmlx.reactions.melt.create` 只是把左右两侧、``l2r``/``r2l``、``t2q`` 全部
取反/交换，所以 ``heat`` 仍是**吸收**的热量（J/kg，> 0，指"熔化/汽化"方向吸热），
落到内核是 ``dheat < 0``。

**C++ 对应**：内核只看到一条普通 ``reaction_ty``（``zml/seepage/reaction.h``），
**没有"冻结"这个概念**，也没有冰/水蒸气的相平衡实现：本函数取反、交换之后产出的
dict 与 :mod:`zmlx.reactions.melt` 完全同构（``components`` / ``p2t`` / ``t2q`` /
``dheat`` / ``t0``），C++ 只按这些字段消费（原 ``update_ice`` 导出在
``zml/dll/main/zml.h`` 中被注释掉）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（与 melt 的方向关系），并补齐 create 的
    Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 取反/交换后内核只见一条普通
    ``reaction_ty``，没有"冻结"语义，也没有冰/水蒸气相平衡实现；另补模块级参数单位约定。
"""
from zmlx.reactions import melt


def create(flu, sol, vp, vt, temp, heat, fa_t=None, fa_c=None, t2q=None,
           l2r=True, r2l=True):
    """
    创建一个从液体到固体结冰（或从气体到液体凝结）的反应，及其逆过程。

    Args:
        flu: 高温相（液体或气体）的组分 ID，即 melt 里的 ``flu``。
        sol: 低温相（固体或液体）的组分 ID，即 melt 里的 ``sol``。
        vp (list): 相平衡曲线上的压力，单位 **Pa**。
        vt (list): 与 ``vp`` 对应的温度，单位 **K**。
        temp (float): 相变的参考温度，单位 **K**。
        heat (float): 参考温度下 1 kg 物质相变**吸收**的热量，单位 **J/kg**，
            须 > 0。
        fa_t (int|str, optional): 温度属性 ID，默认按 ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。
        t2q (tuple, optional): ``(t, q)`` 速率曲线。按 **melt 的方向**约定：
            ``t == 0`` 时 ``q == 0``；``t < 0`` 时 ``q > 0``；``t > 0`` 时 ``q < 0``。
            本函数内部会先把 ``q`` 取反，再交给
            :func:`zmlx.reactions.melt.create`。
        l2r (bool, optional): 是否允许 flu → sol（凝固/凝结），默认 ``True``。
        r2l (bool, optional): 是否允许 sol → flu（熔化/蒸发），默认 ``True``。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 结冰/融化：``flu`` 为液体、``sol`` 为固体（融化吸热）；
        * 凝结/蒸发：``flu`` 为气体、``sol`` 为液体（蒸发吸热）；
        * 与 :func:`zmlx.reactions.melt.create` 相比，左右两侧与 ``l2r`` / ``r2l``
          都做了交换；
        * 交换 + 取反之后，C++ 拿到的仍是 melt 那种同构 dict（``components`` /
          ``p2t`` / ``t2q`` / ``dheat`` / ``t0``），内核完全不区分"冻结"与"熔化" ——
          所以 ``t2q`` 的符号约定必须按 **melt 的方向**给（见上面 ``t2q`` 的说明），
          弄反会让反应朝相反方向跑。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（t2q 的符号约定与方向交换）。

    Modified by DeepSeek, 2026-11-20: 补内核侧只是一条同构 ``reaction_ty``，t2q 符号须按
        melt 方向给。
    """
    if t2q is not None:
        t, q = t2q
        q = [-x for x in q]
        t2q = [t, q]

    return melt.create(
        sol=sol, flu=flu, vp=vp, vt=vt, temp=temp, heat=heat,
        fa_t=fa_t, fa_c=fa_c, t2q=t2q,
        l2r=r2l, r2l=l2r,  # 和melt相比，方向改变
    )
