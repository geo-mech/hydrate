"""
甲烷（CH₄）水合物反应的定义与基本参数。

本模块提供两类内容：

* **相平衡数据**：温度-压力曲线 ``vt`` / ``vp``（取自 Tough+Hydrate 的手册；
  ``vt`` 单位 K，``vp`` 单位 Pa），以及 :func:`get_p` / :func:`get_t` 的插值查询、
  :func:`create_t2p` / :func:`create_p2t` 保留原始节点的分段线性插值对象；
* **反应工厂** :func:`create`：返回描述「水合物 ⇌ 甲烷气 + 水」的 dict，可直接交给
  :func:`zmlx.reactions.alg.add_reaction` 或 ``tfc.create(reactions=[...])``。
  该反应是**平衡态**的（速率给得很大，局部瞬时达到相平衡），也是
  ``zmlx.demos.hydrate`` 里甲烷水合物场景的基础。

反应类型与符号：**水合物分解 / 生成**（相变），**可逆**；分解吸热，``create`` 传入的
``heat`` 是**吸收**的热量（J/kg，正数），经 :func:`zmlx.reactions.endothermic.create`
取负后成为内核的 ``dheat``（< 0）。

**实现说明**：本模块只有"数据"——45 点相平衡曲线 ``vt``（K）/ ``vp``（Pa）、水合数
折算的 ``mg`` 与离解热。它们经 :func:`zmlx.reactions.hydrate.create` 变成
``reaction_ty`` 的 ``p2t`` / ``components`` / ``dheat`` / ``t0``（见
:func:`zmlx.reactions.alg.add_reaction` 的字段表）；**TOUGH+ Hydrate 的相平衡数据、
``get_p`` / ``get_t`` 的插值内核里没有对应实现**（内核不查水合物相平衡表，只线性
插值 Python 给出的 ``p2t`` 曲线，且在压力越界时夹到端点、不外推）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（数据单位、create 的用途与调用方式），
    并补齐 get_p / get_t / create_t2p / create_p2t / create 的 Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。本模块的 ``vp`` / ``vt`` 就是 ``p2t``
的两列。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 相平衡曲线 (vp, vt) 与 mg/dheat
    只是 Python 侧数据，内核里仅成为 ``reaction_ty`` 的 p2t/components/dheat/t0；
    并补模块级参数单位约定。

Modified by Codex, 2026-12-21: 相平衡插值对象保留原表节点，防止重采样改变反应方向。
"""


import zmlx.reactions.hydrate as hydrate
from zmlx.algs.interp import interp1
from zmlx.exts import Interp1

# 温度压力曲线：取自Tough+Hydrate的手册
vt = [148.714, 154.578, 159.889, 166.418, 174.827, 183.458, 192.199, 200.277,
      207.026, 213.887, 222.739, 231.259,
      236.017, 241.438, 247.746, 253.278, 258.257, 261.134, 265.007, 267.663,
      270.207, 272.752, 275.408, 278.728,
      281.494, 284.703, 287.69, 289.461, 291.784, 293.776, 295.325, 297.095,
      299.198, 302.185, 304.066, 305.726,
      307.497, 309.488, 311.48, 313.14, 316.017, 317.566, 319.004, 320, 320.221]

vp = [5262.24, 8054.63, 11965.9, 18591.3, 32551.1, 56148.2, 94000.9, 147142,
      209015, 292504, 434544, 617269, 738443,
      890026, 1.10525e+06, 1.34212e+06, 1.57001e+06, 1.73008e+06, 1.96429e+06,
      2.16456e+06, 2.34989e+06, 2.57021e+06,
      3.23978e+06, 4.56786e+06, 6.11232e+06, 8.68254e+06, 1.23335e+07,
      1.5089e+07, 2.01908e+07, 2.60274e+07,
      3.16053e+07, 3.95423e+07, 5.13549e+07, 7.24068e+07, 8.85833e+07,
      1.05184e+08, 1.23967e+08, 1.46104e+08,
      1.73484e+08, 1.98446e+08, 2.57728e+08, 3.0149e+08, 3.57991e+08,
      3.97448e+08, 4.47894e+08]


def get_p(t):
    """
    返回给定温度下水合物的相平衡压力。

    Args:
        t (float): 温度，单位 **K**；有效区间由 ``vt`` 决定（约 148.7~320.2 K）。

    Returns:
        float: 相平衡压力，单位 **Pa**（由 ``vt``/``vp`` 线性插值）。

    Notes:
        区间外会抛 ``ValueError``（底层 ``scipy.interpolate.interp1d`` 不允许外推）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与区间限制。
    """
    return interp1(vt, vp, t)


def get_t(p):
    """
    返回给定压力下水合物的相平衡温度。

    Args:
        p (float): 压力，单位 **Pa**；有效区间由 ``vp`` 决定（约 5.3 kPa~448 MPa）。

    Returns:
        float: 相平衡温度，单位 **K**（由 ``vp``/``vt`` 线性插值）。

    Notes:
        区间外会抛 ``ValueError``（不允许外推）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与区间限制。
    """
    return interp1(vp, vt, p)


def create_t2p():
    """
    返回「温度 → 压力」的插值对象（用于查某温度下的相平衡压力）。

    Returns:
        Interp1: x 为温度（**K**）、y 为压力（**Pa**），保留相平衡表的原始节点。

    Modified by DeepSeek, 2026-11-20: 补 Returns 与坐标轴单位（此前无 docstring）。
    Modified by Codex, 2026-12-21: 去掉等温间隔重采样，保持与 get_p 的分段线性插值一致。
    """
    return Interp1(x=vt, y=vp)


def create_p2t():
    """
    返回「压力 → 温度」的插值对象（即 ``Reaction.p2t`` 需要的方向）。

    Returns:
        Interp1: x 为压力（**Pa**）、y 为温度（**K**）；可用
            ``reaction.p2t.clone(create_p2t())`` 复制到反应的压力曲线。

    Modified by DeepSeek, 2026-11-20: 补 Returns 与坐标轴单位（此前无 docstring）。
    Modified by Codex, 2026-12-21: 去掉等压间隔重采样，避免低压区温度偏差导致反应反向。
    """
    return Interp1(x=vp, y=vt)


def get_mg_vs_mh(nh=6.0):
    """
    返回 1 kg 水合物分解后产生的甲烷气体的质量。

    Args:
        nh (float, optional): 水合数（每个气体分子对应的水分子数），默认 6.0。

    Returns:
        float: 质量，单位 **kg/kg**；``nh=6`` 时约 0.129，``nh=5`` 时约 0.151
            （即 :func:`create` 传给 ``hydrate.create`` 的 ``mg``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与单位。
    """
    return 16.0 / (18.0 * nh + 16.0)


def get_dheat(nh=6.0):
    """
    返回分解 1 kg 甲烷水合物所需要消耗的热量。

    Args:
        nh (float, optional): 水合数，默认 6.0。

    Returns:
        float: 热量，单位 **J/kg**；按 1 mol 水合物 54.2 kJ 折算，
            ``nh=6`` 时约 437097，``nh=5`` 时约 511321（即 :func:`create`
            传给 ``hydrate.create`` 的 ``heat``）。

    Notes:
        2022-10-29：分解 1 mol 水合物消耗的热量按 **54.2 kJ** 计
        （此前的 62.8 kJ 数据来源不明，已弃用）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与数据来历。
    """
    return (54.2e3 / 16.0E-3) * get_mg_vs_mh(nh)


def create(gas, wat, hyd, fa_t=None, fa_c=None, dissociation=True,
           formation=True, nh=6.0):
    """
    创建一个甲烷水合物反应（**平衡态**：速率给得很大，局部瞬时达到相平衡）。

    by 张召彬

    Args:
        gas: 甲烷气体的流体 ID（也可给流体名，由 ``add_reaction`` 解析）。
        wat: 液态水的流体 ID。
        hyd: 甲烷水合物的 ID（作为固体/不流动相参与反应）。
        fa_t (int|str, optional): 温度属性 ID；默认在添加时按
            ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID；默认按 ``'specific_heat'`` 注册。
        dissociation (bool, optional): 是否允许分解（水合物 → 气 + 水），
            默认 ``True``。
        formation (bool, optional): 是否允许生成（气 + 水 → 水合物），
            默认 ``True``。
        nh (float, optional): 水合数，默认 6.0；决定 ``mg`` 与 ``heat``。

    Returns:
        dict: 反应定义，可直接用于
            :func:`zmlx.reactions.alg.add_reaction`，或作为
            ``tfc.create(reactions=[...])`` 的一项。

    Notes:
        内部走 :func:`zmlx.reactions.hydrate.create`：

        * 左端 1 kg 水合物，右端 ``mg`` kg 甲烷 + ``1-mg`` kg 水
          （``mg`` 见 :func:`get_mg_vs_mh`）；
        * ``p2t`` 用本模块的 ``vp``（Pa）/ ``vt``（K）；
        * 参考温度固定 273.15 K，反应热见 :func:`get_dheat`（J/kg）；
        * 未给 ``t2q``，因此用默认速率 ``rate=1.0``：dT=1 K 时速率约 1 s⁻¹，
          即把偏离平衡的温度迅速拉回平衡；
        * 内核侧看到的就是一条 ``reaction_ty``：``p2t`` = 本模块的 ``(vp, vt)``、
          ``components`` 3 项、``dheat = −heat``（吸热为负）、``t0 = 273.15 K``。
          内核不查水合物相平衡表，也不认识"甲烷水合物"这个名字。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、平衡态含义、速率与单位。

    Modified by DeepSeek, 2026-11-20: 补内核侧的字段映射（内核无甲烷水合物专用实现）。
    """
    return hydrate.create(
        vp=vp, vt=vt, temp=273.15, heat=get_dheat(nh=nh),
        mg=get_mg_vs_mh(nh=nh),
        gas=gas, liq=wat, hyd=hyd,
        fa_t=fa_t, fa_c=fa_c,
        dissociation=dissociation, formation=formation)


if __name__ == '__main__':
    print(get_dheat(6.0))
    print(get_dheat(5.0))
