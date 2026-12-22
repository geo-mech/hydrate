"""
二氧化碳（CO₂）水合物反应的定义与基本参数。

与 :mod:`zmlx.reactions.ch4_hydrate` 结构相同，但用的是 CO₂ 水合物的相平衡数据
（``vt`` 单位 K、``vp`` 单位 Pa，区间约 265~284.4 K / 0.95~34.8 MPa）：

* 相平衡查询：:func:`get_p` / :func:`get_t`，以及 :func:`create_t2p` / :func:`create_p2t`
  保留原始节点的分段线性插值对象；
* 物性折算：:func:`get_mg_vs_mh`（1 kg 水合物产气量）、:func:`get_mol_mass`、
  :func:`get_dheat`（分解热）；
* 反应工厂 :func:`create`：返回「CO₂ 水合物 ⇌ CO₂ + 水」的**平衡态**反应 dict，
  可直接交给 :func:`zmlx.reactions.alg.add_reaction` 或 ``tfc.create(reactions=[...])``。

反应类型与符号：与甲烷水合物相同 —— **水合物分解 / 生成**、**可逆**；分解吸热，
``create`` 传入的 ``heat`` 是**吸收**的热量（J/kg，正数），由
:func:`zmlx.reactions.endothermic.create` 取负写成内核的 ``dheat``（< 0）。

**实现说明**：本模块提供的只是数据 —— 22 点相平衡曲线 ``vt``（K）/ ``vp``（Pa）与
``mg`` / ``get_dheat`` 的折算值，经 :func:`zmlx.reactions.hydrate.create` 变成
``reaction_ty`` 的 ``p2t`` / ``components`` / ``dheat`` / ``t0``。**CO₂ 水合物相平衡
数据与文献折算内核里没有对应实现**（内核不认识 CO₂ 水合物，只按 ``reaction_ty``
的字段消费 Python 给的曲线）。

参考文献：
Anderson G K, 2003.. The Journal of Chemical Thermodynamics, 35(7): 1171–1183. DOI:10.1016/S0021-9614(03)00093-4.
Zhou X, Fan S, Liang D, et al., 2008. . Energy Conversion and Management, 49(8): 2124–2129. DOI:10.1016/j.enconman.2008.02.006.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（数据单位与 create 的用途），并补齐
    get_p / get_t / create_t2p / create_p2t / create 的 Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。本模块的 ``vp`` / ``vt`` 就是 ``p2t``
的两列。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 相平衡曲线与分解热折算只是 Python
    侧数据，内核里仅成为 ``reaction_ty`` 的 p2t/components/dheat/t0；并补模块级参数
    单位约定。

Modified by WorkBuddy, 2026-12-21: 相平衡插值对象保留原表节点，防止等距重采样改变反应方向。
"""


import zmlx.reactions.hydrate as hydrate
from zmlx.algs.interp import interp1
from zmlx.exts import Interp1

# 温度
vt = [265, 273.25, 274.33, 275.6, 276.12, 276.63, 277.34, 278.09, 279.32,
      280.02,
      280.64, 281.25, 281.86, 282.19, 282.53, 282.81, 283.14, 283.38, 283.67,
      284.01,
      284.2, 284.44]

# 压力
vp = [952740, 1152740, 1263150, 1479310, 1586770, 1694230, 1802670,
      2016120, 2546270, 2759470, 2972170, 3708620, 4549820, 6332280,
      8219490, 10001700, 12203200, 16394400, 21214300, 27291500, 30644500,
      34835700]


def get_p(t):
    """
    返回给定温度下 CO₂ 水合物的相平衡压力。

    Args:
        t (float): 温度，单位 **K**；有效区间约 265~284.4 K。

    Returns:
        float: 相平衡压力，单位 **Pa**（由 ``vt``/``vp`` 线性插值）。

    Notes:
        区间外会抛 ``ValueError``（不允许外推）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与区间限制。
    """
    return interp1(vt, vp, t)


def get_t(p):
    """
    返回给定压力下 CO₂ 水合物的相平衡温度。

    Args:
        p (float): 压力，单位 **Pa**；有效区间约 0.95~34.8 MPa。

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
    Modified by WorkBuddy, 2026-12-21: 去掉等温间隔重采样，保持与 get_p 的分段线性插值一致。
    """
    return Interp1(x=vt, y=vp)


def create_p2t():
    """
    返回「压力 → 温度」的插值对象（即 ``Reaction.p2t`` 需要的方向）。

    Returns:
        Interp1: x 为压力（**Pa**）、y 为温度（**K**）；可用
            ``reaction.p2t.clone(create_p2t())`` 复制到反应的压力曲线。

    Modified by DeepSeek, 2026-11-20: 补 Returns 与坐标轴单位（此前无 docstring）。
    Modified by WorkBuddy, 2026-12-21: 去掉等压间隔重采样，避免低压区温度偏差导致反应反向。
    """
    return Interp1(x=vp, y=vt)


def get_mg_vs_mh(nh=5.75):
    """
    返回 1 kg CO₂ 水合物分解后产生的气体的质量。

    Args:
        nh (float, optional): 水合数，默认 5.75（取自
            https://www.science.org/doi/10.1126/sciadv.aao6588 的附件）。

    Returns:
        float: 质量，单位 **kg/kg**；``nh=5.75`` 时约 0.298
            （即 :func:`create` 传给 ``hydrate.create`` 的 ``mg``）。

    Notes:
        ``nh=5.75`` 时按 ``44.01 / (18.015 * nh + 44.01)`` 计算；
        早于 2024-2-17 的版本返回固定值 0.286。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与单位。
    """

    # 在上一个版本中，返回固定值0.286 (before 2024-2-17)
    return 44.01 / (18.015 * nh + 44.01)


def get_mol_mass(nh=5.75):
    """
    返回 CO₂ 水合物的摩尔质量。

    Args:
        nh (float, optional): 水合数，默认 5.75。

    Returns:
        float: 摩尔质量，单位 **kg/mol**；``nh=5.75`` 时约 0.147
            （``(18.015 * nh + 44.01) / 1.0e3``）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与算式。
    """
    return (18.015 * nh + 44.01) / 1.0e3


def get_dheat(nh=5.75):
    """
    返回分解 1 kg CO₂ 水合物所需要消耗的热量。

    Args:
        nh (float, optional): 水合数，默认 5.75。

    Returns:
        float: 热量，单位 **J/kg**；按 1 mol 水合物约 60 kJ 折算，
            默认参数下约 406514 J/kg（即 :func:`create` 传给
            ``hydrate.create`` 的 ``heat``）。

    Notes:
        60 kJ/mol 取自 https://www.science.org/doi/10.1126/sciadv.aao6588
        （Long-term viability of carbon sequestration in deep-sea sediments）附件；
        旧版本返回固定值 394225.0。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与数据来历。
    """
    # return 394225.0  (旧版本)
    return 60.0e3 / get_mol_mass(nh=nh)  # 默认返回 406514.3


def create(gas, wat, hyd, fa_t=None, fa_c=None, dissociation=True,
           formation=True, nh=5.75):
    """
    创建一个 CO₂ 水合物反应（**平衡态**：速率给得很大，局部瞬时达到相平衡）。

    by 张召彬

    Args:
        gas: CO₂ 气体的流体 ID（也可给流体名，由 ``add_reaction`` 解析）。
        wat: 液态水的流体 ID。
        hyd: CO₂ 水合物的 ID（作为固体/不流动相参与反应）。
        fa_t (int|str, optional): 温度属性 ID；默认在添加时按
            ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID；默认按 ``'specific_heat'`` 注册。
        dissociation (bool, optional): 是否允许分解（水合物 → 气 + 水），
            默认 ``True``。
        formation (bool, optional): 是否允许生成（气 + 水 → 水合物），
            默认 ``True``。
        nh (float, optional): 水合数，默认 5.75；决定 ``mg`` 与 ``heat``。

    Returns:
        dict: 反应定义，可直接用于
            :func:`zmlx.reactions.alg.add_reaction`，或作为
            ``tfc.create(reactions=[...])`` 的一项。

    Notes:
        内部走 :func:`zmlx.reactions.hydrate.create`：

        * 左端 1 kg 水合物，右端 ``mg`` kg CO₂ + ``1-mg`` kg 水
          （``mg`` 见 :func:`get_mg_vs_mh`）；
        * ``p2t`` 用本模块的 ``vp``（Pa）/ ``vt``（K）；
        * 参考温度固定 273.15 K，反应热见 :func:`get_dheat`（J/kg）；
        * 未给 ``t2q``，因此用默认速率 ``rate=1.0``：dT=1 K 时速率约 1 s⁻¹；
        * 内核侧看到的就是一条 ``reaction_ty``：``p2t`` = 本模块的 ``(vp, vt)``、
          ``components`` 3 项、``dheat = −heat``（吸热为负）、``t0 = 273.15 K``。
          内核不查 CO₂ 水合物相平衡表。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、平衡态含义、速率与单位。

    Modified by DeepSeek, 2026-11-20: 补内核侧的字段映射（内核无 CO₂ 水合物专用实现）。
    """
    return hydrate.create(
        vp=vp, vt=vt, temp=273.15, heat=get_dheat(nh),
        mg=get_mg_vs_mh(nh),
        gas=gas, liq=wat, hyd=hyd, fa_t=fa_t, fa_c=fa_c,
        dissociation=dissociation, formation=formation
    )


if __name__ == '__main__':
    # 和甲烷水合物比较(总的来说，各个参数都在接近的的量级)
    from zmlx.reactions.ch4_hydrate import get_dheat as get_dh
    from zmlx.reactions.ch4_hydrate import get_mg_vs_mh as get_mg
    from zmlx.reactions.ch4_hydrate import vp as vp1
    from zmlx.reactions.ch4_hydrate import vt as vt1

    print(f'mg = {get_mg_vs_mh()}, {get_mg()}')
    print(f'dh = {get_dheat()}, {get_dh()}')

    from zmlx.fig import plot2d, xy

    plot2d(xy(vt1, vp1, c='b'),
           xy(vt, vp, c='r'),
           xlabel='x',
           ylabel='y'
           )
