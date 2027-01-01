# zmlx.operators — 数值算子

算子读取一个或多个数据对象的状态，计算物理量或推进模型。一个算子可以只计算流动，
也可以联立求解流动、传热和化学反应。

可用算子见下表；每个算子的具体约定写在其 Python 文件的 docstring 中，目录工作
约定集中在 [AGENTS.md](AGENTS.md)。现有模型仍通过
[`tfc.iterate()` 或 `tfc.solve()`](../tfc/ReadMe.md) 推进。

## 可用算子

| 算子 | 模块 | 作用 |
|---|---|---|
| `FlowOperator` | [flow.py](flow.py) | 渗流：对 `Seepage` 单步推进压力场与相质量输运（相渗、重力、可选惯性分支）；走内核整包路径 `FlowSol.iterate` |
| `FlowStepOperator` / `ImplicitUpwindFlowStepOperator` | [flow_steps.py](flow_steps.py) | 渗流：只用内核导出的无状态步骤函数在 Python 侧组合出一步（默认路径 / implicit_upwind 路径），与 `FlowOperator` 逐位一致；同文件提供可单独调用、可替换的步骤算子（`FlowProperties`、`PressureSolver`、`FluidTransport`、`PhaseTransport`、`UpwindInit`、`UpwindUpdate`、`PhasePlanner`）。比整包路径每步多约 0.4–0.6 ms 的固定 ctypes 开销，1 000 个 Cell 以上差别在 25 % 以内（基准脚本 `demos/operators/bench_flow_steps.py`，报告见仓库根 `archive/cpp/2026-12-30-flow-steps-benchmark.md`） |
| `Stokes2DOperator` | [stokes2d.py](stokes2d.py) | 在规则矩形腔体上按单元黏度求解 Stokes 流，返回速度、压力和可用于 `model.transport` 的面流量 |
| `Stokes2DMeshOperator` | [stokes2d_mesh.py](stokes2d_mesh.py) | 在 Mesh3 的 XY 投影上按单元厚度和黏度求解二维 Stokes 流，可生成配套的 SeepageMesh |
| `Stokes3DOperator` | [stokes3d.py](stokes3d.py) | 基于 Mesh3 共形体网格和逐单元黏度求三维封闭域 Stokes 流，返回可直接输运的内部面流量 |
| `solve_stokes_box` | [stokes_box.py](stokes_box.py) | 在常黏度均匀二维或三维长方体上用紧凑数组求速度、压力和散度 |
| `HydrateKineticOperator` | [hydrate_kinetic.py](hydrate_kinetic.py) | 甲烷水合物动力学相变：局部反应子步（TOUGH+HYDRATE 动力学相关式，逐格隐式二分） |
| `ToughHydrateOperator` | [tough_hydrate.py](tough_hydrate.py) | 外部 TOUGH+HYDRATE v1.5（`th.dll`，**商业软件，需自行编译；本仓库不发布该 DLL**）全耦合推进 `Seepage`：每个接受步内联立流动/传热/相变并写回状态；15 例见 `demos/operators/tough_hydrate_cases.py`，实验室尺度 lab_diss 3 例见 `demos/operators/tough_hydrate_lab.py`，竖直二维 prod_v2 见 `demos/operators/tough_hydrate_prod_v2.py`；支持平衡/动力学（`eos='kinetic'`）、盐（`inhibitor=`）、井/加热（`wells=`）、非活动/瞬态边界（`inactive_cells=`/`transient_boundaries=`） |

结果类型分别为 `FlowResult`（`FlowOperator` 与两个 `FlowStep*` 算子共用）、`Stokes2DResult`、`Stokes2DMeshResult`、`Stokes3DResult`、`StokesBoxResult`、`HydrateKineticResult` 和 `ToughHydrateResult`，详细用法见对应模块的 docstring。

## 商业软件声明：TOUGH+HYDRATE

⚠️ **TOUGH+HYDRATE 是商业软件。** `ToughHydrateOperator` 依赖从其 v1.5 源码编译的
`th.dll`；本仓库和发布包**不随包分发** T+H 源码发行版，也**不发布** `th.dll`（开发仓
不纳入 git，发布仓与 wheel 也排除该 DLL）。如需使用，请联系作者，按作者指定的方式取得授权源码
并自行编译：把编译出的 `th.dll` 放到 `zmlx/operators/th.dll`，或用 `dll_path=` /
环境变量 `ZMLX_TH_DLL` 指定；编译脚本见 [th_dll/__init__.py](th_dll/__init__.py) 与
[th_dll/build_dll.sh](th_dll/build_dll.sh)（需自备合法取得的 T+H v1.5 源码）。
请勿将 T+H 源码或 `th.dll` 提交到仓库、打包发布或再分发，否则可能构成侵权。

## 算子与 `transport` 的接口约定

绑定 `Seepage` 的三个 Stokes 算子按模型 Face 顺序返回 `q`，正号由第一个 Cell 指向第二个。调用 `model.transport(dt, q=field.q)` 时，首轮按 Face 编号执行，分批补运可能重排。分相及报告字段见 `FlowSol.transport` 的 docstring。
