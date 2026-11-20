"""低压下（1 kPa 量级，水的三相点附近）水的气-液相变反应.

相平衡数据来自同目录的 ``p2t_h2o_gas_liq.txt``（第 0 列压力，单位 Pa；
第 1 列温度，单位 K），由 :func:`create` 读入后交给
:func:`zmlx.reactions.freeze.create`（平衡态相变）。

反应类型与符号：**相变（水蒸气 ⇌ 液态水）**，**可逆**；``heat=336000`` J/kg 是
**吸收**的热量（沿"液 → 汽"方向），经 freeze → melt → endothermic 取负后成为内核的
``dheat``（< 0）。

**C++ 对应**：只是一条通用 ``reaction_ty``（``zml/seepage/reaction.h``）——
``p2t`` = 数据文件的 ``(vp, vt)``、``components`` 两项、``t2q``、``dheat``、
``t0 = 273.15``。**这张低压相平衡表与三相点附近的相变 C++ 无对应实现**：内核只
线性插值 Python 给的 ``p2t``。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

参考文献：Phase equilibria in the system CO2-H2O I: New equilibrium relations at
low temperatures.

Modified by DeepSeek, 2026-11-20: 补模块说明（数据文件与内部实现）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 低压相平衡表与三相点附近的相变
    只在 Python 侧，内核里仅是一条 ``reaction_ty``；并补模块级参数单位约定。
"""
import os

from zmlx.io.base import load_col
from zmlx.reactions.freeze import create as create_freeze


def create(gas, liq, fa_t, fa_c, t2q=None):
    """
    创建低气压（1 kPa 量级，水的三相点附近）下「水蒸气 ⇌ 液态水」的相变反应。

    Args:
        gas: 水蒸气的组分 ID（高温相）。
        liq: 液态水的组分 ID（低温相）。
        fa_t (int): 温度属性 ID（本函数**必给**，无默认值）。
        fa_c (int): 比热属性 ID（本函数**必给**，无默认值）。
        t2q (tuple, optional): ``(t, q)`` 自定义速率曲线；不给时用默认的
            平衡态速率（``rate=1.0``，约 1 s⁻¹ 每 K 偏移）。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 相平衡曲线读自同目录 ``p2t_h2o_gas_liq.txt``（压力 Pa、温度 K）；
        * 参考温度 273.15 K、潜热 336000 J/kg —— 这是代码里原样给的数值
          （水/冰的潜热量级），对气-液相变并不严格对应汽化潜热，需要精确
          能量核算时请自行传入相应参数；
        * 内部走 :func:`zmlx.reactions.freeze.create`：``gas → liq`` 为凝固方向，
          逆过程为蒸发；
        * 数据文件是在**调用本函数时**才读的（用 ``__file__`` 定位，与当前工作目录
          无关；导入模块本身不读文件）；
        * 落到内核是一条 ``reaction_ty``：``p2t`` = 文件里的 ``(vp, vt)``、
          ``dheat = −336000``、``t0 = 273.15``、``t2q`` 见上一节。C++ 不读这个数据
          文件，也不做三相点附近的相平衡。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（数据文件、单位与内部实现）。

    Modified by DeepSeek, 2026-11-20: 补「何时读文件」与内核侧字段（p2t/dheat/t0）。
    """
    fname = os.path.join(os.path.dirname(__file__), 'p2t_h2o_gas_liq.txt')
    vp = load_col(fname, 0)
    vt = load_col(fname, 1)
    return create_freeze(
        flu=gas, sol=liq,
        vp=vp, vt=vt,
        temp=273.15,
        heat=336000.0,
        fa_t=fa_t, fa_c=fa_c,
        t2q=t2q)


if __name__ == '__main__':
    print(create(0, 1, 0, 1))
