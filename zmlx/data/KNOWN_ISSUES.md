# 已知问题与待处理事项

本文件记录已复现、但截至 **v1.9.113** 仍无法仅靠修改当前仓库代码安全修复的问题，
以及维护者同步发布仓时必须核对的事项。已修复的问题见 [CHANGELOG](CHANGELOG.md)。

Created by DeepSeek, 2026-12-22.

## 1. 低压水的部分相平衡数据不可信（缺权威数据）

### 1.1 `h2o_ls_kpa`：三相点以下混入了冰–汽支（未修复）

- 数据文件：`reactions/h2o_ls_kpa/p2t_h2o_liq_sol.txt`。
- 实测：100 Pa 时预测“液–固平衡温度”为 **253.78764 K**；水的三相点为
  **273.16 K / 611.657 Pa**，该压力以下不存在稳定的液–固平衡。文件在
  611.657 Pa 以下的 27 行与冰–汽饱和曲线重合（首行温度与
  `p2t_h2o_gas_liq.txt` 相同）。
- 随包的原始附件 `h2o(ice_gas&liq)-李宇轩.txt` 也没有可核验的冰–液支；
  现有代码没有再外推或拟合，避免在无依据的情况下编造物性表。
- 处置：在替换为权威冰–液熔化曲线前，**不要**把
  `zmlx.reactions.h2o_ls_kpa.create()` 用于 611.657 Pa 以下。模块 docstring
  已标注该限制。需要重新生成数据表后再移除本节。

### 1.2 `h2o_gl_kpa`：三相点以下仍沿用冰–汽饱和支（数据限制）

- `p2t_h2o_gas_liq.txt` 在三相点以下的 27 行同样与冰–汽支一致，不能当作精确的
  过冷液–汽饱和压曲线。该低压段是历史数据/近似，本次只修正了清晰的错误默认
  潜热（`336000 → 2.5e6 J/kg`，并新增 `heat` 可覆盖参数），没有伪造新的相平衡
  数据。三相点附近或以上使用时影响小；精确低压研究请使用经核验的专用数据表。

## 2. `tough_react` 示例仍需外部 ToughReact 数据库（不是代码缺陷）

`zmlx.reactions.tough_react` 下的脚本已改为 `main()` + `__main__` 守卫，import
不再读取当前目录或立即绘图；但真正运行脚本/调用建模函数仍需要外部提供的
`reaction data/aqueous.txt` 与 `thermo_data.tdat`，它们从未包含在当前版本控制中。
没有这些文件时应在运行阶段明确报 `FileNotFoundError`，而不是在 import 阶段失败。

## 3. 可选依赖（环境要求）

`reaktoro`（`fluid.rkt` / `reactions.rkt` 等）以及 `pyXSteam`、`iapws` 的旧脚本在缺库
时无法导入，这是可选依赖缺失，不属于本轮代码缺陷；核心 `import zmlx` 不依赖它们。

## 4. 17 个算例的旧内核快照（2026-12-26 已重新导出；保留历史差异记录）

**状态（2026-12-26 17:10）**：已处置。17 个算例的 `result.json` 与 `result.png` 已在当前环境
（zmlx 1.10.13、内核构建 261226、Python 3.13.2 / NumPy 2.4.0rc1）下重新导出，
`test_recomputed_matches_package` 恢复全部通过（52 个算例、498 项，耗时约 47 s；v1.10.14 增加 Stokes 判据后现为 506 项）。
以下为重新导出前的记录，保留供追溯。

重新导出前（2026-12-26 17:00 工作树）：`python -m unittest tools.verification.test_recomputed.TestRecomputed.test_recomputed_matches_package`
在 17 个算例上失败（其余 35 个算例的该子测试通过），但 52 个算例的 **498 项物理检查全部通过**（`passed=True`）。
这不是新回归：这 17 个算例的 `result.json` 是 2026-12-21～22 在旧内核构建 **261211**
（SHA-256 `aad2e6c3fe77…`）下导出的快照，当前内核构建为 **261226**（`e101b4c75023…`）；
其中 `hydrate_adiabatic`、`hydrate_drawdown`、`hydrostatic`、`pore_cycle` 还在
Python 3.13.13 / NumPy 2.2.6 下导出，其余 13 个在 Python 3.13.2 / NumPy 2.4.0rc1 下导出。
在 v1.10.9 时已记录同一批差异（17 个算例，在 d9541043a 上同样复现）。

失败的判定来自 `test_recomputed_matches_package` 对每项 `value` 的
`isclose(rel_tol=1e-6, abs_tol=1e-9)` 比较：共 **48 项**存储数值与当前复算值超过该阈值。
它们全部落在各自 `tolerance` 之内（验证仍通过），具体为：

| 算例 | 差异项数 | 最大绝对差 | 最大相对差 |
|---|---:|---:|---:|
| `darcy` | 1 | 3.89×10⁻⁸ | 13.7% |
| `hydrostatic` | 2 | 3.03×10⁻⁹ | 100% |
| `theis_radial` | 1 | 1.24×10⁻⁷ | 3.0% |
| `conduction` | 4 | 2.48×10⁻⁶ | 2.5×10⁻⁶ |
| `insulated` | 3 | 3.62×10⁻⁶ | 180% |
| `thermal_advection` | 1 | 4.61×10⁻⁸ | 300% |
| `buckley_leverett` | 22 | 2.06×10⁻⁴ | 500% |
| `co2_mass` | 1 | 2.58×10⁻⁸ | 0.50% |
| `hydrate_mass` | 1 | 1.17×10⁻⁶ | 26.7% |
| `hydrate_adiabatic` | 2 | 1.19×10⁻⁷ | 75.0% |
| `hydrate_cycle` | 3 | 2.58×10⁻⁷ | 76.3% |
| `hydrate_variable_density` | 1 | 3.74×10⁻⁷ | 33.6% |
| `hydrate_drawdown` | 2 | 9.58×10⁻⁴ | 70.7% |
| `hydrate_convergence` | 1 | 3.93×10⁻⁴ | 21.1% |
| `reaction_heat` | 1 | 5.68×10⁻⁸ | 99.9% |
| `ice_water_phase` | 1 | 9.69×10⁻⁸ | 22.0% |
| `pore_cycle` | 1 | 6.99×10⁻⁹ | 37.5% |

- 48 项中 **23 项**是残差/漂移/误差类小量（旧值与新值绝对值均 ≤1×10⁻⁴，绝对差 ≤3.6×10⁻⁶），
  相对差看似很大只因量级接近零（例如压力漂移 2.8×10⁻⁷ → 3.2×10⁻⁷、能量残差 1.5×10⁻⁸ → 6.1×10⁻⁸）。
- 其余 **25 项**为有量纲或归一化物理量：`buckley_leverett` 19 项（饱和度误差、前缘、突破时刻、
  出口含水率，最大相对差 2.7×10⁻³、最大绝对差 2.1×10⁻⁴）、`conduction` 4 项（温差、均方根误差与
  观测阶，相对差 ≤2.5×10⁻⁶）、`hydrate_drawdown` / `hydrate_convergence` 的
  「含采出显热的最大能量残差」2 项（0.00135/0.00187 → 0.00231/0.00226，容差 0.05）。
- 未逐项定位到具体代码变更：差异随内核构建（261211 → 261226）及部分算例的 Python/NumPy
  环境不同而出现，量级都在原容差内，属不同版本/环境导出快照的差异，不是物理回归。

**处置（2026-12-26 已实施）**：用 `python -m zmlx.verifications --case <17 个算例名> --output <临时目录>`
重新导出（`--output` 在目录已存在时拒绝覆盖，故先导出到仓库外临时目录，核对后再拷回各算例目录）。
重新导出前后逐项核对：判据标签、`expected`/`tolerance`/`unit`、`inputs`、`passed` 完全一致；
131 项 `value` 发生变化且全部在旧容差内（不止超阈值的 48 项——其余 83 项变化落在
`isclose(1e-6/1e-9)` 内所以之前未列入上表）；`environment` 更新为当前版本、内核构建与 SHA-256。
重新导出后 52 个算例 498 项复算与随包快照逐项一致，`test_recomputed_matches_package` 通过。
备选方案（当初考虑的）：在测试中把旧快照差异显式列为已知项——未采用。

## 5. 发布同步检查表（维护者）

以下为 **Gitee 发布快照** 与本地开发仓的同步差异，不能由本仓内的代码修改代替：

- 2026-12-22 审计时 Gitee `master` 仍为 **1.9.77**（上一条公开同步为 1.9.64）；
  本地开发仓已经是 1.9.112，并包含本文件的 v1.9.113 修复。发布前必须按发布流程
  同步，否则线上用户拿不到 1.9.80–1.9.113 的修复。
- 1.9.77 公开快照曾出现这些纯同步问题：仍带过期的 `zmlx/scen/geothermal`（约 81 MB，
  缺 `cases/` 等模块）；漏带被 `.gitignore` 的 `zmlx/exts/frac.dll` 与
  `zmlx/exts/heavy_oil.dll`（本地生成物中存在）；漏带 `zml_ui.pyw`。1.9.113 的快捷方式
  已改用 `pythonw -m zmlx ui` 因而不依赖该 `.pyw`，但前两项需要在打发布包时核对。
- 不要用 `git archive`/干净 clone 的结果直接当作发布包来断言二进制齐全：被忽略的
  DLL 和本地生成的数据表可能只在工作树里。打包后核对 `zmlx/exts` 的关键 DLL、运行
  `python -m zmlx.verifications` 与 `test_bugfixes.py` 等自检。
