"""ToughReact 多反应系统.

一个**脚本**：从 ``reaction data/aqueous.txt`` 解析出全部反应，挑出物种都在
``user_reactant_pool`` 里的所有反应（可以是多个），逐个把 8 个温度节点的
log₁₀K 拟合成 Arrhenius 形式并画图 + 打印表格。

与 ``Single_react.py``（只匹配第一个、要求物种完全相等）的区别：这里用
**子集**匹配（``species ⊆ pool``），因此一个反应物池可以命中多条反应。

脚本入口是 ``main()``（仅直接运行时执行）；import 本模块不会读文件。脚本真正运行时
仍需当前工作目录下的 ``reaction data/aqueous.txt``。

**实现说明**：只做解析/拟合/画图，**不调用 ``zmlx.reactions.alg``**，因此不进内核；
内核不认识 ToughReact 数据库与 Arrhenius 拟合，多个反应也只是 Python 侧的多条
``reaction_ty``。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补脚本说明（子集匹配、与 Single_react 的区别、
    导入即执行），并补齐 extract_reaction_blocks / match_all_reactions /
    arrhenius_fit / plot_results 的 Args、Returns 与单位。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 纯拟合脚本，不进内核。

Modified by DeepSeek, 2026-12-22: 顶层读文件/绘图代码收进 main() 并加 __main__ 守卫，
    修复 import 即因 cwd 无数据库而失败的问题；直接运行行为不变。
"""
import warnings
from typing import Dict, List

import matplotlib.pyplot as plt
import numpy as np

# 多种物质多个反应检索脚本

# ---------- 用户输入部分 ----------
user_reactant_pool = ["Ca++", "Mg++", "HCO3-", "H+", "OH-"]  # 多种反应物

# ---------- 温度定义 ----------
T_celsius = np.array([0, 25, 60, 100, 150, 200, 250, 300])
T_kelvin = T_celsius + 273.15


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
                    float(part)  # 检查是否为数字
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
                break  # 非数字行跳过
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
        list[dict]: 满足 ``species ⊆ pool`` 的反应块（保持原顺序）；可能为空列表。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与子集匹配规则（此前无 docstring）。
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
        tuple: ``(A, Ea, k)`` —— 指前因子、活化能（**J/mol**）、各节点的速率常数
            ``k``（单位同数据库，通常为 mol⁻¹·L·s⁻¹）。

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


def plot_results(T, k, A, Ea, title):
    """
    画图并打印表格（某条反应的正向速率常数随温度的变化）。

    Args:
        T (array-like): 温度节点，单位 **K**。
        k (array-like): 各节点的速率常数（通常为 mol⁻¹·L·s⁻¹）。
        A (float): 指前因子（画拟合曲线用）。
        Ea (float): 活化能，单位 **J/mol**（图上按 kJ/mol 显示）。
        title (str): 反应名，用作图标题与表头。

    Returns:
        None: 直接 ``plt.show()``，并把表格打印到标准输出。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与纵轴单位（此前无 docstring）。
    """
    T_fit = np.linspace(min(T), max(T), 300)
    k_fit = A * np.exp(-Ea / (8.314 * T_fit))

    plt.figure(figsize=(8, 5))
    plt.plot(T, k, 'o', label='Data')
    plt.plot(T_fit, k_fit, '-', label=f'Arrhenius Fit\nA={A:.2e}, Ea={Ea / 1000:.2f} kJ/mol')
    plt.xlabel('Temperature (K)')
    plt.ylabel('k (mol$^{-1}$·L·s$^{-1}$)')
    plt.yscale('log')
    plt.title(f'Reaction: {title}')
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()

    # 表格输出
    print(f"\n[ {title} ]")
    print("Temperature (K) | k (mol⁻¹·L·s⁻¹)")
    print("----------------|----------------------")
    for T_val, k_val in zip(T, k):
        print(f"{T_val:15.2f} | {k_val: .3e}")


# ---------- 主程序 ----------
def main():
    """直接运行脚本：读取 cwd 下的 ToughReact 数据库，匹配多条反应并绘图."""
    file_path = "reaction data/aqueous.txt"
    reactions = extract_reaction_blocks(file_path)
    matched_list = match_all_reactions(user_reactant_pool, reactions)

    if matched_list:
        for match in matched_list:
            A, Ea, k_vals = arrhenius_fit(T_kelvin, match['log10_k'])
            plot_results(T_kelvin, k_vals, A, Ea, match['title'])
    else:
        print("未找到与所提供反应物匹配的反应。请检查拼写和格式。")


if __name__ == '__main__':
    main()
