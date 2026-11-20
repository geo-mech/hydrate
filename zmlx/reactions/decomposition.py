"""分解反应（吸热、不可逆）.

提供 :func:`create`：一种物质在温度超过 ``temp`` 后吸热分解为若干产物，
反应**不可逆**（只允许左 → 右）。返回的 dict 交给
:func:`zmlx.reactions.alg.add_reaction`。

反应类型与符号：**分解（吸热）**，**不可逆** —— 吸热由 ``dheat < 0`` 表达（``heat``
是吸收的热量，经 :func:`zmlx.reactions.endothermic.create` 取负）；不可逆由
``t2q`` 在 dT < 0 一侧被**置 0** 表达（``r2l=False``），内核里没有"不可逆"标志位。

**C++ 对应**：产出的 dict 只是一条通用 ``reaction_ty``（``zml/seepage/reaction.h``）：
``components``（左侧 1 项 −1、右侧各项按质量权重）、常数 ``p2t``
（``([0.01e6, 100e6], [temp, temp])``）、``t2q``、``dheat``（< 0）、``t0 = temp``。
**分解动力学/裂解曲线 C++ 里没有对应实现**，速率完全由 Python 给的 ``t2q``（或
``rate`` 造的线性曲线）决定。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（不可逆、吸热与调用方式），并补齐 create
    的 Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 吸热 = ``dheat < 0``、不可逆 =
    ``t2q`` 负侧置 0；内核没有"不可逆"标志，也没有裂解动力学；并补模块级参数单位约定。
"""
from zmlx.reactions import endothermic


def create(left, right, temp, heat, rate, fa_t=None, fa_c=None):
    """
    创建物质吸热**分解**的反应（不可逆，只允许左 → 右）。

    Args:
        left: 待分解的物质 ID（单组分）。
        right: 产物列表 ``[(组分ID, 权重), ...]``，权重须 > 0。
        temp (float): 分解温度，单位 **K**。
        heat (float): 分解 1 kg 左侧物质**吸收**的热量，单位 **J/kg**，须 > 0。
        rate (float): 速率曲线的斜率，单位 **1/(s·K)**：温度超过分解温度 1 K 时，
            1 kg 左侧物质在 1 s 内反应掉约 ``rate`` kg，须 > 0。
        fa_t (int|str, optional): 温度属性 ID，默认按 ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        内部调用 :func:`zmlx.reactions.endothermic.create` 并设
        ``l2r=True, r2l=False``；``p2t`` 与 ``t2q`` 都不给，因此基准温度与压力
        无关、速率用 ``rate`` 造出的线性曲线。
        落到内核是 ``reaction_ty``：``t2q`` 在 dT < 0 一侧**全是 0**（这就是"不可逆"
        的全部实现），``p2t`` = ``([0.01e6, 100e6], [temp, temp])``、
        ``dheat = −heat``（< 0）、``t0 = temp``；C++ 侧没有"分解"的专门逻辑。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（单位与不可逆性）。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（不可逆 = t2q 负侧置 0、dheat 取负）。
    """
    return endothermic.create(
        left=[(left, 1), ],
        right=right,
        temp=temp,
        heat=heat,
        rate=rate,
        fa_t=fa_t,
        fa_c=fa_c,
        l2r=True, r2l=False, p2t=None, t2q=None)
