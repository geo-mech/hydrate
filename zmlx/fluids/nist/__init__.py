"""NIST 流体属性接口（ch4/co2/h2o）.

三个子包（``ch4/``、``co2/``、``h2o/``）结构完全一样：一个 ``data.txt`` + 一个
``create(...)``，后者把数据交给 :func:`zmlx.fluids.alg.from_file` 建成 ``FluDef``
（``den`` / ``vis`` 是 P×T 插值表、``specific_heat`` 是常数）。

``data.txt`` 的列（三个文件统一，见各子包的 ``ReadMe.md``）::

    第 1 列  T [K]
    第 2 列  P [Pa]
    第 3 列  ρ [kg/m³]
    第 4 列  μ [Pa·s]
    第 5 列  相态标志（0 = vapor, 1 = liquid, 2 = supercritical）

数据来源：NIST Chemistry WebBook <https://webbook.nist.gov/chemistry/fluid/>，
由谢卓然于 2024-01 导出。⚠ **第 5 列不被读取**（``from_file`` 只取前四列），所以
近饱和线处同一 ``(T, P)`` 上的气相/液相两支会作为重复坐标一起送去建表（ch4 有 71
对、co2 有 58 对重复点，h2o 没有），最终取到哪一支由 scipy 散点插值器决定 ——
这是本子包的固有限制，不是参数问题。

**精度**：与 CoolProp（Helmholtz EOS）逐点对比，三张表在各自默认域内基本吻合到
3~4 位有效数字（实测 ch4 300 K/20 MPa、h2o 320 K/80 MPa 的密度比都是 1.000）；
``co2`` 在跨饱和线的窄带内偏差可达约 9%（两侧密度相差数倍，插值跨过了这个跳变）。

**C++ 对应**：**内核无对应实现**（内核不认识 NIST 数据，也没有 co2 的物性；
甲烷只有 ``zml/data/ch4.h`` 的 Sanchez 关联式）。内核只通过 ``FluDef``
（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费这里建出来的表。

Modified by DeepSeek, 2026-11-20: 补列格式、数据来源、第 5 列相态标志被忽略的
影响（重复坐标），以及 C++ 无对应实现的说明。

Modified by DeepSeek, 2026-11-20: 补与 CoolProp 的精度对比（基本吻合到 3~4 位
有效数字；co2 在饱和线窄带内偏差可达约 9%）。
"""
