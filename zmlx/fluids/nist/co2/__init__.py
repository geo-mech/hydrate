"""CO₂ 的 NIST 物性表（数据文件版）。

``data.txt``：NIST Chemistry WebBook（<https://webbook.nist.gov/chemistry/fluid/>），
谢卓然 2024-01-24 导出。覆盖 **T 273~330 K、P 1~50 MPa**，共 3016 行，五列依次为
T[K]、P[Pa]、ρ[kg/m³]、μ[Pa·s]、相态标志（0/1/2）。相态标志不被读取（见
:mod:`zmlx.fluids.nist`）。32 个坐标同时有气相与液相两支（例如 274 K/3.56 MPa），
另有 26 个坐标（8 MPa、305~330 K）各有三条物性相同的记录，建表时各保留一条。

:func:`create` 默认只取数据域**内侧**的一段（T 274~329 K、P 2~49 MPa），也就是把
文件边缘各让开 1 K / 1 MPa；采样域由 :func:`zmlx.fluids.alg.from_data` 按
**p 向 1 MPa、T 向 1 K** 重采样成 P×T 插值表，比热固定 2303.56 J/(kg·K)。域外查询
被夹到边界值，不报错、不外推。

⚠ 这份数据横跨 CO₂ 的液-气饱和线（临界点 304.13 K / 7.38 MPa 也在范围内），
而相态列不被读取。同一 ``(T, P)`` 上同时有气相与液相两支的重复数据行会在建表时
**整行删除**，并改用线性散点插值（不使用 CloughTocher 光滑插值）—— 否则光滑插值
在饱和线间断附近过冲，实测会出现负密度和负黏度（如 295 K、5.92 MPa 处
−436.8 kg/m³、−3.5×10⁻⁵ Pa·s，参考值约 202 kg/m³）。即便如此，受原始数据间距
（约 1 MPa）限制，近饱和区（274~304 K）的结果是气液两相的线性过渡、不对应单一
真实相态；需要更准确的液相/密相 CO₂ 时请用 :mod:`zmlx.fluids.co2_lyx`
（全相态、0.1 MPa 网格；:mod:`zmlx.fluids.co2` 只有气相支，密相区偏低，也不适合）。

**实现说明**：**内核无对应实现**（内核完全没有 CO₂ 的物性模型）。内核只通过
``FluDef``的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费本模块建出的表。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）—— 补数据来源、
覆盖范围、五列格式与相态列被忽略、重复 (T,P) 点、默认窗口的“内缩”取法、采样分辨率、
跨饱和线的风险，以及内核无对应实现的说明。

Modified by WorkBuddy, 2026-12-21: 修正饱和线间断引发的负密度/负黏度 —— 建表时删除
重复 (T,P) 数据行并改用线性散点插值；订正密相 CO₂ 的推荐模块为 co2_lyx。
Modified by Codex, 2026-12-21: 区分两类重复记录，对齐原表的温压网格。
"""

import os

from zmlx.algs.fsys import join_paths
from zmlx.fluids.alg import from_file


def data_file():
    """返回本子包 ``data.txt`` 的绝对路径。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有）。
    """
    return join_paths(os.path.dirname(__file__), 'data.txt')


def create(t_min=274, t_max=329, p_min=2.0e6, p_max=49.0e6, name=None):
    """创建液态 CO₂ 的定义（读本子包的 ``data.txt``）。

    Args:
        t_min / t_max: 温度采样范围 [K]，默认 274 / 329（数据文件是 273~330 K，
            默认值往里各让 1 K）。实现里**没有断言**。
        p_min / p_max: 压力采样范围 [Pa]，默认 2.0e6 / 49.0e6（数据文件是
            1~50 MPa）。同样没有断言。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: CO₂ 定义 —— ``den`` / ``vis`` 是 P×T 插值表（p 向 1 MPa、
        T 向 1 K，见 :func:`zmlx.fluids.alg.from_data`），``specific_heat`` 为
        常数 2303.56 J/(kg·K)。可直接用于 ``tfc.create(fludefs=[...])``。

    Notes:
        数据跨 CO₂ 的饱和线，且建表时相态列不被读取：同一 ``(T, P)`` 上同时有
        气相与液相两支的重复行会被删除，并用 ``smooth=False`` 的线性散点插值
        建表，避免光滑插值在间断附近过冲（测得的负密度/负黏度已修正）。
        由于原始数据压力间隔约 1 MPa，近饱和区的结果仍是两相的线性过渡而非
        单一真实相态；需要准确的密相 CO₂ 时请用 :mod:`zmlx.fluids.co2_lyx`。
        域外查询被夹到边界值。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/
        Returns（默认值“内缩”的来源、无断言、单位）、表分辨率与跨饱和线的说明。
    Modified by WorkBuddy, 2026-12-21: 删除重复 (T,P) 行并改用线性插值，消除
        饱和线附近的负密度/负黏度。
    Modified by Codex, 2026-12-21: 保留物性唯一的重复点，按 1 MPa、1 K 对齐默认网格。
    """
    return from_file(
        fname=data_file(),
        t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max,
        name=name, specific_heat=2303.56,
        smooth=False, dedupe=True, align_grid=True)


def test():
    t_min = 274
    t_max = 329
    p_min = 1.0e6
    p_max = 49.0e6
    flu = create(t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max)
    print(flu)
    try:
        from zmlx.plt import show_flu_def
        show_flu_def(flu, [p_min, p_max], [t_min, t_max])
    except Exception:
        pass


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(test, close_after_done=False)
