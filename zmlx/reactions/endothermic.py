"""吸热反应基础工厂.

本模块是 ``melt`` / ``hydrate`` / ``decomposition`` / ``combustion`` /
``CaOH2_deshydra`` 等共同的地基：把「左侧 → 右侧（吸热）」的反应写成
:class:`zmlx.exts.Seepage.Reaction` 需要的 dict（``components`` / ``p2t`` /
``t2q`` / ``inhibitors``）。温度高于基准温度时正向（左 → 右）吸热，低于时逆向。

反应类型与符号：**吸热（左 → 右）**。``heat`` 在这里是**吸收**的热量（J/kg，> 0），
写进 dict 时取负（``data['heat'] = -heat``），因为 ``Reaction.heat`` / 内核 ``dheat``
约定的是「1 kg 反应**释放**的热量、正值放热」。可逆性由 ``l2r`` / ``r2l`` 实现 ——
把 ``t2q`` 在不需要的方向上**置 0**（dT > 0 = 正向、dT < 0 = 逆向），内核没有方向
开关，所以"不可逆"只是"另一侧的速率为 0"。

**实现说明**：本模块产出的 dict 经 :func:`zmlx.reactions.alg.add_reaction` 变成
``reaction_ty``（导出）：
``components`` → ``components``（每项 index/weight/fa_t/fa_c）、``temp`` → ``t0``、
``heat`` → ``dheat``、``p2t`` → ``p2t``、``t2q`` → ``t2q``、``inhibitors`` →
``inhibitors``。**这里没有任何内核专属实现**：内核不认识"吸热"也不认识"可逆"，
它只按 ``dheat`` 的符号改温度、按 ``t2q``/``t2qr`` 的数值算速率（算法见
:func:`zmlx.reactions.alg.add_reaction` 的 Notes）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（在 reactions 里的地基地位、正逆方向），
    并补齐 create 的 Args/Returns（含返回 dict 的键）与符号约定。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— dict 键到 ``reaction_ty`` 字段的映射，
    说明内核不认识"吸热/可逆"，只有 ``dheat`` 的符号与 ``t2q`` 的数值；并补模块级
    参数单位约定。
"""
from zmlx.algs.base import clamp


def create(left, right, temp, heat, rate=None, fa_t=None, fa_c=None, l2r=True,
           r2l=True, p2t=None,
           t2q=None, inhibitors=None):
    """
    创建吸热的化学反应（以及其逆过程）：左侧物质转化为右侧物质会吸收热量，
    温度升高促使反应向右进行。

    Args:
        left: 左侧物质 ``[(组分ID, 权重), ...]``，权重须 > 0（内部取负）。
        right: 右侧物质 ``[(组分ID, 权重), ...]``，权重须 > 0。
        temp (float): 反应发生的参考温度，单位 **K**，须 > 0。
        heat (float): 参考温度下反应**吸收**的热量，单位 **J/kg**
            （1 kg 左侧物质转化为 1 kg 右侧物质），须 > 0。
        rate (float, optional): 速率曲线的斜率，单位 **1/(s·K)**（温度超过
            平衡温度 1 K 时速率约 ``rate`` 1/s）；只在 ``t2q`` 未给定时起作用，
            须 > 0。
        fa_t (int|str, optional): 流体温度属性的 ID；``None`` 表示稍后按
            ``'temperature'`` 动态注册。
        fa_c (int|str, optional): 流体比热属性的 ID；``None`` 表示稍后按
            ``'specific_heat'`` 动态注册。
        l2r (bool, optional): 是否允许左侧 → 右侧（吸热方向），默认 ``True``。
        r2l (bool, optional): 是否允许右侧 → 左侧（放热方向），默认 ``True``。
        p2t (tuple, optional): ``(p, t)`` 温度-压力曲线，即不同压力下的临界
            反应温度（p 单位 **Pa**、t 单位 **K**）；不给时用 ``temp`` 作为
            所有压力下的临界温度。
        t2q (tuple, optional): ``(t, q)`` 自定义速率曲线，x 为 **dT（K）**、
            y 为速率（**1/s**）；给定时 ``rate`` 不起作用，且要求
            ``len(t) == len(q) >= 3``。``dT == 0`` 的速率项会归零，其余点的
            符号按允许方向过滤。
        inhibitors (list, optional): 抑制剂定义列表，格式见
            :func:`zmlx.reactions.inh.create_inh`。

    Returns:
        dict: 反应定义，含这些键：

            * ``components``：``[{'kind', 'weight', 'fa_t', 'fa_c'}, ...]``，
              左侧权重为负、右侧为正；
            * ``p2t``：``(p, t)``；
            * ``temp`` / ``heat``：参考温度（K）与**释放**的热量（J/kg，已取负）；
            * ``t2q``：``(t, q)``，按 ``l2r`` / ``r2l`` 把不允许的方向置 0；
            * ``inhibitors``：原样透传（默认 ``[]``）。

    Notes:
        返回的 dict 可直接用于 :func:`zmlx.reactions.alg.add_reaction`，
        或作为 ``tfc.create(reactions=[...])`` 的一项。
        ``heat`` 的符号在这里被翻转 —— ``Reaction.heat`` 约定正值为放热。

        与内核 ``reaction_ty`` 的逐项对应（算法见
        :func:`zmlx.reactions.alg.add_reaction` 的 Notes）：

        * ``components`` → ``component_ty``：``weight`` 在这里已被夹到
          ``±[1e-5, 1]``，同侧之和不必等于 1 —— 内核 ``adjust_weights`` 会把正、
          负两侧分别归一到 +1 / −1，``weight`` 只表达**比例**；
        * ``p2t`` → ``p2t``：不给时填 ``([0.01e6, 100e6], [temp, temp])``，因为是
          常数曲线，任何压力（越界被夹到端点）都得到 ``temp``，即"与压力无关"；
        * ``t2q`` → ``t2q``：``l2r`` / ``r2l`` 的"置 0"就发生在这里，给了 ``t2q``
          就完全覆盖 ``rate``；
        * ``temp`` → ``t0``（**只作为 ``heat`` 的参考温度与数值基点，不移动相平衡**），
          ``heat`` → ``dheat``（负值 = 吸热）；
        * ``fa_t`` / ``fa_c`` 若给的是 > 9999 的整数，会被换回默认属性名
          （``'temperature'`` / ``'specific_heat'``），用来兜住旧模型里的无效 ID。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（返回 dict 的键）与符号约定。

    Modified by DeepSeek, 2026-11-20: 补与内核的逐项对应 —— weight 归一化、常数 p2t、
        t2q 覆盖 rate、t0 只作参考温度、无效 fa_t/fa_c 的兜底。

    Modified by DeepSeek, 2026-12-22: 补 ``dT == 0`` 的速率归零；此前只处理正负
        两侧，自定义曲线在平衡点的非零值可绕过 ``l2r`` / ``r2l`` 方向开关。
    """
    data = {}

    if fa_t is None:
        fa_t = 'temperature'  # 后续动态注册属性id

    if not isinstance(fa_t, str):
        if fa_t > 9999:
            fa_t = 'temperature'

    if fa_c is None:
        fa_c = 'specific_heat'  # 后续动态注册属性id

    if not isinstance(fa_c, str):
        if fa_c > 9999:
            fa_c = 'specific_heat'

    # 左侧的物质
    components = []
    for kind, weight in left:
        assert weight > 0
        components.append({'kind': kind,
                           'weight': -clamp(abs(weight), 1.0e-5, 1.0),
                           'fa_t': fa_t, 'fa_c': fa_c})

    # 右侧的物质
    for kind, weight in right:
        assert weight > 0
        components.append({'kind': kind,
                           'weight': clamp(abs(weight), 1.0e-5, 1.0),
                           'fa_t': fa_t, 'fa_c': fa_c})

    # 组分、权重等信息
    data['components'] = components

    # 参考温度
    assert temp > 0

    # 在参考温度下，反应吸收的热量
    assert heat > 0

    if p2t is not None:
        # 设置温度压力曲线 (如果给定的话)
        data['p2t'] = p2t
    else:
        # 设置分解的温度曲线 <与压力无关的曲线>
        data['p2t'] = ([0.01e6, 100e6], [temp, temp])

    # 设置反应发生的参考温度和在参考温度下的热量
    data['temp'] = temp
    data['heat'] = -heat  # 加上负号非常重要，因为heat为吸收的热量，但是反应的定义需要释放的热量.

    # 定义反应的速率
    if t2q is not None:
        # assert rate is None
        t, q = t2q
        # 复制一份再改：不能就地修改调用方传入的 q（否则同一 t2q 复用时会丢方向）
        t = list(t)
        q = list(q)
        assert len(t) == len(q)
        assert len(t) >= 3
    else:
        # 反应的速率
        assert rate > 0
        dt_max = 1.0e3
        t = [-dt_max, 0, dt_max]
        q = [-rate * dt_max, 0, rate * dt_max]

    for i in range(len(t)):
        if t[i] < 0:
            # 温度低，右侧物质转化为左侧, q <= 0
            if not r2l:
                q[i] = 0
            else:
                q[i] = min(0, q[i])
        elif t[i] > 0:
            # 温度高，左侧物质转化为右侧，q >= 0
            if not l2r:
                q[i] = 0
            else:
                q[i] = max(0, q[i])
        else:
            # 平衡点不驱动任一方向；即使只允许单向，也不能保留跨方向的非零速率。
            q[i] = 0

    data['t2q'] = (t, q)

    # 其它数据
    assert inhibitors is None or isinstance(inhibitors, list)
    data['inhibitors'] = inhibitors if inhibitors is not None else []

    # 完成，返回数据
    return data
