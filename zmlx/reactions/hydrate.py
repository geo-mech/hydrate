"""水合物反应.

提供通用的水合物反应工厂 :func:`create`：一种固体（水合物）与两种流体（气体 + 液体）
之间的可逆反应 —— 相平衡由 ``p2t`` 曲线给出、热量由 ``heat`` 给出、速率由 ``t2q``
（或默认的 ``rate``）给出。具体的甲烷 / CO₂ 参数见
:mod:`zmlx.reactions.ch4_hydrate` / :mod:`zmlx.reactions.co2_hydrate`，它们都只是把
本模块的 :func:`create` 参数化。

反应类型与符号：**相变（水合物生成 / 分解）**，**可逆** —— 温度高于平衡温度时分解
（左 → 右：固 → 气 + 液），低于时生成（右 → 左）；``dissociation`` / ``formation``
分别允许这两个方向，实现方式是让 ``t2q`` 在对应 dT 区间取 0（内核没有"方向开关"，见
:func:`zmlx.reactions.endothermic.create`）。``heat`` 在本模块是**分解吸收**的热量
（J/kg，正数），:func:`zmlx.reactions.endothermic.create` 会取负写入 ``Reaction.heat``，
因此落到内核里是 ``dheat < 0``（左 → 右吸热、降温）。

**C++ 对应**：内核里只有通用的 ``reaction_ty``（``zml/seepage/reaction.h``；DLL 导出
``zml/dll/exports/reaction.h``，由 ``zml/dll/main/zml.h`` 编入库）。本模块产出的 dict
经 :func:`zmlx.reactions.alg.add_reaction` 只落到它的字段：``components``（3 项 ——
水合物 −1、气体 +mg、液体 +(1−mg)，质量权重）、``p2t``（= ``[vp, vt]``，Pa → K）、
``t2q``、``dheat``（= −heat）、``t0``（= ``temp``）。**水合物相平衡曲线、离解热、
默认速率这些具体数据 C++ 里没有对应实现**，全部在 Python 侧；内核只按上述字段消费
（m·c 加权温度 − ``p2t``(孔隙压力) → 查 ``t2q`` → 64 步二分 → 按 ``dheat`` 改温度）。
内核里同样没有"水合物专用"代码：``zml/dll/exports/update_hyd.h`` / ``update_ice.h``
在 ``zml/dll/main/zml.h`` 里已被注释掉（它们 include 的 ``zml/alpha/hyd_base/*``
目录也早已不存在）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（与 ch4/co2 hydrate 的关系、create 的定位），
    并补齐 create 的 Args、Returns、rate 与 t2q 的关系、单位与符号约定。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 本反应在内核里只是一条
    ``reaction_ty``（components/p2t/t2q/dheat/t0），相平衡曲线与离解热 C++ 无对应实现；
    并说明水合物专用的 ``update_hyd``/``update_ice`` 导出在内核里已被注释掉；
    另补模块级参数单位约定。
"""
from zmlx.reactions import endothermic


def create(gas, liq, hyd, mg, vp, vt, temp, heat, fa_t=None, fa_c=None,
           t2q=None, rate=1.0,
           dissociation=True, formation=True):
    """
    创建一个水合物反应：一种固体 ``hyd`` 和两种流体 ``gas``、``liq`` 之间的可逆反应。

    反应按质量权重写为 ``hyd(1 kg) ⇌ gas(mg kg) + liq(1-mg kg)``；相平衡由
    ``vp``/``vt`` 给出，反应热由 ``temp``/``heat`` 给出。未给 ``t2q`` 时用 ``rate``
    造一条线性速率曲线（见 Notes）。

    by 张召彬

    Args:
        gas: 气体组分的流体 ID（也可给名称，由 ``add_reaction`` 解析）。
        liq: 液体组分的流体 ID（也可给名称）。
        hyd: 水合物的 ID（作为不流动的固体相）。
        mg (float): 1 kg 水合物分解产生的气体质量，单位 kg/kg，须在 ``(0, 1)`` 内。
        vp (list[float]): 相平衡曲线上的压力，单位 **Pa**。
        vt (list[float]): 与 ``vp`` 对应的温度，单位 **K**（即 ``p2t = [vp, vt]``）。
        temp (float): 与 ``heat`` 对应的参考温度，单位 **K**，须 > 0。
        heat (float): 分解 1 kg 水合物**吸收**的热量，单位 **J/kg**，须 > 0。
        fa_t (int|str, optional): 温度属性 ID，默认按 ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。
        t2q (tuple, optional): ``(t, q)`` 自定义速率曲线，x 为 dT（**K**）、
            y 为速率（**1/s**）；给定时 ``rate`` 不起作用。
        rate (float, optional): 默认速率曲线的斜率，单位 **1/(s·K)**。``t2q`` 为
            ``None`` 时取 ``t=[-1e3, 0, 1e3]``、``q=[-rate*1e3, 0, rate*1e3]``，
            即 dT = 1 K 时速率约 ``rate`` s⁻¹。默认 1.0。
        dissociation (bool, optional): 是否允许分解（左 → 右，温度高于平衡温度时），
            默认 ``True``。
        formation (bool, optional): 是否允许生成（右 → 左，温度低于平衡温度时），
            默认 ``True``。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * ``heat`` 在此是**吸收**的热量，
          :func:`zmlx.reactions.endothermic.create` 会把它取负后写入
          ``Reaction.heat``（该属性约定正值为放热）；
        * 速率的定义见 :class:`zmlx.exts.Seepage.Reaction`：单位时间（1 s）内
          反应掉的左侧质量与 Cell 中相关组分总质量之比，单位 1/s；
        * ``dissociation`` / ``formation`` 至少有一个为 ``True``，否则断言失败；
        * 返回的 dict 在内核里就是一条 ``reaction_ty``：``components`` 3 项（质量权重
          水合物 −1、气体 +mg、液体 +(1−mg)）、``p2t = [vp, vt]``、``t2q``、
          ``dheat = −heat``、``t0 = temp``。C++ 侧**不做任何水合物判断**，只按这些
          字段算速率（``get_rate``）和反应量（``react`` 的 64 步二分）；
        * ``p2t`` / ``t2q`` 的 x 超出给定范围时会被**夹到端点值**（C++ 用
          ``linterp1d::get_no_external``，不外推），所以 ``vp`` 只覆盖关心的压力区间
          即可，但不要指望越界后还能得到合理的外插温度。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、rate 与 t2q 的关系、单位与符号约定。

    Modified by DeepSeek, 2026-11-20: 补「交给内核后是什么」—— 字段映射、C++ 不做水合物
        判断、以及 p2t/t2q 越界被夹到端点的插值语义。
    """
    assert 0 < mg < 1, f'The mg should be in (0, 1) while it is {mg}'
    assert heat > 0
    assert dissociation or formation
    return endothermic.create(
        left=[(hyd, 1.0), ],
        right=[(gas, mg),
               (liq, 1.0 - mg)],
        temp=temp,
        heat=heat,
        rate=rate,
        fa_t=fa_t,
        fa_c=fa_c,
        l2r=dissociation,  # 允许水合物分解
        r2l=formation,  # 允许水合物生成
        p2t=[vp, vt], t2q=t2q)
