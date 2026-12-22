"""CO₂ 的流体定义（LYX 数据表版，**全相态**）。

相态：每个 (P, T) 节点取 NIST 给出的**稳定相**（气相、液相或超临界），所以在 CO₂
实际为液态/密相的地方给出的是液相的密度和粘度。这是与 :mod:`zmlx.fluids.co2` 的主要
区别：那张表整张都是气相支，液态/密相区的密度只有真实值的 0.2~0.7 倍（见其模块
docstring），范围也只有 1~30 MPa、250~301 K。两者的 ``create(name=None)`` 签名与
比热都相同，可以直接互换，例如::

    from zmlx.fluids import co2_lyx
    model = hydrate.create(..., co2_def=co2_lyx.create(name='co2'))

读取本目录下的 ``den.txt`` / ``vis.txt``（:class:`Interp2` 序列化文件）：压力
0.1~60 MPa（步长 0.1 MPa，600 个节点）× 温度 250~380 K（步长 1 K，131 个节点）。
节点正好落在 NIST 的取值点上，节点值就是 NIST 原值，节点之间线性插值。比热固定
2844.8 J/(kg·K)（与 :mod:`zmlx.fluids.co2` 相同）。

数值来源：NIST Chemistry WebBook（<https://webbook.nist.gov/chemistry/fluid/>，
2026-11-20 按等温线下载，6 位有效数字）；状态方程 Span & Wagner (1996),
*A New Equation of State for Carbon Dioxide Covering the Fluid Region ...*,
J. Phys. Chem. Ref. Data 25(6) 1509-1596；粘度 Laesecke & Muzny (2017),
*Reference Correlation for the Viscosity of Carbon Dioxide*, J. Phys. Chem.
Ref. Data 46(1) 013107。建表脚本 ``create_data.py``（下载 131 条等温线、只取网格
节点上的行、跳过饱和行，并按内核 ``Interp2.create`` 的分段规则换算步长，使采样点
落在节点上）按仓库 ``.gitignore`` 的约定不随包发布。

**饱和线**：温度低于临界温度（304.13 K）时，饱和压力两侧的密度相差数倍（如 280 K
的饱和压力 4.161 MPa 处，气相 121.7 kg/m³、液相 883.6 kg/m³）。饱和线落在相邻两个
压力节点之间，两个节点各取自己一侧的稳定相（280 K：4.1 MPa 为 118.4、4.2 MPa 为
884.1），所以这个跳变在 0.1 MPa（沿温度方向为 1 K）以内线性过渡；这一窄带里的值
是两相的插值（如 4.15 MPa 给出 501.2），不对应真实状态。

**有效范围**：``den.xrange()`` / ``yrange()`` = (1.0e5, 6.0e7) Pa × (250, 380) K。
域外查询被夹到最近的边界值，不报错、不外推。

**校核**：

- 节点值与下载的 NIST 等温线逐点一致；每条等温线上密度随压力单调增加；
- 与 :mod:`zmlx.fluids.nist.co2` 的 ``data.txt``（2024 年独立导出）在 2954 个共同
  节点上比较：密度中位差 0.0004%，粘度中位差 0.09%；差别超过 1% 的只有 1 个节点，
  位于 ``data.txt`` 在饱和线处同一 (T, P) 给出两支的重复点上；
- 与 CoolProp（:func:`zmlx.fluids.cp.co2_density` / ``co2_viscosity``，同为
  Span-Wagner 与 Laesecke-Muzny）逐点对比，密度在 4~5 位有效数字上一致、粘度差别
  不超过 0.1%，例如
  250 K/5 MPa 1058.9、270 K/10 MPa 989.5、281.5 K/18.5 MPa 980.0、
  300 K/30 MPa 959.7、350 K/50 MPa 884.8、283 K/60 MPa 1098.8 kg/m³。

**C++ 对应**：内核无对应实现。内核只通过 ``FluDef``（``zml/fluid.h`` 的
``fludef_ty``）的 ``den`` / ``vis`` 插值表和 ``specific_heat`` 常数消费这张表。

Created by Claude, 2026-11-27（数据表于 2026-11-20 生成）

Modified by DeepSeek, 2026-12-15: ``den.txt`` / ``vis.txt`` 的 Boost 归档版本头
由 20 改为 19 —— 当前内核（v1.9.77 起的构建）只接受版本 19，否则
``Interp2(path=...)`` 抛 ``unsupported version``；数据内容与数值不变
（已核对 docstring 列出的 NIST 节点值）。
"""

import os

from zmlx.exts import FluDef, Interp2


def create(name=None):
    """创建 CO₂ 的定义（全相态；读取本目录的 ``den.txt`` / ``vis.txt``）。

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: CO₂ 定义 —— ``den`` / ``vis`` 是读入的 P×T 插值表（0.1~60 MPa ×
        250~380 K，域外查询被夹到边界值，不报错），``specific_heat=2844.8``
        J/(kg·K) 为常数。可直接用于 ``tfc.create(fludefs=[...])``，或作为
        ``hydrate.create(co2_def=...)`` 的 CO₂ 定义。

    Notes:
        签名与比热都和 :func:`zmlx.fluids.co2.create` 相同，区别只在 ``den`` /
        ``vis`` 表：本表在液态/密相区给出液相值。比热是常数，不随 P、T 变化 ——
        需要真实 cp(P,T) 时请用 :func:`zmlx.fluids.cp.co2_specific_heat`。

    Created by Claude, 2026-11-27
    """
    folder = os.path.dirname(__file__)
    return FluDef(den=Interp2(path=os.path.join(folder, 'den.txt')),
                  vis=Interp2(path=os.path.join(folder, 'vis.txt')),
                  specific_heat=2844.8, name=name)


def show_all():
    """画出密度与粘度的 P×T 分布（直接运行本文件时调用）。

    Created by Claude, 2026-11-27
    """
    from zmlx.plt import show_field2
    flu = create()
    show_field2(flu.den, [0.1e6, 60e6], [250, 380], caption='den')
    show_field2(flu.vis, [0.1e6, 60e6], [250, 380], caption='vis')


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(show_all, close_after_done=False)
