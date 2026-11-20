"""抑制剂反应（给反应追加「抑制剂 / 催化剂」数据）.

一个反应 dict 的 ``inhibitors`` 项就由本模块构造：:func:`create_inh` 生成单条
抑制剂定义（浓度 → 基准温度 ``c2t``、浓度 → 速率 ``c2q``、正向/逆向浓度指数
``exp`` / ``exp_r``），:func:`add_inh` 把它追加到已有反应 dict 上。

抑制剂本身不参与反应，只影响**平衡温度**与**反应速率**；盐度对水合物相平衡的
影响就是通过 ``c2t`` 实现的（见 :mod:`zmlx.reactions.alpha.salinity`）。

反应 dict 里 ``inhibitors=[...]`` 的一项 → C++ ``reaction_ty::inhibitor_ty``
（``zml/seepage/reaction.h``，DLL 导出 ``zml/dll/exports/reaction.h`` 的 ``rea_inh_*``），
字段逐项对应：

* ``sol`` → ``sol``：溶质（抑制剂载体）的 fluid 索引路径（``[流体ID]`` 或
  ``[流体ID, 组分ID]``）；
* ``liq`` → ``liq``：溶液的 fluid 索引路径；**空列表表示"全部流体之和"**；
* ``use_vol`` → ``use_vol``：浓度按**体积分数**还是**质量分数**（默认质量）；
* ``c2t`` → ``c2t``：``(c, t)``，浓度（0~1）→ **基准温度调整量**，单位 **K**。
  内核里是 ``T -= c2t(c)``，所以**值为正 = 基准温度升高 = 实际 dT 减小**（更难反应）；
* ``c2q`` → ``c2q``：``(c, q)``，浓度 → 反应速率的**直接叠加**，单位 **1/s**。
  内核里是 ``rate += c2q(c)``，位置在 ``qf - qr`` 之后、乘 ``irate`` 之前；
* ``exp`` / ``exp_r`` → ``exp`` / ``exp_r``：正向 / 逆向速率的浓度指数，内核里
  ``qf *= c**exp``、``qr *= c**exp_r``（仅当 ``|exp|`` / ``|exp_r|`` ``>= 1e-10``）；
  默认 0 = 不起作用。

浓度 ``c`` 由 C++ 的 ``get_c`` 计算：``m(sol) / m(liq)``（``use_vol=True`` 时为
``v(sol) / v(liq)``，``liq`` 为空则分母取全部流体），结果**夹到 [0, 1]**。
**C++ 里没有"盐度""抑制剂种类"这些概念** —— 它只把 inhibitor 当作「一个浓度 →
两条曲线」，物理含义全在 Python 侧。

**C++ 对应**：本模块只负责构造上面这些字段的 dict，真正的计算全在内核的
``reaction_ty::get_rate`` 里；具体抑制机理（盐度对相平衡的影响等）C++ 没有对应实现。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块说明（inhibitors 的作用与 c2t/c2q 的分工），
    并补齐 create_inh / add_inh 的 Args、Returns 与单位。

Modified by DeepSeek, 2026-11-20: 补「与 C++ ``inhibitor_ty`` 的字段对照」—— sol/liq/
    use_vol/c2t/c2q/exp/exp_r 的语义与单位、get_c 的 m(sol)/m(liq) 并夹到 [0,1]、
    c2t 是基准温度调整量（正 = 实际 dT 减小）、c2q 是直接加到速率上、exp 乘 c**exp。
"""
from zmlx.system import warn

def create_inh(
        sol, liq, c=None, t=None, *, use_vol=False,
        c2t=None, c2q=None, exp=None, exp_r=None):
    """
    创建反应的「抑制剂」（催化剂）数据。

    返回值是反应 dict 中 ``inhibitors`` 列表的一项，也可以先用 :func:`add_inh`
    追加到已有反应 dict 上。

    Args:
        sol: 抑制剂（溶质）的流体/组分 ID，可为 ``(流体ID, 组分ID)``。
            浓度按 ``sol 的质量（或体积）/ liq 的质量（或体积）`` 计算，取值 0~1。
        liq: 溶液（液体）的流体 ID。
        c (list, optional): 抑制剂浓度向量。**已弃用**，请改用 ``c2t``。
        t (list, optional): 平衡温度调整量向量。**已弃用**，请改用 ``c2t``。
        use_vol (bool, optional): 浓度是否按**体积分数**计；默认 ``False``，
            即质量分数。
        c2t (tuple, optional): ``(c, t)`` —— 浓度 → 基准温度调整量，
            t 的单位是 **K**（基准温度升高相当于实际 dT 减小）。
        c2q (tuple, optional): ``(c, q)`` —— 浓度 → 反应速率的**直接叠加**矫正，
            q 的单位是 **1/s**。
        exp (float, optional): 正向速率的浓度指数，速率乘以 ``c**exp``；
            默认 0（不起作用）。
        exp_r (float, optional): 逆向速率的浓度指数；默认 0（不起作用）。

    Returns:
        dict: ``{'sol', 'liq', 'use_vol', 'c2t', 'c2q', 'exp', 'exp_r'}``，
            可直接作为反应 dict 里 ``inhibitors=[...]`` 的一项。

    Notes:
        同时给 ``c`` 和 ``t`` 时会发 ``DeprecationWarning``（``c`` / ``t`` 计划
        2026-5-30 之后删除，改用 ``c2t``）。
        返回 dict 的键与 C++ ``inhibitor_ty`` 一一对应（见模块文档）；值为 ``None``
        的键在 :func:`zmlx.reactions.alg.add_reaction` 里会被当作"不设置"，于是
        C++ 侧保持默认（空曲线 = 该修正不起作用、``exp``/``exp_r`` = 0）。
        曲线的 x 须单调递增（浓度 0~1）；浓度先被内核夹到 [0, 1] 再插值，越界不外推。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与弃用说明。

    Modified by DeepSeek, 2026-11-20: 补与 C++ ``inhibitor_ty`` 的键对应、None 的语义
        与曲线单调性/越界夹紧。
    """
    if c is not None and t is not None:
        c2t = c, t
        warn(
            'The arguments c and t will be removed after 2026-5-30, please use c2t instead',
            DeprecationWarning, stacklevel=2)

    return dict(
        sol=sol, liq=liq, use_vol=use_vol, c2t=c2t, c2q=c2q,
        exp=exp, exp_r=exp_r)


def add_inh(r: dict, *args, **kwargs):
    """
    把一个抑制剂追加到已创建的反应 dict 上（**就地修改**）。

    Args:
        r (dict): 反应定义 dict，必须已有 ``'inhibitors'`` 列表
            （:func:`zmlx.reactions.endothermic.create` 等工厂生成的都会有）。
        *args, **kwargs: 原样传给 :func:`create_inh`，即 ``sol``、``liq``、
            ``c2t``、``c2q``、``exp``、``exp_r``、``use_vol``。

    Returns:
        None: 结果直接写进 ``r['inhibitors']`` 的末尾。

    Notes:
        追加顺序不影响结果：C++ ``reaction_ty::get_rate`` 对 ``inhibitors`` 逐个遍历，
        ``c2t`` 是依次**减**、``exp`` 是依次**累乘**、``c2q`` 是依次**累加**（都可交换）。
        但一个反应最终只对应一条 ``reaction_ty``，所以抑制剂数量受模型对象限制
        （每追加一个就相当于 C++ 里 ``reaction_set_inh_n`` +1）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与就地修改的语义（此前无 docstring）。

    Modified by DeepSeek, 2026-11-20: 补追加顺序无关（C++ 逐个遍历、加减乘均可交换）。
    """
    r['inhibitors'].append(
        create_inh(*args, **kwargs)
    )
