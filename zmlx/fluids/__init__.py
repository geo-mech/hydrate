"""流体属性定义（水、甲烷、CO2、水合物等）。

提供各种流体的 FluDef 创建函数，支持 cp/（CoolProp）和 rkt/（Reaktoro）两种计算引擎。

Modified by Claude, 2026-08-12

⚠️ **本目录 2026-10-16 由 ``zmlx.fluid`` 改名为 ``zmlx.fluids``**
（与 ``algs`` / ``utils`` / ``reactions`` / ``geometries`` / ``demos`` / ``meshes`` / ``seepage_meshes`` / ``scripts`` / ``krs`` 等一批包统一用**复数**目录名 ——
``各种流体（水、甲烷、CO2、水合物……）``，复数才是它实际的形态）。

⚠️ **旧名 ``zmlx.fluid`` 保留为兼容垫片**（导入即发 :class:`DeprecationWarning`，
**2027-10-16 删除**）—— 那只是过渡，**将来一定会删**，所以来历记在这里（新家）。

Modified by DeepSeek, 2026-10-16: 包名由 ``zmlx.fluid`` 改为 ``zmlx.fluids``.

本包含哪些流体（每个 ``<模块>.create(...)`` 都返回一个 :class:`zmlx.exts.FluDef`，
可直接放进 ``tfc.create(fludefs=[...])``。统一单位：温度 K、压力 Pa、密度 kg/m³、
粘度 Pa·s、比热 J/(kg·K)；``create`` 的 ``t_min/t_max/p_min/p_max`` 是**插值表的
采样域**，域外查询会被夹到**最近的边界值**（不外推、不报错 —— Python 侧
``Interp2.get`` 默认 ``no_external=True``，内核 ``set_fluid_property`` 也走
``get_no_external``））：

- ``h2o.create``：液态水，密度/粘度为 P×T 插值表；默认 272~300 K、1~40 MPa。
- ``h2o_ice.create``：冰（固相），常数密度 917 kg/m³、粘度 1e30（不可流动）。
- ``ch4.create``：甲烷气体，P×T 插值表；默认 270~290 K、1~40 MPa。
- ``ch4_hydrate.create``：甲烷水合物（固相），常数密度 919.7 kg/m³。
- ``ch4_hydrate_th.create``：按 Tough+Hydrate 公式算密度的甲烷水合物
  （⚠ 代码自己 ``warn`` 说密度数值可疑，不要用于正式计算）。
- ``co2_hydrate.create``：CO₂ 水合物（固相），默认密度 1112 kg/m³。
- ``co2.create``（子包 ``co2/``）：CO₂ 的**全相态**数据表（气相、液相、超临界的
  稳定相，NIST / Span-Wagner），读取同目录 ``den.txt``/``vis.txt``
  （0.1~60 MPa、250~380 K；生成脚本 ``co2/create_data.py``）。
- ``c11h24.create``（子包 ``c11h24/``）：十一烷（液态），读取同目录数据表。
- ``ch4_lyx.create``（子包 ``ch4_lyx/``）：甲烷（LYX 数据表，250~600 K）。
- ``oil.create``：重油，粘度随温度急剧下降（低温时几乎不流动）。
- ``kerogen.create``：干酪根（固相），常数密度 2590 kg/m³。
- ``CaO.create`` / ``CaOH.create``：氧化钙 / 氢氧化钙（固相）。
- ``char.create``：焦炭（固相）。
- ``h2o_gas``（子包，本包导出为 ``create_h2o_gas``）：气相水，NIST 数据表。

组合与工具（不是新物种，只是拼装/读取已有的 ``FluDef``）：

- ``solution.create_solute``：由“溶剂”派生的单个“溶质”（按倍数缩放密度/粘度）。
- ``_aqueous.create_aqueous``：水溶液 = 水 + 若干溶质（导出为 ``create_aqueous``）。
- ``_mixture.create_mixture``：多组分混合物（导出为 ``create_mixture``）。
- ``alg.from_data`` / ``alg.from_file``：用 p-T-ρ-μ 数据/文本建 ``FluDef``。
- ``alg.load_fludefs``：按 JSON 描述从文件批量载入 ``FluDef``。

顶层 ``zmlx`` 直接导出了 ``create_h2o`` / ``create_h2o_gas`` / ``create_h2o_ice`` /
``create_ch4`` / ``create_ch4_hydrate`` / ``create_co2`` / ``create_co2_hydrate``；
其余（``oil`` / ``kerogen`` / ``CaO`` / ``CaOH`` / ``char`` / ``c11h24`` /
``ch4_lyx`` / ``co2_liq`` / ``ch4_hydrate_th``）需从各自的子模块导入。

⚠ 查物性时**别把 ``create()`` 写成一行**：``flu.den`` / ``flu.vis`` 返回的是
``FluDef`` 内部插值表的**非拥有视图**（:class:`zmlx.exts.Interp2`，只是一个句柄），
``FluDef`` 一被回收句柄就悬空。所以 ``create_h2o().den(1e6, 300)`` 是错的（会撞内核
断言 ``RuntimeError``，也可能静默读到垃圾值），要先留一个引用::

    flu = create_h2o()
    rho = flu.den(1e6, 300)      # ✅ flu 还活着

**C++ 对应**（发布包不含 C++，这里写明哪些流体是内核里也有的）：内核只有水和甲烷
有硬编码关联式 —— ``zml/data/h2o.h``（``get_h2o_density`` / ``get_h2o_viscosity``，
Sanchez et al. 2018 Eq. 1/17）与 ``zml/data/ch4.h``（Eq. 2/18）；本包的
``h2o.create`` / ``ch4.create`` 与它们逐式一致（见各模块文档）。其余流体（冰、
水合物、油、CO2、干酪根、CaO/CaOH/char、水溶液……）**C++ 里没有对应实现**：
它们只是 Python 侧生成的 p-T 表或常数，内核只通过 ``FluDef`` 的 ``den`` / ``vis``
插值表消费。因此这些模块的数值来源、适用范围与参考只能写在本包里。

Modified by DeepSeek, 2026-11-20: 补「有哪些流体 / 各 create 的默认范围 / 顶层导出清单」，
原有改名说明保留。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应 —— 仅 h2o/ch4 有内核关联式
（``zml/data/*.h``），其余流体是纯 Python 数据表。

Modified by DeepSeek, 2026-11-20: **修正错误** —— 原文写“域外查询会被插值器外推”，
实际 ``Interp2.get`` 默认 ``no_external=True``、内核 ``set_fluid_property`` 用
``get_no_external``，两边都是**夹到最近的边界值**、不进行外推。

Modified by DeepSeek, 2026-11-20: 补一条使用陷阱 —— ``flu.den`` / ``flu.vis`` 是
``FluDef`` 内部插值表的非拥有视图，``create().den(...)`` 这种一行写法会因 ``FluDef``
被回收而悬空（实测抛 ``RuntimeError``）。

Modified by DeepSeek, 2026-11-20: **修正错误** —— ``co2.create`` 原写成通用 CO₂，
实测是**气相侧**表（密相区比参考 EOS 低 0.2~0.7 倍），补上语气与替代模块。

Modified by Claude, 2026-11-20: ``co2.create`` 的数据表已换成全相态 NIST 数据
（0.1~60 MPa、250~380 K），相应改写该条说明。
"""

from zmlx.exts import SelfPath
from zmlx.fluids._aqueous import create_aqueous
from zmlx.fluids._mixture import create_mixture
from zmlx.fluids.alg import from_data, from_file
from zmlx.fluids.alg import load_fludefs
from zmlx.fluids.ch4 import create as create_ch4
from zmlx.fluids.ch4_hydrate import create as create_ch4_hydrate
from zmlx.fluids.co2 import create as create_co2
from zmlx.fluids.co2_hydrate import create as create_co2_hydrate
from zmlx.fluids.h2o import create as create_h2o
from zmlx.fluids.h2o_gas import create as create_h2o_gas
from zmlx.fluids.h2o_ice import create as create_h2o_ice
from zmlx.fluids.solution import create_solute

get_path = SelfPath(__file__)

if __name__ == "__main__":
    print(get_path())
