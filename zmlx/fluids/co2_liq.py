"""CO2 液体属性测试脚本。

本模块**不定义** ``create``（只有演示函数 :func:`test1`）：``create`` 是从
:mod:`zmlx.fluids.nist.co2` 导入的，返回液态 CO₂ 的 FluDef：

- 签名：``create(t_min=274, t_max=329, p_min=2.0e6, p_max=49.0e6, name=None)``
- 温度 274~329 K、压力 2~49 MPa（``from_file`` 的采样域；**域外查询被夹到最近的
  边界值**，不外推、不报错）
- 比热固定 2303.56 J/(kg·K)；密度/粘度取自 ``nist/co2/data.txt`` 的四列数据
  （T[K], P[Pa], ρ[kg/m³], μ[Pa·s]）
- ``name=None`` → 空串 ``''``
- 返回 ``FluDef``，可直接用于 ``tfc.create(fludefs=[...])``

数据出处与表结构见 :mod:`zmlx.fluids.nist.co2`（NIST Chemistry WebBook，2024 年
1 月由谢卓然导出，P 1~50 MPa、T 273~330 K）。

:func:`test1` 用 274~329 K、1~49 MPa 画密度/粘度云图，只是演示（它的
``p_min`` 与 ``create`` 的默认值不同）。

**实现说明**：**内核无对应实现**。内核只有水与甲烷的关联式
（内核），没有 CO₂ 的物性；内核只通过 ``FluDef``
的 ``den`` / ``vis`` 插值表消费这份数据。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补真正 ``create`` 的签名/采样范围/单位，并说明
本模块只是 demo。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询由插值器外推”，
实际 ``Interp2.get`` 默认 ``no_external=True``、内核 ``set_fluid_property`` 用
``get_no_external``，两边都是**夹到边界值**、不进行外推；同时补数据出处与
内核无对应实现的说明。

Modified by WorkBuddy, 2026-12-21: 注明本模块只是 ``nist.co2.create`` 的转发（含
两相线性过渡区）；需要全相态、近饱和更准确的 CO₂ 物性请用 :mod:`zmlx.fluids.co2_lyx`。
"""
from zmlx.fluids.nist.co2 import create


def test1():
    """液态 CO₂ 的演示：建 FluDef 并在 274~329 K、1~49 MPa 上画密度/粘度云图。

    只是给人看的 demo（``python -m zmlx.fluids.co2_liq``），不参与任何计算；
    它用的 ``p_min=1e6`` 与 ``nist.co2.create`` 的默认 ``p_min=2e6`` 不同。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有）。
    """
    from zmlx.plt import show_flu_def
    t_min = 274
    t_max = 329
    p_min = 1.0e6
    p_max = 49.0e6
    flu = create(t_min=t_min, t_max=t_max, p_min=p_min, p_max=p_max, name='co2_liq')
    print(flu)
    show_flu_def(flu, [p_min, p_max], [t_min, t_max], caption='Fluid Definition')


if __name__ == '__main__':
    from zmlx.ui import gui

    gui.execute(test1, close_after_done=False)