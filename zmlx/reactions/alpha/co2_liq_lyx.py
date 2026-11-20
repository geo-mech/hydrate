"""
定义二氧化碳气液转化临界曲线
参考文献：Span, R.; Wagner, W., A New Equation of State for Carbon Dioxide Covering the Fluid Region from the Triple-Point
Temperature to 1100 K at Pressures up to 800 MPa, J. Phys. Chem. Ref. Data, 1996, 25, 6, 1509-1596, https://doi.org/10.1063/1.555991

⚠️ 本模块**没有可导入的内容**：温度/压力表与 ``t2p`` / ``p2t`` 两个 ``Interp1``
对象都只在 ``if __name__ == '__main__'`` 分支里构造，直接
``python co2_liq_lyx.py`` 运行才存在；需要曲线时请在此文件里取值或自行用
``Interp1`` 重建。

**C++ 对应**：**C++ 里没有任何 CO₂ 气液/临界曲线实现**（内核只有通用的
``reaction_ty`` 曲线容器 + ``linterp1d`` 线性插值）。本模块目前也拿不出数据 ——
要把它用到反应上，需要自己重建 ``p2t``（压力 Pa → 温度 K）再交给
:func:`zmlx.reactions.alg.add_reaction`。

Modified by DeepSeek, 2026-11-20: 补「无可导入内容」的说明（数据只在 __main__ 分支构造）。

Modified by DeepSeek, 2026-11-20: 补「C++ 无 CO₂ 气液曲线实现」的说明。
"""

from zmlx.exts import Interp1

if __name__ == '__main__':
    vt = [250, 255, 260, 265, 270, 275, 280, 285, 290, 295, 300]

    vp = [1.7850e6, 2.0843e6, 2.4188e6, 2.7909e6, 3.2033e6, 3.6589e6, 4.1607e6,
          4.7123e6, 5.3177e6, 5.9822e6, 6.7131e6]

    t2p = Interp1(x=vt, y=vp).to_evenly_spaced(300)
    p2t = Interp1(x=vp, y=vt).to_evenly_spaced(300)
