# zmlx.operators 下一步工作清单

更新：2026-12-26。目录约定见 [AGENTS.md](AGENTS.md)，已有算子见 [ReadMe.md](ReadMe.md)。
本清单只排下一步工作；算子的具体契约仍写在其 Python 文件 docstring 中。

## 已完成（基线）

- [x] `Stokes2DMeshOperator` 支持逐单元厚度。已验证变厚度制造解、两相收支、
  三角形与四边形混合网格，以及单层三维 `depth=np.inf` 和二维之间的逐面流量。

- [x] `Stokes3DOperator` 首版与 Mesh3 体网格映射。已验证四面体和六面体制造解加密、
  五面体与混合网格、移动壁面、内外面方向和两相反馈。示例见 `zmlx/demos/operators/stokes3d.py`。

- [x] `Stokes2DOperator` 首版与外部流量输运耦合。已验证变黏度制造解、静水压、
  面方向、封闭方腔的两相守恒及等黏度对照。示例见 `zmlx/demos/operators/stokes2d.py`。

- [x] `FlowOperator` 首版：对 `Seepage` 单步推进压力场与相质量输运；`FlowResult`
  返回是否接受、实际步长、CFL、缩步次数和建议步长。
- [x] 初版对照：`zmlx/demos/operators/flow.py`。两相水/油柱与 `tfc.iterate_flow`
  单步逐位一致；重力、惯性分支抽查通过；CFL 缩步与质量守恒通过。

- [x] `HydrateKineticOperator` 首版（2026-12-26）：局部水合物动力学相变反应子步，
  按 TOUGH+HYDRATE v1.5 `Kinetic_Dissociation_Rate` 公式逐格隐式二分求出分解/生成量；
  自包含验证见 `zmlx/demos/operators/hydrate_kinetic.py` / `test_hydrate_kinetic.py`；
  TOUGH+HYDRATE 随包 5 个动力学算例对照见 `zmlx/verifications/tough_hydrate/`（1Tk −5.77%，
  对加密参考 −1.00%；1Pk −2.36%，对加密参考 −0.18%；1TbSk −1.00%；1TbSk2 −0.89%；VBk −0.75%）。
- [x] 2026-12-27 验证水合物反应子步的双向速率、质量与显热收支、拒步不写回、
  重试、零速率、掩码及惰性组分隔离。井例增加独立的采出组分与流量检查。
- [ ] 水合物动力学算子后续：补无游离气分支（T+H `Phases2_AqH_Kin`，需溶解态 CH4 分压）；
  按需要接入 `phase_factor`（两相分支面积系数 0.6）；评估局部反应步与流动/传热的耦合阶数
  （`flow_relief` 的线性化泄压目前在低渗柱会与后续流动步耦合振荡）；再考虑统一到组合调度。

## 1. 先把渗流算子验证做扎实

- [ ] 补独立参考算例，不只与同内核的 `tfc.iterate_flow` 对比：优先接
  `verifications/flow/` 的 `darcy_1d`、`hydrostatic`、`compressible_darcy`，
  以及 `verifications/multiphase/` 的守恒和驱替算例。
- [ ] 补真实内核 CFL 失败路径的复算（返回 `dt_error` 时状态不变、`accepted=False`）；
  当前只在单测中构造过失败报告。
- [ ] 补存盘/载入后续算，以及调用 `get_flow_sol().reset()` 后的再算。
- [ ] 补不同线程数的对照（相对误差 ≤ 1e-10）与同线程逐位一致检查；确认现有
  `tfc.iterate_flow` 默认路径没有被改变。

## 2. 下一个过程算子

按顺序评估，不预先绑定公共接口：

- [ ] 传热（`ThermalSol.iterate`）
- [ ] 流固换热（`Seepage.exchange_heat`）
- [ ] 组分扩散（`tfc._diff`）
- [ ] 局部反应/相变（`Reaction.react`；先做通用局部反应步）
- [ ] 源汇：注入器、生产控压、分布式加热
- [ ] 闭合类更新：导流系数（gr）、密度/粘度（是否单独成算子待定）

## 3. 组合与调度

等多个算子跑通后再做：

- [ ] 定统一的返回/步长记账约定；明确谁更新 `time`/`step`/`dt`、谁提交累计量。
- [ ] 调度时跳过已被专用算子覆盖的过程，避免重复计算物性/导流、源汇、反应和热量。
- [ ] 评估 `tfc.solve(operator=...)` 之类的接入方式；在此之前不改变默认路径。
  `FullyImplicit`、`StepResult` 等名字目前只是设想，未定为公开 API。

## 4. 水合物全隐式主线

按 [HANDOFF_operators.md](HANDOFF_operators.md) 第 7 节的建议推进：

- [ ] 0D 甲烷水合物绝热封闭单元：先做独立组分与能量核算，分开核对反应热参考态
  与步内耦合。
- [ ] 最小水合物算子：从 CH₄ / H₂O / 水合物 / 岩石、局部热平衡开始；试
  P、T、Sg、Sh 四个主变量，对应甲烷质量、水质量、能量和水合物反应四个方程；
  明确无气、无水合物等相态边界的闭合条件。
- [ ] 1D 降压柱验证：对齐简化物理假设，对比现有 TFC、新算子和独立有限体积参考解。
- [ ] 出现真实复用需求后，再提取公共的状态适配、方程和隐式推进工具（暂不整体
  移动 TFC，也不预建公共接口）。
