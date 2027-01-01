# 测试记录：C++ 0.2.9～0.2.12 之后的 zmlx 全量回归（verifications 新旧对比 + demos 全量）

## 基本信息

- 日期时间：2026-12-31 19:00–21:10（Asia/Shanghai）
- 执行者：WorkBuddy（GLM-5.4）会话，张老师的工作副本
- 触发原因：用户明确要求——重建 DLL 后做 zmlx 的 demos 与 verifications 全量回归，与昨天或前几天的版本对比
- 用户确认：张老师 2026-12-31 原话「这次的全量回归测试，不需要再向我确认了」
- 关联改动：C++ 提交 `b179ba4c9`（0.2.9）、`788d66f6c`（0.2.10）、`b3b7bd90a`（0.2.11）、`3b7a2db36`（0.2.12）；zmlx 代码未动（1.11.4）
- 基线：(a) `tools/verification/results/20261230-220416-154442`（12-30，zml.dll SHA-256 `4c1568f6…`，build 261230）；
  (b) `results/20261231-171613-940773`（12-31 17:16，`2032e718…`，build 261231，0.2.9 之后、0.2.10 之前）；
  (c) demos 对照用旧 `zml.dll` SHA-256 `f1786508b862a6b9…`（12-31 16:03，0.2.6 的库，不含本会话任何改动），
  备份于 `%TEMP%\zml_dll_backup_20261231\`，运行时放进隔离副本 `%TEMP%\zml_rand_dir_check\oldproj\`（已删除）
- 版本与环境：zmlx 1.11.4；`zmlx.__file__` `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\zmlx\__init__.py`；
  待测内核 `zmlx/exts/zml.dll` SHA-256 `c0e518413f89e783…`（build 261231，由 `3b7a2db36` 的源码重建），
  `dsmc.dll` `b81ca764…`、`frac.dll` `594873a7…`、`fractal.dll` `70cf6502…`、`heavy_oil.dll` `f5e7b9b8…`、
  `seepage_topology.dll` `3956264e…`；Python 3.13.2（WinPython WPy64-31320）；Windows 11；CPU 32 逻辑核
- 资源设置：verifications 由 `run.py` 自身串行（内核并行关闭，线程数 1）；demos `--jobs 8`，OMP/OpenBLAS/MKL 线程数 1；
  36 个超时 demo 的新旧对照各自串行，但两轮**同时运行**（见「局限」）

## 改动与影响

本会话的 C++ 改动：`crand.h` 改为每线程独立生成器（并行 worker 的随机流改变，主线程序列不变）；`rand_dir.h`
兜底修正；`zml::lic` 清理零消费者符号；`attr.h` / `linterp.h` 参数改名；`mesh/test` 5 个测试迁出库；
另一会话同期的 `cputime_log_ty` 封装重构与 §10 签名注释。预期：52 项 verifications 的数值逐位不变
（它们不触及 `crand` / `dsmc`）；demos 无失败。

## 测试范围与命令

| 批次 | 命令 | 范围 | 结果 | 耗时 |
|---|---|---|---|---|
| 重建 | `exts/build.bat`、`build_ext.bat <dsmc/frac/fractal/heavy_oil/seepage_topology>` | 6 个库 | 全部成功；`exports.py check` 8/8 匹配，`zml.dll` 3866 零变化 | 64 s |
| 冒烟 | `python -B -X utf8 tools/smoke_exts.py` | 主库 + 5 扩展库 | OK | 2 s |
| verifications | `python -B -X utf8 tools/verification/run.py` | 全部 52 项 | 52/52 通过，rc=0 | 21 s |
| 新旧对比 | `ver_cmp.py`（逐 case 逐 check 比较两份 `report.json`） | 12-30 与 12-31 17:16 两份基线 | 506 项检查逐位相同，通过状态零变化 | <1 s |
| demos | `python -B -X utf8 zmlx/demos/test_all_demos.py --jobs 8 --timeout 60` | 全部 135 个 | **99 OK / 0 FAIL / 36 TIMEOUT / 0 ERROR**，rc=0 | 6 min 57 s |
| demos 复查 | `demo_ab.py` / `demo_ab_old.py`：36 个超时 demo，180 s 超时，新旧库各一轮 | 36 个 | 新库 13 完成 / 23 超时 / 0 失败；旧库 12 / 24 / 0 | 91 + 90 min |
| DSMC 针对性 | 并行 `roll_back`，40000 分子 | `dsmc.dll` | 26676 反射，方向分布对称（\|vy\|/v 0.3317，\|vz\|/v 0.3313） | 0.2 s |

## 结果详情

- verifications：52/52 算例、506/506 检查通过；报告 `results/20261231-190436-438720/report.json`
  （`environment.kernel_sha256` 以 `c0e51841` 开头）。
- 新旧对比（verifications）：待测报告与 12-30 的 `20261230-220416-154442`、与 12-31 17:16 的 `20261231-171613-940773`
  比较，**506 个 `value` 全部 `repr` 相同，52 个算例的 `passed` 不变**。即从 12-30 的库到 0.2.12 的库，
  这 52 个算例没有任何数值变化。
- demos：135 个，99 OK、36 超时（60 s，8 路并行）、0 失败、0 错误；报告
  `D:\pythonProject\test_output_2026-12-31-19-06-03\test_report.log`。
- demos 超时复查（36 个，180 s）：新旧库**都 0 失败**；33/36 的「能否完成」结论一致。13 个新库能跑完的 demo
  返回码全为 0，其中 `heat_convection.py` 52 s、`form_case2.py` 73 s——在 60 s 边缘，说明 60 s 超时主要是
  8 路并行下的时限问题。3 个不一致：`gas_prod.py`、`co2_cylinder.py` 新库跑完（152 s、148 s）而旧库超时——
  两轮同时运行、旧库那轮受争抢更重；`others\pre.py` 新库超时而旧库 66 s 完成——**用新库独占复跑 92 s 通过**，
  确认是 CPU 争抢，不是回归。其余 23 个两边都超时的，是需要远超 180 s 的大算例（水合物 `prod_v2` 系列、`lab_diss` 系列等）。
- 结果文件：`results/20261231-190436-438720/`；`%TEMP%\zml_rand_dir_check\demo_{new,old}.json`、`demo_ab_*.log`、
  `ver_cmp.py`；验证过的库另存 `%TEMP%\zml_dll_backup_20261231_0212_verified\`。

## 未测试、失败与局限

- 36 个超时 demo 的两轮对照是**同时运行**的，耗时数字不可直接比较，只能比「能否在 180 s 内完成」；`pre.py` 的不一致已用独占复跑排除。
- 23 个两边都超时的 demo 本次仍未跑完（历史记录建议 `--timeout 600`）；它们没有失败迹象，但**不能据此宣称 135 个全部通过**。
- 本记录只覆盖 `3b7a2db36` + `c0e51841` 这套库。回归期间另一会话继续改了源码（归档 `alpha/resources/`）并于 20:52 重建了
  `zml.dll`（`3fff6755…`，导出 8/8、冒烟通过）；那个库及其源码改动**未在本次回归中验证**。
- `zml.so` 的 Linux 构建未做。另发现既有的 Linux 平台问题：g++ 下 `make_trimesh_in_circle` 的 Delaunay 对随机点集返回空
  （与 `crand` 改动无关，用旧头对照结果相同），见 `cpp/CHANGELOG.md` 0.2.12。

## 结论

- 状态：**通过**（verifications 全量 + 新旧逐位对比 + demos 全量 0 失败 + 36 个超时项的新旧对照）
- 是否满足外部行为不变：**是**——52 项 / 506 检查与 12-30、12-31 两个基线逐位相同；demos 无失败，超时项在新旧库上表现一致。
- 后续动作：以后跑全量 demos 用 `--timeout 600`；`alpha/resources` 归档后的库另做回归；Linux 的 Delaunay 问题待单独处理。
