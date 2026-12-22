"""Ca(OH)₂ 脱水 / CaO 水合的可逆反应（热化学储热）.
Create a reversible reaction of <(Ca(OH)2)> dehydration and <(CaO)> hydration.
During dehydratation process (heat storage), <(Ca(OH)2)> absorbs heat and decomposes to produce <(CaO)> and <(H2O)>.
In the exothermic process, <(CaO)> reacts with <(H2O)> to form <(Ca(OH)2)>, 
releasing stored chemical energy as heat.
by Maryelin

本模块的数值约定：``vt`` 为温度（**K**）、``vp`` 为平衡水蒸气压力（**Pa**）；
:func:`create` 返回的 dict 交给 :func:`zmlx.reactions.alg.add_reaction`，或作为
``tfc.create(reactions=[...])`` 的一项，即可参与储热/放热循环的计算。

反应类型与符号：**脱水（吸热，储热）/ 水合（放热，释热）**，**可逆**（``l2r`` /
``r2l`` 都开）；``heat`` 是**脱水吸收**的热量（J/kg，正数），经
:func:`zmlx.reactions.endothermic.create` 取负写入 ``Reaction.heat``，所以内核里
``dheat < 0``（左 → 右吸热），反方向放热。

**实现说明**：产出的 dict 只是一条通用 ``reaction_ty``：
``components`` 三项（Ca(OH)₂ −1、CaO +0.757、H₂O +0.243 —— 均为质量权重）、
``p2t``（= 本模块 ``(vp, vt)``，Pa → K）、``t2q``、``dheat``、``t0 = 773.15``。
**CaO/Ca(OH)₂ 的平衡水蒸气压力曲线与反应焓内核里没有对应实现**，全部在 Python 侧；
内核只线性插值 ``p2t``（压力越界夹端点）并按 ``dheat`` 改温度。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（单位约定与 create 的调用方式），并补齐
    create_t2p / create_p2t / get_mca_vs_mcaoh / get_dheat / create 的
    Args、Returns 与单位（并更正「碳酸钙」的口误）。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 脱水/水合只是一条可逆
    ``reaction_ty``（p2t=vp/vt、dheat<0），CaO/Ca(OH)₂ 的平衡曲线与焓变内核无实现；
    并补模块级参数单位约定。

Modified by WorkBuddy, 2026-12-21: 相平衡插值对象保留原表节点，去掉等距重采样。
"""

import zmlx.reactions.endothermic as endothermic
from zmlx.exts import Interp1, np

"""
vt, vp 
Kinetics of the CaO/Ca(OH)2 Hydration/Dehydration Reaction for
Thermochemical Energy Storage Applications
by https://doi.org/10.1021/ie404246p

"""

vt = [float(i) for i in range(723, 823)]
vp = [2.30e8 * np.exp(-11607 / t) * 1000 for t in vt]


def create_t2p():
    """
    返回「温度 → 平衡水蒸气压力」的插值对象。

    曲线由 ``vp = 2.30e8 * exp(-11607/t) * 1000`` 在 ``vt = 723~822`` K 上算出。

    Returns:
        Interp1: x 为温度（**K**）、y 为平衡压力（**Pa**），保留原表节点。

    Modified by DeepSeek, 2026-11-20: 补 Returns 与坐标轴单位（此前无 docstring）。
    Modified by WorkBuddy, 2026-12-21: 去掉等距重采样，保持与原表分段线性一致。
    """
    return Interp1(x=vt, y=vp)


def create_p2t():
    """
    返回「平衡水蒸气压力 → 温度」的插值对象（即 ``Reaction.p2t`` 的方向）。

    Returns:
        Interp1: x 为压力（**Pa**）、y 为温度（**K**）；可用
            ``reaction.p2t.clone(create_p2t())`` 复制到反应的压力曲线。

    Modified by DeepSeek, 2026-11-20: 补 Returns 与坐标轴单位（此前无 docstring）。
    Modified by WorkBuddy, 2026-12-21: 去掉等距重采样，保留原表节点。
    """
    return Interp1(x=vp, y=vt)


def get_mca_vs_mcaoh():
    """
    返回 1 kg Ca(OH)₂ 脱水后生成的 CaO 的质量。

    反应 ``Ca(OH)2 (s) ↔ CaO (s) + H2O (g)``：1 mol Ca(OH)₂ 生成 1 mol CaO，
    因此质量比就是摩尔质量比 ``56.077e-3 / 74.093e-3``。

    Returns:
        float: 质量，单位 **kg/kg**（约 0.757），即 :func:`create` 里 CaO 的质量
            权重；水的权重取 ``1 - 该值``（约 0.243）。

    Notes:
        原 docstring 把生成物写成了「Calcium Carbonate」（碳酸钙），实际是
        **CaO**（氧化钙），此处按代码更正。

    Modified by DeepSeek, 2026-11-20: 补 Returns、单位，并更正「碳酸钙」的口误。
    """
    return 56.077e-3 / 74.093e-3


def get_dheat():
    """
    返回脱水 1 kg Ca(OH)₂ 所需要消耗的热量。

    反应 ``Ca(OH)2 (s) ↔ CaO (s) + H2O (g)`` 的焓变 ΔH = 104.4 kJ/mol
    （by https://doi.org/10.3390/en16073019）。

    Returns:
        float: 热量，单位 **J/kg**，即 ``104.4e3 / 74.093e-3``（约 1.409e6），
            也就是 :func:`create` 传给 ``endothermic.create`` 的 ``heat``。

    Modified by DeepSeek, 2026-11-20: 补 Returns、单位与算式。

    Modified by DeepSeek, 2026-12-22: **修正错误** —— 热值按 1 kg Ca(OH)₂ 归一，
        直接由摩尔焓除以 Ca(OH)₂ 摩尔质量；删除多余的 CaO 质量分数因子，避免低估
        24.3%。
    """
    return 104.4e3 / 74.093E-3


def create(CaOH2, liq, CaO, fa_t=None, fa_c=None):
    """
    创建 Ca(OH)₂ 脱水 / CaO 水合的**可逆**反应（热化学储热）。

    Args:
        CaOH2: 氢氧化钙（固体）的组分 ID，作为左端物质。
        liq: 水的组分 ID —— 本反应里水以**气相** H₂O(g) 出现，建议传水蒸气的
            流体/组分。
        CaO: 氧化钙（固体）的组分 ID，作为右端生成物。
        fa_t (int|str, optional): 温度属性 ID，默认在添加时按
            ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 质量权重：1 kg Ca(OH)₂ → ``0.757`` kg CaO + ``0.243`` kg H₂O
          （见 :func:`get_mca_vs_mcaoh`）；
        * 参考温度 773.15 K（500 °C），反应热见 :func:`get_dheat`（约 1.409e6 J/kg，
          由 ``endothermic.create`` 取负写入 ``Reaction.heat``）；
        * ``p2t`` 用本模块的 ``vp``（Pa）/ ``vt``（K）：常压下脱水温度 400~600 °C、
          放热温度 25~约 500 °C，具体取决于蒸汽分压；
        * 两个方向都允许（``l2r=True, r2l=True``），速率取默认 ``rate=1.0``
          （偏离平衡 1 K 时约 1 s⁻¹）；
        * 落到内核是 ``reaction_ty``：``components`` 三项（Ca(OH)₂ −1、CaO +0.757、
          H₂O +0.243）、``p2t`` = 本模块 ``(vp, vt)``、``dheat = −get_dheat()``
          （< 0 = 脱水吸热）、``t0 = 773.15``；内核不认识 CaO/Ca(OH)₂。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（单位、质量权重与速率）。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（dheat 取负、p2t = vp/vt）。

    Modified by DeepSeek, 2026-12-22: 同步 :func:`get_dheat` 修正后的热值说明。
    """
    return endothermic.create(
        left=[(CaOH2, 1.0), ],
        right=[(CaO, get_mca_vs_mcaoh()),
               (liq, 1.0 - get_mca_vs_mcaoh())],
        temp=(500 + 273.15), heat=get_dheat(),
        rate=1.0,
        fa_t=fa_t, fa_c=fa_c,
        l2r=True, r2l=True,
        p2t=[vp, vt], t2q=None)
