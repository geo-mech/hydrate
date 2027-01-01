# 测试记录：重建 zml.dll 与 zml.so 并核对构建日期

## 基本信息

- 日期时间：2027-01-01 10:37–10:41（Asia/Shanghai）
- 执行者：DeepSeek Harness（GLM-5.4）
- 触发原因：用户准备同步到发布仓，要求检查 `zml.dll`、`zml.so` 是否最新。核对发现两者都早于最新
  C++ 提交，于是从当前源码重建并验证。
- 用户确认：用户原话「看看zml.dll和zml.so是不是最新的。接下来我需要同步到发布仓」。
- 关联改动：重建工作树基于 `7ef6f07df`（zmlx 1.11.7，C++ 0.2.22 `5e2c0be6b`）；二进制被 `.gitignore` 忽略，
  不进入 git。
- 版本与环境：Windows 11 / Python 3.13.2；MSVC v142（14.29）、Boost 1.83 vc142、Eigen 5.0.0；
  WSL Ubuntu-24.04（g++、Boost、Eigen、OpenSSL）。
- 资源设置：构建通过 `start "" /b /low /wait` 以 Idle 优先级启动（批处理内自检打印 `Idle`）；
  WSL 构建在 `nice -n 19` 下执行；两次构建串行，未同时运行。

## 改动与影响

- 核对时间线：最新 C++ 提交 `5e2c0be6b`（07:57:56）改了 `zml/dyn_sys → zml/dyn` 等头文件；
  原 `zml.dll` 构建于 07:54:55（早于该提交）；原 `zml.so` 内嵌日期为 `Dec 30 2026`。
- 用当前源码重建：
  - `zmlx/exts/build.bat` → `zml.dll` 10:37:45，内嵌 `get_time_compile()` 为 `Jan  1 2027, 10:37:10`。
  - `wsl ... nice -n 19 bash build.sh` → `zml.so` 10:39:17，内嵌日期 `Jan  1 2027`。
- 只重建了 `zml.dll` 与 `zml.so`，未改源码。

## 测试范围与命令

| 批次 | 命令 / 操作 | 结果 |
|---|---|---|
| 构建 DLL | `zmlx/exts/build.bat`（Idle） | 成功，退出码 0；37.6 s |
| 构建 SO | `wsl --cd .../zmlx/exts -e nice -n 19 bash build.sh`（Idle） | 成功，退出码 0；88.2 s |
| 加载核对 | Python 导入 `zmlx`，读取 `core.version` 并 ctypes 调用 `get_version` / `get_time_compile` | `zmlx 1.11.7`、`core.version=270101`；DLL 内嵌 `Jan  1 2027, 10:37:10`；SO 内嵌 `Jan  1 2027` |
| 冒烟 | `python -X utf8 tools/smoke_exts.py` | `OK`，退出码 0（含 1D Darcy、frac/fractal/heavy_oil/dsmc、拓扑导出检查） |
| 发布一致性 | `python -X utf8 tools/verification/check_release.py` | PASS 5 / WARN 4 / FAIL 0 |

构建前后 SHA-256：

| 文件 | 构建前 | 构建后 |
|---|---|---|
| `zmlx/exts/zml.dll` | `6B8E25661D34D7684A5E91F0D0A0D86534550B09269F283BBAC23C3A92E64D7F` | `3AFF3EC02F90AE6C7F7FAB4C141DAC393FC7CEF626F9B879230B9043D9377EC6` |
| `zmlx/exts/zml.so` | `43A6BEFDD24D69967B4D3C9C8199F6F0B01783237283372982647E9C8DD27F26` | `01BB986CA59CB15A982F436DAD225ED54C3945381F954DCD31BF783D56F0BA9A` |

## 未测试、失败与局限

- 未运行全量 demos / verifications；仅做了构建、加载、冒烟与发布一致性检查。
- `check_release.py` 的 4 条 WARN 均为既有卫生项（旧导出件、构建副产物、T+H 结果目录、随包文档本机路径）。
- 其余 6 个随包 DLL 未重建：`dsmc/fractal/heavy_oil`（2027-01-01 00:00–00:01）、`frac`（07:21:43）、
  `beta`（2026-12-30 18:17）、`pardiso`（2026-12-30 13:53）；其源码最近改动在 2026-12-31 15:04，
  是否需要在同步前重建待用户决定。`check_release.py` 仍显示 7 个 Windows 库齐全。
- 构建日志：`%TEMP%\zml_rebuild_20270101\build_dll.log`、`build_so.log`、`prio*.txt`（临时，可删）。

## 结论

- 状态：通过（`zml.dll` / `zml.so` 已为当前 0.2.22 源码重建并通过加载与冒烟）。
- 是否满足外部行为不变：本次只重建二进制，未改源码；既有冒烟通过。
- 后续动作：可同步发布仓；是否一并重建其余 6 个 DLL 待用户决定。
