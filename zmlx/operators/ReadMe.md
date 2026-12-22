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

`FlowOperator` 的结果类型为 `FlowResult`；用法、读写字段、步长与失败语义见
[flow.py](flow.py) 的 docstring。
