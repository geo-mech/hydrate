"""
定义甲烷水合物的基本参数

甲烷水合物（固相，Tough+Hydrate 公式版）：密度按 Tough+Hydrate 1.5 手册第 27 页
式 (2.30) 计算，并在 ``create`` 的采样域上生成 P×T 插值表；粘度固定 1e30 Pa·s
（不可流动）、比热 2100 J/(kg·K)。默认采样域 270~290 K、1~40 MPa。

公式（实现里的全部常数）::

    ρ(P, T) = 1 / (v0 * exp(a1*dT + a2*dT^2 + a3*dT^3 + a4*dP))
    dT = T - 298.15 K,  dP = P - 1.0e5 Pa
    v0 = 1000 * MH / (22.712 * NH)        # 摩尔体积参数，MH/NH 由调用方给
    a1 = 3.38496e-4, a2 = 5.40099e-7, a3 = -4.76946e-11, a4 = 1.0e-10

⚠ 代码自己认为这条密度公式的结果可疑（函数里每次都 ``warn`` 提示「密度的数值
看上去还不对」），不要用于正式计算 —— 常规用途请用 :mod:`zmlx.fluids.ch4_hydrate`。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有水与甲烷的关联式
（``h2o.h`` / ``ch4.h``），没有 Tough+Hydrate 的任何公式；内核只消费本模块生成的
``den`` 插值表（``zml/fluid.h`` 的 ``fludef_ty``，``linterp2d``）。注意
``v0`` 里的 ``MH`` 是**按调用方约定**的量（示例传 100），并非从分子量算出，
所以本公式的密度量纲完全取决于 ``MH`` 的单位 —— 这也是它“看上去还不对”的
可能原因之一。

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补相态/公式来源/「勿用」提示/默认采样范围。

Modified by DeepSeek, 2026-11-20: 补完整公式与常数、C++ 无对应实现的说明，以及
``MH`` 单位依赖这个可疑点（不臆断具体错在哪）。
"""

from zmlx.system import warn
import math


from zmlx.exts import FluDef, Interp2


def create(MH, NH=6, t_min=270, t_max=290, p_min=1e6, p_max=40e6, name=None):
    """
    根据Tough+Hydrate 1.5手册的27页公式2.30来计算密度。

    看上去还不对，勿用!!

    甲烷水合物的比热随着温度和压力略有变化，但是变化的幅度很小，所以可以视为常数:
    参考：
    https://pubs.usgs.gov/fs/2007/3041/pdf/FS-2007-3041.pdf

    大约2100左右

    Args:
        MH: 水合物摩尔质量参数，**必给**（无默认值）；只参与摩尔体积
            ``v0 = 1000*MH/(22.712*NH)`` 的计算（示例代码里传的是 100）。
            单位随该公式的定义，需自行确认。
        NH: 水合物中的水分子数，默认 6。
        t_min / t_max: 温度采样范围 [K]，默认 270 / 290。实现里**没有断言**，
            调用方需保证 ``t_min < t_max``。
        p_min / p_max: 压力采样范围 [Pa]，默认 1e6 / 40e6（同样没有断言）。
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 甲烷水合物定义 —— ``den`` 是 P×T 插值表（p 步长 0.1 MPa、
        T 步长 1 K，⚠ 数值可疑），``vis=1.0e30`` Pa·s，``specific_heat=2100``
        J/(kg·K)。

    Warns:
        RuntimeWarning: **每次调用**都发一次，提示密度数值看上去不对。

    Notes:
        密度表是“两层夹取”：① 建表时 ``get_density`` 先把 P、T 夹进
        ``[p_min, p_max]`` / ``[t_min, t_max]``；② 查询时 ``Interp2.get`` 默认
        ``no_external=True``，表域外再夹到边界值。所以任何 P、T 都能算出一个数，
        不报错、不外推 —— 但域外的值只是边界值。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Warns —— MH 必给、范围无断言、
    每次调用发警告，并再次标出密度不可用。

    Modified by DeepSeek, 2026-11-20: 补密度表的“两层夹取”与域外行为。
    """
    warn('密度的数值看上去还不对', RuntimeWarning)
    a1 = 3.38496e-4
    a2 = 5.40099e-7
    a3 = -4.76946e-11
    a4 = 1.0e-10
    T0 = 298.15
    P0 = 1.0e5
    v0 = 1000.0 * MH / (22.712 * NH)

    def get_density(P, T):
        dP = max(p_min, min(p_max, P)) - P0
        dT = max(t_min, min(t_max, T)) - T0
        return 1.0 / (v0 * math.exp(
            a1 * dT + a2 * dT ** 2 + a3 * dT ** 3 + a4 * dP))

    def create_density():
        den = Interp2()
        den.create(p_min, 0.1e6, p_max, t_min, 1, t_max, get_density)
        return den

    return FluDef(
        den=create_density(),
        vis=1.0e30,
        specific_heat=2100.0, name=name)


if __name__ == '__main__':
    flu = create(100, name='ch4_hydrate')
    print(flu)
    try:
        from zmlx.plt import show_flu_def

        show_flu_def(flu, [1e6, 20e6], [270, 290])
    except Exception:
        pass
