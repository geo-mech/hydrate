"""两相三组分封闭柱的独立隐式离散参考。

只依据题设几何、物性、初始状态和步长重建两格压差与组分输运，不调用被测
求解器，不读取模型状态、面通量或结果文件。与求解器共用线性孔隙、幂律相渗
和面流度离散约定，只核对离散递推，不验证连续解。

Created by DeepSeek, 2026-12-22
Modified by DeepSeek, 2026-12-22: 利用题设单向流和上游油相配比不变条件，改为压差递推与上游体积守恒的直接累计。
"""

import numpy as np


def received_masses(*, steps, dt_s, sw, pressure_Pa, volume_m3, oil_a_fraction,
                    cond_m3, density_kg_m3, viscosity_Pa_s, beta_per_Pa,
                    reference_Pa, kr_power=2):
    """计算下游单元各步收到的水、油 A、油 B 累计质量。

    两格均为等温、两相不可压、线性孔隙压缩的封闭控制体。题设
    V_i(p) = V_ref,i [1 + beta (p - P_ref)]，故体积对压力的导数为
    C_i = dV_i/dp = beta V_ref,i。取面流度
    G = cond_m3 [kr_w(s_w^face)/mu_w + kr_o(s_o^face)/mu_o]，
    压力隐式离散给出压差递推和单步流出体积

    dp^+ = dp / [1 + dt G (1/C_0 + 1/C_1)]
    dV = dt G dp / [1 + dt G (1/C_0 + 1/C_1)]

    初始 dp > 0 时递推分母恒为正，dp 恒正且 dV >= 0，流动始终由格 0
    流向格 1。格 0 只流出不流入，油相 A、B 按上游初始质量分数 a0 同比例
    减少，因此上游 A 质量分数保持 a0。首步总流度取两格初始饱和度的算术
    平均，相分流始终取上游格 0 的步初饱和度，后续各步总流度也取上游格 0
    的步初饱和度。递推直接更新上游水、油体积和累计流出体积，再按密度与
    a0 换算三种组分的累计质量增量。

    适用条件为初始上游压力高于下游、两格初始水饱和度在 0 到 1 之间、
    上游油相 A 初始质量分数在 0 到 1 之间，且两种油组分密度和黏度相同。

    Args:
        steps: 时间步数。
        dt_s: 固定步长，s。
        sw: 两个单元的初始水饱和度。
        pressure_Pa: 两个单元的初始压力，Pa。
        volume_m3: 两个单元的参考孔隙体积，m³。
        oil_a_fraction: 上游油相中 A 的初始质量分数。
        cond_m3: 面传导系数 kA/Δz，m³。
        density_kg_m3: 水、油相密度，kg/m³，两种油组分取相同油相密度。
        viscosity_Pa_s: 水、油相黏度，Pa·s。
        beta_per_Pa: 孔隙压缩系数，Pa⁻¹。
        reference_Pa: 参考压力，Pa。
        kr_power: 相对渗透率幂指数。

    Returns:
        形状为 (steps, 3) 的数组，按列依次为水、油 A、油 B 在下游单元的
        累计质量增量，kg。

    Created by DeepSeek, 2026-12-22
    Modified by DeepSeek, 2026-12-22: 改为单向流压差递推和上游体积直接累计，不读取下游库存差，也不模拟双向分支。
    """
    if steps <= 0 or dt_s <= 0:
        raise ValueError("步数和步长必须为正")
    if len(sw) != 2 or len(pressure_Pa) != 2 or len(volume_m3) != 2:
        raise ValueError("两格初始状态和参考体积必须各有两个值")
    if len(density_kg_m3) != 2 or len(viscosity_Pa_s) != 2:
        raise ValueError("两相密度和黏度必须各有两个值")
    if kr_power <= 0 or beta_per_Pa <= 0 or cond_m3 <= 0:
        raise ValueError("幂指数、压缩系数和面传导系数必须为正")
    rho_w, rho_o = map(float, density_kg_m3)
    mu_w, mu_o = map(float, viscosity_Pa_s)
    if min(rho_w, rho_o, mu_w, mu_o) <= 0:
        raise ValueError("密度和黏度必须为正")
    sw = np.asarray(sw, dtype=float)
    pressure = np.asarray(pressure_Pa, dtype=float)
    v_ref = np.asarray(volume_m3, dtype=float)
    if not np.all((sw >= 0.0) & (sw <= 1.0)):
        raise ValueError("水饱和度必须在 0 到 1 之间")
    if not 0.0 <= oil_a_fraction <= 1.0:
        raise ValueError("上游油相 A 质量分数必须在 0 到 1 之间")
    if pressure[0] <= pressure[1]:
        raise ValueError("题设单向流要求上游压力高于下游")
    if np.any(v_ref <= 0.0):
        raise ValueError("参考孔隙体积必须为正")
    capacity = beta_per_Pa * v_ref
    volume = v_ref[0] * (1.0 + beta_per_Pa * (pressure[0] - reference_Pa))
    if volume <= 0.0:
        raise ValueError("初始孔隙体积必须为正")
    water = volume * sw[0]
    oil = volume * (1.0 - sw[0])
    a0 = float(oil_a_fraction)
    dp = float(pressure[0] - pressure[1])
    inv_capacity = 1.0 / capacity[0] + 1.0 / capacity[1]
    face_sw = 0.5 * (sw[0] + sw[1])
    face_so = 1.0 - face_sw
    water_out = oil_out = 0.0
    result = np.empty((steps, 3), dtype=float)
    for step in range(steps):
        mobility = cond_m3 * (face_sw ** kr_power / mu_w + face_so ** kr_power / mu_o)
        decay = 1.0 / (1.0 + dt_s * mobility * inv_capacity)
        transported = dt_s * mobility * dp * decay
        dp *= decay
        sw_up = water / (water + oil)
        so_up = 1.0 - sw_up
        gw = sw_up ** kr_power / mu_w
        go = so_up ** kr_power / mu_o
        water_flux = transported * gw / (gw + go)
        oil_flux = transported - water_flux
        water -= water_flux
        oil -= oil_flux
        water_out += water_flux
        oil_out += oil_flux
        result[step] = (rho_w * water_out, rho_o * a0 * oil_out,
                        rho_o * (1.0 - a0) * oil_out)
        face_sw = water / (water + oil)
        face_so = 1.0 - face_sw
    return result
