"""ToughReact 热力学数据加载.

一个**脚本**（没有定义公共函数）：以 Latin-1 编码读取工作目录下的
``thermo_data.tdat``，找到含 ``Ca++`` 且含 ``CO3--`` 或 ``HCO3-`` 的反应条目，
解析其 8 个温度节点的 log₁₀K，用 ``ln K`` ~ ``1/T`` 拟合 Van't Hoff 曲线
（温度 0~300 °C），最后打印 ``T(°C) / log10K / K / k_norm`` 四列表格。

入口是 :func:`main`，只有直接运行时才读取文件/打印；import 不会访问 cwd。真正运行脚本时
文件路径仍相对当前工作目录。

**实现说明**：本脚本**不产生任何反应数据**（只打印拟合表），也不调用
``zmlx.reactions.alg``，所以它不会进入内核；内核侧不认识 ``thermo_data.tdat``、
``log K`` 或 Van't Hoff 拟合。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补脚本说明（输入文件、编码、输出列与导入即执行）。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 纯数据脚本，不进内核。

Modified by DeepSeek, 2026-12-22: 把读文件及后续计算收进 main()，加 __main__ 守卫；
    import 不再因 cwd 无 thermo_data.tdat 而失败，直接运行行为不变。
"""
import codecs

import numpy as np


def main():
    """读取 cwd 下的 thermo_data.tdat，拟合目标反应并打印 Van't Hoff 表."""
    # 1. 读取 tdat 文件（Latin-1 编码）
    with codecs.open('thermo_data.tdat', 'r', 'latin-1') as f:
        lines = [line.rstrip('\n') for line in f]

    # 2. 找到包含给定反应物的反应条目
    reactants = ['Ca++', 'CO3--']
    target_block = None
    for i, line in enumerate(lines):
        if 'species in reaction' in line:
            # 解析化学计量行，提取正计量的物种名
            parts = line.split()
            try:
                n = int(parts[0])
            except Exception:
                continue
            # 回溯寻找反应名称行
            name_line = None
            k = i - 1
            while k >= 0:
                if lines[k].strip() == '' or lines[k].startswith('*') or lines[k].startswith(' '):
                    k -= 1
                else:
                    name_line = lines[k].strip()
                    break
            # 提取物种列表
            species_tokens = []
            m = i + 1
            while m < len(lines) and len(species_tokens) // 2 < n:
                tokens = lines[m].strip().split()
                species_tokens.extend(tokens)
                m += 1
            species = [species_tokens[j * 2 + 1] for j in range(n)]
            # 检查是否包含反应物列表（兼容 CO3-- 与 HCO3-）
            names = [s for s in species if float(species_tokens[2 * species.index(s)]) > 0]
            if 'Ca++' in names and any(sp in names for sp in ['CO3--', 'HCO3-']):
                target_block = (name_line, species_tokens, m)
                break

    # 3. 解析目标反应的 logK 数据
    if target_block:
        name_line, species_tokens, m = target_block
        # 从 m 行开始取出后续的 logK 数值
        log10K_values = []
        while len(log10K_values) < 8 and m < len(lines):
            nums = [float(x) for x in lines[m].split() if x.replace('.', '', 1).replace('-', '', 1).isdigit()]
            log10K_values.extend(nums)
            m += 1
        log10K = np.array(log10K_values[:8])
        T_C = np.array([0, 25, 60, 100, 150, 200, 250, 300])
        T_K = T_C + 273.15
        K_vals = 10 ** log10K

        # 4. 拟合 Van't Hoff 曲线
        invT = 1.0 / T_K
        lnK = np.log(K_vals)
        slope, intercept = np.polyfit(invT, lnK, 1)
        # 任意温度计算 K(T) 和归一化 k(T)
        T_query = np.linspace(273.15, 573.15, 101)  # 0°C 到 300°C
        lnK_query = intercept + slope * (1.0 / T_query)
        K_query = np.exp(lnK_query)
        k_norm = K_query / np.max(K_query)

        # 5. 输出结果（表格和图形）
        print("T(°C)\tlog10K\tK\tk_norm")
        for Tc, lnKv, Kv, kn in zip(T_query - 273.15, lnK_query / np.log(10), K_query, k_norm):
            print(f"{Tc:.0f}\t{(lnKv):.2f}\t{Kv:.2e}\t{kn:.3f}")


if __name__ == '__main__':
    main()
