"""ToughReact 反应脚本集合（不是一套 API）.

这些脚本共同做一件事：从 ToughReact 的数据库（``aqueous.txt`` /
``thermo_data.tdat``）里取出某个反应的 ``log10K(T)``，拟合成 ``K(T)`` / Arrhenius
形式，再组装成 zmlx 的反应定义（``alg.create_reaction`` / ``alg.add_reaction``）：

* ``co2_react.py`` / ``react0611.py`` —— 建「CO₂ 注入 + CaCO₃ 溶解/沉淀」的完整模型；
* ``Single_react.py`` / ``Multiple_react.py`` / ``Kf_Kr.py`` /
  ``Kf_Kr_interpolation.py`` —— 检索反应、拟合速率常数并绘图；
* ``thermo_loader.py`` —— 读取 ``thermo_data.tdat`` 里的热力学数据。

各模块把实际操作收在 ``main()`` 中（只有直接运行才读当前工作目录下的
``reaction data/``），可安全 import；真正执行仍需要外部 ToughReact 数据库。
本包目前不在这里聚合导出任何符号。

**实现说明**：这些脚本里只有 ``react0611.py`` 的 ``build_reaction`` 和 ``co2_react.py``
的 ``add_caco3_reaction`` 会真正建反应，最终落到内核的 ``reaction_ty``
的 ``components`` / ``t2q`` / ``t2qr`` / ``dheat`` /
``p2t`` 字段；其余脚本只解析数据库、拟合 ``log₁₀K`` 并画图，**不进内核**。
ToughReact 的数据库格式、``log₁₀K`` 与 Arrhenius 拟合在内核里**没有对应实现**。

Modified by DeepSeek, 2026-11-20: 补包说明（脚本性质、与 alg 的关系、导入即执行的坑）。

Modified by DeepSeek, 2026-11-20: 补「实现说明」—— 只有两个脚本会产出 reaction_ty，
    数据库/拟合本身在内核里没有实现。

Modified by DeepSeek, 2026-12-22: 补齐各脚本 main() 守卫后更新包说明；
    import 不再执行数据读取/绘图，直接运行行为不变。
"""
