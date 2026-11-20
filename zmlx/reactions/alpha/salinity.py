"""
盐度对甲烷水合物平衡温度的影响

by 李宇轩 2022-12-23

todo:
    添加参考文献. (并在此文件夹放pdf)

关于盐度，需要特别说明，在程序计算的时候，盐度一定指的是质量浓度，
而非体积浓度 (即盐的质量，除以溶液的质量)

本模块的公开内容：

* ``data = (vs, vt)`` —— 15 MPa 下「盐度（质量分数，0~0.2）→ 平衡温度偏移（K）」，
  可以直接作为抑制剂 ``c2t`` 的输入（浓度 → 基准温度调整量）；
* :func:`get_ch4_hydrate_t` / :func:`get_ch4_hydrate_p` —— 给定盐度后查甲烷水合物的
  平衡温度 / 平衡压力（在 :mod:`zmlx.reactions.ch4_hydrate` 的纯水曲线基础上叠加偏移）。

**C++ 对应**：本模块只是**一张数据表**（盐度质量分数 → 平衡温度偏移，K）。它进入
内核的唯一途径是当抑制剂的 ``c2t``：``create_inh(sol=..., liq=..., c2t=data)`` →
``reaction_ty::inhibitor_ty.c2t``（``zml/seepage/reaction.h``），内核按浓度线性插值后
**从基准温度里减掉**（``temperature -= c2t(c)``）。因为 ``vt`` 是负的（盐使平衡温度
降低），减一个负数 = 把 dT 抬高 = 同一温度下水合物更易分解（更难生成）—— 这正是盐的
抑制作用。**盐度对水合物相平衡的影响在 C++ 里没有对应实现**：内核不知道"盐度"，
只知道"一个浓度 → 一条温度修正曲线"，且浓度先被夹到 [0, 1]（单位必须是**质量分数**，
``use_vol=False``）。

Modified by DeepSeek, 2026-11-20: 补模块说明（data 的含义与两个查询函数的用途），
    并补齐 get_ch4_hydrate_t / get_ch4_hydrate_p / test_1 / test_2 的
    Args、Returns 与单位。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 数据表只通过 inhibitor.c2t 进入内核，
    盐度模型 C++ 无对应实现。
"""

from zmlx.algs.interp import interp1
from zmlx.reactions.ch4_hydrate import get_p as ch4_get_p_
from zmlx.reactions.ch4_hydrate import get_t as ch4_get_t_

# 15MPa (不同盐度下，平衡温度的变化幅度)
vs = [0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08,
      0.09, 0.1, 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18,
      0.19, 0.2]
vt = [0, -0.220, -0.493, -0.818, -1.194, -1.618, -2.087, -2.6,
      -3.154, -3.745, -4.37, -5.026, -5.709, -6.415, -7.141,
      -7.883, -8.635, -9.396, -10.16, -10.922, -11.679]


def get_ch4_hydrate_t(p, s=0.0):
    """
    在盐度为 ``s`` 的情况下，返回给定压力下甲烷水合物的平衡温度。

    Args:
        p (float): 压力，单位 **Pa**。
        s (float, optional): 盐度，**质量分数**（盐的质量 / 溶液的质量），
            默认 0.0；有效范围 0~0.2。

    Returns:
        float: 平衡温度，单位 **K**。等于纯水体系的平衡温度加上盐度引起的
            温度偏移 ``interp1(vs, vt, s)``（偏移为负值，即盐使水合物更难生成）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与盐度含义。
    """
    return ch4_get_t_(p) + interp1(x=vs, y=vt, xq=s)


def get_ch4_hydrate_p(t, s=0.0):
    """
    在盐度为 ``s`` 的情况下，返回给定温度下甲烷水合物的平衡压力。

    Args:
        t (float): 温度，单位 **K**。
        s (float, optional): 盐度，**质量分数**，默认 0.0；有效范围 0~0.2。

    Returns:
        float: 平衡压力，单位 **Pa**。先把温度按盐度偏移折回纯水体系
            （``t - interp1(vs, vt, s)``），再查
            :func:`zmlx.reactions.ch4_hydrate.get_p`。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与盐度含义。
    """
    return ch4_get_p_(t - interp1(x=vs, y=vt, xq=s))


def test_1():
    """
    自检：在 10 MPa、盐度 0.1 下先用 :func:`get_ch4_hydrate_t` 求平衡温度，
    再用 :func:`get_ch4_hydrate_p` 反算压力，并打印 ``p1 / t1 / p2``。

    Modified by DeepSeek, 2026-11-20: 补说明（此前无 docstring）。
    """
    p1 = 10e6
    s = 0.1
    t1 = get_ch4_hydrate_t(p1, s)
    p2 = get_ch4_hydrate_p(t1, s)
    print(f'p1 = {p1}, t1 = {t1}, p2 = {p2}')


# 10MPa
__s2 = [0, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08,
        0.09, 0.1, 0.11, 0.12, 0.13, 0.14, 0.15, 0.16, 0.17, 0.18,
        0.19, 0.2]
__dT2 = [0, -0.247, -0.543, -0.889, -1.282, -1.721, -2.204,
         -2.729, -3.293, -3.894, -4.53, -5.198, -5.894, -6.617,
         -7.362,
         -8.127, -8.908, -9.703, -10.507, -11.317, -12.130]

# 用以导出的数据：其它所有数据都不要使用
data = (vs, vt)


def test_2():
    """
    自检：把 15 MPa（``vs``/``vt``）与 10 MPa（``__s2``/``__dT2``）两条
    「盐度 → 平衡温度偏移」曲线画在一起对比。

    Modified by DeepSeek, 2026-11-20: 补说明（此前无 docstring）。
    """
    from zmlx.fig import plot2d, xy
    plot2d(xy(vs, vt), xy(__s2, __dT2))


if __name__ == '__main__':
    test_2()
