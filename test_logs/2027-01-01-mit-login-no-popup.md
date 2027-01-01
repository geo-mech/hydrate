# 测试记录：MIT 许可与「未登录不再弹登录窗」的针对性检查

## 基本信息

- 日期时间：2027-01-01 10:15（Asia/Shanghai）
- 执行者：DeepSeek Harness（GLM-5.4）
- 触发原因：用户明确要求的两项改动——① `LICENSE` 改为 MIT 并同步各处措辞；② `web_license.check_once()`
  不再调用 `gui.show_reg_tool()`，未登录时只保留终端提示。本次为针对性验证。
- 用户确认：用户 2027-01-01 原话「选用MIT吧；同时，修改md中措辞」「如果只是print出来的提示，是可以保留的，
  但是不要弹出界面就行」「check_once()不需要调用 gui.show_reg_tool()」。未启动全量回归，无需另行确认。
- 关联改动：基于 `5e2c0be6b`（zmlx 1.11.4）的未提交工作树，12 个文件（见「改动与影响」）。
- 基线：无数值基线（本次不做数值对比）。
- 版本与环境：zmlx 1.11.4；`zmlx.__file__`
  `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\zmlx\__init__.py`；内核
  `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\zmlx\exts\zml.dll`，
  SHA-256 `6b8e25661d34d7684a5e91f0d0a0d86534550b09269f283bbac23c3a92e64d7f`；Python 3.13.2；
  Windows-11-10.0.28000；CPU 24 物理核 / 32 逻辑核；内存 63.6 GB，测试开始时可用约 28 GB。
- 资源设置：优先级 Idle（`start "" /b /low /wait` 启动整批，批处理内自检打印 `Idle`）；并发 N=1
  （串行批处理，子进程继承 Idle；依据：都是秒级的单元测试与导入检查，无大规模数值计算）；
  线程限制：未额外设置。

## 改动与影响

- 代码只改一处：`zmlx/exts/_lic.py` 的 `WebLicense.check_once()` 删除末尾「GUI 模式下调用
  `gui.show_reg_tool()`」的 6 行。签名、返回值（`None`）、「不抛异常」契约、联网查询、
  每个 feature 每次运行只查一次的闸门、终端提示文本均未改动。迭代路径上的 12 处调用点
  （`_seepage.py` 4 处、`_flow_steps.py` 8 处）未改。
- 新增回归用例 `zmlx/tests/test_login_no_popup.py`（2 项）。
- 文档与元数据：`LICENSE`（MIT 全文）、`pyproject.toml`（许可注释 + OSI 分类器）、`README.md` 与
  `zmlx/data/README.md`、`CONTRIBUTING.md` §9/§10、`zmlx/exts/ReadMe.md`、
  `zmlx/ui/setups/license_register.py` 与 `setups/AGENTS.md` 的引用说明、
  `zmlx/ui/plugins/architecture.py` 排错表一行、`tools/verification/ROADMAP.md` 第 7 项。
- 不涉及求解器、物理模型、默认值、数据结构、内核绑定，无任何数值路径改动。

## 测试范围与命令

| 批次 | 命令 | 范围 | 结果 | 耗时 |
|---|---|---|---|---|
| 语法 | `python -c "ast.parse(…)"` 4 个改动的 `.py` | `_lic.py` / `architecture.py` / `license_register.py` / 新测试 | `syntax ok` | < 1 s |
| 单元测试（新增） | `python -B -X utf8 zmlx/tests/test_login_no_popup.py` | `check_once` 未登录 / 已登录两例 | 2 项通过 | < 1 s |
| 单元测试 | `python -B -X utf8 zmlx/exts/_test_feedback_api.py` | `WebLicense` 解码链 | 27 通过 / 0 失败 | 约 1 s |
| 单元测试 | `python -B -X utf8 zmlx/tests/test_audit_ui.py` | UI 回归 10 项 | `OK`（退出码 0） | 数秒 |
| 导入安全 | `python -B -X utf8 zmlx/demos/test_import_all_demos.py` | 197 个模块 | 196 通过 / **1 失败** | 墙钟 3.77 s |
| 装配自检 | `python -c "from zmlx.ui.setups import setup_ui; print('ok')"` | `setups` 无头导入 | `ok` | < 1 s |
| 插件机制自检 | `python -B -X utf8 -m zmlx.ui.plugins._alg` | 名单 / 排序 / 禁用 / 路径往返 | `test_1 passed` | 约 1 s |
| 发布一致性 | `python -B -X utf8 tools/verification/check_release.py` | 版本号 / CHANGELOG / README 配对 / DLL / 验证 CLI | PASS 5 / WARN 5 / FAIL 0 | 约 10 s |
| demos 全量 | — | 未运行 | 未运行 | — |
| verifications 全量 | — | 未运行 | 未运行 | — |
| 新旧对比 | — | 未做（无数值改动） | — | — |

整批墙钟 30.1 s。

## 结果详情

- 新增用例：未登录时 `check_once` 返回 `None`，终端提示含 `not logged in`、登录入口「帮助」与服务端原话；
  `zmlx.ui.gui` 与 `gui_buffer.gui` 两个假对象的 `exists` / `show_reg_tool` 均**未被调用**；同一 feature
  重复调用只联网 1 次。已登录（答复 `Yes`）时不打印任何内容、不碰 `gui`。
- `test_audit_ui.py`：10 项全过。输出里的 `QFontDatabase: Cannot find font directory` 为离屏 Qt 的环境提示。
- 导入安全的 1 项失败：`operators/bench_flow_steps.py` ——「副作用: 环境变量 +['OMP_NUM_THREADS']」。
  根因是 `zmlx/demos/operators/bench_flow_steps.py:18` 在模块顶层执行
  `os.environ.setdefault('OMP_NUM_THREADS', '1')`。该文件最近一次改动是提交 `0c42c1f45`
  （2026-12-31，v1.11.0），本次未改动，属既有问题。
- `check_release.py`：版本号两处一致（1.11.4）、CHANGELOG 顶条一致、两份 README 的 SHA-256 相同
  （`2a4de9141ff8…`）、7 个内核库齐全、`python -m zmlx.verifications --list` 列出 52 个算例。
  5 条 WARN 均为既有卫生项：未跟踪的旧导出件 `VERIFICATION_REPORT.docx`、`zmlx/exts` 下 21 个构建副产物、
  `tough_hydrate/results/` 557 个文件、15 个随包文件含本机绝对路径、工作区有未提交改动。
- 结果文件 / 日志路径：`%TEMP%\zmlrun_20270101\`（`prio` / `env` / `syntax` / `t1`–`t7` 共 10 个小文件）。
  属临时产物，可删除；复跑命令见上表，批处理以 `start "" /b /low /wait` 启动。

## 未测试、失败与局限

- **全量 demos 与 verifications 未运行**。判断依据：改动只删除一个 GUI 副作用并修改文档 / 许可元数据，
  不触及求解器、物理模型、默认值、数据结构或内核绑定，没有数值路径改动，按包级约定不属于重大改变。
  如需全量回归，另行确认后运行。
- **真实图形界面下「不再弹窗」未做人工目视验证**：未启动 GUI，由单元测试覆盖（两处 `gui` 假对象均未被调用）。
- `bench_flow_steps.py` 的导入副作用未修复（超出本次范围）。

## 结论

- 状态：部分通过（针对性检查全部通过；导入安全检查有 1 项与本次无关的既有失败）。
- 是否满足外部行为不变：本次无数值改动；`check_once` 的签名、返回值、不抛异常契约与终端提示文本均不变。
  唯一的行为变化是**未登录时不再自动弹出登录窗口**（作者要求）。登录入口（菜单「帮助 → 登录」、
  状态栏按钮、关于页、ReadMe 链接）全部保留。
- 后续动作：改动尚未提交（提交时需升版本号并写 CHANGELOG）；`bench_flow_steps.py` 的导入副作用可另行处理。

## 补充（2027-01-01 10:27）：说明 DLL 与源码的口径后再改 README

- 改动：两份 README 的「许可证与引用」各加一段（C++ 内核以二进制随包提供、同样按 MIT 授权、源码暂不公开）；
  仓库根 `AGENTS.md` 把「C++ 包仅限内部」限定为**源码**，并写明随包 DLL 按 zmlx 的 MIT 分发、不附带公开源码的义务。
- 复核（优先级 Idle，批处理内自检打印 `Idle`）：
  - 两份 README 逐字节一致：`git hash-object` 均为 `fcffdab616582868d728e2e7c5d41902b3f4704d`。
  - `tools/verification/check_release.py`：PASS 5 / WARN 5 / FAIL 0，WARN 与上一轮相同，均为既有卫生项。
- 只读核对：`cpp/INTERNAL_USE.md` 与 `cpp/ReadMe.md` 的「内部使用、暂不对外分发」都限定于 `cpp/` 下的
  C++ **源码包**，与随包 DLL 按 MIT 分发不冲突，未改动。
- 日志：`%TEMP%\zmlrun_20270101\`（本轮新增 `prio2` / `t8`）。
- 状态不变：仍为「部分通过」，改动仍未提交。
