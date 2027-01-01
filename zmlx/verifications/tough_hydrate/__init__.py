"""TOUGH+HYDRATE v1.5 随包 15 个算例的对照复算（外部基准，独立入口）。

本子目录不属于 ``python -m zmlx.verifications`` 的 52 个判据算例（``_catalog.CASES``）：
参考结果是 T+H v1.5 官方输出提取的终态、剖面与时序（``refs.json`` / ``history.csv``），
全量复算耗时较长（约 1 小时），因此保留独立入口（在 ``projects/zml/`` 下运行）：

    python zmlx/verifications/tough_hydrate/run_all.py [1T 1P ...]       # 6 个平衡算例
    python zmlx/verifications/tough_hydrate/run_kinetic.py [1Tk ...]     # 5 个动力学算例
    python zmlx/verifications/tough_hydrate/run_wells.py [2Qp ...]       # 4 个定流量井算例
    python zmlx/verifications/tough_hydrate/summarize_all.py             # 汇总 results/ 打表

⚠️ **TOUGH+HYDRATE 是商业软件。** T+H 源码与编译产物 ``th.dll`` 均不随本仓库/发布包
分发；本目录的参考数据取自 T+H 官方输出，仅用于独立对照。运行算子版 demo 前，请先
联系作者并按作者指定方式用授权 T+H v1.5 源码自行编译 ``zmlx/operators/th.dll``；
请勿提交、发布或再分发 ``th.dll``。

算子版 15 例（ToughHydrateOperator + 用户自行编译的 th.dll，全量约 9 s）已归入 demo：
``zmlx/demos/operators/tough_hydrate_cases.py``（参考数据同目录
``tough_hydrate_cases_data.json``，取自本目录 ``refs.json``；回归测试
``zmlx/demos/operators/test_tough_hydrate_cases.py``）。

单元测试在本目录内运行 ``python -m unittest``。用法、配置、结果与剩余偏差见同目录
``README.md``；交接信息与外部参考路径见 ``HANDOFF.md``；算子契约见
``zmlx/operators/hydrate_kinetic.py``（zmlx 自研分裂算子）与
``zmlx/operators/tough_hydrate.py``（TOUGH+HYDRATE 全耦合算子）。

2026-12-26 晚由 ``tools/verification/tough_hydrate/`` 迁入（v1.10.15）。
Modified by Codex, 2026-12-27: 按合并后的开发版本标记迁入记录。
Modified by DeepSeek, 2026-12-30: 补充 TOUGH+HYDRATE 商业软件声明，明确源码与 th.dll 不随
仓库/发布包分发、需联系作者并用授权源码自行编译。
"""
