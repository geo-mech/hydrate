# AGENTS.md — 用 zmlx 建模（给 AI 代理）

本文件面向**把 `zmlx` 当库用、通过写 Python 脚本建模型**的 AI 代理。目标只有一个：
让代理在**不读完整源码**的前提下，一次写对「建模型 → 推进 → 看结果」的脚本。

- 完整参数说明：`tfc/ReadMe.md`（耦合引擎）、`demos/ReadMe.md`（建模指南）、各函数 docstring。
- 修改库源码前先读[包级维护约定](../AGENTS.md)。保留用户现有脚本的调用方式、默认设置和结果。
  复现旧算例时先原样运行，分别记录输入、版本和输出，不要靠改模型参数消除新旧差异。
- 每个 Python 示例都在**无头模式下逐字跑过**（独立临时目录，不往仓库写文件）；
  §3 的两行 bash 是运行方式说明，不是代码。

---

## 1. 最短正确路径（照抄，再改参数）

```python
from zmlx import create_cube, create_h2o, linspace, tfc

mesh = create_cube(x=linspace(0, 100, 21), y=(-0.5, 0.5), z=linspace(0, 50, 11))
model = tfc.create(
    mesh,
    fludefs=[create_h2o(name='h2o')],       # 名字要给：s 是按名字指定饱和度的
    porosity=0.3, perm=1e-14,               # 建模参数，经 **kwargs 透传给 set_model
    p=10e6, s={'h2o': 1}, temperature=280,  # p 必给（见硬规则 2）
    dt_max=3600 * 24,
    strict=True,                             # 写错建模参数名直接 TypeError（推荐）
)

problems = tfc.check_seepage(model)         # 自检：空列表 = 通过
if problems:
    print('\n'.join(problems))
print(tfc.summary(model))                   # 量级快照（时间/压力/温度/各相体积，可选）

tfc.solve(model, folder='output', time_forward=365 * 24 * 3600, strict=True)
```

`tfc.create()` 的 `**kwargs` **不是**普通关键字参数，而是「建模参数」：`porosity` /
`perm` / `p` / `s` / `temperature` / `denc` / `heat_cond` / `pore_modulus` / `dist`
等都由它转给 `set_model`。所以**参数名写错不会报错**（见硬规则 3），
建完一定先跑 `tfc.check_seepage()`。

---

## 2. 三条硬规则（违反 = 跑得通但结果不对）

1. **推进用 `tfc.iterate()` / `tfc.solve()`，不要用 `model.iterate()`。**
   `Seepage.iterate()` 只解流动：传热、换热、反应、`time/step/dt` 都不会推进。
2. **`p` 必须给。** `p=None` 时 `set_cell_ini` 跳过 `set_pore` 与 `fill`，Cell 既没有
   孔隙压力也没有流体（`fluid_vol` 停在 1e-100）。症状是「算得动但什么都没发生」。
3. **参数名写错不会抛异常。** 未识别的键会被忽略：现在会发一条 `UserWarning`
   （带 `permeabilty → 应写 perm` 这类提示）并记进 `model.temps['ignored_kwargs']`，
   `tfc.check_seepage()` 会再报一次。看到「忽略了未知参数」就停下来改，不要继续算。
   **给 AI 生成的脚本建议加 `strict=True`**：`tfc.create(..., strict=True)` 会把未知
   参数直接变成 `TypeError`（消息里同样有拼写建议），从根上杜绝「参数没生效」。
   `tfc.iterate(..., strict=True)`、`tfc.solve(..., strict=True)`、
   `tfc.set_solve(model, strict=True, ...)` 同样检查各自的选项键（默认仍容忍，
   但未知键会记进 `model.temps['ignored_iterate_opts']` / `['ignored_solve_opts']`）。

---

## 3. 无头（脚本）运行约定

```bash
python my_case.py              # 有界面（默认）
python my_case.py --no-gui     # 无头；gui.* 调用自动变成空操作
```

- 入口只写 `if __name__ == '__main__': gui.execute(main, close_after_done=False)`，
  **不要**把 `gui.execute` 放进函数里。
- 长循环里放 `gui.break_point()`（无头下是空操作，很便宜）。
- **`tfc.solve()` 必须有终止条件**：`time_max` / `time_forward` / `step_max` /
  `step_forward` 至少一个。都没有时，无头模式会抛 `ValueError`（否则会永远推进，
  脚本永远不返回）；确实要无限推进传 `forever=True`。
- 试用新模型时先小步数：`tfc.solve(model, step_max=10)`，确认
  `tfc.get_time(model)` / `tfc.get_step(model)` 在动，再放大。

---

## 4. 建模 → 自检 → 调试 的循环

| 步骤 | 做什么 |
|---|---|
| 1. 建模型 | `tfc.create(mesh, fludefs=[...], p=..., s=..., ...)` |
| 2. 自检 | `tfc.check_seepage(model)` —— 空列表才继续 |
| 3. 看快照 | `print(tfc.summary(model))` —— 时间/步长/压力温度范围/各相体积，一次看全 |
| 4. 走一步 | `tfc.iterate(model, dt=3600, strict=True)`（`int` / `float` 都行），看 `get_time` / `get_step` |
| 5. 小跑 | `tfc.solve(model, step_max=10, folder=None, strict=True)`，再 `summary` 确认在变 |
| 6. 正式跑 | `tfc.solve(model, folder='output', time_forward=..., strict=True)` |

自检能发现的典型问题：没给 `p`（Cell 无流体）、`perm` 没生效（所有 `cond` = 0）、
参数名拼错、配了 `gr` 但 `fv0`/`g0`/`igr` 键不全或 `igr` 编号越界、`dt` 非法、
没有流体定义、`iterate` / `solve` 的未知选项没生效。

调试用取值函数都在 `tfc` 命名空间：`tfc.get_time` / `get_step` / `get_dt` /
`get_p` / `get_t` / `get_x`（`get_*` 返回 numpy 数组，可用 `shape=` 整形）；
相体积用 `tfc.get_v(model, fid=...)`（不给 `fid` 是总体积，两者相除即饱和度）。
结果不对时，先在**小模型**上打印这几个量，确认物理量级合理，再去调参数。

---

## 5. 单位一律 SI

| 量 | 参数名 | 单位 |
|---|---|---|
| 压力 | `p` / `prods[]['p']` | Pa |
| 渗透率 | `perm` | m² |
| 长度 / 网格坐标 | `create_cube(x=..., y=..., z=...)` | m |
| 时间 / 步长 | `time` / `dt` / `time_max` / `time_forward` | s |
| 温度 | `temperature` | K |
| 体积热容 | `denc` | J/(m³·K) |
| 导热系数 | `heat_cond` | W/(m·K) |
| 孔隙刚度 | `pore_modulus` | Pa |
| 注入速率（流体） | `injectors=[{'value': ...}]` | m³/s |

⚠️ 时间**不是**天/年：`dt_max=3600 * 24` 才是「一天」。年用 `365 * 24 * 3600`。

---

## 6. 核心建模范式

**空间分布函数** —— 物性写成 `(x, y, z) -> 值` 的闭包，交给 `create` 逐 Cell 调用
（下面这段可以单独运行）：

```python
from zmlx import create_ch4, create_cube, create_h2o, linspace, tfc

mesh = create_cube(x=(0, 100), y=(-0.5, 0.5), z=linspace(-100, 0, 21))

def get_k(x, y, z):
    return 1e-14 if -70 < z < -30 else 1e-15     # 储层 vs 盖层

def get_s(x, y, z):
    return {'h2o': 0.6, 'ch4': 0.4}              # 名字取自 fludefs 的 name

model = tfc.create(mesh, fludefs=[create_h2o(name='h2o'), create_ch4(name='ch4')],
                   porosity=0.3, perm=get_k, p=10e6, s=get_s, temperature=280)
print(tfc.check_seepage(model))                  # 空列表 = 通过
```

**边界条件**（写在代码里，没有单独的「边界」对象）：

| 想要 | 做法 |
|---|---|
| 定压边界 | 让边界 Cell 的**孔隙体积**极大：`porosity` 给分布函数，边界返回 `1e6`（其余 `0.3`）——孔隙体积一大，压力就基本不变 |
| 定温边界 | `denc` 给分布函数，边界返回 `1e20`（极大热容） |
| 封闭 | 不连 Face，或该 Face 的 `perm=0` |
| 不考虑重力 | 不传 `gravity`（默认 0） |
| 注入井 | `tfc.create(..., injectors=[{'cell': 0, 'fluid_id': 'h2o', 'value': 1e-4}])`，`value` 单位 m³/s |
| 生产井 | `tfc.create(..., prods=[{'index': idx, 't': [0, 1e20], 'p': [3e6, 3e6]}])`；`index` / `t` / `p` 三个都要给（漏一个只发警告、不生效），`p` 是井底压力 [Pa] |

---

## 7. 文档地图（先查再猜）

| 要查什么 | 去哪 |
|---|---|
| 某个 API 有没有 / 签名 / 完整 docstring | `python -m zmlx api --grep 关键词`；`python -m zmlx api tfc.create` 看全文；`--module tfc` 看子包、`--json` 结构化 |
| 建模全流程、常见陷阱 | `demos/ReadMe.md` |
| `create` / `iterate` / `solve` 的参数 | `tfc/ReadMe.md`，以及同名函数的 docstring |
| `Seepage` / `Cell` / `Face` / `FluDef` 的属性与单位 | `exts/_seepage.py` 的 docstring |
| 流体定义（`create_h2o` / `create_ch4` / `create_co2` …） | `fluids/ReadMe.md` |
| 相渗 / gr 曲线（`create_kr` / `create_krf`） | `krs/base.py` 与 `krs/ReadMe.md` |
| 化学反应（`create_reaction`） | `reactions/ReadMe.md` |
| 可运行的完整例子（100+ 个） | `demos/` 下各子目录；`demos/ReadMe.md` 有索引 |
| 基础物理过程的参考解、误差和复算方法 | [数值验证](verifications/ReadMe.md)，运行 `python -m zmlx.verifications` |

写新案例时**优先复制一个同类 demo 再改**（`demos/flow_1ph/` 最简单、`demos/hydrate/`
是场景级完整例子），比从零拼 API 可靠得多。

要找具体某个 demo 时，别靠猜文件名 —— 127 个 demo 都带一句话描述，直接检索：

```python
from zmlx.demos import find_demos           # 返回结构化 dict 列表

for item in find_demos('水合物 降压'):
    print(item['relpath'], '|', item['desc'], '|', item['main_signature'])
```

命令行（无需界面）: ``python -m zmlx find_demo 水合物 --json``；搜索范围含相对路径、
``desc``、模块文档、入口签名和写法标注；`--regex` 可用正则、`--limit N` 限制条数。
需要全部条目时调用原接口 `list_demo_files()`（返回 `[(绝对路径, 描述), ...]`）。

demo 都是 **import 安全**的：也可以直接 `from zmlx.demos.hydrate import prod_v2`，
调用它的 `create(...)` 拿到一个现成模型，再按需改参数（比从零写省一多半代码）。
