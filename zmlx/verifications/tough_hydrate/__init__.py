"""TOUGH+HYDRATE v1.5 随包 15 个算例的对照复算（外部基准，独立入口）。

本子目录不属于 ``python -m zmlx.verifications`` 的 52 个判据算例（``_catalog.CASES``）：
参考结果是 T+H v1.5 官方输出提取的终态、剖面与时序（``refs.json`` / ``history.csv``），
全量复算耗时较长（约 1 小时），因此保留独立入口（在 ``projects/zml/`` 下运行）：

    python zmlx/verifications/tough_hydrate/run_all.py [1T 1P ...]       # 6 个平衡算例
    python zmlx/verifications/tough_hydrate/run_kinetic.py [1Tk ...]     # 5 个动力学算例
    python zmlx/verifications/tough_hydrate/run_wells.py [2Qp ...]       # 4 个定流量井算例
    python zmlx/verifications/tough_hydrate/summarize_all.py             # 汇总 results/ 打表

单元测试在本目录内运行 ``python -m unittest``。用法、配置、结果与剩余偏差见同目录
``README.md``；交接信息与外部参考路径见 ``HANDOFF.md``；算子契约见
``zmlx/operators/hydrate_kinetic.py``。

2026-12-26 晚由 ``tools/verification/tough_hydrate/`` 迁入（v1.10.15）。
Modified by Codex, 2026-12-27: 按合并后的开发版本标记迁入记录。
"""
