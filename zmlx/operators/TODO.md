# zmlx.operators 下一步工作清单

更新：2026-12-30。目录约定见 [AGENTS.md](AGENTS.md)，已有算子见 [ReadMe.md](ReadMe.md)。
本清单只排下一步工作；算子的具体契约仍写在其 Python 文件 docstring 中。

## 已完成（基线）

- [x] `FlowStepOperator` / `ImplicitUpwindFlowStepOperator`（2026-12-30）：只用内核导出的
  8 个无状态流动步骤函数（C++ 0.2.0：主路径 5 个 + implicit_upwind 原语 3 个）在
  Python 侧组合出一步渗流；同文件提供步骤算子（`FlowProperties`、`PressureSolver`、
  `FluidTransport`、`PhaseTransport`、`UpwindInit`、`UpwindUpdate`、`PhasePlanner`），可
  单独调用或替换后再组合。与 `FlowSol.iterate` 逐位一致：默认路径（单相、两相 ± 重力、
  惯性、CFL 缩步）与 implicit_upwind 路径（静态 / 惯性、有 / 无 CFL、含压力写回）共 8 项，
  见 `zmlx/demos/operators/test_flow_step_operators.py`。`FlowOperator` 走的仍是内核整包路径，
  默认行为不变。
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

- [x] `ToughHydrateOperator` 首版（2026-12-27）：把 TOUGH+HYDRATE v1.5 编译成 `th.dll`
  （`zmlx/operators/th_dll/build_dll.sh`；`th.dll` 须由用户联系作者、按作者指定方式用授权
  T+H 源码本地编译，不随仓库/发布包分发，开发仓与发布仓均不纳入 git，wheel 也排除；
  本地编译的 DLL 与 TH.exe 的 15 个随包算例 SAVE 逐位一致），
  算子把 `Seepage` 映射成 T+H 输入卡片、调用 `th_step` 推进一个接受步并写回状态。
  1T / 1P 对照 T+H 参考：CH4 −0.041% / −0.103%，T RMSE 0.026 K / <0.001 K，相饱和 RMSE ≤0.003，
  写回后 `tfc.get_p/get_t`/相体积与 T+H 逐单元一致（≤2.3e-8 Pa）。验证见
  `zmlx/demos/operators/tough_hydrate.py` / `test_tough_hydrate.py`。
- [x] `ToughHydrateOperator` 扩展（2026-12-27）：①`eos='kinetic'`（HYDRATE-KINETIC，主变量
  布局按 T+H 表：Aqu/AqG 多出 Sh 等）；②`inhibitor=` 盐（液相 `['h2o','inh']`，初态 X_iA
  取液相盐质量分数、写回按 T+H 液相盐质量分数拆组分并保持组分体积和=液相体积）；
  ③`wells=`（T+H `GENER`：`COM1` 定质量流率（正产出/负注入）、`HEAT` 定功率）；
  ④`inactive_cells=`（T+H 非活动固定边界，活动标记 `I`）与 `transient_boundaries=`
  （活动标记 `Vjj` + INCON `>>>BOUNDARIES` 时间表，PV 号按 T+H 主变量编号）；⑤`face_d1=`
  （逐面 d1，渗透率拟合与 CONNE 距离权重用 T+H 的 `wt=d2/(d1+d2)`）、`cell_media=`
  （逐单元介质覆盖，如 1TbS 左边界 BOUND：φ=0、k=0、thr_w=thr_d=100）、
  `hydrate_density='ballard'`（N_Rho=0，Ballard 水合物密度，VB/VBk）。元素→Seepage
  单元按卡片单元名（`th_get_names`）反查映射。
  15 个 T+H 随包算例全部用算子复算通过（demo：`zmlx/demos/operators/tough_hydrate_cases.py`
  ＋ `test_tough_hydrate_cases.py`，约 9 s）：CH4 偏差 −0.02%~+0.34%（多数 <0.1%），
  T RMSE ≤1.5e-3 K（多数 <1e-4 K），写回 dp ≤4e-8 Pa；1T/1Tk/1P_ice 等与参考逐位级接近，
  1P 族（1P/1Pk/1P_ice）因牛顿迭代次数在收敛容差边界的微小差异走不同步长序列（偏差
  0.3% 量级、1P_ice 冰饱和度分布差 0.05 而累计 CH4 一致）。
- [ ] `ToughHydrateOperator` 后续：①溶解态 CH4/CO2 组分（Seepage 液相 `ch4_in_liq` ↔
  T+H 溶解气，去掉“并入载体组分”的近似）；②定压/BHP 井（T+H 井指数 DELV）与产气产水
  累计量直接导出（`CumCH4_RelMass` 等）；③外部改状态后再同步（`th_set_x`/重建）与
  T+H 重启（SAVE）；④从 Seepage 的 kr/毛管曲线反演 RPCAP 参数或直接写 T+H 参数；
  ⑤重力驱动/非均质渗透率（拟合残差诊断）的算例验证；⑥多线程/多模型性能评估。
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
