"""水合物封闭单元平衡态的独立参考解。

Created by DeepSeek, 2026-12-22
"""

import numpy as np
from scipy.optimize import brentq

from zmlx.verifications.hydrate._cell import CP, MODULUS, P0, PV, RHO, T_REF, TEQ, constants

P1, T1 = 6112320., 281.494


def _equilibrium(initial, temp):
    """独立联立孔隙弹性、显热与分解热收支及局部线性相平衡曲线。

    Args:
        initial: 三相（甲烷、水、水合物）的质量向量，单位 kg。
        temp: 无外部供热时的初始温度，单位 K。

    Returns:
        tuple: 分解量 (kg)、平衡压力 (Pa) 和平衡温度 (K)。

    Created by Codex, 2026-12-21
    Modified by DeepSeek, 2026-12-22: 原样移至共享模块，供绝热与循环算例共用；方程和求根区间不变。
    """
    gas, latent = constants()
    change = np.array([gas, 1 - gas, -1.])
    dp = MODULUS / PV * np.sum(change / RHO)
    slope = (T1 - TEQ) / (P1 - P0)

    def residual(dm):
        """给定分解量，计算平衡态所需的净外部供热。

        Created by Codex, 2026-12-21
        """
        capacity = (initial + change * dm) @ CP
        return capacity * (TEQ + slope * dp * dm - T_REF) - (initial @ CP) * (temp - T_REF) + dm * latent

    extent = brentq(residual, 0., min(initial[2], (P1 - P0) / dp))
    return extent, P0 + dp * extent, TEQ + slope * dp * extent
