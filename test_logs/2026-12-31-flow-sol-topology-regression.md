# 测试记录：flow_sol_ty 拆分与拓扑导出的全量回归（demos 被 concurrent 改名打断）

## 基本信息

- 日期时间：2026-12-31 14:22–14:59（Asia/Shanghai）
- 执行者：WorkBuddy（GLM-5.4）会话，张老师的工作副本
- 触发原因：用户明确要求——「针对最近做的这些更改，做 demos 和 verifications 的回归测试」
- 用户确认：用户本次已明确要求（2026-12-31 14:21）
- 关联改动：本会话的 flow_sol_ty 拆分（C++ 0.2.0 / zmlx 1.11.0）与 `PnwTopology` 导出（0.2.1–0.2.2 /
  1.11.1–1.11.2）、版本号改号；测试启动时 HEAD = `e2bbdc381`（zmlx 1.11.3）
- 基线：`zml.dll` SHA-256 `6beab7348b4f8ce8…`（2026-12-30 flow_sol_ty 拆分**之前**的库，
  备份于 `%TEMP%\zml_libs_pre_flow_upwind_2026-12-30\`）——一次对比覆盖本会话全部内核更改
- 版本与环境：zmlx 1.11.3；`zmlx.__file__`
  `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\zmlx\__init__.py`；内核
  `…\projects\zml\zmlx\exts\zml.dll`，SHA-256 `c45b83e7ddf516b0…`（待测）/ `6beab7348b4f8ce8…`（基线）；
  Python 3.13.2（WinPython `D:\WinPython\WPy64-31320`，numpy 2.4.0rc1）；OS Windows 11 10.0.28000；
  CPU 32 逻辑核；内存 63.6 GB 总 / 28.9 GB 可用（开始时）
- 资源设置：优先级 Normal；并发 N=4（依据：12-30 两轮 demos 相同设置，便于横向对比；机器 32 核、
  开始时 CPU 负载 11%）；线程限制：`tools/verification/run.py` 自带单线程隔离；demos 子进程未额外限制

## 改动与影响

本会话的 C++ 改动**全部为新增**：4 个新头文件、26 个新导出（后调整为 4 + 18 + 独立库）、
`vector_oper_ty` 两个只读访问器；既有内核头与导出签名未改。回归要回答的是：既有路径的数值是否不变。

## 测试范围与命令

| 批次 | 命令 | 范围 | 结果 | 耗时 |
|---|---|---|---|---|
| verifications（待测） | `python -u tools/verification/run.py` | 全部 52 项 | 52/52 PASS，506/506 检查 | 26 s |
| verifications（基线） | 同上，换基线 `zml.dll` | 全部 52 项 | 52/52 PASS，506/506 检查 | 23 s |
| 新旧对比 | 逐字段比较两份 `report.json`（排除 `seconds`） | 52 项全部检查 | **2881 个数值零差异** | <1 s |
| 单元测试 | `python -m unittest -v test_pnw_topology test_flow_step_operators test_flow_steps test_transport` | 4 个模块 | 49/49 OK | 0.6 s |
| `test_implicit_upwind.py` | 脚本方式运行 | 1 个 | OK | <1 s |
| 冒烟 | `python tools/smoke_exts.py` | 内核库 + 扩展库 | 通过（zml.dll build 261231） | 3 s |
| 发布自检 | `python tools/verification/check_release.py` | 版本 / CHANGELOG / ReadMe / 库 | PASS 5 / FAIL 0 | 1 s |
| **demos（待测）** | `python -u zmlx/demos/test_all_demos.py --jobs 4 --timeout 600` | 全部 135 个 | **92 OK / 37 FAIL / 6 TIMEOUT**，exit=1 | **35 min 24 s** |
| demos（基线） | — | — | **未运行**（见下） | — |

## 结果详情

- verifications：待测 52/52，基线 52/52，506 项检查全部通过；两份 `report.json` 的 2881 个数值
  **逐位相同**，算例名与顺序一致。结果：`tools/verification/results/20261231-142228-015772/`（待测）、
  `…/20261231-142259-521318/`（基线）。基线跑完后立即恢复待测库并核对哈希 `c45b83e7ddf516b0` 一致。
  - 核对说明：个别检查项 `|value|/tolerance` 达 1e12（如水合物比热容 2100、容差 1e-9），经核实是
    判定为 `|value − expected| ≤ tol` 的物理量检查，非误判；7 项容差为 0 的是精确相等检查。均通过。
- demos：135/135 跑完，**92 OK、37 FAIL、6 TIMEOUT、0 ERROR**，进程退出码 1。报告
  `D:\pythonProject\test_output_2026-12-31-14-23-51\test_report.log`。
  - **37 个 FAIL 全部是同一个异常**：`ModuleNotFoundError: No module named 'zmlx.exts._pnw_topology'`，
    发生在 `import zmlx` 阶段（traceback 止于 `_seepage.py` 第 100 行），**没有任何数值计算**。
    分布：`mech\` 21 个、`hydrate\` 10 个、`hydrate\lab_diss\` 4 个、`hydrate\lab_form\` 2 个。
  - 6 个 TIMEOUT：`flow_2ph\oil_prod.py`、`heavy_oil\icp_xz.py`、`hydrate\form.py`、`others\gas_mig.py`、
    `others\sand.py`、`thermal\egs2.py`（均 600 s 限时）。这 6 个在 12-30 的两轮里同样超时。
- 原始日志：`%TEMP%\zml_ab_regression_20261231\`（`verif_new.log`、`verif_old.log`、`demos_new.log`、
  `demos_new.meta`、`unit.log`；待测库备份 `zml_new_c45b83e7.dll`）。

## 未测试、失败与局限

- **demos 的 37 个 FAIL 不是回归缺陷，是并发改动打断**：`git reflog` 显示 **14:41** 另一会话提交
  `bcd81d36b`（「`PnwTopology` 改名 `SeepageTopology`，拓扑导出移入独立内核库」），删除了
  `_pnw_topology.py`。本轮 demos 14:23 启动，14:41 之后启动的子进程 import 失败。全部 FAIL 的
  traceback 一致指向该模块，且发生于计算之前。
- **demos 新旧对比未完成**：基线轮未运行；待测轮本身无效。因此 **demos 批次对本会话的内核更改
  不构成验证证据**。
- 14:59 之后另一会话仍在进行未提交的重构（`dll/exports/` 105 个文件移往 `dll_exports/`、7 个适配层
  源文件修改），且正在重建 `zml.dll`（核对时该文件暂不存在，`exports.py check` 报 8 库 7 匹配）。
  在其完成前无法重跑 demos。
- 单元测试的 49 项中有 21 项测的是 `PnwTopology`，该名已在 14:41 改为 `SeepageTopology`；
  本记录的单元测试结果对应改名前的代码。
- 未运行：`zml.so` / `seepage_topology.so` 的 Linux 构建、`compile --all`。

## 结论

- 状态：**部分通过**
- 是否满足外部行为不变：**verifications 层面是**（52/52、2881 数值零差异，覆盖本会话全部内核更改，
  且早于并发改名）；**demos 层面证据不足**——待测轮被并发改名打断，基线轮未跑。
- 后续动作：
  1. 待另一会话的目录移动与 `zml.dll` 重建完成、工作区干净后，在稳定窗口内重跑 demos
     （待测轮 + 基线轮，各约 35–60 min），再做逐 demo 退出状态对比；
  2. 重跑前确认 `exports.py check` 8 库 8 匹配、`smoke_exts.py` 通过；
  3. 复跑命令：`cd projects/zml && python -u zmlx/demos/test_all_demos.py --jobs 4 --timeout 600`。
