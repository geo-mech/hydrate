"""T+H v1.5 的相平衡曲线与解离热（按 T_Hydrate_Properties.f90 逐项移植）。

zmlx 自带 ch4_hydrate.vt/vp 表在 0~12 ℃ 比 T+H 的 `Hydrate_Equilibrium_Pressure`
高 2~3%（等价于 Teq 低 0.15~0.35 K），会让降压算例多分解约 5~10%。
这里按 T+H 源码的分段多项式生成 p2t 曲线，供外部脚本覆盖反应 dict 使用。
"""
import math
import numpy as np

# Hydrate_Equilibrium_Pressure 系数（T_Hydrate_Properties.f90 173~395 行）
_A = [-1.94138504464560e5, 3.31018213397926e3, -2.25540264493806e1,
      7.67559117787059e-2, -1.30465829788791e-4, 8.86065316687571e-8]
_B = [-4.38921173434628e1, 7.76302133739303e-1, -7.27291427030502e-3,
      3.85413985900724e-5, -1.03669656828834e-7, 1.09882180475307e-10]
_C = [9.652117566301735e-1, 5.563942679876470e-2, 2.934835672207024e-2,
      7.696735279663661e-3, -6.147609081030884e-3, -1.931115655395969e-3,
      6.350841470341581e-4, 1.682282887657391e-4]


def _poly(c, x):
    v = 0.0
    for a in reversed(c):
        v = v * x + a
    return v


def pe_th(t_k):
    """T+H 的平衡水合物压力 Pe(T) [Pa]，TemperatureShift=0，Moridis(2003) 方程。"""
    t = float(t_k)
    if t > 325.4:
        return 1.0e10
    if t > 275.0:
        return 1.0e6 * math.exp(_poly(_A, t))
    if t > 274.5:
        f1 = 1.0e6 * math.exp(_poly(_A, t))
        f2 = 1.0e6 * math.exp(_poly(_C, t - 273.15))
        return f1 + 2.0 * (275.0 - t) * (f2 - f1)
    if t > 272.0:
        return 1.0e6 * math.exp(_poly(_C, t - 273.15))
    if t > 271.5:
        f1 = 1.0e6 * math.exp(_poly(_B, t))
        f2 = 1.0e6 * math.exp(_poly(_C, t - 273.15))
        return f2 + 2.0 * (272.0 - t) * (f1 - f2)
    if t >= 148.8:
        return 1.0e6 * math.exp(_poly(_B, t))
    raise ValueError(f'T={t} K out of T+H Pe range')


def teq_th(p_pa):
    """T+H 平衡温度 Teq(P) [K]（对 pe_th 二分求逆，Pe 单调增）。"""
    p = float(p_pa)
    lo, hi = 250.0, 325.3
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if pe_th(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def heat_th(t_k):
    """T+H 的解离热 H_diss(T) [J/kg hydrate]：33.72995*(13521-4.02*T_K)。"""
    return 33.72995 * (13521.0 - 4.02 * float(t_k))


def p2t_curve(p_min=5.0e4, p_max=4.5e7, count=400):
    """生成 p2t 曲线 [p_list, t_list]，供 reaction dict 的 'p2t' 使用。"""
    ps = np.geomspace(p_min, p_max, count)
    ts = [teq_th(p) for p in ps]
    return ps.tolist(), ts


def patch_reaction(kwargs, t_ref=278.0):
    """把 hydrate.create_kwargs(...) 返回的 kwargs 中第一个反应改为 T+H 精确曲线。"""
    vp, vt = p2t_curve()
    r0 = kwargs['reactions'][0]
    r0['p2t'] = [vp, vt]
    r0['heat'] = -abs(heat_th(t_ref))
    return kwargs
