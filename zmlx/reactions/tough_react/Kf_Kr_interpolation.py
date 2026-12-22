"""ToughReact Kf/Kr 插值.

与 ``Kf_Kr.py`` 用同一份数据（``reaction data/aqueous.txt`` 的 8 个温度节点
log₁₀K），但把温度**加密**到 100 个点（273.15~573.15 K）：先用
:func:`arrhenius_fit` 得到 ``A`` / ``Ea``，再在密集温度上算 ``k_f``，并用平均
``K_eq`` 近似 ``k_r``，最后画「密集插值」曲线并打印表格。

脚本入口是 ``main()``（仅直接运行时执行）；import 本模块不会读文件。脚本真正运行时
仍需当前工作目录下的 ``reaction data/aqueous.txt``。

**实现说明**：与 :mod:`zmlx.reactions.tough_react.Kf_Kr` 一样，本脚本只做拟合与绘图，
**不建反应**，所以不进内核；温度加密到 100 点只是画图/查表用，内核侧只对 Python 最后
写进 ``reaction_ty.t2q`` / ``t2qr`` 的曲线做线性插值（越界夹端点）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补脚本说明（与 Kf_Kr.py 的差别、加密温度、导入即执行），
    并补齐 extract_reaction_blocks / match_all_reactions / arrhenius_fit /
    compute_reverse_k / plot_dense_results 的 Args、Returns 与单位。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 纯拟合脚本，加密温度不进内核。

Modified by DeepSeek, 2026-12-22: 顶层读文件/绘图代码收进 main() 并加 __main__ 守卫，
    修复 import 即因 cwd 无数据库而失败的问题；直接运行行为不变。
"""
import warnings
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np

# ---------- 用户输入部分 ----------
user_reactant_pool = ["Ca++", "Mg++", "HCO3-", "H+", "OH-"]  # 多种反应物

# ---------- 原始与加密温度定义 ----------
T_celsius_raw = np.array([0, 25, 60, 100, 150, 200, 250, 300])
T_kelvin_raw = T_celsius_raw + 273.15
T_kelvin_dense = np.linspace(T_kelvin_raw.min(), T_kelvin_raw.max(), 100)


# ---------- 辅助函数 ----------
def extract_reaction_blocks(filepath: str):
    """
    解析 ``aqueous.txt``，返回其中所有带完整 8 个 log₁₀K 值的反应块。

    Args:
        filepath (str): ``aqueous.txt`` 路径。

    Returns:
        list[dict]: 每项为 ``{'title': 反应名, 'species': 物种名列表,
        'log10_k': 8 个温度点的 log₁₀K}``；log₁₀K 数量不为 8 的块会被丢弃。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与文件格式（此前无 docstring）。
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    reactions = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line == '':
            i += 1
            continue
        title = line
        i += 1
        while i < len(lines) and not lines[i].strip().endswith("species in reaction"):
            i += 1
        if i >= len(lines):
            break
        num_species = int(lines[i].split()[0])
        i += 1
        species = []
        while len(species) < num_species * 2 and i < len(lines):
            parts = lines[i].strip().split()
            for part in parts:
                try:
                    float(part)
                    species.append(part)
                except ValueError:
                    species.append(part)
            i += 1
        species_list = [species[i + 1] for i in range(0, len(species), 2)]

        # Get log10(k)
        logk = []
        count = 0
        while count < 8 and i < len(lines):
            parts = lines[i].strip().split()
            try:
                values = [float(x) for x in parts]
                logk.extend(values)
                count += len(values)
            except ValueError:
                break
            i += 1

        if len(logk) == 8:
            reactions.append({
                'title': title,
                'species': species_list,
                'log10_k': logk
            })
    return reactions


def match_all_reactions(pool: List[str], reactions: List[Dict]) -> List[Dict]:
    """
    从已解析的反应里挑出「物种全部落在 ``pool`` 内」的那些。

    Args:
        pool (list[str]): 允许出现的物种名集合（比较时去掉空格）。
        reactions (list[dict]): :func:`extract_reaction_blocks` 的结果。

    Returns:
        list[dict]: 满足 ``species ⊆ pool`` 的反应块（保持原顺序）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与匹配规则（此前无 docstring）。
    """
    pool_set = set([s.replace(" ", "") for s in pool])
    matched = []
    for r in reactions:
        reaction_set = set([s.replace(" ", "") for s in r['species']])
        if reaction_set.issubset(pool_set):
            matched.append(r)
    return matched


def arrhenius_fit(T, log10_k):
    """
    用 8 个温度点的 log₁₀K 做 Arrhenius 线性拟合。

    ``k = 10**log₁₀K``（先截断到 ``[-100, 100]`` 防溢出），再对 ``ln k`` ~ ``1/T``
    做最小二乘，得 ``A = exp(截距)``、``Ea = -斜率 * R``（R = 8.314 J/(mol·K)）。

    Args:
        T (array-like): 温度节点，单位 **K**，长度与 ``log10_k`` 一致。
        log10_k (list[float]): 对应的 log₁₀K。

    Returns:
        tuple: ``(A, Ea, k)`` —— 指前因子、活化能（**J/mol**）、以及各节点的
            速率常数 ``k``（单位同数据库，通常为 mol⁻¹·L·s⁻¹）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、单位与截断处理（此前无 docstring）。
    """
    log10_k_arr = np.array(log10_k)
    log10_k_arr = np.clip(log10_k_arr, -100, 100)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        k = np.power(10.0, log10_k_arr)
    ln_k = np.log(k)
    inv_T = 1 / T
    slope, intercept = np.polyfit(inv_T, ln_k, 1)
    R = 8.314
    Ea = -slope * R
    A = np.exp(intercept)
    return A, Ea, k


def compute_reverse_k(k_forward, delta_logK):
    """
    由正向速率常数和 log₁₀K 计算逆向速率常数 ``k_r = k_f / 10**log₁₀K``。

    Args:
        k_forward (array-like): 正向速率常数 ``k_f``。
        delta_logK (list[float]): log₁₀K（先截断到 ``[-100, 100]`` 防溢出）。

    Returns:
        array-like: 逆向速率常数 ``k_r``，单位同 ``k_f``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与截断处理（此前无 docstring）。
    """
    logK = np.clip(np.array(delta_logK), -100, 100)  # 限制防止 overflow
    K_eq = np.power(10.0, logK)
    return k_forward / K_eq


def plot_dense_results(T_dense, kf_dense, kr_dense, A, Ea, title):
    """
    画密集温度点上的正向/逆向速率常数曲线，并打印表格。

    Args:
        T_dense (array-like): 加密后的温度节点，单位 **K**。
        kf_dense (array-like): 对应的正向速率常数。
        kr_dense (array-like): 对应的逆向速率常数。
        A (float): 指前因子；本函数**不使用**，仅为与其他绘图函数保持签名一致。
        Ea (float): 活化能（J/mol）；本函数**不使用**，仅为保持签名一致。
        title (str): 反应名，用作图标题与表头。

    Returns:
        None: 直接 ``plt.show()``，并把表格打印到标准输出。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与「A/Ea 未使用」的事实
        （此前无 docstring）。
    """
    plt.figure(figsize=(9, 6))
    plt.plot(T_dense, kf_dense, '-', label='Forward k(T)')
    plt.plot(T_dense, kr_dense, '--', label='Reverse k_r(T)')
    plt.xlabel('Temperature (K)')
    plt.ylabel('Rate Constant k (mol$^{-1}$·L·s$^{-1}$)')
    plt.yscale('log')
    plt.title(f'Densely Interpolated Reaction: {title}')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()

    print(f"\n[ {title} - Dense Output ]")
    print("Temperature (K) | k(T) Forward | k_r(T) Reverse")
    print("----------------|----------------|----------------")
    for T_val, k1, k2 in zip(T_dense, kf_dense, kr_dense):
        print(f"{T_val:15.2f} | {k1: .3e}   | {k2: .3e}")


# ---------- 主程序 ----------
def main():
    """直接运行脚本：读取 cwd 下的 ToughReact 数据库，拟合密集曲线并绘图."""
    file_path = "reaction data/aqueous.txt"
    reactions = extract_reaction_blocks(file_path)
    matched_list = match_all_reactions(user_reactant_pool, reactions)

    if matched_list:
        for match in matched_list:
            A, Ea, k_vals_raw = arrhenius_fit(T_kelvin_raw, match['log10_k'])
            k_rev_raw = compute_reverse_k(k_vals_raw, match['log10_k'])

            # 使用拟合的 A 与 Ea 计算密集温度点上的 kf 和 kr
            kf_dense = A * np.exp(-Ea / (8.314 * T_kelvin_dense))
            logK_clip = np.clip(np.array(match['log10_k']), -100, 100)
            Keq_dense = np.mean(np.power(10.0, logK_clip))
            kr_dense = kf_dense / Keq_dense

            plot_dense_results(T_kelvin_dense, kf_dense, kr_dense, A, Ea, match['title'])
    else:
        print("未找到与所提供反应物匹配的反应。请检查拼写和格式。")


if __name__ == '__main__':
    main()
