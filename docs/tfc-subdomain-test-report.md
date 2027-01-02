# TFC 子域并行（`zmlx.tfc.subdomain`）功能测试报告

- 日期：2027-01-01（Asia/Shanghai）
- 执行：WorkBuddy（DeepSeek-V4.1-Flash），张老师工作副本
- 被测：`zmlx/tfc/subdomain/`（`create` / `create_group` / `is_group` / `iterate` / `split` /
  `create_virtual_groups`），仓库版本 v1.11.7（`cb13439`），未改仓库代码
- 环境：Python 3.15.2；zmlx 1.11.7；内核 `zmlx/exts/zml.dll`（SHA-256 `3aff3ec02f90ae6c…`）；
  Windows 10；16 逻辑核；`core.parallel_enabled = False`，OMP / OPENBLAS / MKL = 1（子域之间并行）
- 测试脚本：`C:\Users\zhang\AppData\Local\Temp\zml_subdomain_test\`（汇总 `subdomain_check.py`；
  分项 `probe2.py`–`probe22.py`）
- 测试模型：一维 10 单元单相水柱（`tfc.create`，左 2 MPa / 右 1 MPa 定压，perm=1e-14 m²，
  `dt=1e5 s`、`disable_update_dt`）；另有一维导热模型（10 单元、`heat_cond=1`、`disable_flow`）

## 一、结果总览

| # | 测试项 | 结果 |
|---|---|---|
| 1 | `split()` 按 Cell 交集分组 | ✅ 通过（`[[0,1],[2]]`） |
| 2 | 两个模型同 group、`ThreadPool(2)` 并行 10 步 vs 单模型串行参考 | ✅ 逐位一致（Δp=0，`n_loop=10`） |
| 3 | 虚拟子域**不相交**拆分（0..4 / 5..9）vs 完整模型（切口面 cond=0） | ✅ max\|Δp\|=9.6e-6 Pa |
| 4 | 虚拟子域**重叠**拆分（0..5 / 4..9）vs 完整模型 | ❌ max\|Δp\|=5.55e5 Pa 且不收敛（问题 2） |
| 5 | 已推进模型（t=5e5）建虚拟子域 + 默认 `time=0` 建 space | ❌ `space.time` 倒退、`n_loop=0`、无警告（问题 3） |
| 6 | 虚拟面导热：config 不给 / 给 `heat_cond` | ❌ 不给时导热被关；给了则与参考 5.7e-14 K 一致（问题 4） |
| 7 | 真实模型带注入器 / 生产设置（`prods`）时拆分 | ❌ 每个子域继承一份，`cell_id` / `index` 错位（问题 1） |
| 8 | 三子域重叠（0..4 / 3..7 / 6..9）分组 | ✅ 得到 2 组 `[2,1]`（A、C 同组，B 另一组） |
| 9 | 注入点 config（`pos` / `fluid_name` / `rate`） | ✅ 生效（压力有明显响应） |
| 10 | 温度等 Cell 属性经 `cell_copy` 同步 | ✅ 温度一致（300.5…304.5 K） |
| 11 | `is_group` 与 `create_group` 边界一致性 | ⚠️ 空 models / tuple 不一致（问题 5） |
| 12 | 无 `check_dt` tag 模型的警告 | ⚠️ 每次迭代每个模型发 RuntimeWarning（问题 6） |
| 13 | `space.dt` 非模型 dt 整数倍 | ⚠️ 模型时间可超调（问题 7） |
| 14 | 60×60 两模型同组并行时长 | ✅ 2×串行 0.18 s → 同组 0.11–0.12 s；内核并行关 0.11 s 略快于开 0.12 s |
| 15 | 虚拟模型创建后再 `add_cell` 并 `cell_copy` | 未复现故障（句柄是否长期安全不确定，见「局限」） |

## 二、可用部分（机制成立）

- `split()`：贪心按 Cell 集合有无交集分组，三模型重叠链得到 `[[0,2],[1]]` 语义正确。
- 多模型同 group 并行：结果与串行逐位一致；`n_loop` 记录 `iterate_until` 轮数正确。
- 虚拟子域（不相交）：`create_virtual_groups` 建虚拟 Cell/Face、`CellCopyTask` 正反同步、
  `iterate_until` 时间对齐均正常；与「切口面断开」的完整模型一致（9.6e-6 Pa 为求解顺序差异）。
- `cell_copy` 会拷贝 Cell 的全部数据（含 temperature 等属性）。
- 自定义 `injectors`（`pos` + `fluid_name` + `rate`）能生效。
- 性能：把子域放 `ThreadPool(2)` 并行有收益（~0.6× 双模型串行耗时）；关闭内核并行后略快。

## 三、发现的问题

### 问题 1【严重】虚拟模型继承真实模型的注入器 / 生产设置，cell 索引错位

- 现象：真实模型 `real.add_injector(cell=0, fluid_id=0, value=1e-6)` 后
  `create_virtual_groups([real], [cells 1..4, cells 5..9])`：
  - 两个虚拟模型的 `injector_number` 都是 1（各继承了一份注入器）；
  - 其注入器的 `cell_id=0` 仍指向虚拟模型自己的 0 号单元——对第二块子域，本地 0 号 = 真实 5 号单元
    （内部单元，孔隙体积小 1e6 倍）；单步后真实 5..9 号压力被注高最多 4e5 Pa（错误解）。
  - 真实模型带 `prods`（文本 `prod_settings`，例：`index=2` 目标 0.5 MPa）时，两个虚拟模型都继承同一
    `index=2`；第二块子域本地 2 号 = 真实 7 号单元也被错误施加生产控制（p 变化 ~100 Pa）。
- 原因：`_virtual_groups.py` L43-45 / L59 用 `real_models[0].get_copy()` 做模板，
  `clear_cells_and_faces()` 只清单元和面；`Seepage.clone` 会连注入器、`prod_settings` 文本等一起拷贝。
  configs 里另外配置的 `injectors` 也会叠加（共两份）。
- 建议：模板初始化时清空/重建注入器、`prod_settings`、以及任何带 Cell 索引的模型状态
  （或改成只拷贝物性/流体定义/模型 tag/键表），并在文档写明「真实模型上的井不会自动带到子域」。

### 问题 2【严重/功能】重叠拆分的子域不满足耦合流动，结果错误且不收敛

- 现象：两个共享 2 个单元的子域（0..5、4..9）模拟 1D 流动，最终压力是「左半 2 MPa / 右半 1 MPa」
  的台阶，与完整模型 max|Δp| = 5.55e5 Pa；缩小步长（dt=1000 / 100 s）误差 4.79e5 / 2.22e5 Pa；
  跑 200 步（T=2e7 s）仍是 5.52e5 Pa，不趋于线性稳态。
- 原因：`configs` 的面只连接本子域自己的 Cell，跨子域的切口没有通量交换；`split` 把共享 Cell 的
  模型分到不同组后，组间是「后跑的组用局部解覆盖共享 Cell」的 Gauss–Seidel 式更新，没有界面条件/通量机制。
- 结论：该功能目前只能处理「物理上互不流通」的分区；「拆大模型并行求解」这个主要用途未实现，
  不建议直接使用。修法是增加子域界面通量（halo + 固定边界值或界面耦合算子），不是一行改动。

### 问题 3【中】`space['time']` 与虚拟模型时间不一致时静默失效

- 现象：真实模型已推进 5 步（time=5e5）后 `create_virtual_groups`，虚拟模型继承 time=5e5；
  `space = sd.create(groups, dt=1e5)` 默认 `time=0`；`sd.iterate(space)` 后 `space['time']=1e5`
  （倒退），`n_loop=0`，真实模型数据完全没动，无任何警告。显式 `time=tfc.get_time(real)` 后正常。
- 原因：`_model.py` L233 `time = space.get('time', 0.0)`；模板 `get_copy()` 拷贝了真实模型的 `time`。
- 建议：`create` 未给 `time` 时从 group 内模型时间推断，或 `iterate` 检查 `space['time']` 与
  模型时间一致性并报错/警告；文档补「续算时须显式给 time」。

### 问题 4【中】虚拟面 `heat_cond` 默认 0，导热被静默关掉

- 现象：config 的 face 不写 `heat_cond` 时 `_virtual_groups.py` L92 取默认 0.0 → `set_face(heat_cond=0)`
  把 g_heat 写成 0。一维导热测试：不给 heat_cond 时温度停在初始值（对比参考 6.9 K 偏差）；
  显式给 `heat_cond=1.0` 时与参考差 5.7e-14 K。
- 建议：未给 `heat_cond` 时不传该参数（让 `set_face` 不写 g_heat），或文档明确「导热必须显式给」。

### 问题 5【低】`is_group` / `create_group` 校验不一致

- `is_group({'models': [], ...})` 返回 True（docstring 说 models 非空）；`create_group` 用 assert 拒绝空列表。
- `is_group` 接受 `models` 为 tuple，`create_group` 只接受 list（tuple 抛 AssertionError）。
- 另外两处均用 `assert` 而非 ValueError（`python -O` 下失效）。

### 问题 6【低】`check_dt` 警告噪声

- `_model.py` L137-138 对没有 `check_dt` tag 的模型每次迭代都发
  `RuntimeWarning: 模型 … 没有 check_dt 标签`；而 `check_dt` 是手工 `add_tag` 的可选项，
  标准 `tfc.create` 模型默认没有 → 正常使用也一直报警。要么删掉，要么改成只提示一次/降级为 debug。

### 问题 7【低/说明】时间对齐是近似的

- `space['dt']` 只是对齐间隔：模型步长与其不成整数倍时会超调（space.time=150000 时 model.time=200000，
  `n_loop` 在 1/2 间波动）；各子域步长不同时时间彼此也不一致。文档已有半句说明，建议写得更明确。

## 四、结论

- 子域框架的底层拼装（`split`、同组多模型并行、虚拟模型 + `CellCopyTask` 同步、时间推进）可运行，
  在「互不相交/互不耦合」的场景下结果正确。
- 作为「大模型分域求解」的核心用途目前**不能用**：重叠拆分不对（问题 2）；
  带井模型拆分还会错误继承注入器/生产设置（问题 1）；另有时间记账（问题 3）、
  导热默认值（问题 4）等坑。
- 建议优先级：问题 1（正确性/易踩） > 问题 2（功能核心） > 问题 3、4 > 5、6。
  在修复并补上回归测试（模块目前无 demo、无测试）之前，不建议在正式算例中使用。

## 五、附：测试脚本

- `subdomain_check.py`：汇总（split / 多模型并行 / 不相交 / 重叠 / 时间错位 / is_group）
- `probe13.py`–`probe15.py`：注入器继承、prods 继承、dt 错位、温度拷贝
- `probe16.py`–`probe18.py`：prods 影响、自适应步长
- `probe22.py`：导热拆分（heat_cond）
- 以上均在系统临时目录，未入库。
