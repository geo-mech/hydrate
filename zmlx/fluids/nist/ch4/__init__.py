"""甲烷的 NIST 物性表（数据文件版）。

``data.txt``：NIST Chemistry WebBook（<https://webbook.nist.gov/chemistry/fluid/>），
谢卓然 2024-01-25 导出。覆盖 **T 260~330 K、P 1~100 MPa**，共 7242 行，五列依次为
T[K]、P[Pa]、ρ[kg/m³]、μ[Pa·s]、相态标志（0/1/2）。相态标志不被读取（见
:mod:`zmlx.fluids.nist`）；其中 71 个 ``(T, P)`` 坐标各出现三次，密度、黏度完全相同，
合并重复坐标后共有 7100 个物性点。

:func:`create` 默认只取数据域**内侧**的一段（T 261~329 K、P 2~99 MPa），也就是把
文件边缘各让开 1 K / 1 MPa；采样域由 :func:`zmlx.fluids.alg.from_data` 按
**p 向 1 MPa、T 向 1 K** 重采样成 P×T 插值表（与数据文件的原始分辨率无关），
比热固定 2225.062 J/(kg·K)。域外查询被夹到边界值，不报错、不外推。

**实现说明**：**内核无对应实现**（这张 NIST 表在内核里没有）。内核里甲烷的物性
只有 ``get_ch4_density`` / ``get_ch4_viscosity``
（Sanchez et al. 2018 Eq. 2/18，T 夹 270~290 K、P 夹 0.1~40 MPa），与这里的数据
不是同一套；内核只通过 ``FluDef``的
``den`` / ``vis`` 插值表消费本模块建出的表。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）—— 补数据来源、
覆盖范围、五列格式与相态列被忽略、重复 (T,P) 点、默认窗口的“内缩”取法、采样分辨率，
以及内核无对应实现的说明。
Modified by Codex, 2026-12-21: 核实原始表重复行的数量和物性一致性。
"""

import os

from zmlx.algs.fsys import join_paths
from zmlx.fluids.alg import from_file


def data_file():
    """返回本子包 ``data.txt`` 的绝对路径。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有）。
    """
    return join_paths(os.path.dirname(__file__), 'data.txt')


def create(t_min=261, t_max=329, p_min=2.0e6, p_max=99.0e6, name=None):
    """创建甲烷的定义（读本子包的 ``data.txt``）。

    Args:
        t_min / t_max: 温度采样范围 [K]，默认 261 / 329（数据文件是 260~330 K，
            默认值往里各让 1 K）。实现里**没有断言**，给反了会导致密度/粘度表
            建不出来（之后查表报错）。
        p_min / p_max: 压力采样范围 [Pa]，默认 2.0e6 / 99.0e6（数据文件是
            1~100 MPa）。同样没有断言。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 甲烷定义 —— ``den`` / ``vis`` 是 P×T 插值表（p 向 1 MPa、
        T 向 1 K，见 :func:`zmlx.fluids.alg.from_data`），``specific_heat`` 为
        常数 2225.062 J/(kg·K)。可直接用于 ``tfc.create(fludefs=[...])``。

    Notes:
        建表走 :func:`zmlx.fluids.alg.from_file`：只读前四列（相态列忽略），
        同一坐标的重复行具有相同物性。域外查询被夹到边界值。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/
        Returns（默认值“内缩”的来源、无断言、单位）、表分辨率与域外行为。
    Modified by Codex, 2026-12-21: 根据原始表纠正重复行说明，建表逻辑不变。
    """
    return from_file(
        fname=join_paths(os.path.dirname(__file__), 'data.txt'),
        t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max,
        name=name, specific_heat=2225.062)


def test():
    t_min = 261
    t_max = 329
    p_min = 2.0e6
    p_max = 99.0e6
    flu = create(t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max)
    print(flu)
    try:
        from zmlx.plt import show_field2
        show_field2(flu.den, [p_min, p_max], [t_min, t_max], caption='density')
        show_field2(flu.vis, [p_min, p_max], [t_min, t_max],
                    caption='viscosity')
    except Exception:
        pass


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(test, close_after_done=False)
