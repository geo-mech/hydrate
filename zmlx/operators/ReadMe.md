# zmlx.operators — 数值算子

算子读取一个或多个数据对象的状态，计算物理量或推进模型。一个算子可以只计算流动，
也可以联立求解流动、传热和化学反应。

可用算子见下表；每个算子的具体约定写在其 Python 文件的 docstring 中，目录工作
约定集中在 [AGENTS.md](AGENTS.md)。现有模型仍通过
[`tfc.iterate()` 或 `tfc.solve()`](../tfc/ReadMe.md) 推进。

## 可用算子

| 算子 | 模块 | 作用 |
|---|---|---|
| `FlowOperator` | [flow.py](flow.py) | 渗流：对 `Seepage` 单步推进压力场与相质量输运（相渗、重力、可选惯性分支） |
| `Stokes2DOperator` | [stokes2d.py](stokes2d.py) | 在规则矩形腔体上按单元黏度求解 Stokes 流，返回速度、压力和可用于 `model.transport` 的面流量 |
| `Stokes2DMeshOperator` | [stokes2d_mesh.py](stokes2d_mesh.py) | 在 Mesh3 的 XY 投影上按单元厚度和黏度求解二维 Stokes 流，可生成配套的 SeepageMesh |
| `Stokes3DOperator` | [stokes3d.py](stokes3d.py) | 基于 Mesh3 共形体网格和逐单元黏度求三维封闭域 Stokes 流，返回可直接输运的内部面流量 |
| `solve_stokes_box` | [stokes_box.py](stokes_box.py) | 在常黏度均匀二维或三维长方体上用紧凑数组求速度、压力和散度 |
| `HydrateKineticOperator` | [hydrate_kinetic.py](hydrate_kinetic.py) | 甲烷水合物动力学相变：局部反应子步（TOUGH+HYDRATE 动力学相关式，逐格隐式二分） |

结果类型分别为 `FlowResult`、`Stokes2DResult`、`Stokes2DMeshResult`、`Stokes3DResult`、`StokesBoxResult` 和 `HydrateKineticResult`，详细用法见对应模块的 docstring。

## 算子与 `transport` 的接口约定

绑定 `Seepage` 的三个 Stokes 算子按模型 Face 顺序返回 `q`，正号由第一个 Cell 指向第二个。调用 `model.transport(dt, q=field.q)` 时，首轮按 Face 编号执行，分批补运可能重排。分相及报告字段见 `FlowSol.transport` 的 docstring。
