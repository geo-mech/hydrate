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
由谢卓然于 2024-01 导出。**第 5 列不被读取**（``from_file`` 只取前四列）。
甲烷表中 71 个坐标各出现三次，重复行的密度和黏度相同。水表没有重复坐标。
CO₂ 表中 32 个气液两支共存的坐标不参与建表，另有 26 个物性相同的重复坐标各保留一条记录。

**精度**：与 CoolProp 对照需分别检查物性和温压区间。甲烷表的黏度仅保留约三位有效数字，
在 274~290 K、1~40 MPa 整点与 CoolProp 8.0.0 HEOS 比较时最大相对差约 1.69%。
密度在部分点吻合到 3~4 位有效数字（实测 ch4 300 K/20 MPa、h2o 320 K/80 MPa 的密度比都是 1.000）；
``co2`` 在跨饱和线的网格内给出气液两支之间的线性过渡，不能据此确定单相物性。

**实现说明**：**内核无对应实现**（内核不认识 NIST 数据，也没有 co2 的物性；
甲烷只有 Sanchez 关联式）。内核只通过 ``FluDef``
的 ``den`` / ``vis`` 插值表和
``specific_heat`` 常数消费这里建出来的表。

Modified by DeepSeek, 2026-11-20: 补列格式、数据来源、第 5 列相态标志被忽略的
影响（重复坐标），以及内核无对应实现的说明。

Modified by DeepSeek, 2026-11-20: 补与 CoolProp 的精度对比（基本吻合到 3~4 位
有效数字；co2 在饱和线窄带内偏差可达约 9%）。
Modified by Codex, 2026-12-21: 区分甲烷和二氧化碳重复点，补充甲烷黏度对照范围。
Modified by Codex, 2026-12-21: 更新 CO₂ 重复点处理说明，移除旧网格的精度估计。
"""
