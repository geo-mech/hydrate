"""基于 CoolProp 自动创建 FluDef 插值表.

把 CoolProp 的连续物性 ``PropsSI`` 采样成内核能吃的 ``FluDef``：``den`` / ``vis``
是 P×T 二维插值表，``specific_heat`` 是范围内若干采样点的**平均值**（常数）。
适用于“想要 CoolProp 的精度、但模型要跑 ``tfc``”的场合。

**C++ 对应**：CoolProp 侧**内核无对应实现**；本模块的输出就是 C++ 的
``zml/fluid.h`` 里的 ``fludef_ty`` —— 内核只消费它的 ``den`` / ``vis``
（``linterp2d``，用 ``get_no_external`` 取值，域外夹到边界）与常数
``specific_heat``。注意采样域外 CoolProp 的精度优势不再存在：插值表在域外只会
给出边界值。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有），补“采样成
FluDef”的定位与 C++ 对应，以及域外只剩边界值这个后果。
"""

import numpy as np

# 流体名 → CoolProp 名称
_FLUIDS = {
    'h2o': 'Water',
    'water': 'Water',
    'h2': 'Hydrogen',
    'hydrogen': 'Hydrogen',
    'he': 'Helium',
    'helium': 'Helium',
    'ch4': 'Methane',
    'methane': 'Methane',
    'c2h6': 'Ethane',
    'ethane': 'Ethane',
    'n2': 'Nitrogen',
    'nitrogen': 'Nitrogen',
    'o2': 'Oxygen',
    'oxygen': 'Oxygen',
    'co2': 'CO2',
}


def create_fludef(fluid, t_min=280.0, t_max=500.0, p_min=1e5, p_max=30e6,
                  name=None):
    """基于 CoolProp 创建 FluDef.

    在压力/温度范围内采样密度和粘度，生成 Interp2 插值表。
    比热取范围内若干采样点的平均值。

    Args:
        fluid: 流体名称，如 'h2o' / 'water', 'ch4' / 'methane'；大小写不敏感
            （内部先 ``lower()``）。可用名见 ``_FLUIDS``：``h2o``/``water``、
            ``h2``/``hydrogen``、``he``/``helium``、``ch4``/``methane``、
            ``c2h6``/``ethane``、``n2``/``nitrogen``、``o2``/``oxygen``、``co2``。
        t_min: 最低温度 (K)，默认 280。
        t_max: 最高温度 (K)，默认 500。
        p_min: 最低压力 (Pa)，默认 1e5（0.1 MPa）。
        p_max: 最高压力 (Pa)，默认 30e6（30 MPa）。
        name: FluDef 名称（默认使用 ``fluid.lower()``，不是 None → 名称为空串）。

    Returns:
        FluDef: ``den`` / ``vis`` 是 P×T 插值表（p 向 0.1 MPa、T 向 1 K 的期望
        步长），``specific_heat`` 是 7×7 个采样点 cp 的算术平均（常数）。可直接
        用于 ``tfc.create(fludefs=[...])``。

    Raises:
        ValueError: ``fluid`` 不在 ``_FLUIDS`` 里。
        ModuleNotFoundError: 未安装 CoolProp（``from CoolProp.CoolProp import
            PropsSI`` 失败）。

    Notes:
        - 采样域是 ``[p_min, p_max] × [t_min, t_max]``，域外查表只会得到边界值；
        - ``specific_heat`` 的均值里，**取不到的点被静默跳过**（``except: pass``），
          全部失败时才退回 4200.0 —— 所以 cp 的具体含义是“能算出来的那些点的均值”，
          不保证覆盖整个域；
        - 每次调用都会新建两张表，没有缓存；批量建多个流体时注意耗时。

    Modified by DeepSeek, 2026-11-20: 补 Returns/Raises/Notes 与可用的流体名清单，
        并说明 name 默认值、cp 均值的取法（含静默跳过）与域外行为。
    """
    from CoolProp.CoolProp import PropsSI
    from zmlx.exts import FluDef, Interp2

    fluid = fluid.lower()
    if fluid not in _FLUIDS:
        raise ValueError(f"Unknown fluid '{fluid}'. Valid: {list(_FLUIDS.keys())}")
    cp_name = _FLUIDS[fluid]

    if name is None:
        name = fluid

    # 采样密度/粘度到 Interp2（步长与 ch4.py 一致）
    def _make_interp(fn):
        interp = Interp2()
        interp.create(p_min, 0.1e6, p_max, t_min, 1.0, t_max, fn)
        return interp

    def _get_density(P, T):
        return PropsSI("D", "T", T, "P", P, cp_name)

    def _get_viscosity(P, T):
        return PropsSI("V", "T", T, "P", P, cp_name)

    # 比热均值
    Ts = np.linspace(t_min, t_max, 7)
    Ps = np.linspace(p_min, p_max, 7)
    cp_vals = []
    for T in Ts:
        for P in Ps:
            try:
                cp_vals.append(PropsSI("C", "T", T, "P", P, cp_name))
            except Exception:
                pass
    specific_heat = float(np.mean(cp_vals)) if cp_vals else 4200.0

    return FluDef(
        den=_make_interp(_get_density),
        vis=_make_interp(_get_viscosity),
        specific_heat=specific_heat,
        name=name,
    )


if __name__ == '__main__':
    from zmlx.ui import gui
    from zmlx.plt import show_flu_def

    def show():
        flu = create_fludef('ch4', name='ch4_cp')
        show_flu_def(flu, [4e6, 15e6], [274, 290])

    gui.execute(show, close_after_done=False)
