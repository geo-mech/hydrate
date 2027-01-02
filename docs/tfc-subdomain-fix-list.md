# TFC 子域并行（`zmlx.tfc.subdomain`）修复清单

- 来源：`test_logs/2027-01-01-subdomain-test-report.md`（2027-01-01）
- 被测版本：zmlx 1.11.7（`cb13439`），Python 3.15.2，Windows 10 x64
- 测试模型：一维 10 单元单相水柱（`tfc.create`；左 2 MPa / 右 1 MPa 定压；perm=1e-14 m²；
  `dt=1e5 s`、`disable_update_dt`）；一维导热模型（10 单元，`heat_cond=1`，`disable_flow`）
- 复现脚本：`%TEMP%\zml_subdomain_test\`（`subdomain_check.py`，`probe13/14/15/17/18/22.py`）
- 测量约定：`core.parallel_enabled = False`，OMP / OPENBLAS / MKL = 1（子域已并行，关闭内核并行；实测略快）

## 总览（按修复优先级）

| 编号 | 优先级 | 问题 | 位置 |
|---|---|---|---|
| 1 | P0 | 虚拟模型继承真实模型的注入器 / 生产设置（`cell_id` / `index` 错位） | `_virtual_groups.py:44-45,59` |
| 2 | P0 | 重叠拆分的子域不满足耦合流动，结果错误且不收敛 | `_virtual_groups.py` / `_model.py:144-177`（设计） |
| 3 | P1 | `space['time']` 与模型时间不一致时静默失效（时间倒退、不计算） | `_model.py:233,247` |
| 4 | P1 | 虚拟面 `heat_cond` 默认 0 → 导热被静默关闭 | `_virtual_groups.py:92-93` |
| 5 | P2 | `is_group` / `create_group` 校验不一致（空列表、tuple、assert） | `_model.py:42-43,70-78` |
| 6 | P2 | 无 `check_dt` tag 的标准模型每次都发 RuntimeWarning | `_model.py:137-138` |
| 7 | P2 | `space['dt']` 只是近似对齐：模型时间可超调；缺说明/提示 | `_model.py:233-252`（文档） |

---

## [P0-1] 虚拟模型继承真实模型的注入器 / 生产设置，Cell 索引错位

- [ ] **现象**
  - 真实模型 `add_injector(cell=0, fluid_id=0, value=1e-6)` 后拆成 `cells 1..4` 与 `cells 5..9`
    两块子域：两个虚拟模型的 `injector_number` 都是 1，且继承的注入器 `cell_id=0` 仍指向**本地** 0 号单元。
    第二块子域的本地 0 号是真实 5 号单元（内部单元，体积小 1e6 倍），单步后真实 5..9 号压力被抬高最多
    **4e5 Pa**（错误结果）。
  - 真实模型带 `prods`（文本 `prod_settings`，如 `index=2` 目标 0.5 MPa）时，两个虚拟模型都继承同一条
    `index=2`；第二块子域本地 2 号 = 真实 7 号单元被错误施加生产控制。
- [ ] **复现**：`probe15.py`（A2/A3）、`probe18.py`（E3）
- [ ] **原因**：`_virtual_groups.py:44` 用 `real_models[0].get_copy()` 做模板，`:45` 的
  `clear_cells_and_faces()` 只清 Cell/Face；`Seepage.clone` 会连 `injectors`、`prod_settings` 文本等一起拷贝；
  子域建好后 `configs['injectors']` 又 `add_injector` 一份，共两份。
- [ ] **修复建议**
  - 生成模板时清除所有依赖真实模型 Cell 索引的模型级配置：
    - `model.injector_number = 0`（该属性 setter 专门用于清空注入点）；
    - 生产设置：`put_configs(model, text_key='prod_settings', data=[])`（或 `_prod.set_settings(model, [])`）；
    - 同类 text 配置也要核查（如 `cap_settings`、`fluid_heating` 等含 Cell 索引的键）；
    - 或改成**白名单**：模板只保留流体定义 / keys / tags / 物性，不带任何井与模型级配置。
  - 文档写明：真实模型上的井不会自动带入子域，需用 `configs['injectors']` 显式配置。
- [ ] **验收**
  - 带注入器 / `prods` 的真实模型拆分后：虚拟模型 `injector_number == 0`，`prod_settings` 为空；
    同场景 `iterate` 后与「无注入器真实模型」的拆分结果一致；
  - `configs['injectors']` 显式配置的注入点仍生效、且只一份、位置正确。

## [P0-2] 重叠拆分的子域不满足耦合流动，结果错误且不收敛

- [ ] **现象**
  - 共享 2 个单元的两块子域（0..5、4..9）模拟一维流动：最终压力呈「左半 2 MPa / 右半 1 MPa」台阶，
    与完整模型 max|Δp| = **5.55e5 Pa**；dt 缩到 1000 / 100 s 时误差 4.79e5 / 2.22e5 Pa；
    跑 200 步（T=2e7 s）仍 5.52e5 Pa，不趋于线性稳态。
  - （对照：**不相交**拆分 + 切口面 cond=0 的完整模型，偏差仅 9.6e-6 Pa，一致。）
- [ ] **复现**：`subdomain_check.py` 第 4 项、`probe11.py`、`probe12.py`
- [ ] **原因**：`configs` 的面只连接本子域自己的 Cell，跨子域切口没有通量交换；
  `split` 把共享 Cell 的模型排到不同组后，组间只是「后跑组用局部解覆盖共享 Cell」的
  Gauss–Seidel 更新（`_model.py:144-177`），没有界面条件/通量耦合。
- [ ] **修复建议**
  - 若要做「大模型拆分」：需补界面通量机制（相邻子域交换界面面的流量，或 halo 单元固定为上一轮值作 Dirichlet），
    并给出一维/二维与完整模型的收敛判据；
  - 若短期不做：至少在文档/`create_virtual_groups` docstring 明确「当前只支持互不交换流量的分区；
    有耦合流动的模型拆分会得到错误结果」，并考虑在检测到共享 Cell 的配置时发警告。
- [ ] **验收**：重叠子域一维算例与完整模型偏差随 dt 减小并收敛（或文档+警告已明确限制，需求方确认）。

## [P1-3] `space['time']` 与模型时间不一致时静默失效并倒退

- [ ] **现象**：真实模型已推进 5 步（time=5e5）后建虚拟子域（模板继承 time=5e5）；
  `space = sd.create(groups, dt=1e5)` 默认 `time=0`；`sd.iterate(space)` 后 `space['time']=1e5`（倒退），
  `n_loop=0`，真实数据完全不动，**没有任何警告**。
- [ ] **复现**：`subdomain_check.py` 第 5 项、`probe8.py`
- [ ] **原因**：`_model.py:233` `time = space.get('time', 0.0)`；模板 `get_copy()` 拷贝了真实模型的 `time`。
- [ ] **修复建议**
  - `create` 未显式给 `time` 时从组内模型推断（如取 `max(get_time(m))`），或 `iterate` 检查
    `space['time']` 与模型时间一致性：目标时间小于模型时间时 `raise ValueError`（或警告并修正）；
  - `space['time']` 单调不回退（`_model.py:247` 先改后算，异常时会留下脏值，可调整为先算后写）；
  - 文档补「续算时须显式 `time=tfc.get_time(real)`」。
- [ ] **验收**：已推进模型 + 默认 `time` 时不再静默空转（要么正确推进、要么明确报错）；`space['time']` 不倒退。

## [P1-4] 虚拟面 `heat_cond` 默认 0 → 导热被静默关闭

- [ ] **现象**：config 的 face 不写 `heat_cond` 时（`_virtual_groups.py:92` 默认 0.0）
  `set_face(heat_cond=0)` 把 `g_heat` 写成 0。一维导热测试：不给 `heat_cond` 时温度停在初值
  （与参考差 6.9 K）；显式给 `heat_cond=1.0` 时与参考差 **5.7e-14 K**（正确）。
- [ ] **复现**：`probe22.py`
- [ ] **修复建议**
  - 默认值不要用 0.0：改为 `heat_cond = f_data.get('heat_cond')`（None 时不写 g_heat，语义更清楚）；
  - 导热模型（未 `disable_ther` / 存在 `g_heat` 键）拆分且 config face 缺 `heat_cond` 时发警告；
  - 文档明确：面的 `area/dist/perm/heat_cond` 必须按真实模型对应值填写（`perm` 缺省 0 → cond=0 同理）。
- [ ] **验收**：缺 `heat_cond` 时有明确提示或文档说明；给了 `heat_cond` 的导热拆分与参考一致。

## [P2-5] `is_group` / `create_group` 校验不一致

- [ ] **现象**
  - `is_group({'models': [], 'cell_copy': None})` 返回 **True**（docstring 说 `models` 非空）；
  - `is_group` 接受 tuple 形式的 `models`，但 `create_group` 的 `assert isinstance(models, list)` 会拒绝；
  - 两处均用 `assert`（`python -O` 下失效），不符合仓库「用 ValueError/TypeError」约定。
- [ ] **位置**：`_model.py:42-43`、`:70`、`:78`
- [ ] **修复建议**：`is_group` 加 `len(models) > 0`；list/tuple 二选一统一（建议两边都接受 list/tuple 或都只认 list）；
  `assert` 换成带说明的 `TypeError` / `ValueError`。
- [ ] **验收**：`is_group({'models': []}) is False`；`create_group((m,))` 与 `create_group([m])` 行为一致；
  非法输入抛明确异常。

## [P2-6] 无 `check_dt` tag 的标准模型每次都发 RuntimeWarning

- [ ] **现象**：`_model.py:137-138` 对没有 `check_dt` tag 的模型每次 `iterate` 都发
  `RuntimeWarning: 模型 … 没有 check_dt 标签`；而 `check_dt` 是可选的手工 `add_tag`（`tfc/_main.py` tag 表），
  标准 `tfc.create` 模型默认没有 → 正常使用也刷警告。
- [ ] **位置**：`_model.py:137-138`
- [ ] **修复建议**：删除该警告，或只在确实需要提醒的情形（未 `disable_update_dt` 且无 `dt_max`/`cfl`）
  对每个模型提示一次（或并入 `tfc.check_seepage` 的自检项）。
- [ ] **验收**：标准 `tfc.create` 模型调用 `sd.iterate` 不再输出该 RuntimeWarning。

## [P2-7] `space['dt']` 只是近似对齐（模型时间可超调），缺说明/提示

- [ ] **现象**：`space.dt=1.5e5`、模型 `dt=1e5`：第一轮后 `space.time=150000` 而 `model.time=200000`，
  `n_loop` 在 1/2 间波动；不同子域步长不同时彼此时间也不一致。
- [ ] **位置**：`_model.py:233-252`
- [ ] **修复建议**：文档（`ReadMe.md` 与 `iterate` docstring）写明「`dt` 只是对齐间隔，各子域实际时间可超出最多
  一个自身步长」；可选：`iterate` 结束后用模型实际时间更新 `space['time']`，或与实际偏差过大时发警告。
- [ ] **验收**：行为与文档一致；测试覆盖非整数倍 dt 的情况。

---

## 建议补的回归测试（模块目前 0 测试、0 demo）

新建 `zmlx/demos/operators/test_subdomain.py`（unittest，不依赖 `th.dll`，一维 10 单元模型即可）：

1. `split`：不相交进同组、重叠进不同组、三模型链、空输入；
2. 两模型同 group + `ThreadPool(2)`，与单模型串行参考逐位相等（Δp=0、`n_loop=N`）；
3. 虚拟子域不相交拆分 vs「切口面 cond=0」完整模型（阈值 < 1 Pa）；
4. 导热拆分：config 给 `heat_cond` 与参考一致（< 1e-9 K）；缺省行为的明确性（警告或文档）；
5. 已推进模型（t>0）建子域 + `sd.create(groups, dt=...)`：不得静默空转/时间倒退；
6. 带 `injectors` / `prods` 的真实模型拆分：虚拟模型不继承井配置；`configs['injectors']` 只生效一份；
7. `is_group` / `create_group` 边界输入；`sd.iterate` 对标准模型无 RuntimeWarning。

## 备注（非本次 7 项，建议顺带处理）

- `CellCopyTask` 存的是 Cell 的裸 `handle`（`tfc/_base.py:2825-2831`）：`create_virtual_groups` 之后再对虚拟模型
  `add_cell` / `remove_cell`（C++ vector 扩容）可能令句柄失效。测试中未复现故障，但建议在 docstring 限制
  「创建后不要再增删 Cell；需要改结构请重建 `create_virtual_groups`」。
- 模块文档（`subdomain/ReadMe.md`）目前只列接口，建议补「适用/不适用场景」和上面几条约束。
