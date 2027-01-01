# 测试记录索引

按时间倒序列出所有记录。每次测试写完后，在本表最上面加一行。

| 日期 | 记录 | 测试类型 | 范围摘要 | 结果 | 执行者 |
|---|---|---|---|---|---|
| 2027-01-01 | [重建 zml.dll 与 zml.so 并核对构建日期](2027-01-01-rebuild-zml-dll-so.md) | 构建 + 加载 + 冒烟 + 发布一致性 | 两个库从 C++ 0.2.22 当前源码重建；内嵌日期均为 2027-01-01；smoke_exts 与 check_release 通过 | 通过 | DeepSeek Harness（GLM-5.4） |
| 2027-01-01 | [主 Readme 去掉 ToughHydrateOperator 的专门说明](2027-01-01-main-readme-tough-hydrate-wording.md) | 文档检查（文本搜索、README 配对） | 两份 README 与 CONTRIBUTING 去除算子说明；算子自身文档保留 | 通过 | DeepSeek Harness（GLM-5.4） |
| 2027-01-01 | [v1.11.6 合入 master 前后复测](2027-01-01-merge-1116.md) | 针对性集成回归 | 两次均通过单元 49 项、登录 2 项、导入 197 项、隐式迎风、冒烟、导出与模拟打包 | **部分通过**（未重跑全量） | Codex |
| 2027-01-01 | [拓扑替换、分步流动算子与打包审阅](2027-01-01-topology-flow-review.md) | 针对性测试与历史回归复核 | 单元 49/49，导入 197/197，7 库导出匹配，隐式迎风、冒烟与模拟打包通过 | **部分通过**（候选未跑全量，历史 demos 有 18 个超时） | Codex |
| 2027-01-01 | [MIT 许可与登录不再弹窗的针对性检查](2027-01-01-mit-login-no-popup.md) | 针对性检查（单元测试、导入安全、发布一致性） | `check_once` 不再弹登录窗 + LICENSE 改 MIT；未跑全量 demos / verifications | **部分通过**（新增 2 项与其余检查通过；导入安全 196/197，1 项为与本次无关的既有失败） | DeepSeek Harness（GLM-5.4） |
| 2026-12-31 | [C++ 0.2.19（hf3 / seepage 去假泛型）后的 zmlx 回归](2026-12-31-regression-0219.md) | verifications 全量 + 与 12-30 基线逐位对比（三个库）、demos 全量、扩展库重建 | 通过：52/52 与基线 2881 项逐位相同；demos 117 OK / 18 超时 / 0 失败；7 库导出匹配 | WorkBuddy（GLM-5.4） |
| 2026-12-31 | [C++ 0.2.9～0.2.12 之后的 zmlx 全量回归](2026-12-31-full-regression-0212.md) | verifications 全量 + 新旧对比（12-30、12-31 两个基线）、demos 全量、36 个超时项的新旧对照 | 52 项 / 506 检查逐位相同；demos 135 个 99 OK / 0 FAIL / 36 TIMEOUT，超时项新旧库均 0 失败 | **通过**（23 个大算例 180 s 内未跑完；另一会话 20:52 重建的库未覆盖） | WorkBuddy (GLM-5.4) |
| 2026-12-31 | [include/zml 归档失效头、修复悬空引用与空行规范化后的内核回归](2026-12-31-dead-headers-blank-lines-regression.md) | verifications 全量 + 新旧对比、头文件检查、导出表、冒烟、单元测试 | 悬空引用 16 → 0；独立编译 31 失败 → 0；52 项 / 506 检查 / 2881 数值零差异；单元测试 50 通过 | **通过**（demos 全量未运行） | WorkBuddy (GLM-5.4) |
| 2026-12-31 | [flow_sol_ty 拆分与拓扑导出的全量回归](2026-12-31-flow-sol-topology-regression.md) | verifications 全量 + 新旧对比、单元测试、demos 全量 | 52 项 / 506 检查 / 2881 数值零差异；demos 135 个 92 OK / 37 FAIL / 6 TIMEOUT | **部分通过**（demos 被并发改名打断，待重跑） | WorkBuddy (GLM-5.4) |

建立本目录时还没有测试记录。
