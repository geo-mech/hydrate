# 交接说明 · TOUGH+HYDRATE 基准复刻（随包验证目录）

[验证图册](../ReadMe.md) · [15 例对照与曲线](README.md) · [井口收支](README.md#井口收支复核)

> **2026-12-27 复核** 试算过程记录保留旧数值。当前数据和限制见 [井口收支复核](README.md#井口收支复核)。3Qp 已改为 25 s，井例按流动后各相热容混合。动力学拒步不写回，掩码外与盐、冰的温度保持原值。以下为历史记录。

> **迁入 zmlx 包内（2026-12-26 晚，v1.10.15，张老师要求）**　本目录已由
> `tools/verification/tough_hydrate/` 移到 `zmlx/verifications/tough_hydrate/`，
> 随 `zmlx` 包发布；脚本内容与结果不变，文档里的相对路径已同步。它**不接入**
> `python -m zmlx.verifications` 的 52 个判据算例（`_catalog.py`），仍用本目录自己的
> 入口（`run_all.py` / `run_kinetic.py` / `run_wells.py` / `summarize_all.py`）。
> ⚠️ 因目录现在位于 `projects/zml/zmlx/` 之内，**改本目录也要按 `GIT.md` §1.1
> 升版本号并写 CHANGELOG**（§1 表格已更新）。

> **性能（2026-12-26 晚，v1.10.15）**：`z_therm` / `z_cap4` 已向量化（`tfc.as_numpy` 批量读写；
> 面-单元邻接与初始 `g_heat` 首次调用缓存；`solid_buffer` 用 `core.dll` 裸 ctypes；
> `inventory()` 批量读）。同网格同 `dt=1 s` 单步：2500/5000/10000 格 290.8/584.8/1163.3 →
> 15.1/26.5/49.0 ms（T+H 为 65.6/136.0/271.8 ms）；2D 全量 350.9 → 17.2 s，数值等价
> （公式与 4 步状态逐位一致，全量 z 差 1.3e-7）。详见 README「单步性能与外部更新器向量化」。
> **时间步长/策略对照（2026-12-26 晚，v1.10.15）**：`TIME_STEP_STUDY.md` —— 1T/1Pk/2Qp/2D 的
> T+H `dtmax` 扫描与 zmlx `dtmax`/`dt_next`/`check_dt` 策略的步数/耗时/终值；同 dtmax 下小网格
> T+H 每步更快（0.15–0.5 ms vs 2.6–6 ms）、2D 上 zmlx 快 4–5 倍；zmlx 对大步长更敏感
> （1Pk dt≥600 偏差 −17%~−47%、2D dt≥30000 +55%、2Qp dt≥200 发散）——原验证 dt 上限是必要的。
> **发散机理追查（2026-12-27，v1.10.15，`TIME_STEP_STUDY.md` §9）**：2Qp 真发散（阈值
> dt≈140 s）＝定流量井体积汇 + 瞬时平衡反应在极小井格（τ=ρV_pore/Q≈24 s）上的算子分裂
> 不稳定（关反应/速率减半即稳；zmlx 原生 `dt_next` 会压到 ~1.3 s/步）；2D dt≥3000 s 偏差
> ＝流动 CFL>1（关反应对照：温度场不变，流动/井已失真，产水 3.3×）；1Pk 大步长负偏＝
> 动力学算子反应子步的“封闭格”局部反馈过度自抑制（CFL<0.3；关任一反馈则全部分解）。
> 另发现 `check_dt` 只缩流动 dt、整步时间/传热/反应不缩（固定 dt 循环不要依赖，PLAN
> T-20261227-01）。2Qp/3Qp 的 +12~20% 确为模型差异（dt 50/100/120 结果一致；3Qp dt=50
> 仍 +18%）。
> **VB 残差追查（2026-12-27，v1.10.15）**：新增 `z_vb_trace.py` + `vb_ref_trace.json`（T+H 随包
> 输出 26 个打印时刻 × 11 格单元表，末态与 `refs.json` 逐项相等）。第 2 格残差分成三段：中段
> 1.2e4–3e5 s 全柱无游离气、水合物再生成时第 1 格 S_H 0.479 vs 0.502（dt 15/5 s 相同）⇒ 缺溶解态
> CH4 分支（T-20261226-04）；末段 4.6e5 s 后解离前缘推进，dt 15→5 s 把第 2 格残差减半（S_H
> +0.033→+0.025、T +0.036→+0.016 K、p +8.7→+4.1 kPa，178,431 步），前段 t≤4095 s 两档完全一致；
> 内部 4–10 格 S_G +0.011/S_A −0.009 与步长无关（模型差异）。另核对两项物性口径：CH4 粘度应改
> T+H 的 Quinones 式（现经验式偏高 10–12%，按源码移植与输出四位吻合）；水合物密度 T+H 用 Ballard
> 式 914.4–916.1 kg/m³，zmlx 常数 919.7 偏高 0.58%（核心 `zmlx/fluids/ch4_hydrate_th.py` 的公式
> 有两处错：22.712 应为 22.7712、写成倒数）。单例试算见 README，已登记 PLAN `T-20261227-07`
> （追查条目 `T-20261227-06`），未改默认。§7 第 1、2 条（3T/VB 近边界残差）的状态以上述与 README 为准。

> **第六阶段更新（2026-12-27，DeepSeek）**　15 个随包算例已全部有 zmlx 复算结果：
> 6 个平衡（第五阶段，−3.06%~+1.00%）+ 5 个动力学（1Tk −5.77%、1Pk −2.36%、1TbSk −1.00%、
> 1TbSk2 −0.89%、VBk −0.75%）+ 4 个定流量井（2Qp +17.09%、3Qp +19.81%、3Qpk +16.36%、
> 2D +2.97%）。新增入口 `run_kinetic.py` / `run_wells.py` / `summarize_all.py`；新增实现
> `z_kinetic.py`（T+H 动力学专用算子，逐格隐式二分）、`z_well.py`（定流量井外部算子：v0 体积汇 +
> 质量恢复 + 显热输运）、`z_2Qp.py` / `z_2D.py`（径向/2D 网格与建模）。`refs.json`/`history.csv`
> 补齐 9 个新算例参考与 4 份几何。**完整用法、配置、复算结果、加密参考对照和剩余偏差分析以
> [README.md](README.md) 的「第六阶段」一节为准**（1Tk/1Pk 对加密 T+H 参考分别 −1.00%/−0.18%；
> VBk 的边界经官方输出核对为常数 P=2.7 MPa、T=1.0 ℃，不是瞬态表；井例共同 +12%~+19% 的
> 系统性偏高及已排除/未排除的原因见该节）。单元测试 13 项通过（`python -m unittest`，约 4 s）。
> 提交范围仍只含本目录；`results/` 不入库（用 `summarize_all.py` 可重生成总表）。
> **算子迁入**（2026-12-26 晚，v1.10.15，张老师要求）：`THKineticOperator` 已移到
> `zmlx/operators/hydrate_kinetic.py`（改名 `HydrateKineticOperator`，自包含验证在
> `zmlx/demos/operators/test_hydrate_kinetic.py`）；本目录 `z_kinetic.py` 改为转发兼容层，
> 结果不变。后续调整在 zmlx 包内进行。

> **第五阶段更新（2026-12-26 晚，Codex 起草，续作收尾）**　当前用法、配置、数据、残差与复算命令以 [README.md](README.md) 为准。
> 下文 §0–9 保留第三阶段交接记录；第三阶段之后的改动（第四、五阶段）都在 README 与本节说明里。
> - **方法**：`run_all.advance` 调 `tfc.iterate`，对齐 466 个参考时刻、81 个活动单元；终点取参考输出秒数
>   （1TbS 28453200 s、VB 884000 s）。参考数据为 `refs.json`、`history.csv`、`ice_steps.json`
>   （最后者由 `refine_ice.py` 用本机 T+H 生成，是 1P_ice 加密早期步长的对照，未改原参考）。
> - **物理**：1T/1P/1P_ice/VB 共用 `z_column.add_column_transport`（流动前面驱动压差设为两相流度加权
>   `fw·Δ(Pw−Pg)`，毛管交换后按净水质量通量隐式迎风更新水温），并启用 EPM2 `gr`、等体积毛管交换
>   （`z_cap4`，气相相渗分母 0.88）；1T/1P/1TbS/VB 用 T+H 近似物性；1TbS 用盐摩尔分数温降 + 整液相携盐；
>   1P_ice 冰相变取 273.16 K、潜热 333.5 kJ/kg；3T 用 CONNE 几何、INDOM 初始 9.11 MPa/SH 0.50、
>   `dist=0.001 m`。新增文件：`z_compare.py`（第四阶段）、`z_column.py`、`refine_ice.py`、
>   `ice_steps.json`、`plot_results.py`、`test_verification.py`。
> - **结果**（默认步长上限 1T 10 s / 1P 15 s / 1P_ice 120 s / 3T 5 s / 1TbS 1200 s / VB 15 s，
>   六例约 15 分钟）：1T −0.69%、1P +1.00%、1P_ice −0.26%（对加密到 0.0625 s 的 T+H，冰 RMSE 0.010、
>   早期释放 RMSE 0.25 kg）、1TbS −1.11%、3T −3.06%、VB −0.11%。单元测试 7 项通过。
> - **优先排查**：3T 压力场与首格温度（2 s 上限复核：首格 8.183 ℃ 趋近参考，但压力最大仍 103 kPa
>   在第 17 格，残差不只来自步长）、1P_ice 冻结/解离/融冰时序与相变热、VB 第 2 格残差；
>   定流量井 3 例与动力学 6 例仍未开始。

> 2026-12-26 写。给接手继续做的下一个 agent。
> **如果就在这台电脑上接手：先看 §2.1「本机路径速查」**（仓库、外部参考、Python、本地日志的绝对路径）。
> 本目录是**验证测试**，不是生产代码：**不改 `zml/` 内核、不改 `zmlx/` 的默认物性/默认参数/公共 API**
> （唯一已迁入核心的例外是 `zmlx/operators/hydrate_kinetic.py`，见上）。

## 0. 第三阶段记录

用 `zmlx` 复刻 TOUGH+HYDRATE（T+H）v1.5 的 15 个随包算例：**6 个平衡算例已实现**（1T、1P、1P_ice、
1TbS、3T、VB），累计量相对误差 −8.4% ~ +1.7%；**剩 9 个未做**：3 个定质量流量井算例
（2Qp、3Qp、2D）+ 6 个动力学算例（1Tk、1Pk、1TbSk、1TbSk2、3Qpk、VBk）。T+H 的参考输出
（全部 15 个）已经在本机外部目录里，不需要重新装 T+H。

### 0.1 15 个算例总览

| 算例 | 机理/模型 | 网格与初边值要点 | 状态 |
|---|---|---|---|
| Test_1T | 热激·平衡 | 1D 10 格（1 m 柱），P=4 MPa、T=1.2 ℃、SH=0.5，x=0 处 45 ℃ 温水边界 | ✅ +1.66% |
| Test_1P | 降压·平衡 | 同 1T，边界 2.7 MPa、1 ℃；初温 7.2 ℃（`PARAM` 实际值，手册写 1 ℃） | ✅ −1.05% |
| Test_1P_ice | 降压带冰·平衡 | 同 1P，边界 0.5 MPa（低于四相点，经历结冰→水合物耗尽→冰融化） | ✅ −0.21% |
| Test_1TbS | 含 NaCl 生成·平衡 | 1D，P=4 MPa、T=8.5 ℃、盐 1e-3，左边界域 2 不透水、右边界域 1 恒压；Cold 端 1.2 ℃ | ✅ −1.06%（329.3 d） |
| Test_3T | 径向热激·平衡 | 柱坐标 32 格（r≈10 m），初态 P=9.91 MPa、SH=0.7、T=12 ℃；内边界 4.51 MPa、45 ℃ | ✅ −3.22% |
| Test_VB | 1D 降压·瞬态边界·平衡 | 1D 柱，内边界 P/T 按表随时间变（3.5→2.7 MPa，2→1 ℃） | ✅ −8.38% |
| Test_1Tk | 热激·**动力学** | 同 1T，`NumCom/NumEqu`=3/4 | ○ |
| Test_1Pk | 降压·**动力学** | 同 1P | ○ |
| Test_1TbSk | 含盐生成·**动力学** | 同 1TbS，动力学 | ○ |
| Test_1TbSk2 | 含盐生成·**动力学** | 同 1TbSk，初温 4.5 ℃（`NumCom`=4、`NumEqu`=5），生成更快约为 8.5 ℃ 的 1.8 倍 | ○ |
| Test_2Qp | 径向单井降压·平衡·**定流量井** | 柱坐标 3+30+1 格、Rmax=500.1 m；P=9.8 MPa、T=12.5 ℃、SH=0.5；井 1 kg/s | ○ |
| Test_3Qp | 径向单井+加热·平衡·**定流量井** | 同 2Qp 网格；P=9.51 MPa、T=12.5 ℃、SG=0.3、SA=0.3、SH=0.4；井 0.3 kg/s + 6 kW | ○ |
| Test_3Qpk | 同 3Qp 的**动力学**对照 | 同 3Qp | ○ |
| Test_2D | 2D 平面降压·平衡·**定流量井** | 50×50=2500 格，50 m×50 m×10 m；P 为 12.5 ℃ 平衡压、SG=0.1、SA=0.3、SH=0.6；井 0.1 kg/s，10 天 | ○ |
| Test_VBk | 瞬态边界·**动力学** | 同 VB，仅 T 随时间变化；渗透率 2.96e-14 | ○ |

（✅ = 已实现并有 `run_all.py` 对照；○ = 待做。以各自输入文件为准，手册与输入不一致处见 `REPORT.md` §1。）

## 1. 边界与硬规则

| 规则 | 说明 |
|---|---|
| 只改本目录、不改默认行为 | 缺的物理（毛管、EPM#2、物性、导热、T+H 相平衡）全部用**公开扩展点**在本目录内补：外部 `FluDef`、`tfc.iterate(opt_iter=dict(diffusions=[...], cond_updaters=[...]))`、`gr` 曲线、反应 dict 覆盖 `p2t`/`heat`。**不改 `zmlx/` 的默认物性、默认参数与公共 API**；算子 `zmlx/operators/hydrate_kinetic.py` 已在 v1.10.15 迁入（见 `operators/TODO.md`），后续动核心要走仓库根 `PLAN.md` 登记 |
| 提交范围 | 只 add 本目录 `zmlx/verifications/tough_hydrate/` 与自己在包内改的文件（如 `zmlx/verifications/ReadMe.md`、`zmlx/operators/*`、`pyproject.toml`、`zmlx/__init__.py`、`zmlx/data/CHANGELOG.md`、`PLAN.md`）。工作区多人共用，先 `git status` 看清别人的改动，**别人的文件不要 `git add`** |
| 版本号 / CHANGELOG | 本目录在 `projects/zml/zmlx/` 之内 ⇒ 改动按 `projects/zml/GIT.md` §1.1 走完整流程：**升 patch 版本号（`pyproject.toml` 与 `zmlx/__init__.py` 同步）+ 在 `zmlx/data/CHANGELOG.md` 顶部新增一条** |
| Git | **永不 `git push`**；多行提交描述用 `git commit -F <文件>`（PowerShell 的 `-m` 会吃掉换行） |
| 临时产物 | 放本目录 `results/`（已 gitignore）或系统临时目录，别提交原始 T+H 输出/可执行文件 |

## 2. 参考资源与本机路径（外部目录只读）

### 2.1 本机路径速查（如果接手 agent 就在这台电脑上，先按这里找）

> 以下路径 2026-12-26 确认存在；**只读**，不要改这两个外部目录。需要新实验就在本目录 `results\`
> 或系统临时目录新建。若某路径不存在，说明不在同一台机器上，按 2.2 末尾的说明重建。

| 用途 | 绝对路径 | 备注 |
|---|---|---|
| 仓库根（含 C++ `zml/`、`PLAN.md`） | `C:\Users\zhaob\OneDrive\MyProjects\zml` | 工作流权威在根 `AGENTS.md`「工作流」节 |
| 工作区（`zmlx/`、`tools/`） | `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml` | 命令都在这里跑；本目录相对路径 `zmlx\verifications\tough_hydrate` |
| 本目录 | `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\zmlx\verifications\tough_hydrate` | 交接文档与代码（git 跟踪） |
| 当日流水日志（本地，不在 git） | `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\.workbuddy\memory\2026-12-26.md` | 三轮复刻的详细实验过程（约 25 KB） |
| 项目长期记忆（本地，不在 git） | `C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml\.workbuddy\memory\MEMORY.md` | 末尾有本验证目录的索引；同工作区新会话会自动注入 |
| 上一轮对话记录（本地，不在仓库） | `C:\Users\zhaob\.workbuddy\projects\c-Users-zhaob-OneDrive-MyProjects-zml-projects-zml\226f2da1-6e88-46c8-9fcd-49302fad900a.jsonl` | 要查原始推理细节时看；一般读本文件足够 |
| T+H 编译/源码工作区 | `C:\Users\zhaob\Desktop\TOUGH-Hydrate` | `build\TH.exe`、`extracted\Sample_T+H`（15 算例输入+官方输出）、`extracted\Source_T+H`、`extracted\Source_Core`、`extracted\Executable_T+H`（官方 exe）、`docs\*.md`（手册全文）、`report\TOUGH-Hydrate_v1.5_环境配置与算例验证报告.md` |
| 复刻外部目录 | `D:\AI_Workspace\zml\hydrate_bench` | `ref\`（`TH.exe`、`inputs\`、`runs\<case>\`、`ablations\`）、`scripts\`（全部开发脚本）、`results\`（实验日志、`figs\compare_profiles.png`）、`cases\`（空） |
| Python | `D:\WinPython\WPy64-31520\python\python.exe` | 3.15.2，含 numpy/scipy/matplotlib/PyQt6，能加载 zmlx 内核 DLL；`OMP_NUM_THREADS=1` |
| 临时脚本/中间产物 | `D:\AI_Workspace\zml\` | 别放在 OneDrive 工作区里 |

**最快的上手动作**：`cd C:\Users\zhaob\OneDrive\MyProjects\zml\projects\zml` →
读本文件 → `OMP_NUM_THREADS=1 D:\WinPython\WPy64-31520\python\python.exe zmlx\verifications\tough_hydrate\run_all.py 1T`
（约 4 s，确认环境可用；全部 6 个约 3 分钟）。

### 2.2 外部目录内容明细

| 路径 | 内容 |
|---|---|
| `C:\Users\zhaob\Desktop\TOUGH-Hydrate\` | 另一个 agent 搭的 T+H 编译/验证工作区 |
| └ `build\TH.exe` | 本机 gfortran 编译的 T+H v1.5；运行方式 `TH.exe < Test_XX > stdout.txt`（单算例 1~6 s） |
| └ `extracted\Sample_T+H\` | 15 个算例输入 + 官方参考输出（`Hydrate_Status_*`、`Test_*.out` 等） |
| └ `extracted\Source_T+H\`、`extracted\Source_Core\` | T+H Fortran 源码，**物理公式以源码为准**（手册与输入有几处不一致，见 `REPORT.md`） |
| └ `docs\T+H_Manual_v1.5s.md`、`docs\T+C_Manual_v1.5s.md` | 手册的 Markdown 全文（可 grep） |
| `D:\AI_Workspace\zml\hydrate_bench\` | 本工作的外部临时目录（开发期脚本、实验日志都在这里） |
| └ `ref\TH.exe`、`ref\inputs\Test_*` | 参考可执行文件与 15 个输入 |
| └ `ref\runs\<case>\stdout.txt`、`Hydrate_Status` | **全部 15 个算例**的参考运行输出（后续 9 个算例的参考值从这里提取） |
| └ `ref\ablations\` | 消融实验（`__no_pc`、`__dt*`、`__kdry*`），用于判断某个物理项的影响 |
| └ `scripts\` | 开发期全部脚本，含实验脚本 `exp_*.py`、`ablate_th.py`、`ref_run.py`、`parse` 参考输出的旧工具 |
| └ `results\` | 外部阶段的实验日志（`exp_*.log`、`z_3T*.log`）、`figs/compare_profiles.png`、`summary.json`、`stage3_summary.json`、`REPORT.md` |

> ⚠️ 这两个外部目录**只在本机**，不在 git 仓库里；`refs.json` 是随仓库走的唯一参考数据。
> 换机器后若缺外部目录：6 个已实现算例仍可凭 `refs.json` 复算；要做剩余 9 个算例，需要重新准备
> T+H 可执行文件与 15 个随包输入/输出（来源：官方 T+H v1.5 包，或本机 `C:\Users\zhaob\Desktop\TOUGH-Hydrate`）。

- Python：`D:/WinPython/WPy64-31520/python/python.exe`（3.15.2，含 numpy/scipy/matplotlib/PyQt6，能加载 zmlx 内核 DLL）。
  运行时设 `OMP_NUM_THREADS=1`（单线程稳定可复现、避免线程过订阅拖慢）。
- **`refs.json`** 是仓库内的自包含参考数据：6 个算例的 T+H 终态标量（`status_final`）、终态剖面
  （`profile`，字段 `name/p/T/sh/sa/sg/si`）与 `geometry_Test_3T`（从 ELEME/CONNE 提取的网格几何）。
  **不含** T+H 可执行文件或原始输入输出。新增算例时从 `ref/runs/<case>/` 提取后追加即可；
  原始解析代码见外部 `D:\AI_Workspace\zml\hydrate_bench\scripts\z_common.py`（`read_hydrate_status`
  读 `Hydrate_Status`；`parse_th_final_1d` 取 `stdout.txt` 里**最后一张** `ELEM   INDEX    Pressure`
  表，列顺序 `P, T, S_Hyd, S_Aqu, S_Gas, S_Ice, ...`，`X_Inhib` 是第 10 个浮点数，索引 9）。
  本目录的 `z_common.parse_th_final_1d` 只从 `refs.json` 读已提取好的 `profile`。

## 3. 本目录结构与依赖

```
zmlx/verifications/tough_hydrate/
├─ run_all.py            入口：跑 6 个算例、对照 refs.json、写 results/summary.json
├─ refs.json             参考数据（见上）
├─ README.md / REPORT.md / stage3_summary.json   用法、三阶段过程记录、第三阶段汇总
├─ z_common.py           路径（ROOT、把 projects/zml 加进 sys.path）、读 refs.json
├─ 算例脚本
│   ├─ z_1T.py           Test_1T（build(dt_max, gr_crit, gr_n, th_fluid, no_gr, ...)）
│   ├─ z_1P.py           Test_1P；传 p_b=0.5e6 即 Test_1P_ice
│   ├─ z_1TbS.py         Test_1TbS（含 NaCl、生成水合物、左边界不透水）
│   ├─ z_3T_exact.py     Test_3T（几何取自 refs.json 的 geometry_Test_3T）
│   └─ z_VB.py           Test_VB（瞬态 P/T 左边界）
└─ 外部物理/辅助
    ├─ z_th.py           T+H 精确相平衡 Pe(T)（分段多项式）+ 解离热；patch_reaction(kwargs)
    ├─ z_fluid.py        T+H 物性 FluDef：IAPWS-97 水密度 + Vogel 水粘度 + PR 甲烷密度
    ├─ z_cap4.py         T+H 毛管（自由孔隙饱和度 van Genuchten），经 model.diffusion 等体积水/气交换（已向量化）
    ├─ z_therm.py        MOP(10)=0 饱和导热系数，经缩放 face/cell g_heat 实现（已向量化）
    ├─ z_cond.py         EPM#2 逐面调和导流（备选，3T 实测不如内核 gr；保留备查）
    ├─ z_drive.py        solve()/make_opts()：把 cap/therm/epm 更新器装进 tfc.solve 的 opt_iter
    ├─ z_mesh.py         解析 ELEME/CONNE 构造 SeepageMesh（仅 3T 在用，几何已存 refs.json）
    └─ z_common.py
```

扩展点与实现的对应关系（**不要改内核**，就靠这五个口子）：

| T+H 机制 | zmlx 扩展点 | 实现 |
|---|---|---|
| 相平衡 Pe(T)、解离热 | `hydrate.create_kwargs()['reactions'][0]` 的 `p2t` / `heat` | `z_th.patch_reaction(kwargs)` |
| 水/甲烷物性表 | `create_kwargs(ch4_def=..., h2o_def=...)`（`FluDef`） | `z_fluid.create_h2o_th()/create_ch4_th()`，由 `z_*` 的 `th_fluid=True` 启用 |
| EPM#2 渗透率折减 | `create_kwargs(gr=create_krf(faic=0.05, n=3.0))` | 算例脚本 `gr_crit=0.05, gr_n=3.0` |
| 毛管压力 | `tfc.iterate(opt_iter=dict(diffusions=[upd]))`，`upd(model, dt)` 内调 `model.diffusion(...)` | `z_cap4.capillary_diffusion_kernel` |
| 饱和导热系数 | `opt_iter=dict(cond_updaters=[upd])`，`upd(model)` | `z_therm.update_heat_cond` |
| 精确径向网格 | 直接构造 `SeepageMesh`（注意 `tfc.create` 的 face `cond` 由几何算） | `z_mesh.build_mesh` + `refs.json` 几何 |
| 瞬态 P/T 边界 | `cond_updaters` 每步改边界单元 `v0`（`p=(v-v0)/k`）与温度 | `z_VB.boundary_updater(m)` |

## 4. 运行与复算

在 `projects/zml/` 下：

```powershell
$env:OMP_NUM_THREADS = "1"
python zmlx/verifications/tough_hydrate/run_all.py             # 全部 6 个，约 3 分钟
python zmlx/verifications/tough_hydrate/run_all.py 1T 1P 3T    # 只跑选定算例
python zmlx/verifications/tough_hydrate/run_all.py --list
```

结果写到 `results/summary.json`（已 gitignore）。**当前结果**（与 `stage3_summary.json` 一致，1TbS 为 329.3 d 终值）：

| 算例 | 最佳配置 | zmlx / T+H | 相对误差 | T RMSE (K) | S_H RMSE |
|---|---|---|---|---|---|
| Test_1T | 精确 Pe + TH 相渗，dt≤100 s | 12.837 / 12.628 kg CH₄ | +1.66% | 0.464 | 0.015 |
| Test_1P | TH 物性 + EPM2 gr + z_cap4，dt=120 s | 8.708 / 8.800 kg CH₄ | −1.05% | 0.035 | 0.0455 |
| Test_1P_ice | EPM2 gr + z_cap4，dt=120 s | 17.809 / 17.847 kg CH₄ | −0.21% | 0.085 | 0 |
| Test_1TbS | EPM2 gr + z_cap4 + z_therm + TH 物性，dt=1200 s，到 329.3 d | 110.57 / 111.76 kg 水合物 | −1.06% | — | — |
| Test_3T | CONNE 精确径向网格 + TH Pe + EPM2 gr，dt≤1e4 | 4.075e4 / 4.210e4 kg CH₄ | −3.22% | 0.752 | 0.0031 |
| Test_VB | TH 物性 + EPM2 gr + 瞬态 P/T 边界（无毛管） | 5.361 / 5.852 kg CH₄ | −8.38% | 0.045 | 0.0803 |

注：1TbS 只有总量——`run_all.py` 未算其剖面的 RMSE；剖面状态见 §7 未闭合问题。

## 5. 复刻方法（已验证有效的流程）

1. **读 T+H 输入**（`ref/inputs/Test_XX`）：`PARAM`（时间控制/最大步）、`ROCKS`（两行：材料 + `CritSat/PermExpon`）、
   `HYDRATE`、`RPCAP`（相渗与毛管类型，type 9 / CASE(7)）、`GENER`（井/热源/定压边界）、`ELEME`/`CONNE`
   （网格与连接，**`[15:20]` 是材料域编号，决定该格是否透水**）、`INCON`/`INDOM`。必要时看 T+H 源码
   里该选项的实际分支（`MOP(8)` 对应 EPM 选项，`MOP(10)` 对应导热系数，`MOP(11)` 对应界面权重）。
2. **建网格与初边值**：1D/2D 用 `create_cube` 加边界格（边界格用大孔隙 + 大 `denc` 当恒压热库）；
   径向/非结构网格用 `z_mesh` 从 `ELEME/CONNE` 直接建，否则几何差 1.7 倍（见 §6.4）。
3. **先跑通"无毛管、默认参数"再逐项加机制**，每加一项记录（T RMSE、S_H RMSE、累计产气）。判断某项是否
   真正有用靠 **T+H 消融**（改输入用 `TH.exe` 重跑很便宜）与 zmlx 侧开关（`th_fluid`、`gr_crit`、`cap_kw`、
   `therm_kw`）。T+H 输入是**固定列宽**，改字段要按列切（例见外部 `scripts/ablate_th.py` 与 `ref/ablations/`）：
   - **关毛管**：把 `RPCAP` 块里的毛管类型字段改成 0（或整块删除，保留相渗）；
   - **`ROCKS` 第一行**（`A5,I5,9E10.4`）：`[0:5]` 材料名、`[5:10]` 附加行数（2 行即含第二行）、
     `[10:20]` 颗粒密度、`[20:30]` 孔隙度、`[30:40]/[40:50]/[50:60]` 三方向渗透率、`[60:70]` 水饱和导热系数、
     `[70:80]` 比热；
   - **`ROCKS` 第二行**（`11E10.4`）：第 1 压缩系数、第 2 膨胀系数、第 3（`[20:30]`）`k_dry`、第 4 迂曲度、
     第 5 Klinkenberg、第 6 有机碳、第 7（`[60:70]`）`CritSat`、第 8（`[70:80]`）`PermExpon`；
   - **`PARAM` 第二行**：`[0:10]` `TimeOrigin`、`[10:20]` `SimulationTimeEnd`、`[20:30]` `InitialTimeStep`、
     `[30:40]` `MaxTimeStep`（10.4E 格式）、`[40:50]` 跟踪单元名、`[50:60]` 重力；第一行 `[0:10]` 的
     `Max_NumTimeSteps` 是最大步数（`3 080` → 改成 `3 999` 放开步数限制）。
4. **时间步必须受控**：`tfc.iterate` 是流动→传热→反应算子分裂，`tfc.solve` 自适应大跨步会明显偏差（§6.2）。
   算例脚本通过 `dt_max` 传进 `create_kwargs`，再由 `z_drive.solve(..., dt_max=...)` 限制。
5. **剖面误差指标**：`parse_th_final_1d(case)` 取 T+H 终态剖面，与 zmlx 各格终态 `T/s_hyd` 算 RMSE。
   注意 1T 的边界格（`A00 0`）不算在内；`z_1P.profile` 已按组分体积把 `sh/si/sw/sg` 拆开。

## 6. 踩过的坑与判据（按时间顺序，含失败尝试）

### 6.1 相平衡曲线与解离热（影响最大）
- zmlx 默认 `reactions/ch4_hydrate.py` 的 `vt/vp` 表在 0~12 ℃ 比 T+H 源码 `Hydrate_Equilibrium_Pressure`
  高 2~3%（Teq 低 0.15~0.35 K）：2.7 MPa 下 zmlx `Teq=0.117 ℃`，T+H `0.432 ℃`。1P 会多分解 5~10%。
- 解法：`z_th.py` 按 `T_Hydrate_Properties.f90` 的 A/B/C 分段多项式逐项移植（含 271.5/272/274.5/275 K 的
  过渡段），解离热用 `Hydrate_Dissociation_Heat(T)=33.72995*(13521-4.02T)` ≈ 419 kJ/kg（zmlx 默认 437）。
- 效果：1P 收敛后释放 8.686 kg，T+H **关掉毛管**的消融结果 8.685 kg（修复前 9.375 kg）。**这是后面所有
  算例的前提**——先对齐无毛管消融，再加毛管。

### 6.2 时间步 / 算子分裂（被低估）
- 1P 对 dt 极敏感：dt=7200→5.89 kg，600→7.77，120→8.69，T+H 8.80 kg；T+H 改 `MaxTimeStep` 消融显示
  其 10 d 解已收敛（8.805~8.818）。所以**小算例 dt≤120 s、热激 1T dt≤100 s、1TbS dt=1200 s、3T dt≤1e4**。
- 后果：1P 10 天 = 7200 步 ≈ 20 s；1TbS 跑到 329 天要几分钟（所以放后台跑）。别用 `tfc.solve` 默认步长
  去对比 T+H。

### 6.3 边界单元的介质域（1TbS）
- `ELEME[15:20]` 是材料域编号：`Test_1TbS` 左边界 `A00 0` 是域 2（`BOUND`，perm=0，不透水只导热），
  而 `Test_1T` 的左边界是域 1（恒压透水）。弄反的后果：冷端被大水库灌水、盐不浓缩、生成量差很远。
- `z_1TbS.py` 用 `left_impermeable`（把左边界面的 `cond` 置 0 或 `perm` 保真）处理。
- 另：`z_1TbS` 的右边界 `A0011` 是域 1（恒压补水补气），用大孔隙边界格实现。

### 6.4 径向网格必须逐连接对齐 CONNE
- `zmlx` 的 `create_cylinder` 用中心半径缩放面面积、中心距当连接长度；T+H 的 `CONNE` 直接给 `D1/D2/Area`
  （3T 首层 0.05916 m vs 0.035 m，差 1.7 倍）。用 `z_mesh.build_mesh` 按 `ELEME/CONNE` 建 `SeepageMesh`，
  3T 累计释放从 +65% 降到 +18.6%（再加后续机制到 −3.2%）。
- 3T 的几何已存进 `refs.json`（`geometry_Test_3T`）。**新算例（2Qp、2D 等径向/平面）照同样方式先提取几何**，
  不要用 `create_cylinder`/`create_cube` 近似；2D 是 50×50 均匀网格（`ELEME` 可直接解析或按 CONNE 长度建）。

### 6.5 EPM #2 渗透率折减（MOP(8) 全部非 0）
- `T_Hydrate_EOS.f90`：`CO=((1-S_solid-CritSat)/(1-CritSat))^PermExpon`，`ROCKS` 第二行给出
  `CritSat=0.05`、`PermExpon=3.0`；`MOP(8)=4/2` 时 `k_face` 用 `MOP(11)=2` 的调和加权
  `wt1=d2/(d1+d2)`，**Dirichlet 边界连接按内部单元流度**；`MOP(8)=2` 时毛管压力还要乘
  `sqrt((1-S_solid)/CO)`（`z_cap4` 的 `mop8_scaling=True`；3T 用）。
- zmlx 默认 `gr` 是 `create_krf(faic=0.2, n=2)` —— 与 T+H 不同。换成 `create_krf(faic=0.05, n=3.0)`
  （即 `gr_crit=0.05, gr_n=3.0`）后：**3T 从 +18.6% → −3.2%，S_H RMSE 0.003**。
- 失败尝试：`z_cond.py` 在外层逐面重写 `face.cond`（调和加权 + `g0` 基准）在 3T 反而 +10.6%，说明其
  距离权重/边界连接细节与内核 `gr` 的内部实现不一致（而且 `f.cond` 在后续迭代可能被 `gr` 覆盖）。结论：
  **用内核 `gr`，不要用 `z_cond`**；`z_cond.py` 只留备查。

### 6.6 毛管压力：试了四种，只有 z_cap4 可用
- 目标：T+H 的 `Capillary_Pressure_2Phase_V` CASE(7) van Genuchten，输入 **自由孔隙水饱和度**
  `S_aqu_adj = V_liq/(V_liq+V_gas)`（不含固体）；参数 `lam=0.45, sirA=0.11, P0=1/inv_p0`
  （1P/1T/1TbS 的 `inv_p0=8e-5`，3T 是 `5e-5`），`Pmax=1e6, Smax=1.0`。**MOP(8)=4 时 Pc 不再乘系数**，
  只是相渗也用 `S_aqu_adj`。
- 失败 ①：`tfc._cap`（现成的 `add_setting`/`iterate_1` 接口，底子也是 `model.diffusion`）：给 1P 装上后
  结果几乎不变（实测），具体是饱和度口径、导流串联还是设置生效时机的原因未再深究——直接改用 `z_cap4`
  自行算 `ls0/k/g` 并调 `model.diffusion`。
- 失败 ②：`z_cap2`（外部显式搬水，用 `V_liq/V_pore(含固体)`）对 1P 有效但 1TbS 把气挤掉。
- 失败 ③：`z_cap3`（按水相单边势 `P_l=P-Pc` 显式搬液相质量）——被单元孔隙柔度 `k≈3e-10 m³/Pa` 放大，
  压力冲击 + 棋盘振荡，加柔度限幅也只能收敛到很弱的置换。
- **可用方案 `z_cap4.py`**：作为 `tfc.iterate(diffusions=[...])` 的更新器，在**固体已弹出**（单元只剩 gas(0)/liq(1)）
  时算 `S_a_adj`、Pc、`kr`，交换导流 `g = 1/(1/gw + 1/gg)`，`gw=cond·krw/μw`，然后调 kernel
  `model.diffusion(dt, fid_liq, fid_gas, ps0, pk, pg, ds_max)`。kernel 做**等体积反向交换**（每格总流体
  体积不变，隐式稳定）。边界大孔隙格（`vtot > 1e3*median`）在交换里用内部格的流度镜像（允许水从边界进、
  气从边界出）。默认 `ds_max=0.2`，每步 `n_sub=1`。
- 已知结构近似：T+H 毛细驱动允许改变单元总流体体积，而 `diffusion` 强制等体积。它在 6 个算例上总量都对到
  ±3% 内，但 1TbS 的剖面/盐度、VB 近边界残余压差可能与此有关（§7）。若下一步要改，需要稳定的小步长
  单相势方案，或改内核驱动压，后者按规则要先登记 PLAN 并由用户拍板。

### 6.7 物性表 `z_fluid.py`（外部 FluDef）
- 水密度：IAPWS-97 区域 1（T+H `T_H2O_Properties.f90` 的 34 项系数），与 T+H 输出一致。
- 水粘度：T+H 输出 0.44 ℃ 为 `1.7632e-3 Pa·s`，zmlx 内置公式 `1.485e-3`（低 16%）。T+H 源码里的
  IAPWS-2008 `Hij` 逐项实现与它自己的输出差 2~4 倍（**原因未查清**），因此改用 Vogel 方程（0~50 ℃ 与
  T+H 输出偏差 <0.5%）。
- CH4 密度：Peng-Robinson（`Tc=190.56 K, Pc=4.600155e6 Pa, ω=0.011, M=0.016043`），与 T+H `Dens_Gas`
  逐位吻合（38.228 vs 38.232、20.677 vs 20.679 kg/m³）；zmlx 内置经验式低 2~4%。
- CH4 粘度：**未移植**（T+H 用 Chung 型，zmlx 原式偏高约 10%）——这是一个可能残留误差源。
- 传参：`hydrate.create_kwargs(ch4_def=..., h2o_def=...)`；插值域要够宽（`t` 至少到 350 K、`p` 到 45 MPa
  或 20 MPa），否则 45 ℃ 边界被端点夹取。对 1P 累计产气影响很小（8.703→8.708 kg）。

### 6.8 导热系数（MOP(10)=0）
- 公式：`k = k_dry + (sqrt(S_aqu)+sqrt(S_hyd))*(k_wet-k_dry) + phi*S_ice*k_ice + phi*S_gas*0.02`，
  `k_dry=0.5, k_wet=3.1`；`S_aqu` 用**未调整**饱和度（与毛管用的 `S_aqu_adj` 不同）。界面按 T+H 调和
  加权 `C0*C1/(wt1*C0+wt2*C1)`，`wt1=d2/(d1+d2)`。实现方式：记住初始 face/cell `g_heat`（对应 `k_wet`），
  每步按 `kcell/k_wet` 缩放。
- 效果：1TbS 52 d 生成量 81.4→97.3 kg；但 1T 温度 RMSE 从 0.46→0.84 K 变差，所以 **1T 配置里不启用**。
  1T 的热平衡还有别的差异（流体焓/解离热/边界换热），未查清。
- 注意 `update_heat_cond(model)` 在 `cond_updaters` 里被调用时**固体在 `model.temps['solid_buffer']`**，
  代码已做兼容（`c.fluid_number >= 3` 用第 3 种流体，否则读 buffer）。

### 6.9 瞬态边界（Test_VB）
- 左边界 P(t)、T(t) 按 T+H 的表线性插值（3.5→2.7 MPa，2→1 ℃）。实现：`boundary_updater` 每步把边界格的
  `v0` 调到使 `p=(v-v0)/k` 等于目标压力，同时设边界 Cell/Fluid 温度。
- 结果：内部 4~10 格 SH/SA/SG 与 T+H 几乎一致，但近边界 Cell 1 SH 仍 0.30（T+H 为 0），残余压差
  69 kPa（T+H 4.7 kPa）。疑似与边界连接处的毛管/导流处理有关（VB 当前配置没开毛管）。

### 6.10 其它判据 / 小坑
- `tfc.iterate` 期间固体被 `pop_fluids` 到 `model.temps['solid_buffer']`（`CellData`，按 `index` 存取），
  所以 `diffusions`/`cond_updaters` 回调里单元只有 2 种流体；回调结束后固体被 `push_fluids` 放回。
  `z_cap4`（`ls = vl/(vl+vg)`）、`z_therm`（读 buffer 里的组分体积）都依赖这一点。
- 自定义毛管/导热回调通过 `tfc.solve(..., opt_iter=dict(diffusions=[...], cond_updaters=[...]))` 或
  `tfc.iterate(m, dt=..., **opts)` 传入；`cond_updaters` 的函数签名是 `upd(model)`，`diffusions` 是
  `upd(model, dt)`。
- 边界大孔隙格：`z_1P`/`z_1T`/`z_1TbS` 用 `F_BC=1e10` 孔隙度 + `denc=1e20`；`z_cap4` 的“大孔隙”判据是
  `vtot > 1e3*median(vtot)`，加新几何时确认这条判据仍成立（2D 网格没有大孔隙边界格就不触发）。
- 1TbS 的 `xinh`（盐质量分数）是 zmlx 的 `inh` 组分浓度，T+H 用 `X_Inhib`（第 10 个浮点数）；两者量纲对照
  见 `z_1TbS.profile`。
- 参考输出里 `Test_1P_ice` 实际是 `HYDRATE-EQUILIBRIUM`（手册 §6.6 标题写的 Kinetic 与输入不符）；
  `Test_2Qp`/`Test_3Qpk` 的初始温度、`3Qpk` 的加热功率、`2D` 的结果时间与手册也有出入——**以输入为准**。
- 全部 15 个算例的 `MOP(8)` 都非 0；T+H 的 3T 用 `MOP(8)=2`（毛管压力要乘缩放）。
- 性能：`OMP_NUM_THREADS=1`；`tfc.solve(show_state=False)`；3T 用自适应 `cfl=10` 跑 55k 步约 115 s，
  而 `dt_max=1e4` 约 10 s——别用 `cfl` 默认去磨时间。

## 7. 未闭合问题（按优先级）

1. **3T 近壁 Cell 1 温度偏高 3.8 K**（12.25 vs 8.09 ℃），其余 30 格在 0.1~0.3 K 内；累计产气 −3.2% 主要来自
   这里。怀疑内边界（`A00 0` 与 `A0011` 之间）连接的热/流权重或边界格处理。可试：检查 `z_mesh` 解析的
   `CONNE` 内边界那行（`D1/D2/Area` 是否与 T+H 一致、边界 face 的 `cond` 是否被 `gr` 按内部格折减）、
   用 T+H 消融比对边界热流。
2. **VB 近边界 Cell 1 解离不足**（SH 0.30 vs 0，残余压差 69 kPa vs 4.7 kPa）。与上一条可能同源（边界连接），
   或需要在 VB 打开毛管（`z_cap4`）再试。
3. **1TbS 终态剖面偏平**：总量对（−1.06%），但冷端水合物 0.80 vs 0.89、盐度 0.005 vs 0.018——生成沿程
   更均匀、盐浓缩不足。检查盐输运、边界补给与毛管强度/相渗的共同作用；`z_therm` 只在 1TbS 开了。
4. **1P_ice 冰分布偏均匀**（0.42~0.45 vs T+H 0.15~0.43 非单调）：总量与 SA/SG 对上了，冻结前缘历史、
   冰的比热/相变热参数需再对（T+H 冰的焓在 `T_H2O_Properties.f90`）。
5. **1T 热平衡**：开启 `z_therm` 后 T RMSE 变差（0.46→0.84 K），说明流体焓/解离热/边界换热还有差异。
6. **CH4 粘度未移植**（T+H Chung 型），可能影响压力场/流量 1~10%。

## 8. 剩余 9 个算例的实施路线

参考输出都在 `D:\AI_Workspace\zml\hydrate_bench\ref\runs\<case>\`，输入在 `ref\inputs\`。先给 `refs.json`
追加对应算例的 `status_final`/`profile`（以及新几何），再在 `run_all.py` 加 case。

### 8.1 定质量流量井：2Qp、3Qp、2D（3 个，建议先做）
- T+H 的井是 `GENER` 里的 `COM1`：给定质量流量（2Qp 1 kg/s、3Qp 0.3 kg/s + 6 kW 加热、2D 0.1 kg/s），
  抽出的气/液按井格流度比例分配（T+H 的 `WEL` 源项）。zmlx 的 `tfc.prods` 只能定压、`injectors` 只能注入。
- 建议实现：在外部 `march` 步进循环里加一个“井”步骤：每步从井格按 `kr_g/μ_g : kr_l/μ_l`（用当前
  饱和度，T+H 的井模型）的比例移除总质量 `Q·dt` 的 gas/liq（`c.get_fluid(k)` 减质量/体积，注意用
  `Fluid.mass` 的写接口或 `model.get_cell(...).set_fluid...`——先在 `tfc/_prod.py` 里看它怎么改）。3Qpk/3Qp
  还需加 6 kW 热源：每步给井格注入 `Q·dt` 的能量。
- 网格：2Qp 是径向 3+30+1 格（Rmax=500.1 m）、3T 那套解析同法；2D 是 50×50 平面（50 m×50 m×10 m），
  用 `z_mesh` 解析 `ELEME/CONNE` 建网格。
- 3Qp 是 3Qpk 的**平衡**对照（同网格/井/加热，只把反应换成平衡）——可以先不出井，用 3Qpk 的输入改反应类型。

### 8.2 动力学：1Tk、1Pk、1TbSk、1TbSk2、3Qpk、VBk（6 个）
- T+H 手册 §2（`T+H_Manual_v1.5s.md` 约 960~1110 行）的 Kim-Bishnoi 速率：
  `Q_H = -K0·exp(-ΔEa/RT)·F_A·A(S_H)·(f_eq - f)`，`A(S_H) ∝ S_H^(2/3)`（`F_A` 为面积因子），
  逸度 `f` 用 Peng-Robinson。手册/源码里具体常数（`K0`、`ΔEa`、`F_A`）在 `T_Hydrate_Specifics.f90` 找
  （搜 `K0`/`Activation`/`Kinetic`）。zmlx 反应速率只有 `t2q(dT)`（温度差→速率），没有逸度差项。
- 建议实现：**外部自定义反应步**——不依赖内置 `reactions` 的速率表（或把它设成很慢），在 `march` 循环里
  每步用当前 `T/P/S_H` 算 `dQ`，按 `z_1T` 的反应 dict 同样的组分化学计量（6 H2O + CH4）增减水合物/水/气。
  先做 1Tk/1Pk（网格与 1T/1P 相同，只换动力学）对照时间序列（`Hydrate_Status` 的累计产气曲线）。
- 注意 1TbSk/1TbSk2 是含盐生成动力学（`NumCom/NumEqu` 各 +1），3Qpk 是井+加热+动力学，VBk 是瞬态边界+
  动力学——前面三个基座做好后，它们主要是“基座 + 换速率”的组合。

## 9. 写回与交接

- 本目录全部是验证资料，**自 v1.10.15（2026-12-26 晚）起随 `zmlx` 包发布**（位于
  `zmlx/verifications/tough_hydrate/`，不接入 `_catalog` 的判据 CLI）；复算产物 `results/`
  不入库。提交时按 §1 的规则只 add 本目录与自己在包内改的文件。
- **文档树**：本目录 `HANDOFF.md` 是唯一权威交接文件（本文件）；`README.md` 是用法与当前结果表；
  `REPORT.md` 是外部阶段三阶段的原始过程记录（含根因证据与消融数据）；`stage3_summary.json` 是第三阶段数值。
  本机另有（**被 `.gitignore` 忽略、不在仓库内**）：`projects/zml/.workbuddy/memory/2026-12-26.md`（当日流水日志）、
  `projects/zml/.workbuddy/memory/MEMORY.md`（项目长期记忆，已加一条指向本目录的索引）；
  外部 `D:\AI_Workspace\zml\hydrate_bench\results\`（实验日志/图）。
- 更新本目录后建议同步维护：`README.md`（用法与结果表）、`stage3_summary.json`（新结果）、`HANDOFF.md`
  （本节状态与未闭合问题）。`REPORT.md` 是外部阶段的原始过程记录（里面的 `D:\AI_Workspace\...` 路径是当时的
  临时目录），保留作历史，不必逐条改路径。
- 若下一步要把毛管/EPM#2/导热/物性表沉淀进 `zmlx` 核心：那属于 B 类改动（可能影响既有数值），
  按 `projects/zml/CONTRIBUTING.md` 与根 `PLAN.md` 走（先登记、升版本号、写 CHANGELOG、对比旧版标量），
  并与本验证目录分开提交。
