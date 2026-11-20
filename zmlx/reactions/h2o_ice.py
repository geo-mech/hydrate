"""水-冰相变反应（融化 / 凝固）.

提供 :func:`create`：以 273.15 K、336000 J/kg 的潜热为默认值的冰水相变，
内部走 :func:`zmlx.reactions.melt.create`（**平衡态**处理，速率给得很大）。

反应类型与符号：**相变（冰 ⇌ 水）**，**可逆**；融化吸热，``heat=336000`` J/kg 是
**吸收**的热量，经 melt → endothermic 取负后成为内核的 ``dheat``（< 0）。

**C++ 对应**：产出的 dict 只是一条通用 ``reaction_ty``（``zml/seepage/reaction.h``）：
``components`` 两项（冰 −1、水 +1）、常数 ``p2t``
（``([0.01e6, 100e6], [temp, temp])``，与压力无关）、``t2q``（``rate=1.0`` 的线性
曲线）、``dheat = −336000``、``t0 = 273.15``。**冰-水相变（熔点、潜热）在内核里没有
对应实现** —— ``zml/dll/exports/update_ice.h`` 已从 ``zml/dll/main/zml.h`` 注释掉，
内核不认识"冰"，只按 ``reaction_ty`` 的字段消费。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（默认潜热与内部实现），并补齐 create 的
    Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 冰水相变只是一条 ``reaction_ty``，
    内核没有熔点/潜热实现（``update_ice`` 导出已被注释掉）；另补模块级参数单位约定。
"""
from zmlx.reactions import melt


def create(flu, sol, fa_t=None, fa_c=None, temp=273.15, heat=336000.0,
           enable_melt=True, enable_freeze=True):
    """
    创建水 ⇌ 冰的相变反应（融化 / 凝固）。

    Args:
        flu: 液态水的组分 ID（高温相）。
        sol: 冰的组分 ID（低温相）。
        fa_t (int|str, optional): 温度属性 ID，默认按 ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。
        temp (float, optional): 相变温度，单位 **K**，默认 273.15；
            须在 ``250~350`` 之间。
        heat (float, optional): 1 kg 冰融化**吸收**的热量，单位 **J/kg**，
            默认 336000（水的熔化潜热），须 > 0。
        enable_melt (bool, optional): 是否允许融化（冰 → 水），默认 ``True``。
        enable_freeze (bool, optional): 是否允许凝固（水 → 冰），默认 ``True``。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        内部调用 :func:`zmlx.reactions.melt.create`，不传 ``vp`` / ``vt``，
        因此相变温度与压力无关；速率取 melt 默认的 ``rate=1.0``。
        落到内核是 ``reaction_ty``：``components`` 两项（冰 −1、水 +1）、
        ``p2t`` = ``([0.01e6, 100e6], [temp, temp])``（常数，与压力无关）、
        ``t2q``（三点线性、斜率 1.0）、``dheat = −heat``（< 0 = 融化吸热）、
        ``t0 = temp``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（常数 p2t、dheat = −heat）。
    """
    assert 250.0 < temp < 350.0
    assert 0 < heat
    return melt.create(
        sol=sol, flu=flu,
        temp=temp, heat=heat,
        fa_t=fa_t, fa_c=fa_c,
        l2r=enable_melt, r2l=enable_freeze)
