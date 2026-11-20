"""Kr 基础模块（Corey/Stone 模型、插值表创建）。

本模块的函数**只生产数据**（`(x, y)` 数组或 `Interp1`），不写进任何模型。
把它们真正装进 `Seepage` 并让 Face 用上，是另一套接口：

- `Seepage.set_kr(index=, saturation=, kr=)` —— 存到指定编号（`index=None` 则写默认曲线）；
- `Seepage.add_kr(...)` —— 追加到末尾，返回编号；
- `Seepage.set_default_kr(...)` —— 写兜底曲线；
- `Face.set_ikr(流体序号, 曲线编号)` —— 让某条 Face 的某种流体用哪条；
- `tfc.create(kr=[(编号, x, y), ...], default_kr=...)` —— 一站式传入。

⚠️ 注意 `kr`（相对渗透率，按**饱和度**取值、每种流体一份）与 `gr`
（导流折减，按**流体体积/初始体积**折减整条 Face 的 `cond`）是两回事：
本模块的 `create_krf` 常被用作 `gr`，但它的自变量语义是"体积分数"，不是饱和度。

**C++ 对应**：内核侧的相渗/导流曲线在 ``zml/data/relative_permeability.h``
（``data::get_kr``：把自变量夹到 [0, 1] 后查表）与 ``zml/data/create_kr.h``
（内置曲线生成）。本模块只生产 ``(x, y)`` 数据，不直接写模型；装进模型的接口见上。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补 C++ 对应（``zml/data/relative_permeability.h``
的 ``get_kr`` 夹取语义、``create_kr.h``）。
"""
from zmlx.algs.base import linspace
from zmlx.exts import Interp1


def create_fracture_kr():
    """
    立方定律：导流的能力和裂缝开度的 3 次方成正比。

    ⚠️ 这里的 x 是**开度**（量纲为长度，范围 0..10），**不是饱和度**。
    这带来两个后果，取决于把它当什么用：

    - **当 `kr` 用**（`set_kr` / `set_ikr`）：C++ 求解时会先把 s 夹到 [0,1]
      （`data::get_kr`），所以有效部分只有 x∈[0,1] 那一段，即 `kr = s³` ——
      恰好就是"把开度归一化到 1"的立方定律，可以正常使用；x>1 的部分用不到。
    - **当 `gr` 用**（`add_gr` / `update_cond`）：gr 的自变量是"流体体积/初始体积"，
      **不会**被夹到 1，所以整条 0..10 都有意义（体积膨胀到 10 倍才封顶）。

    Returns:
        (vs, kr): 开度数组（0..10）与对应的导流倍数（`s**3`）。
    """
    vs = linspace(0.0, 10.0, 1000)
    kr = [s ** 3 for s in vs]
    return vs, kr


def create_kr(srg=0.02, srw=0.2, ag=3.5, aw=4.5, count=100):
    """
    利用Stone模型创建气水两相的相对渗透率；

    公式（`s` 为**气相**体积饱和度，两相共用同一条 x 轴）：
        s > srg: kg = clamp(((s − srg)/(1 − srw))^ag, 0, 1)，否则 0
        s > srw: kw = clamp(((s − srw)/(1 − srw))^aw, 0, 1)，否则 0

    ⚠️ 两个细节容易踩：
        1. 气相分母用的是 `1 − srw`（不是 `1 − srg`），符合 Corey 的常规写法；
        2. 返回的是**三条独立数据**（同一条 `vs` + 两条曲线），要分别用
           `set_kr(index=0, ...)` / `set_kr(index=1, ...)` 存成两条曲线，
           或者用 `tfc.create(kr=[(0, vs, kg), (1, vs, kw)])` 一次传入。
       C++ 里另有一个 `data::create_kr(kr, a, sr)`（单曲线
       `(s^a − sr^a)/(1 − sr^a)`），与这里**不是**同一个函数、也**没有**导出到 Python。

    Args:
        srg: 残余气相饱和度，默认 0.02。
        srw: 残余水相饱和度，默认 0.2。
        ag: 气相 Corey 指数，要求 1..6，默认 3.5。
        aw: 水相 Corey 指数，要求 1..6，默认 4.5。
        count: x 轴采样点数，默认 100。

    Returns:
        (vs, kg, kw): 饱和度数组、气相相对渗透率、水相相对渗透率。
    """
    assert 1.0 <= ag <= 6.0
    assert 1.0 <= aw <= 6.0
    vs = linspace(0.0, 1.0, count)
    kg = []
    kw = []
    for s in vs:
        if s > srg:
            k = ((s - srg) / (1 - srw)) ** ag
            kg.append(max(min(k, 1), 0))
        else:
            kg.append(0)
        if s > srw:
            k = ((s - srw) / (1 - srw)) ** aw
            kw.append(max(min(k, 1), 0))
        else:
            kw.append(0)
    return vs, kg, kw


def create_krf(faic=0.2, n=2.0, as_interp=False, k_max=1.0, s_max=1.0,
               count=100):
    """
    当部分孔隙空间被水合物占据的时候，计算流体渗透率的折减. 其中faic为临界孔隙度和原始孔隙度的比值;
    返回：
        x: 流体的体积占据孔隙空间的比例
        y: 流体渗透率与原始渗透率的比值
    参考文献：
    The Mechanism of Methane Gas Migration Through the Gas Hydrate Stability Zone:
    Insights From Numerical Simulations. Eq 7

    ⚠️ **它的 x 是"体积分数"，不是饱和度** —— 这正是 `gr` 的自变量
    （`cond = g0 * gr(流体体积/初始体积)`），所以 `tfc.create(gr=create_krf(as_interp=True))`
    是它最典型的用法。若把它当 `kr` 用（`set_kr`），C++ 会先把 x 夹到 [0,1]，
    在 `s_max > 1` 时曲线尾部会被截掉。

    Args:
        faic: 临界孔隙度比，取值 [0, 0.98)，默认 0.2。低于它时折减为 0。
        n: 折减指数，取值 1..10，默认 2.0。
        as_interp: True 时返回 `Interp1`（可直接喂给 `tfc.create(gr=...)`），
            否则返回 `(x, y)` 两个数组。默认 False。
        k_max: 折减系数的上限，默认 1.0。
        s_max: x 的上限，默认 1.0（体积比通常不超过 1）。
        count: 采样点数，默认 100。

    Returns:
        (x, y) 或 Interp1: 视 `as_interp` 而定。
    """
    assert 0 <= faic < 0.98
    assert 1.0 <= n <= 10
    vs = linspace(0.0, s_max, count)
    kr = []
    for s in vs:
        if s <= faic:
            kr.append(0)
        else:
            k = ((s - faic) / (1 - faic)) ** n
            kr.append(max(0.0, min(k_max, k)))
    if as_interp:
        return Interp1(x=vs, y=kr)
    else:
        return vs, kr
