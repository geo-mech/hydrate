# zmlx.tfc — Thermal-Flow-Chemical 耦合引擎

`zmlx.tfc` 基于 `Seepage` 提供**渗流（流动）+ 传热 + 化学反应**的联合求解：
建模型 → 写物理参数 → 调 `iterate()` / `solve()` 推进。

**设计理念**：一步迭代所需的全部参数都应存进 `Seepage` 模型并长期保存；函数参数只做
「本次调用」的覆盖。这也是 `create()` / `set_solve()` 把配置写进模型的原因。

> 本文只做**导航 + 约定**：参数细节以 docstring 为准。属性 / tag 的完整表在
> `zmlx/tfc/_main.py` 的模块文档里，gr 的完整说明在 `zmlx/tfc/_cond.py` 的模块文档里
> —— 本文不再复制，避免两处漂移。

---

## 给 agent / 新用户的最短正确路径

```python
from zmlx import *

mesh = create_cube(x=linspace(0, 100, 21), y=(-0.5, 0.5), z=linspace(0, 50, 11))
model = tfc.create(
    mesh,
    fludefs=[create_h2o(name='h2o')],
    porosity=0.3, perm=1e-14,                     # 建模参数：经 **kwargs 透传给 set_model
    p=10e6, s={'h2o': 1}, temperature=280,        # p 必给（见下）
    dt_max=3600 * 24,
)
tfc.solve(model, folder='output', time_forward=365 * 24 * 3600)
```

**三条硬规则**（违反任何一条，代码都会「跑得通但结果不对」）：

1. **推进 TFC 模型用 `tfc.iterate()` / `tfc.solve()`，不要用 `model.iterate()`。**
   `Seepage.iterate()` 只是 `FlowSol.iterate`，**只解流动** —— 传热、换热、反应、
   `time/step/dt` 推进都不会发生。
2. **`p` 必须给。** `create` 自身没有 `p` 参数 —— 它经 `**kwargs` 透传给 `set_model`，
   而 `set_model` 的默认值是 None，此时
   `set_cell_ini` 会跳过 `set_pore` 与 `fill`：Cell 没有孔隙压力、也没有流体
   （`fluid_vol` / `pre` 停在哨兵值 1e-100）。
3. **参数名写错默认不会抛异常。** `create(**kwargs)` 里不认识的键会被 `set_model`
   丢掉，现在会发一条 `UserWarning`（含「`permeabilty → 应写 perm`」这类提示）、
   记进 `model.temps['ignored_kwargs']`，并由 `tfc.check_seepage()` 再报一次；
   `solve(**opt_sol)` / `iterate(**opts)` 里不认识的键默认仍**完全静默**（不报错、
   不生效），但键名会记进 `model.temps['ignored_solve_opts']` /
   `model.temps['ignored_iterate_opts']`，`tfc.check_seepage()` 同样会提示。
   想让写错的参数/选项**直接失败**（AI 生成的脚本建议这样）：`create`、`iterate`、
   `solve`、`set_solve` 都支持 `strict=True`，此时抛 `TypeError`（消息里同样有拼写
   建议）；不传 `strict` 时行为与旧版本一致。

---

## 核心入口

| 函数 | 作用 | 要点 |
|---|---|---|
| `tfc.create(mesh, **kwargs)` | 建模型 | 开关在签名里；`porosity/perm/p/s/temperature/denc/dist/pore_modulus/heat_cond/...` 经 `**kwargs` → `set_model`，见其 docstring「建模参数」；`strict=True` 时未知参数直接抛 `TypeError` |
| `tfc.set_model(...)` / `set_face(...)` / `set_cell(...)` / `add_mesh(...)` | 底层建模 | 写哪些 Face/Cell/流体属性，见 `_main` 模块文档的属性表 |
| `tfc.iterate(model, **opts)` | 推进一步 | 18 段流水线；可选 `condition / time_max / dt / slots / cond_updaters / diffusions / react_bufs`；`strict=True` 时未知选项抛 `TypeError`；返回实际迭代的模型数 |
| `tfc.iterate_until(model, target_time=...)` | 推到目标时间 | 返回 **`(n_loop, n_iter)` 二元组** |
| `tfc.solve(model, folder=..., **opt_sol)` | 主循环 + 定时写盘 | `time_max / time_forward / step_max / step_forward / monitor / show_cells / save_dt_min / save_dt_max`；`strict=True` 时未知的 `opt_sol` / `opt_iter` 键抛 `TypeError`；写盘布局见 docstring；**无头模式必须给终止条件**（见下） |
| `tfc.set_solve(model, **opt)` | 把求解配置存进模型 | `solve` 先读它，本次调用的关键字再覆盖它；`strict=True` 时未知键抛 `TypeError` |
| `tfc.check_seepage(model)` | 建模后自检 | 返回问题清单（空 list = 通过）；查 `p`/流体、`perm`/`cond`、拼错的建模参数/求解选项、gr 三件套与 `igr` 越界等 |
| `tfc.summary(model)` | 结果快照 | 返回 dict：`time`/`step`/`dt`、`p`/`t` 的 min/mean/max、各相体积；只统计、不做物理判断 |

选项细节一律看 docstring（`solve` / `iterate` / `create` 都带完整选项表）。

⚠️ **`solve` 必须有终止条件**：`time_max` / `time_forward` / `step_max` /
`step_forward` 至少给一个（也可以先用 `set_solve` 存进模型）。一个都不给时，无头模式
会抛 `ValueError` —— 否则它会以 `time_max = 1e100` 永远推进，脚本永远不返回；确实要
无限推进时显式传 `forever=True`。界面里手动调不受此限制（可以随时点「停止」）。

---

## 模块地图

| 文件 | 作用 | 包内别名 | 示例 / 状态 |
|---|---|---|---|
| `_main.py` | 核心：`create` / `solve` / `iterate` / 建模函数 | `tfc.seepage` | 全部 demo |
| `_base.py` | NumPy 适配（`as_numpy` / `SeepageNumpy`）、时间 / CFL / 配置工具 | — | `tfc.get_x` 等批量取值都走它 |
| `_cond.py` | 按 gr 更新 Face 的 `cond` | `tfc.cond` | 见模块文档；`create(gr=...)` 自动启用 |
| `_cap.py` | 毛管压力驱动的流体交换 | `tfc.capillary` | 无 demo；`create(caps=...)` |
| `_diff.py` | 溶质扩散（浓度按质量分数） | `tfc.diffusion` | `demos/flow_1ph/diffusion_with_gravity.py` |
| `_fluid.py` | 每步更新流体密度 / 粘度 | — | 内部使用；tag 可关 |
| `_heating.py` | 全储层**流体**的分布式加热 | ⚠️ 无别名 | 无 demo；点加热请用 `Injector` |
| `_inj.py` | 执行注入器 | — | 内部使用；`create(injectors=...)` |
| `_keys.py` | 动态属性键（`m_` / `n_` / `b_` / `f_` 前缀） | `tfc.attr_keys` | `tfc.model_keys(m)` / `cell_keys` / `face_keys` / `flu_keys` |
| `_opts.py` | `merge_opts` 字典合并 | — | 内部使用 |
| `_plt.py` | `show_cells` 画压力/温度/饱和度 | 直接导出 `tfc.show_cells` | — |
| `_prod.py` | 按「时间 → 压力」控制生产 Cell | ⚠️ 无别名 | 无 demo；`create(prods=...)` |
| `_sand.py` | 砂运移（实验性，梯度计算有已知误差） | `tfc.sand` | 无 demo |
| `_settle.py` | 支撑剂沉降（**已弃用，原定 2025-4-13 移除**） | ⚠️ 无别名 | 未接入 `iterate`，只能手动调 |
| `_slots.py` | 槽函数（`get_slots` / `get_slot`） | — | `iterate(slots=...)` 的扩展点 |
| `_solid.py` | 固体相备份 / 恢复 | — | 内部使用；靠 `has_solid` tag |
| `_step.py` | 按步数触发回调 | `tfc.step_iteration` | `demos/flow_thermal/well_heat_extraction.py` |
| `_time.py` | 按时间触发回调 | `tfc.timer` | `demos/hydrate/co2_disp.py` |
| `_traj.py` | 追踪流体质点轨迹 | 直接导出 `tfc.get_cells_along` / `get_cells_along_seg` | — |
| `_vis.py` | 流动求解时临时改粘度 | `tfc.adjust_vis` | 无 demo |
| `_check.py` | 模型自检（`check_seepage`：返回「现象 + 原因 + 修法」清单，空 list = 通过） | 直接导出 `tfc.check_seepage` | — |
| `config.py` | `TherFlowConfig`（**已弃用**，2027-05-25 移除） | `tfc.config` | 新代码用 `create` / `iterate` |
| `subdomain/` | 子域拆分与并行 | 需 `from zmlx.tfc.subdomain import ...` | 只有设计说明，无 demo |
| `tests/` | 小测试 | — | — |

⚠️ **别名只在部分模块上存在**：`_heating` / `_prod` / `_settle` / `_fluid` 没有
`tfc.heating` 这类名字。要用它们请 `from zmlx.tfc._heating import add_setting`，
或走 `create(injectors=...)` / `create(prods=...)`。

⚠️ `_base.py` 里是 `get_recommended_dt`；`zmlx.exts` 里另有低层的
`calc_recommended_dt` —— 两者不是同一个函数，不要混用。

---

## 常用配方

**1）单相流动 + 自定义绘图**

```python
model = tfc.create(mesh, fludefs=[create_h2o(name='h2o')],
                   porosity=0.3, perm=1e-14, p=10e6, s=1.0)
model.add_tag('disable_ther')          # 只要流动
tfc.solve(model, folder='output', time_max=30 * 24 * 3600,
          extra_plot=lambda: plot(show_model, caption='最新状态'))
```

**2）流动 + 传热**

```python
model = tfc.create(mesh, fludefs=[create_h2o(name='h2o')],
                   porosity=0.2, perm=1e-15, p=20e6, s=1.0,
                   temperature=350, denc=2.0e6, heat_cond=2.5,
                   dt_max=3600)
```

**3）gr（导流折减）** —— 需要 `g0` / `igr` / `fv0` 三件套，`create(gr=...)` 会自动备份：

```python
from zmlx.krs import create_krf

model = tfc.create(mesh, fludefs=[...], porosity=0.3, perm=1e-14,
                   p=10e6, s=1.0, gr=create_krf(as_interp=True))
```

**4）定时器 / 步进器** —— 回调默认**不带参数**（要接模型写 `args=['@model']`）；
槽函数必须**通过选项**传进去（`iterate` 每步会重设 `model.temps['slots']`，直接赋值会被覆盖）：

```python
def log_state(model):
    print('t =', tfc.get_time(model, as_str=True))

tfc.timer.add_setting(model, time=3600.0, name='log', args=['@model'])
tfc.solve(model, slots={'log': log_state}, time_max=10 * 3600)
```

**5）重启续算**

```python
tfc.solve(fname='case.seepage', folder='output')   # 从文件加载并继续
tfc.solve(model, fname='case.seepage')             # 先存档当前模型，再继续
```

---

## 底层 API 去哪查

| 你要找的 | 位置 |
|---|---|
| `Seepage` / `Cell` / `Face` / `FluData` / `FluDef` / `Reaction` | `zmlx/exts/_seepage.py` 的 docstring |
| 网格（`SeepageMesh`、`Mesh3`、`create_cube` 的输入） | `zmlx/exts/_mesh.py`、`zmlx/meshes/` |
| 流体定义（`create_h2o` / `create_ch4` / `create_co2` …） | `zmlx/fluids/*.py` |
| 相渗 / gr 曲线（`create_kr` / `create_krf`） | `zmlx/krs/base.py` |
| 字段包装、属性键、保存节奏、绘图壳 | `zmlx/utils/fields.py`、`attr_keys.py`、`save_manager.py`、`gui_iterator.py` |
| 警告与日志（`warn` / `log` / `app_data`） | `zmlx/system/_warn.py`、`_app_data.py` |

这些包的公开 docstring 在 v1.9.52 一并补全过；写模型时遇到「这个参数什么单位」，
优先去对应文件看 docstring，而不是猜。

---

## 写完模型的自检清单

0. **先跑 `tfc.check_seepage(model)`**：空 list 才继续。它能查出「p 没给 / perm 没生效 /
   参数名拼错 / gr 三件套缺键 / dt 非法 / 没有流体定义」这些**不会抛异常**的错误。
1. `create` 时 `p` 给了吗？没给就 `model.get_cell(0).fluid_vol` 看是不是 `1e-100`；
   也可以直接 `print(tfc.summary(model))`，`fluid_volume` 全 0 / `p_mean` 异常时一眼能看出来。
2. 控制台有没有 `忽略了未知参数`（参数名拼错，警告里会写「应写 perm」这类提示）。
3. 只走一步：`tfc.iterate(model, dt=... 或 time_max=...)`，看 `tfc.get_time` / `get_step` 是否推进。
4. 想只算流动就 `add_tag('disable_ther')`；想算传热就别加这个 tag，并确认 `denc` / `heat_cond` 给了。
5. 有 `has_solid` 时确认最后一种流体是固体；有 `gr` 时确认 `fv0` / `g0` / `igr` 都存在。
6. 时间上限写的是 `time_max` / `time_forward` / `step_max`（`solve` 的 `**opt_sol`），
   写错不会报错；无头模式下一个都没给会直接抛 `ValueError`。

---

## 与其他模块的关系

- **输入**：`zmlx.exts`（`Seepage` / `SeepageMesh` / `FluDef` / `Reaction` 等）
- **流体**：`zmlx.fluids`（`create_h2o` / `create_ch4` …）
- **相渗 / gr**：`zmlx.krs`（`create_kr` / `create_krf`）
- **反应**：`zmlx.reactions`；场景里由 `hydrate.create_reactions()` / `icp.create_reactions()` 等生成
- **绘图**：`zmlx.fig` / `zmlx.plt`，或 `tfc.show_cells`
- **高层场景**：`zmlx.scen.hydrate`、`zmlx.scen.icp`、`zmlx.scen.geothermal` 都建在 tfc 之上

---

## 弃用清单（写新代码时避开）

| 对象 | 状态 | 替代 |
|---|---|---|
| `tfc.config.TherFlowConfig` | 2027-05-25 后移除 | `tfc.create` / `set_model` / `iterate` |
| `tfc.parallel_iterate` | 2026-12-9 后移除 | `tfc.iterate` |
| `tfc.parallel_sync` | 2026-12-9 后移除 | `tfc.iterate_until` |
| `zmlx.tfc._settle` | 原定 2025-4-13 移除，已过期仍在包里 | 无（未接入流水线） |
| `dv_relative`（属性 / `create` 参数） | 2027-6-17 后移除 | `cfl` |
| `tfc.solve(gui_mode=...)` | 2027-07-15 后移除 | `gui.execute(lambda: tfc.solve(...))` |

---

## 已知边界

- `has_solid=True` 时，**最后一种流体**必须是固体（`_solid.backup` 按此约定弹出）。
- `gr` 要求 `fv0` / `g0` / `igr` **三个键都注册**，否则整个模型都不更新 `cond`
  （单条 Face/Cell 缺属性时则是逐条静默跳过）——详见 `_cond` 模块文档。
- `heat_cond` 会写两个同名 `g_heat`：Face 上是**导热通量**、Cell 上是**流固换热系数**，
  两者含义不同。
- `create()` 未给 `gr` 时 `bk_fv=False`，**不会**写 `fv0`；`set_model` 直接调用时默认 `True`。
- 扩散的浓度是**质量分数**（不是 mol/L），`fa_d` 的单位要按此理解。
