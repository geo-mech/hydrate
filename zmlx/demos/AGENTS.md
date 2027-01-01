# AGENTS.md

本文件规定 `zmlx/demos/` 的组织和编写方式。兼容性和行为回归遵守[包级约定](../../AGENTS.md)。
已有 demo 也是用户复用的脚本。保留调用入口、默认参数、单位和输出含义。

本 agent **只在 `zmlx/demos/` 内工作**，不改本目录以外的文件。demo 把 `zmlx` 当库用；需要改
`zmlx` 的 API 时把需求写清楚，交给 Python 侧 agent（见 `projects/zml/AGENTS.md`）。
C++ 内核见 ZML C++ 包的 `AGENTS.md`。

## `desc` 是硬要求

GUI 的 `DemoView`（`zmlx/scen/demo_center/demo_view.py`，2026-11-10 由
`zmlx/ui/plugins/demo_menu.py` 并入）靠 `zmlx.demos.list_demo_files()`
（`demo/__init__.py`）列出 demo：

1. 用 `zmlx.algs.list_files` 扫本目录下所有 `.py`（含 `__Trash`/`debugging`，共 193 个）；
2. **跳过**路径含 `__Trash` 或 `debugging` 的文件；
3. 取出所有 `# **` 注释行，**拼接成一段代码后整体 `exec()` 一次**
   （`code_config` 的 `line_by_line` 默认为 `False`，`list_demo_files` 也没传它）；
4. 看得到的命名空间里 `desc` 是否是非空字符串；
5. 返回 `[(绝对路径, 描述), ...]` —— 当前 127 条。

**每个可运行的 demo 都必须有 `# ** desc = '...'`。** 没有 `desc` 的文件在 GUI 里**不可见**
—— 辅助模块（`__init__.py`、`path.py`、`opath.py`）和 `test_all_demos.py` 正是靠这一点不被当成
demo 列出来。因为所有 `# **` 行是**拼接**后一次 exec（不是逐行 exec），多行描述可以直接用
**隐式字符串拼接**：

```python
# ** desc = 'line1\n' 'line2\n' 'line3'
```

## 运行与批量测试

```bash
python zmlx/demos/flow_1ph/darcy_1d.py            # GUI 模式（默认）
python zmlx/demos/flow_1ph/darcy_1d.py --no-gui   # 无头模式，图存到文件
python zmlx/demos/test_all_demos.py [--jobs N] [--timeout N] [--verbose]
```

### import 安全回归测试

```bash
python zmlx/demos/test_import_all_demos.py               # 默认：分批子进程，能发现 import 阻塞（约 2s）
python zmlx/demos/test_import_all_demos.py --isolate     # 每模块一个子进程（最严格，约 20s）
python zmlx/demos/test_import_all_demos.py --in-process  # 单进程（<1s，发现不了阻塞）
python zmlx/demos/test_import_all_demos.py --module flow_2ph/oil_disp_wat.py  # 只测一个
```

`zmlx/demos/` 下除 `__Trash` / `debugging` 外的模块（含辅助模块）都必须 **import 安全**：
顶层只做 import / 常量 / 函数定义；import 不阻塞、不建窗口、不写文件、不改
`cwd` / `sys.path` / 环境变量。新增 demo、改顶层代码后跑一遍。
（spec 存在 = 作者承诺 import 安全；测试把它变成可回归的。）

入口一律 `gui.execute(main, close_after_done=False)`，且**只在 `if __name__ == '__main__'`**
里调用（`gui.execute` 内部自己处理 GUI / 无头，不要写进函数里）。

批量测试按[包级约定](../../AGENTS.md)确认范围、以最低优先级启动并限制并发。脚本以
`--no-gui` 启动子进程，在 `test_output_<时间戳>/test_report.log` 分开记录超时与失败。
它只检查运行状态。回归时要用原输入对比受影响算例的关键数值、曲线和图形。
不得缩短模拟时间、修改默认参数或删除困难算例来掩盖失败。需要快速排查时另用临时副本。
测试结束后按[包级约定](../../AGENTS.md)的「测试记录（必做）」在 `test_logs/` 写记录并更新
`test_logs/INDEX.md`（含演示总数、通过/失败/超时/错误和报告路径）。

## 目录组织

| 目录 | 领域 | 常用 API |
|---|---|---|
| `flow_1ph/` | 单相达西流、扩散 | `Seepage`（手写）、`tfc.create` |
| `flow_2ph/` | 两相驱替、重力分异 | `tfc.create`、`FluDef`、`create_kr` |
| `thermal/` | 纯热传导、EGS | `model.iterate_thermal()` |
| `hydrate/` | 水合物生成与开采 | `hydrate.create`、`hydrate.solve` |
| `heavy_oil/` | 原位转化（ICP） | `icp.create` |
| `mech/` | 固体力学（FEM） | FEM 模块 |
| `spring/` | 弹簧-质量动力学 | FEM 动力学 |
| `flow_dy/` | 流体惯性 / 压力波 | `Seepage`（手写）+ `model.iterate(fa_s/fa_q/fa_k)`（`api='raw'`） |
| `flow_thermal/` | 流动 + 传热耦合 | `tfc.create(heat_cond=...)` |
| `aqueous/` | 水溶液对流扩散 | `tfc.create`、多组分 |
| `plt/` | matplotlib 绘图 demo | `fig`、`plot` |
| `others/` | 杂项（DFN、IP、sand 等） | 各式 |
| `tests/` | 底层 DLL / 函数测试 | 直接调 `zml` |
| `operators/` | 数值算子的验证脚本（不进入 demo 列表） | `zmlx.operators.*` |
| `gui_input/` | GUI 交互控件示例（pyqtgraph ParameterTree） | `pyqtgraph` |
| `debugging/` | 调试中的草稿（**不计入 demo 列表**） | — |

⚠️ `frac/` 目前只有一个空的 `__init__.py`（没有任何 demo），别照它建新目录。
`__Trash/` 是废弃代码，不要引用或复活。

⚠️ 岩体力学的**课堂**演示（原 `rock_mech/`，16 个损伤力学案例 + 参数界面配置）已迁到独立的
教学项目 [teaching](https://gitee.com/geomech/teaching)（`teaching/damage/`），不再随 `zmlx`
分发；那边有自己的「教学演示中心」，不占用本目录的示例中心。

## Demo 写法约定

**高层 demo**（多数）用 `tfc.create()` 或场景级 helper（`hydrate.create()`、`icp.create()`）：

```python
model = tfc.create(mesh, porosity=..., p=..., s=..., perm=...,
                   fludefs=[...], gravity=(0,0,-10), dt_max=...)
tfc.solve(model, time_forward=..., folder='output')
```

**底层 demo**（教学 / 调试）手搭 `Seepage`：

```python
model = Seepage()
c = model.add_cell(); c.pos = [x, y, z]; c.set_pore(...)
face = model.add_face(i0, i1); face.cond = area * perm / dist
model.iterate(dt=...)
```

关键公式：`face.cond = area * perm / dist` —— 两个 cell 之间流动的传导系数。

⚠️ **两种写法不能混**：用 `tfc.create()` / 场景 helper 建的模型，推进**必须**用
`tfc.iterate()` / `tfc.solve()`；`model.iterate()` 只是 `FlowSol.iterate`（只解流动），
不会做传热、换热、反应，也不推进 `time` / `step`。另外 `tfc.create()` 的 `p` 必给，
否则 Cell 不建孔隙也不填流体。完整规则见 [`zmlx/tfc/ReadMe.md`](../tfc/ReadMe.md)
的「最短正确路径」。

### 历史案例的写法标注（不删文件，2026-12-12 起）

⚠️ **不删既有案例**：`CONTRIBUTING.md` §2 的约定是「**不删文件**，废弃代码停用即可」，
所以历史案例（旧写法、旧版本、测试、未完成）**一律保留**，只在文件头加标注：

```python
# ** legacy = "手搭 Seepage + model.iterate；推荐 tfc.create + tfc.solve（参考 flow_2ph/gravity.py）"
# ** style = "可统一写法：用 tfc.set_solve 替代 set_text(key='solve')"
# ** api = 'raw'     # 特意用底层 API（主题就是机制）
```

- `legacy`：有更推荐的写法（值里给替代方案 + 参考文件）；
- `style`：写法可统一到官方入口，**等价替换、不影响结果**；
- `api = 'raw'`：**故意**用底层 API 的教学案例（`darcy_1d` / `two_cells` /
  `pressure_blocks` / `thermal.py`，以及 `flow_dy` 的 3 个动力学案例）；
- 部分案例的 `desc` 还带 `【旧写法】/【旧版本】/【测试】/【未完成】/【参考】/【底层写法】`
  前缀，让示例列表里直接可见。

⚠️ **新 demo 不要带这些标注**；也**不要**为了"统一写法"删 demo、删 `desc` 或删 spec ——
要改就按标注里的替代方案**新增**一个，旧案例留着做对照。完整说明见
[`ReadMe.md`](ReadMe.md) 的「写法标注」一节。

### 空间函数模式

核心建模范式：把物性写成 `(x, y, z) → 值` 的闭包，再传给 `tfc.create(porosity=..., perm=...,
s=..., p=..., temperature=...)`：

```python
def get_k(x, y, z):
    return 1e-14 if -70 < z < -30 else 1e-15   # 储层 vs 盖层

def get_s(x, y, z):
    return {'ch4': 0.5, 'h2o': 0.5}
```

### 边界条件（写在代码里，不是配置）

- **定压**：把边界 Cell 的**孔隙体积**设成 `1e6`（`porosity` 给分布函数、边界返回 `1e6`）
  → 流动中压力几乎不变
- **定温**：把 `denc` 设成 `1e20`（巨大热容）
- **封闭**：不连 face（或 `perm=0`）
- **井**：`model.add_injector(cell=..., flu=..., value=rate)`（流体速率单位 m³/s），或场景创建器里的
  `prods=[{'index': ..., 't': [0, 1e20], 'p': [...]}]`（`index` / `t` / `p` 缺一不可，
  漏了只发警告、该条不生效）

### 可视化

```python
def show(model, jx, jz):
    x = tfc.get_x(model, shape=(jx, jz))
    p = tfc.get_p(model, shape=(jx, jz))
    # ... 用 fig 或 plot 模块画

tfc.solve(model, extra_plot=lambda: show(model, jx, jz), ...)
plot(on_figure, caption='Results')     # 自动适配 GUI / 无头
```

**若这个 demo 有 spec**（`zmlx/scen/demo_center/specs/` 下有同路径文件）：绘图**完全不用改**
—— 从参数界面运行时，界面会自动把 `plot(...)` 重定向到本页；直接跑脚本时仍画在**中间**的
标签页。

⚠️ **不要**再写「优先画到当前控件」（`gui.plot_on_current` 那套）：参数界面不再接收曲线，
那条命令也不再生效（`zmlx/scen/demo_center/plot_service.py` 已删除）。

范例：`flow_1ph/two_cells.py` 的 `draw_curves` ↔ `scen/demo_center/demo_param_view.py`
（通用界面提供参数 / 示意图 / 脚本；从界面运行时 `plot` 自动重定向为界面内的标签页）。
⚠️ 界面**不写推进循环**、也不该被 demo import —— 依赖方向永远是 `scen` → `demos`。

### 路径 helper

- **`from zmlx.demos import get_path`** —— 取 demo 根目录。这是**当前正确**的用法
  （`demo/__init__.py` 里的 `SelfPath(__file__)`，`scen/demo_center/demo_view.py` 就是这么 import 的）。
- `demo/opath.py` —— 输出路径：`opath`（= `get_path`）、`set_output`（= `set_path`），
  转出自 `zmlx.io.path`。
- ⚠️ `demo/path.py` 与 `demo/get_path.py` **都是废弃的转发 shim**（各自带 `DeprecationWarning`，
  分别声明 2027-05-25 / **2026-04-15** 后移除，后者**已过期**）—— 新代码不要 import 它们。

## 新建 / 修改 demo 时

1. 第一行写 `# ** desc = '简洁的中文描述'`
2. 入口用 `gui.execute(main, close_after_done=False)`
3. 按现有 demo 惯例 `from zmlx import *`
4. 代码自包含，中文注释
5. 优先 `tfc.create()`（除非该 demo 就是要教底层机制）
6. 放进与物理领域匹配的子目录
7. 不引用、不修改 `zmlx/demos/` 以外的文件
8. **可调参数写进 `main` 的命名参数**（若这个 demo 以后要配参数界面，见
   `zmlx/scen/demo_center/`）：`def main(jx=50, jz=50, perm=1e-14, ...)`，**不要**只在函数体里
   写死常量、也不要只放在模块级变量里 —— 默认值写在签名里，它是**唯一来源**，界面不复制一份。
   `main()` 仍然要能**无参调用**（`python xxx.py` 照旧跑默认参数）。
9. **界面配置不要写在 demo 里**：标题 / 图标 / `OPTIONS` / `draw_sketch` / `hint` 全部写到
   `zmlx/scen/demo_center/specs/<相对路径>.py`；demo 只保留 `# ** desc` / `# ** highlight`
   + `main` + 物理代码。加界面的完整规范见
   [`zmlx/scen/demo_center/AGENTS.md`](../scen/demo_center/AGENTS.md)。

   - **spec 存在 = 有参数界面**；没有 spec 的 demo 只打开脚本（安全网）。
   - 默认值仍只有 `main` 签名一个来源，spec 不写 `default`。
   - spec 的 `icon` 可用 `base64:`；改了 sketch 后用
     `python zmlx/demos/_gen_icons.py --only <demo> --apply` 重生成（写回 spec）。
   - `main()` 仍然要能**无参调用**（`python xxx.py` 照旧跑默认参数）。
