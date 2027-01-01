# 测试记录：include/zml 归档失效头、修复悬空引用与空行规范化后的内核回归

## 基本信息

- 日期时间：2026-12-31 15:37–16:35（Asia/Shanghai）
- 执行者：WorkBuddy（GLM-5.4）会话，张老师的工作副本
- 触发原因：重大改动的行为回归——本批改动重建了 `zml.dll`（806 个头文件仅改空行，另 4 个头补 / 改了 include），按 `cpp/AGENTS.md`「DLL and integration regression」须做新旧对比
- 用户确认：张老师 2026-12-31 明确要求「整体检查 cpp\include\zml……有明确错误、同时又用不上的代码，可以归档处理」「同意整理一下代码的格式，去除掉多余的空行」；归档范围经 AskUserQuestion 确认（alpha 29 个头 + 2 个消费者全部归档；snippets 归档 2 个失效片段）
- 关联改动：未提交工作树，基于 `dd5e57aeb`（C++ 0.2.4）；提交后为 0.2.5
- 基线：`zml.dll` SHA-256 `c45b83e7ddf516b0…`，备份于 `%TEMP%\zml_libs_pre_seepage_topology_2026-12-31\`，即本任务链（SeepageTopology 独立库 → dll_exports 迁移 → 本批）开始之前的库。该基线此前已由并发会话用同一 Python 代码跑出 `results/20261231-142228-015772`（52/52），本次直接复用该报告做对比，Python 代码两侧固定不变
- 版本与环境：zmlx 1.11.4；`zmlx.__file__` `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\zmlx\__init__.py`；待测内核 `zmlx/exts/zml.dll` SHA-256 `f1786508b862a6b96cb45d057e56a2152281fecad16fba2ec392f1eb3a24fda2`（构建日期 261231），`seepage_topology.dll` `4f110217a7ac0e61…`；Python 3.13.2（WinPython WPy64-31320）；OS Windows-11-10.0.28000；CPU 24 物理核 / 32 逻辑核；内存 63.6 GB 总量，测试开始时可用 28.8 GB
- 资源设置：优先级 Idle（`Start-Process` 后设 `PriorityClass = Idle`）；并发 N=1（`tools/verification/run.py` 本身串行，且 AGENTS.md 要求不要并行跑多份）；线程限制 `OMP_NUM_THREADS = OPENBLAS_NUM_THREADS = MKL_NUM_THREADS = 4`；启动前确认无其他 python 测试进程在跑

## 改动与影响

1. 归档 39 个文件（移出前提交 `dd5e57aeb`，清单 `archive/cpp/2026-12-31-dead-headers-moves.tsv`）：`zml/dll/impl/` 全部 6 个；`zml/alpha/` 29 个（22 个引用 2026-12-29 已归档的目标而无法编译、4 个仅被它们引用、3 个因接口变动无法编译且零引用）；`zml/snippets/` 2 个失效片段；唯一消费者 `cpp/tests/zml/flow_geometry3.cpp` 与 `projects/installdll.cpp`。
2. 修复：`dll/dll_get.h` 与 `dll/import_dll.h` 去掉对已归档 `zml/windows/messagebox.h` 的依赖并补 `<stdexcept>`；`zml/rand_elements.h` 补 `<zml/serialize.h>` 与 `<zml/type.h>`；`snippets/log_buf.h` 改警告文案。
3. 空行规范化：`include/zml/` 全部头文件，806 个文件变动，删 2 597 个空行、插 1 975 个；逐文件比对非空行字节序列、编码、行尾均不变。

对内核行为的影响面：第 3 项与归档只改空白与文件集合；第 2 项中只有 `rand_elements.h` 的两行 include 进入 `zml.dll` 的编译（`dfn2d` 导出使用），且只补直接引用、不改任何声明。预期数值结果零差异。

## 测试范围与命令

| 批次 | 命令 | 范围 | 结果 | 耗时 |
|---|---|---|---|---|
| 头文件引用 | `python cpp/tools/check.py includes`（`cpp/` 下） | `tools/entries.txt` 29 个入口的可达闭包 | 29 entries / 223 paths / 0 errors | <1 s |
| 悬空引用扫描 | 自写脚本（临时目录 `D:\AI_Workspace\spaces\2026_12_30_21-24-14\zml_audit.py`），复用 `check.headers()` 的 include 图 | `include/zml` 全部 900 → 863 个头 | 悬空 include 16 → 0 | 9 s |
| 维护入口编译 | `python tools/check.py compile --all`（MSVC 19.29 v142） | `compile --all` 覆盖的 577 个头 | 577/577 | 43 s |
| 排除目录独立编译 | 自写脚本 `zml_compile_special.py`（临时目录），对 `compile --all` 排除的 `alpha/ dll/ dll_exports/ snippets/ hf3/dll_exports/` 逐头独立 `cl /Zs` | 232 → 195 个头（归档后减少） | 31 失败 → 0 失败 | 51 s / 50 s |
| 空行纯白证明 | 自写比对：`git show HEAD:<f>` 的非空行序列 vs 工作树 | 806 个被改写的头 | 802 个仅空白差异；另 4 个即上述有意修改 | 38 s |
| 导出表 | `python cpp/tools/exports.py check --dir projects/zml/zmlx/exts` | 8 个 Windows 内核库 | 8/8 匹配，相对基线零变化（`zml.dll` 3866） | 2 s |
| 冒烟 | `python tools/smoke_exts.py`（`projects/zml/` 下） | 主库 + 5 个扩展库加载、一维达西 | OK（构建日期均 261231） | 4 s |
| 单元测试 | `python -m unittest zmlx.demos.operators.test_seepage_topology …test_flow_steps …test_flow_step_operators …test_transport` | 4 个模块 | 50 通过 / 0 失败 | 1 s |
| verifications（待测） | `python -B -X utf8 tools\verification\run.py`，Idle、串行 | 全部 52 项 | 52/52 PASS，506/506 检查 | 约 70 s |
| verifications（基线） | 复用并发会话同一 Python 代码下的 `results/20261231-142228-015772`（内核 `c45b83e7`） | 全部 52 项 | 52/52 PASS，506/506 检查 | — |
| 新旧对比 | 直接逐字段比较两份 `report.json`，跳过耗时 / 时间戳 / 哈希类键 | 52 个算例 | **2881 个数值逐位相同，非数值字段 0 差异** | <1 s |

## 结果详情

- 待测报告：`projects/zml/tools/verification/results/20261231-162535-734566/report.json`（`environment.kernel_sha256` 以 `f1786508` 开头，`passed` 为真）。
- 基线报告：`projects/zml/tools/verification/results/20261231-142228-015772/report.json`（内核 `c45b83e7`）。
- 对比口径：两份报告 `cases` 各 52 项，递归比较全部键；数值 2881 个全部相等（逐位，含 NaN 对 NaN），列表长度、字符串、布尔、键集合均一致。并发会话留下的 `compare_verifications.py` 本次**未采用**——它按「每个算例一个子目录」遍历，而本仓报告是单个 `report.json`，对它输出 `cases: baseline=0 new=0`，那个零差异是空比较。
- 排除目录独立编译的失败数 31 → 0：31 = 25 个 alpha 链 + `dll/dll_get.h`、`dll/import_dll.h`、`dll/impl/cputime_log.h`、`dll/impl/protected_time.h`、`dll_exports/dfn2d.h`（因 `rand_elements.h` 缺 include）、`snippets/cputime_log_impl.h`。全部通过归档或修复消除。
- 一次失败的尝试：用 `cmd //c "start /b /low /wait …"` 包一层启动验证，20 分钟后报「拒绝访问」且未产生日志——没有跑到任何算例，不计入结果；改为 PowerShell `Start-Process` 直接拉起 python 并设 Idle 后成功。

## 未测项

- 全量 demos：本批未运行。前一条记录（并发会话）的 demos 全量在 `PnwTopology` 改名前启动、被并发改名打断（37 FAIL / 6 TIMEOUT），其结论对本批无效。本批改动对 demos 的影响面已被 verifications A/B 与 50 项单元测试覆盖，但**不能据此宣称 demos 全量通过**。复跑：`python -B -X utf8 zmlx/demos/test_all_demos.py --jobs 2 --timeout 600`（Idle 优先级）。
- `zml.so` / `seepage_topology.so` 的 Linux 构建未做（本任务链一贯的缺口，需在 WSL 中执行 `exts/build.sh` 与 `build_ext.sh`）。
- `compile --link`（双翻译单元链接检查）：本批未新增自由函数或 inline 变量，未运行。

## 结论

- 状态：**通过**（verifications 全量新旧对比 + 头文件 / 导出 / 冒烟 / 单元测试）；demos 全量**未完成验证**。
- 本批对 `zml.dll` 的改动（806 个文件的空行、`rand_elements.h` 补 include、39 个文件归档）在 52 项算例、506 项检查、2881 个数值上与改动前的库逐位一致。

## 后续动作

- demos 全量待单独安排（建议与 `zml.so` 重建一起，避免重复跑）。
- `zml/alpha/` 仍有 45 个头未纳入维护入口，其中若干可能同样失效；本批只处理了「明确错误 + 零引用」的部分。
