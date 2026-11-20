"""ToughReact 0611 反应模块.

一个可运行的示例脚本：从 ``reaction data/aqueous.txt`` 取出 CaCO₃ 反应，
把 8 个温度点的 log₁₀K 拟合成 ``K(T)`` 与正/逆向速率常数，再组装成 zmlx 的
``components`` + ``t2q`` / ``t2qr``，用 ``alg.create_reaction`` 建反应并加进一个
新建的 ``Seepage`` 模型（:func:`build_reaction`）。

数据库路径都相对**当前工作目录**，只有 ``if __name__ == '__main__'`` 时才会执行。

**C++ 对应**：:func:`build_reaction` 最终产出的就是一条 ``reaction_ty``
（``zml/seepage/reaction.h``）：``components``（按"计量数 × 摩尔质量"归一的质量权重）、
``t2q`` / ``t2qr``（``k_f`` / ``k_r`` 曲线）、``dheat``、``p2t`` =
``([0, 100e6], [0, 0])``。这里 ``t2q`` 的 x 轴能直接用**绝对温度**，唯一原因是
``p2t`` 恒为 0 K（内核算的是 dT = T − p2t(p) = T）；若换成别的 ``p2t``，x 轴就必须
改成 ΔT。**ToughReact 的 log₁₀K 拟合与 Arrhenius 参数 C++ 里没有对应实现** ——
内核只线性插值这两条曲线（越界夹端点）。另外 ``alg.create_reaction`` 的 ``heat`` 是
**直接**写进 ``dheat``、不取负，所以这里的 ``heat=2.73e5`` 表示"放热"，只是示意值。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块说明（脚本性质、数据来源与调用链），并补齐
    extract_reaction / fit_kinetics / load_mol_weights / build_components /
    build_reaction 的 Args、Returns 与单位。

Modified by DeepSeek, 2026-11-20: 补「C++ 对应」—— 产出的 reaction_ty 字段、t2q 用绝对
    温度的前提（p2t 恒 0）、heat 不取负、拟合本身 C++ 无实现。
"""
from typing import List, Dict

import numpy as np

from zmlx.exts import Seepage
from zmlx.reactions import alg

# ---------- 全局常量 ----------
R = 8.314  # 气体常数 J/mol/K


# ---------- 提取反应条目 ----------
def extract_reaction(filepath: str, target_species: List[str]) -> Dict:
    """
    从 ``aqueous.txt`` 中取出物种集合与 ``target_species`` 完全相同的反应。

    Args:
        filepath (str): ToughReact 的 ``aqueous.txt`` 路径。
        target_species (list[str]): 目标反应的物种名（比较时去掉空格）。

    Returns:
        dict: ``{'title': 反应名, 'species': 物种名列表, 'stoichs': 化学计量数,
        'log10_k': 8 个温度点的 log₁₀K}``；找不到时返回 ``{}``。

    Notes:
        文件里每个反应块 = 标题行 + ``N species in reaction`` + N 行
        「计量数 物种名」+ 8 个 log₁₀K 值（温度 0/25/60/100/150/200/250/300 °C）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与文件格式说明（此前无 docstring）。
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        title = lines[i].strip()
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
        species_list = [species[j + 1] for j in range(0, len(species), 2)]
        stoichs = [float(species[j]) for j in range(0, len(species), 2)]

        # 获取 log10(k)
        logk = []
        count = 0
        while count < 8 and i < len(lines):
            try:
                values = [float(x) for x in lines[i].strip().split()]
                logk.extend(values)
                count += len(values)
            except ValueError:
                break
            i += 1

        match_set = set(s.replace(" ", "") for s in species_list)
        if match_set == set(s.replace(" ", "") for s in target_species):
            return {
                'title': title,
                'species': species_list,
                'stoichs': stoichs,
                'log10_k': logk
            }
    return {}


# ---------- 拟合 K(T) 与反应速率 ----------
def fit_kinetics(T_dense, log10_k):
    """
    由 8 个温度节点的 log₁₀K 拟合 ``K(T)``，并给出正向/逆向速率常数。

    ``ln K`` 对 ``1/T`` 线性拟合（节点 273.15~573.15 K），在 ``T_dense`` 上求值；
    正向速率常数用**示例** Arrhenius 参数（``A_f=1e6``、``Ea_f=5e4`` J/mol），
    逆向取 ``k_r = k_f / K``。

    Args:
        T_dense (array-like): 求值温度，单位 **K**。
        log10_k (list[float]): 8 个温度节点上的 log₁₀K。

    Returns:
        tuple: ``(K_dense, k_f, k_r, A_f, Ea_f)`` —— ``T_dense`` 上的平衡常数、
            正向速率常数、逆向速率常数，以及所用的指前因子和活化能（J/mol）。

    Notes:
        ``k_f`` 的绝对大小只是示意，不用于定量标定。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与「示例参数」的说明
        （此前无 docstring）。
    """
    # 原始 8 个温度节点
    T_raw = np.array([273.15, 298.15, 333.15, 373.15, 423.15, 473.15, 523.15, 573.15])
    log10_k = np.clip(np.array(log10_k), -100, 100)
    K_raw = np.power(10.0, log10_k)
    lnK = np.log(K_raw)
    coeff = np.polyfit(1 / T_raw, lnK, 1)
    a, b = coeff
    K_dense = np.exp(a * (1 / T_dense) + b)

    # 任意示例 Arrhenius 参数拟合
    A_f = 1e6
    Ea_f = 5e4
    k_f = A_f * np.exp(-Ea_f / (R * T_dense))
    k_r = k_f / K_dense
    return K_dense, k_f, k_r, A_f, Ea_f


# ---------- 从数据库获取摩尔质量 ----------
def load_mol_weights(filepath="reaction data/thermo_data.tdat") -> Dict[str, float]:
    """
    从 ``thermo_data.tdat`` 读取各物种的摩尔质量。

    Args:
        filepath (str, optional): tdat 文件路径，默认
            ``"reaction data/thermo_data.tdat"``（相对当前工作目录）。

    Returns:
        dict[str, float]: 物种名 → 摩尔质量（单位由文件给出，通常 g/mol）；
            解析失败的行会被跳过。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与相对路径说明（此前无 docstring）。
    """
    weights = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line == '':
            i += 1
            continue
        name = line.split()[0]
        while i < len(lines) and 'mole wt.=' not in lines[i]:
            i += 1
        if i < len(lines):
            try:
                parts = lines[i].split("mole wt.=")[-1].split()
                weight = float(parts[0])
                weights[name] = weight
            except Exception:
                pass
        i += 1
    return weights


# ---------- 构建组件 ----------
def build_components(species: List[str], stoichs: List[float]) -> List[Dict]:
    """
    按化学计量数和摩尔质量把反应组装成 ``alg`` 需要的 ``components``。

    权重按**质量**计：每项 ``|计量数| * 摩尔质量``，再分别用左侧总和、右侧总和
    归一化（左侧之和 -1、右侧之和 +1）。摩尔质量从
    ``"reaction data/thermo_data.tdat"`` 读，查不到时按水的 18.0 处理。

    Args:
        species (list[str]): 物种名。
        stoichs (list[float]): 化学计量数（反应物为负、产物为正）。

    Returns:
        list[dict]: 每项为 ``{'kind': 物种名, 'weight': 质量权重, 'fa_t': 0,
        'fa_c': 0}``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 与权重归一化说明
        （此前无 docstring）。
    """
    mol_weights = load_mol_weights("reaction data/thermo_data.tdat")
    weights = [abs(n) * mol_weights.get(sp, 18.0) for sp, n in zip(species, stoichs)]
    total_react = sum(w for w, n in zip(weights, stoichs) if n < 0)
    total_prod = sum(w for w, n in zip(weights, stoichs) if n > 0)
    components = []
    for sp, n, w in zip(species, stoichs, weights):
        entry = {
            'kind': sp,
            'weight': -w / total_react if n < 0 else w / total_prod,
            'fa_t': 0,
            'fa_c': 0
        }
        components.append(entry)
    return components


# ---------- 构建反应 ----------
def build_reaction():
    """
    读取数据库、构建 CaCO₃ 溶解反应并加入一个**新建的空模型**。

    流程：:func:`extract_reaction` 取反应 → :func:`fit_kinetics` 得 ``k_f``/``k_r``
    → :func:`build_components` 得组分 → 调用已弃用的 ``alg.create_reaction`` 组装
    → ``model.add_reaction`` → 打印反应名。

    Returns:
        None: 内部创建的 ``Seepage`` 与反应不返回（示例脚本）。

    Raises:
        ValueError: 数据库里找不到目标反应时抛出。

    Notes:
        需要当前工作目录下有 ``reaction data/aqueous.txt`` 与
        ``reaction data/thermo_data.tdat``；``heat=2.73e5`` 与
        ``p2t=([0, 100e6], [0, 0])`` 都是示意值。
        ``create_reaction`` 的 ``heat`` **直接**写进 C++ ``dheat``（不取负），
        所以 ``+2.73e5`` 表示放热；``t2q`` / ``t2qr`` 的 x 轴用绝对温度，前提是
        ``p2t`` 恒为 0 K。

    Modified by DeepSeek, 2026-11-20: 补流程说明、Raises 与示意参数（此前无 docstring）。

    Modified by DeepSeek, 2026-11-20: 补 ``heat`` 不取负与 t2q 用绝对温度的前提。
    """
    T_dense = np.linspace(273.15, 523.15, 100)
    rxn = extract_reaction("reaction data/aqueous.txt", ["Ca++", "HCO3-", "H+"])
    if not rxn:
        raise ValueError("未找到指定反应")

    K, kf, kr, A, Ea = fit_kinetics(T_dense, rxn['log10_k'])
    components = build_components(rxn['species'], rxn['stoichs'])

    model = Seepage()
    reaction = alg.create_reaction(
        model,
        name="CaCO3_dissolution",
        temp=298.15,
        heat=2.73e5,
        p2t=([0, 100e6], [0, 0]),
        t2q=(T_dense.tolist(), kf.tolist()),
        t2qr=(T_dense.tolist(), kr.tolist()),
        components=components
    )
    model.add_reaction(reaction)
    print(f"反应 {reaction.name} 已加入模型")


# ---------- 执行 ----------
if __name__ == '__main__':
    build_reaction()
