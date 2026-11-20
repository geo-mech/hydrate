"""
定义蒸汽和水之间的相变的反应.
    假设水的比热取 4200
    蒸汽的比热取 1850.0
那么，将1kg的水，从273+20K加热到373K，需要消耗热量
    4200*80=336000J
接下来，相变气化消耗热量
    2.26e6J
在之后，蒸汽的温度每升高100K，消耗的热量大约为
    1850*100=185000J
因此，对于常温（20度）的水，加热形成蒸汽，所需要消耗的热量，是和蒸汽的温度相关的，具体地，
产生1kg的蒸汽需要消耗的热量大约为
    336000+2.26e6+(T-373)*1850
    =2596000+(T-373)*1850
这样：
    T=400, 2645950J
    T=500, 2830950J
    T=600, 3015950J
    T=700, 3200950J
    T=800, 3385950J
    T=900, 3570950J

本模块同时提供两个公开函数：

* :func:`get_heat_need` —— 按上述近似估算「把 1 kg 某温度的水变成某温度的蒸汽」
  需要多少热量，单位 **J/kg**（仅建模用，不是 IAPWS 精确值）；
* :func:`create` —— 水 ⇌ 蒸汽的**相平衡**反应（p2t 用 Antoine 式，潜热 2.26e6 J/kg），
  返回的 dict 交给 :func:`zmlx.reactions.alg.add_reaction` 或
  ``tfc.create(reactions=[...])``。

反应类型与符号：**相变（水 ⇌ 水蒸气）**，**可逆**（温度高于饱和温度时汽化、低于时
凝结）；汽化吸热，``heat=2.26e6`` J/kg 是**吸收**的热量，经
:func:`zmlx.reactions.melt.create` → :func:`zmlx.reactions.endothermic.create` 取负，
落到内核是 ``dheat = −2.26e6``（< 0）。

**C++ 对应**：产出的 dict 只是一条通用 ``reaction_ty``（``zml/seepage/reaction.h``）：
``components`` 两项（水 −1、蒸汽 +1）、``p2t``（= ``(vp, vt)``，Pa → K）、``t2q``、
``dheat``、``t0 = 373.15``。**Antoine 饱和蒸气压公式与汽化潜热在内核里没有对应实现**
（C++ 不认识"水/蒸汽"，只线性插值 Python 给的 ``p2t``；越界压力被夹到端点温度）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（两个公开函数的用途与 create 的调用方式），
    并补齐 get_heat_need / create / test_2 的 Args、Returns 与单位。

反应 dict 的单位约定：``temp`` **K**；``heat`` **J/kg**（1 kg 反应的热量）；``p2t``
的 x 是压力 **Pa**、y 是平衡温度 **K**；``t2q`` / ``t2qr`` 的 x 是 dT（实际温度 −
平衡温度，**K**）、y 是速率 **1/s**；``components`` 的 ``weight`` 是**质量权重**
（左侧为负、右侧为正，同侧之和归一到 ±1）。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— Antoine 曲线与汽化潜热只在 Python 侧，
    内核里仅是一条 ``reaction_ty``（p2t/t2q/dheat/t0）；并补模块级参数单位约定。
"""

from math import exp

from zmlx.reactions import melt


def get_heat_need(water_t, steam_t):
    """
    返回把 1 kg 的 ``water_t`` 温度的水加热成 ``steam_t`` 温度的蒸汽大约需要的热量。

    Args:
        water_t (float): 初始水的温度，单位 **K**（一般低于 373.15 K）。
        steam_t (float): 出口蒸汽的温度，单位 **K**（一般高于 373.15 K）。

    Returns:
        float: 热量，单位 **J/kg**。由三段组成：

            * 加热到 373.15 K 的水：``4200 * (373.15 - water_t)``；
            * 汽化潜热：``2.26e6``；
            * 蒸汽继续升温：``1850 * (steam_t - 373.15)``。

    Notes:
        水的比热取 4200 J/(kg·K)、蒸汽取 1850 J/(kg·K)，只是建模用的**近似值**，
        不适用于精确的能量核算。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与近似假设。
    """
    E1 = 4200.0 * (273.15 + 100.0 - water_t)  # 首先，加热到100摄氏度的水
    E2 = 2.26e6  # 相变
    E3 = 1850 * (steam_t - (273.15 + 100.0))  # 蒸汽继续升温
    return E1 + E2 + E3


def create(vap, wat, fa_t=None, fa_c=None, temp_max=None):
    """
    创建水 ⇌ 水蒸气的相变反应（**平衡态**：速率给得很大）。

    温度高于平衡温度时汽化、低于时凝结；平衡压力由 Antoine 式给出。

    Args:
        vap: 水蒸气的流体 ID（也可给流体名，由 ``add_reaction`` 解析）。
        wat: 液态水的流体 ID。
        fa_t (int|str, optional): 温度属性 ID，默认在添加时按
            ``'temperature'`` 注册。
        fa_c (int|str, optional): 比热属性 ID，默认按 ``'specific_heat'`` 注册。
        temp_max (float, optional): 液态水允许存在的最高温度，单位 **K**；
            取值须在 ``400~1200``，默认 700。它只用于截断相平衡曲线的温度上限。

    Returns:
        dict: 反应定义，可直接用于 :func:`zmlx.reactions.alg.add_reaction`。

    Notes:
        * 相平衡曲线：温度取 ``290 ~ temp_max-1`` K（整数点），压力
          ``p = exp(9.3876 - 3826.36/(T-45.47)) * 1e6``（单位 **Pa**）——
          注意这个 Antoine 式在高温端可能已超出其适用范围；
        * 参考温度 373.15 K，汽化潜热 ``2.26e6`` J/kg（由
          :func:`zmlx.reactions.melt.create` 传入）；
        * 默认速率 ``rate=1.0``（1/s 每 K 偏移），即局部瞬时达到相平衡；
        * 落到内核是 ``reaction_ty``：``p2t`` = 上面的 ``(vp, vt)``（内核只线性插值，
          压力越界夹到端点温度）、``components`` 两项（水 −1、汽 +1）、
          ``dheat = −2.26e6``（吸热）、``t0 = 373.15``。**Antoine 式本身 C++ 无对应**。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、Antoine 曲线、单位与速率。

    Modified by DeepSeek, 2026-11-20: 补内核侧字段（p2t 由 Antoine 生成、dheat 取负）。
    """
    # 使用Antoine 公式，实际上这个温度范围可能已经超过了该公式的适用范围
    if temp_max is None:
        temp_max = 700

    assert 400 <= temp_max <= 1200
    temp_max = round(temp_max)  # 液态水允许的最高的温度

    vt = [float(i) for i in range(290, temp_max)]
    vp = [exp(9.3876 - 3826.36 / (t - 45.47)) * 1.0e6 for t in vt]

    # 假设反应在373K的时候发生，那么每千克的物质，会释放
    # 大约2.26e6焦耳的热量.
    return melt.create(
        sol=wat,
        flu=vap,
        temp=273 + 100,
        heat=2.26e6,
        fa_t=fa_t,
        fa_c=fa_c,
        vp=vp,
        vt=vt,
        t2q=None)


def test_1():
    """
    参考文献：Wagner, W.; Pruss, A., The IAPWS Formulation 1995 for the Thermodynamic Properties of Ordinary Water Substance for General
        and Scientific Use, J. Phys. Chem. Ref. Data, 2002, 31, 2, 387-535, https://doi.org/10.1063/1.1461829 .
    """
    from zmlx.fig import plot2d, xy

    vt = [float(i) for i in range(290, 1200)]
    vp = [exp(9.3876 - 3826.36 / (t - 45.47)) * 1.0e6 for t in vt]
    vt1 = [455, 460, 465, 470, 475, 480, 485, 490, 495, 500, 505, 510, 515, 520,
           525, 530, 535, 540, 545,
           550, 555, 560, 565, 570, 575, 580, 585, 590, 595, 600]

    vp1 = [1.0462e6, 1.1709e6, 1.3069e6, 1.4551e6, 1.6160e6, 1.7905e6, 1.9792e6,
           2.1831e6, 2.4028e6, 2.6392e6, 2.8931e6,
           3.1655e6, 3.4571e6, 3.7690e6, 4.1019e6, 4.4569e6, 4.8349e6, 5.2369e6,
           5.6640e6,
           6.1172e6, 6.5976e6, 7.1062e6, 7.6444e6, 8.2132e6, 8.8140e6, 9.4480e6,
           10.117e6, 10.821e6, 11.563e6, 12.345e6]

    plot2d(xy(vt1, vp1, c='b'), xy(vt, vp, c='r'), xlabel='x', ylabel='y')


def test_2():
    """
    自检：打印 20 °C（293.15 K）的水生成 400 K 蒸汽所需的近似热量。

    Modified by DeepSeek, 2026-11-20: 补说明（此前无 docstring）。
    """
    print(get_heat_need(273.15 + 20, 400))


if __name__ == '__main__':
    test_1()
