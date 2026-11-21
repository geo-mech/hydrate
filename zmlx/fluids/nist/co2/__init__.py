"""CO₂ 的 NIST 物性表（数据文件版）。

``data.txt``：NIST Chemistry WebBook（<https://webbook.nist.gov/chemistry/fluid/>），
谢卓然 2024-01-24 导出。覆盖 **T 273~330 K、P 1~50 MPa**，共 3016 行，五列依次为
T[K]、P[Pa]、ρ[kg/m³]、μ[Pa·s]、相态标志（0/1/2）。相态标志不被读取（见
:mod:`zmlx.fluids.nist`）；其中 58 对 ``(T, P)`` 在同一坐标上同时有气相与液相两支
（跨 CO₂ 的饱和线，例如 274 K/3.56 MPa）。

:func:`create` 默认只取数据域**内侧**的一段（T 274~329 K、P 2~49 MPa），也就是把
文件边缘各让开 1 K / 1 MPa；采样域由 :func:`zmlx.fluids.alg.from_data` 按
**p 向 1 MPa、T 向 1 K** 重采样成 P×T 插值表，比热固定 2303.56 J/(kg·K)。域外查询
被夹到边界值，不报错、不外推。

⚠ 这份数据横跨 CO₂ 的液-气饱和线（临界点 304.13 K / 7.38 MPa 也在范围内），
而相态列被丢弃，所以近饱和区（尤其 274~304 K 的低压侧）的插值结果对“取到哪一支”
敏感；需要干净的 CO₂ 物性时请用 :mod:`zmlx.fluids.co2`（全相态稳定相表，
0.1~60 MPa、250~380 K，饱和线两侧按相态取值）。

**C++ 对应**：**内核无对应实现**（C++ 完全没有 CO₂ 的物性模型）。内核只通过
``FluDef``（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费本模块建出的表。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）—— 补数据来源、
覆盖范围、五列格式与相态列被忽略、重复 (T,P) 点、默认窗口的“内缩”取法、采样分辨率、
跨饱和线的风险，以及 C++ 无对应实现的说明。

Modified by Claude, 2026-11-20: 指向 :mod:`zmlx.fluids.co2` 的那句改为新的全相态表
（原文说它“只覆盖 250~300 K 的高压段、不跨饱和线”，与旧表实际是气相支不符）。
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
        数据跨 CO₂ 的饱和线，且建表时相态列被忽略：近饱和区同一 ``(T, P)`` 的
        气相/液相两支会作为重复点一起交给散点插值器，结果对“取哪一支”敏感。
        域外查询被夹到边界值。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/
        Returns（默认值“内缩”的来源、无断言、单位）、表分辨率与跨饱和线的说明。
    """
    return from_file(
        fname=data_file(),
        t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max,
        name=name, specific_heat=2303.56)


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
