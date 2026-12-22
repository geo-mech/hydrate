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

## 4. 发布同步检查表（维护者）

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
