# CHANGELOG

## v1.11.7 (2027-01-01)

文档：主 Readme 不再专门介绍 `ToughHydrateOperator`，说明只保留在算子自身及相关 Demo、测试与验证文档中。

- 两份 README 删除 TOUGH+HYDRATE 商业软件声明块与许可证节的算子注记；`CONTRIBUTING.md` 删除对应句子。TOUGH+HYDRATE 的验证对照链接保留在主 Readme 的验证章节。
- 仅文档改动，未改代码与行为；未运行 demos / verifications。

## v1.11.6 (2027-01-01)

[行为变更] 修复替换拓扑后模型内置求解器沿用旧连接、越界索引破坏拓扑，以及分步流动算子在禁用压力属性时误写几何数据、惯性参数缺省值和边界处理与内核不一致的问题。

- 支持用空边表构建孤立节点。自行持有的独立求解器在换图后仍需调用 `reset()`。
- 流动基准模块导入时不再改写环境变量，发行包排除算子目录下的本地动态库（DLL、SO、dylib）。

## v1.11.5 (2027-01-01)

许可证改为 MIT；登录改为完全可选：未登录时 `WebLicense.check_once()` 只向终端打印提示，不再自动弹出登录窗口。

- 许可：`LICENSE` 改为 MIT（任何人可自由使用、修改、分发，含商用，须保留版权声明与许可声明），`pyproject.toml` 加 `License :: OSI Approved :: MIT License` 分类器；README、CONTRIBUTING、`zmlx/exts/ReadMe.md` 等措辞同步。随包的 C++ 内核库（`zmlx/exts/` 下的 DLL / `zml.so`）同样按 MIT 授权，源码暂不公开。
- 登录：`zmlx/exts/_lic.py` 的 `WebLicense.check_once()` 删除未登录时自动调用 `gui.show_reg_tool()` 的 6 行；联网查询、每个 feature 每次运行只查一次的闸门、终端提示与不抛异常契约不变。新增回归测试 `zmlx/tests/test_login_no_popup.py`（2 项）。[行为变更] 未登录时不再自动弹出登录窗口；登录入口保留，完全由用户发起。
- 仅删除界面副作用与文档/许可元数据改动，未触及数值路径；未运行全量 demos / verifications。

## v1.11.4 (2026-12-31)

公开类 `PnwTopology` 改名为 `SeepageTopology`，并改为绑定独立内核库 `seepage_topology.dll` / `seepage_topology.so`（不再由 `zml.dll` 导出）。v1.11.1–v1.11.3 尚未推送，`PnwTopology` 未到达外部用户，故不保留旧名、旧模块与兼容转发。

- Python：`zmlx/exts/_pnw_topology.py` 改名 `_seepage_topology.py`，导出 `SeepageTopology`（`zmlx.exts` 与 `zmlx` 顶层同名导出）；`Seepage.get_topology()` 返回 `SeepageTopology`，`Seepage.set_topology(topo)` 接受 `SeepageTopology`，行为、规模约束与「重置 Cell / Face」语义不变。模块改用独立的 `DllCore` 加载 `seepage_topology.dll`（Linux 为 `.so`）：库缺失时 import 发 `RuntimeWarning`、调用抛 `RuntimeError` 并提示缺库或更新；独立库自行定义 `ZML_APP_STATES`，内核错误经该库错误队列传到 Python。
- 内核库：拓扑的 22 个 C 导出（4 个既有 `new_pnw_topology` / `del_pnw_topology` / `pnw_topology_save` / `pnw_topology_load`，16 个 `pnw_topology_*` 查询与修改，以及 `seepage_get_topology` / `seepage_set_topology`）从 `zml.dll` 移到 `projects/zml/zmlx/exts/seepage_topology.cpp` 构建的独立库（C++ 包 0.2.3）；导出名与签名不变，`zml.dll` 导出 3888 → 3866。新增通用扩展库构建脚本 `build_ext.bat` / `build_ext.sh`。
- 工具与测试：`zmlx/exts/__init__.py` 模块地图、`_seepage.py` 类型标注与文档同步改名；测试 `test_pnw_topology.py` 改名 `test_seepage_topology.py`，新增 1 项独立库检查（共 22 项）；`tools/smoke_exts.py` 增加 `seepage_topology` 检查；`tools/verification/check_release.py` 的必需 Windows 内核库改为 8 个（加入 `seepage_topology.dll`），相关说明同步。
- 验证：`test_seepage_topology` 22 项、`test_flow_steps` / `test_flow_step_operators` 23 项通过；`smoke_exts.py` 通过（主库 + 五个扩展库）；C++ `exports.py check` 8 个库 8 匹配（`zml.dll` 3866、`seepage_topology.dll` 149）；`check.py includes` 29 entries / 223 paths / 0 errors、`check.py compile` 29/29。
- 未运行：`zml.so` / `seepage_topology.so` 的 Linux 构建、全量 verifications 与 demos。

## v1.11.3 (2026-12-31)

- 文档：补充行为回归与测试记录约定——重大改变须先告知用户并取得确认，再运行 demos / verifications 并对比新旧结果，测试进程以最低优先级启动并按 CPU / 内存限制并发；新增 `test_logs/` 测试台账（README、INDEX、TEMPLATE），每次测试记录范围、结果、缺口与复跑方法。

## v1.11.2 (2026-12-31)

- 文档：`PnwTopology` 模块说明、`set_topology` 与 `Seepage.set_topology` 的 docstring 改为如实描述：通过校验后 `set_topology` **把每个 Cell / Face 重置为默认值**（流体、孔隙、导流、驱动势、自定义属性清空——内核 `data_ty::set_topology` 的既有行为，导出未改动）。它的用途是先装骨架、再填物性；要在已有模型上改连接而保留物性，先导出各 Cell / Face 的数据、调用后再按新编号写回。此前写的「不搬动物性数据」没有说明会清空，容易误读。**只改文档，未改动任何代码。**
- 测试：`test_pnw_topology.py` 新增 `test_set_resets_cell_and_face_data`，把「清空物性」这一既有行为钉住（21 项）。
- 验证：21 项通过；新旧 `zml.dll` 全量 verifications A/B 52/52，2881 个数值逐位相同。

## v1.11.1 (2026-12-31)

新增 `PnwTopology`：把孔隙网络的连接图（内核 `pnw::topology_ty`，Seepage 的 Cell / Face 共用这一结构）导出到 Python（C++ 0.2.1）。此前这个类在 DLL 里只能创建与存盘，Python 侧没有任何绑定。现有的 `Seepage` 接口与全部既有导出不变。

- 新增 `zmlx.exts.PnwTopology`（绑定在 `zmlx/exts/_pnw_topology.py`，拥有内核句柄）：
  - 构造：`PnwTopology()` 空图；`PnwTopology.from_links(first, second, *, node_number=None)` 由 link 两端一次建图（`node_number` 缺省为 `max + 1`，有孤立 node 时须显式给出）。
  - 查询：`node_number`、`link_number`、`coord_number`（平均配位数）、`empty()`；`get_links()` → `(first, second)` 两个 uint64 数组；`get_link(i)` → `(n0, n1)`；`get_node_adj(i)` → `(node_ids, link_ids)`，与 `Seepage` 的 `cell.get_cell(j)` / `cell.get_face(j)` 一致；`get_node_link_number(i)`；`get_link_id(n0, n1)`（不存在返回 -1）。
  - 修改：`add_node()`、`add_link(n0, n1)`（不建 node；已有则返回已有 link；相同或越界返回 -1）、`link(n0, n1)`（自动扩 node）、`remove_link(i)` / `remove_links_of_node(i)` / `remove_node(i)`（只删孤立 node）、`clear()`。`remove_*` 返回调用方应对逐 link / 逐 node 数据做的搬运：`[('copy_back', i), ('pop_back', 0)]`——删除时最后一个元素搬过来填坑，调用方须对自己的数据做同样的搬运。
  - 存取：`save(path)` / `load(path)`（内核序列化格式）。
- `Seepage` 新增 2 个方法：`get_topology()` → `PnwTopology`（**拷贝**，独立对象，修改不影响模型）；`set_topology(topo)` 用独立对象替换模型的连接关系，node 数 / link 数须等于 Cell 数 / Face 数且每条 link 连接两个不同的已有 node，否则抛 `RuntimeError` 且模型不变。**通过校验后每个 Cell / Face 被重置为默认值**：流体、孔隙、导流、驱动势、自定义属性全部清空——这是内核 `data_ty::set_topology` 的既有行为（`apply_geometry` 从几何建模型用的是同一个调用），本次导出**未改动**它。因此 `set_topology` 的用途是先装骨架、再填物性；要在已有模型上改连接而保留物性，调用方先导出各 Cell / Face 的数据、调用后再按新编号写回。
- 老内核缺导出时抛 `RuntimeError`（提示更新 `zml.dll` / `zml.so`）；不新增登录检查。
- 测试：新增 `zmlx/demos/operators/test_pnw_topology.py` 20 项——建图与输入校验、查询、增删与搬运操作、与 `Seepage` 的邻接一致、拷贝独立、往返逐位一致、替换连接关系、规模不符拒绝、存取。
- 验证：全量 verifications 新旧 `zml.dll` A/B 52/52 通过，2881 个数值逐位相同；既有 28 项流动步骤测试通过；`smoke_exts.py` 通过。未运行：全量 demos、`zml.so` 重建。

## v1.11.0 (2026-12-30)

新增作用于 `Seepage` 的无状态流动步骤函数并导出到 Python，可以在 `zmlx.operators` 里以算子的形式组合或替换 `iterate` 的各个部分（自定义相渗或驱动势、由外部求解器给出分相体积、Stokes 流动与渗流耦合等）。这是把 `flow_sol_ty` 拆成分步函数（T-20261230-03，两批）；现有的 `Seepage.iterate`、`FlowSol`、`FlowOperator` 与 `seepage_fs_*` 导出全部保留，默认行为与数值不变。

- `Seepage` 新增 8 个方法（绑定在 `zmlx/exts/_flow_steps.py`；`zmlx.exts` 新增导出 `FlowCoefficient`、`PressureSolution`）：
  - `uniform_fluid_number()` → `int`：把各 Cell 的流体数组补齐到最大相数，返回相数。
  - `update_flow_properties(*, upwind=None)` → `FlowCoefficient`：`fluid_n`、`cell_volume`、`face_conductance`、`phase_conductance`、`phase_conductance_unit_kr`、`face_drive`、`phase_drive`（相数组形状 `(face_number, fluid_n)`）。只读模型；不给 `upwind` 时按 Face 上一步分相体积的符号取上游（静止的 Face 取两端平均），因此须在 Face 的 `dv` 历史被清空之前调用；`upwind` 给出取值 -1 / 0 / 1 的数组时按给定方向。
  - `solve_pressure(dt, *, conductance, drive=None, volume=None, area=None, rate=None, inertia=None, p0=None, cv=None, coef=None, solver=None)` → `PressureSolution`（`fp`、`dv`、`v_next`、`dv_rela`）。一次组装一次求解，不缩步、不改模型；`coef` 一次带入物性步骤的体积、导流与驱动；惯性项须同给 `area` / `rate` / `inertia`；`p0` / `cv` 同给时覆盖孔隙 p(V) 的线性化；`solver` 缺省为内置共轭梯度法（容差 1e-12）。`dv` 的正方向为 Face 的第一个 Cell 指向第二个 Cell。
  - `transport_fluids(dt, face_dv, coef, *, cell_volume_target=None, exchange=True)` → `dict`（`transport0`、`transport1`、`exchage_by_dr`）：默认路径的输运内核，先清空 Face 的 `dv` 历史再填入本步的分相体积。
  - `transport_phases(volumes, *, strict=True)` → `int`：按给定的分相体积（形状 `(face_number, fluid_n)`）输运，返回非零 (Face, 相) 的个数；`strict` 时超量或非有限输入抛 `RuntimeError` 且模型不变，否则沿用截断。
  - `init_upwind(coef)` → `(face_number, fluid_n)` 的 int8：各 (Face, 相) 的初始方向（上一步分相体积的符号；静止面按两端相饱和度取，相同为 0）。
  - `update_upwind(coef, sol, dt, *, has_inertia, upwind)` → `(next, changed)`：按解出的相势差 `drop + phase_drive` 判断新方向（阈值 ±1e-3）。
  - `plan_phase_transport(coef, sol, dt, *, has_inertia)` → `(volumes, depletion, cfl)`：冻结收敛后的分相通量，并给出耗尽比与 CFL。
- 组合顺序（与 `iterate` 的默认路径逐位一致）：`uniform_fluid_number()` → `update_flow_properties()` → `solve_pressure(dt, coef=coef, solver=…)` →（`dv_rela` 超过目标 CFL 时自行缩步重算）→ `cells_read(index=ca_p, pointer=fp)`、`faces_read(index=fa_q, pointer=dv / dt)` → `transport_fluids(dt, dv, coef, cell_volume_target=v_next)`。写回方向：`cells_read` / `faces_read` 把数组写进模型，`cells_write` / `faces_write` 是从模型导出到数组。implicit_upwind 路径：`init_upwind` → 迭代（`update_flow_properties(upwind)` → `solve_pressure` → `update_upwind`）→ `plan_phase_transport` 给出 `depletion` / `cfl` 决定缩步 → `transport_phases`（不做 `exchange_by_dr`，重力已含在分相体积里）。
- 新增 `zmlx/operators/flow_steps.py`（算子）：
  - **组合算子** `FlowStepOperator`（默认路径）与 `ImplicitUpwindFlowStepOperator`（implicit_upwind 路径）：只用上述 8 个导出在 Python 侧组合出一步渗流，负责 CFL 缩步、耗尽比缩步、写回与失败时的状态保留；迎风迭代的外层循环和异常都在 Python 侧，C++ 只提供每一步的无状态函数。参数（`fa_s` / `fa_q` / `fa_k` / `ca_p`、`cfl`、`solver`）与返回类型 `FlowResult` 和 `FlowOperator` 相同，可直接互换。
  - **步骤算子** `UniformFluidNumber`、`FlowProperties`、`PressureSolver`、`FluidTransport`、`PhaseTransport`、`UpwindInit`、`UpwindUpdate`、`PhasePlanner`：每个只做一件事，可单独调用，也可以在中间改写系数（例如替换相渗透率）后再交给下一步。
- 内核库（`zml.dll` / `zml.so`，由 `zmlx/exts/zml.cpp` 构建）新增 8 个导出：`seepage_uniform_fluid_number`、`seepage_update_flow_properties`、`seepage_solve_pressure`、`seepage_transport_fluids`、`seepage_transport_phases`、`seepage_init_upwind`、`seepage_update_upwind`、`seepage_plan_phase_transport`（C++ 包 0.2.0）。加载的内核不含这些导出时，上述方法抛 `RuntimeError`。不新增登录检查。需随重新构建的内核库生效。
- 已知差异（设计使然）：`solve_pressure` 接收的是调用方传入的裸数组，不做 `FlowSol.iterate` 对惯性属性的边界夹取（`area` 夹到 [1e-10, 1e10]、`|rate| ≥ 1e10` 当 0、`k ≤ 0` 或 `> 1e30` 当 1e-30）。组合算子在属性值处于正常范围时与内核逐位一致；传入边界值时两条路径可能不同。
- 性能：基准脚本 `zmlx/demos/operators/bench_flow_steps.py`，报告见开发仓 `archive/cpp/2026-12-30-flow-steps-benchmark.md`。与内核整包路径（`FlowOperator`）相比，Python 侧组合的开销是每步固定的 ctypes 往返成本：默认路径约 +0.36 ms，implicit_upwind 路径约 +0.60 ms，与模型规模无关。两相柱上每步墙钟时间的比值：n = 100 时 1.7× / 3.1×，n = 1 000 时 1.24× / 1.51×，n = 10 000 时 1.0× / 1.05×。单线程、WinPython 3.13.2。
- 文档：`zmlx/operators/ReadMe.md` 的算子表加一行；`TODO.md` 的已完成清单加一条。
- 验证：MSVC 19.29（v142）重建 `zml.dll`，WSL（g++ 13.3）重建 `zml.so`（第一批）；`exports.py check` 7 个库 7 匹配（`zml.dll` 3870 个导出），`smoke_exts.py` 通过。`demos/operators/test_flow_steps.py` 15 项、`test_flow_step_operators.py` 8 项通过：单相达西柱、两相柱（带与不带重力）、带惯性的链，以及 implicit_upwind 路径的静态 / 惯性、有 / 无 CFL、含压力写回，组合算子与孪生模型的 `iterate` 逐位一致（Face 分相体积、Cell 相体积、写回的压力与流量、`dt` / `cfl` / `dt_modify_times`）；`solve_pressure` 的通量守恒、`dv_rela`、`p0` / `cv` 覆盖与输入校验；`transport_phases` 的回放、拒绝超量与截断。`test_transport` 5 项与 `tests/test_implicit_upwind.py` 通过。新旧 `zml.dll` 全量 A/B（Python 代码固定，WinPython 3.13.2）：52 项 verifications 各 52/52 通过，506 项检查、2881 个数值逐位相同；135 个 demos 逐条退出状态相同（119 OK / 0 FAIL / 16 TIMEOUT，超时集合相同，均为 600 s 限时下计算量过大的水合物长时算例等）。
- 未完成验证：`zml.so` 的第二批未重建（需在 WSL 中运行 `exts/build_in_wsl.bat`）；16 个超时的 demo 在限时内未跑完，其数值未被新旧对比覆盖。

## v1.10.22 (2026-12-30)

不再要求登录：未登录或离线时 zmlx 照常可用，计算速度与已登录相同；登录提示保留。

- 内核库（`zml.dll` / `zml.so`，由 `zmlx/exts/zml.cpp` 构建）把未取得在线登录时的限速比例设为 1.0（`ZML_SPEED_RATIO`），原先的减速不再发生。该比例只用于登录检查处的等待时间，不参与任何计算，数值结果、接口与默认设置不变；界面状态栏与计算过程中的登录提示保留，登录仍为可选。需随重新构建的内核库生效。
- 文档：ReadMe 的「登录与使用」改为登录可选（未登录、离线均可使用），「隐私声明」改为说明登录状态查询仍会联网、但不再是以使用为前提；`zmlx/exts/ReadMe.md` 的「登录与许可」同步。

## v1.10.21 (2026-12-30)

TOUGH+HYDRATE 是商业软件：`ToughHydrateOperator` 所需的 `th.dll` 不再随仓库或发行包分发，须联系作者并按作者指定方式用授权源码自行编译。

- 文档与提示：`zmlx/operators/tough_hydrate.py`、`th_dll/`、`operators/ReadMe.md`、`verifications/tough_hydrate/README.md`、demo/回归测试及主 ReadMe 补充商业软件声明；明确本仓库与发布包不随包分发 T+H 源码发行版、不发布 `th.dll`，如需使用请联系作者并按作者指定的方式自行编译；DLL 缺失时给出获取授权源码、本地编译与不得再分发的指引。
- 仓库与打包：开发仓与发布仓的 `.gitignore` 明确排除 `th.dll`（开发仓原有 `*.dll` 规则保留）；`pyproject.toml` 的 `exclude-package-data` 排除 `operators/**/*.dll`，即使本地存在 DLL 也不会进入 sdist 或 wheel；发布前自检 `check_release.py` 增加 wheel 含 `operators/*.dll` 的 FAIL 检查及对应单测。
- 更正 v1.10.16 的旧表述：当时称“构建产物随 wheel 打包”，与商业软件的许可要求不符；自本版本起 `th.dll` 仅限本地编译使用，不进入 git、sdist 与 wheel。

## v1.10.20 (2026-12-30)

`implicit_upwind` 的 Python 文档同步到 C++ 0.1.35 的最终语义：开启后各相按本步收敛的有符号体积分别输运（重力含在各相流量里，净流量为零时气水仍可相向流动），不再执行旧的 `exchange_by_dr`；固定步长下某相流出量超过存量会报错。仅文档改动，不启用 tag 时计算路径不变。

## v1.10.19 (2026-12-30)

新增默认关闭的 `implicit_upwind` 相迎风开关，补充求解器文档与回归测试；不启用时保持旧路径不变。

- 内核 `flow_sol_ty::iterate_auto` 在模型带 `implicit_upwind` tag 时，按本步各相势差迭代确定每条 Face 的分相上游（通常 1–2 轮、最多 32 轮，不收敛报错），并跳过旧的跨相重力交换 `exchange_by_dr`；不设 tag 时仍按上一步分相流量选上游，默认行为不变。C++ 包同步升到 `0.1.34`。
- `Seepage` / `FlowSol` / `tfc` 文档补充该 tag 的开关、迭代方式及与旧路径的差异；新增 `zmlx/tests/test_implicit_upwind.py`，覆盖默认旧路径的两网格换向序列与启用后静止接触面保持零流量。

## v1.10.18 (2026-12-29)

Windows 和 Linux 动态库构建脚本适配独立 ZML C++ 包的头文件目录，WSL 编译入口可从当前项目路径调用。

## v1.10.17 (2026-12-29)

新增 `ToughHydrateOperator` 的实验室尺度 `lab_diss` 三例与竖直二维 `prod_v2` 演示（均可对照 zmlx 原版）及对应回归测试，并在算子说明中补充入口。

## v1.10.16 (2026-12-27)

新增 TOUGH+HYDRATE 全耦合算子 `ToughHydrateOperator` 与 `th.dll` 构建链，补充发布前自检与 52+15 例验证文档的模型示意图和参数表。

- 新增 `zmlx/operators/tough_hydrate.py` 的 `ToughHydrateOperator`：把 TOUGH+HYDRATE v1.5 编译为共享库 `th.dll`，将 `Seepage` 映射成 T+H 输入卡片，在每个接受步内由 `th_step` 联立推进流动/传热/相变并写回压力、温度、饱和度与组分；支持平衡与动力学（`eos='kinetic'`）、盐（`inhibitor=`）、定流量井/加热（`wells=`）、非活动固定边界与瞬态边界（`inactive_cells=`/`transient_boundaries=`）、逐面 `face_d1=`、逐单元介质 `cell_media=` 及 Ballard 水合物密度（`hydrate_density='ballard'`）。
- 新增 `zmlx/operators/th_dll/`：TOUGH+HYDRATE v1.5 → `th.dll` 的源码与构建脚本（`th_dll_api.f90`、`th_shim.c`、`ifport_shim.f90`、`apply_gfortran_patches.py`、`apply_dll_patches.py`、`build_dll.sh`，Fortran `STOP` 经 `longjmp` 拦截、不终止宿主进程）；`th.dll` 与 `zmlx/exts/*.dll` 一样被 `*.dll` 忽略、不进入 git，重建需自备 T+H v1.5 源码。（2026-12-30 更正：TOUGH+HYDRATE 为商业软件，`th.dll` 不随仓库/发布包或 wheel 分发，须联系作者并按作者指定方式用授权源码自行编译，见 v1.10.21。）
- 新增 demo 与回归测试（`zmlx/demos/operators/`）：`tough_hydrate.py`（zmlx 1T/1P 柱模型 → `th.dll` 推进与写回一致性，`test_tough_hydrate.py` 9 项）、`tough_hydrate_cases.py` 与 `tough_hydrate_cases_data.json`（15 个 T+H 随包算例：平衡 6、动力学 6、含盐 3、井/加热 4；`test_tough_hydrate_cases.py` 5 项，约 9 s）；CH4 偏差 −0.02%~+0.34%、T RMSE ≤1.5e-3 K、写回 dp ≤4e-8 Pa。
- 文档：`operators/ReadMe.md` 算子表与 `TODO.md` 补 `ToughHydrateOperator` 条目（含 6 项后续）；`verifications/tough_hydrate/README.md` 新增算子版 15 例复算结果表，`__init__.py` 指向 demo 入口。

- 开发仓新增发布前自检 `tools/verification/check_release.py`：核对版本号两处一致、CHANGELOG 顶条、两份 ReadMe 同哈希、7 个内核 DLL 与 `python -m zmlx.verifications --list`；`--wheel` 在临时目录构建 wheel 并检查必需文件、排除项与 `build/` 残留；配套 9 项纯函数测试。
- 数值验证文档：52 个算例各增模型概念示意图 `model.png` 与主要参数表（统一版式：几何、边界、初值、关键符号），写入各算例 `ReadMe.md` 的「模型示意」小节并嵌入 10 份分组报告；导航统一增加「模型示意」、删去重复导航行；`test_references` 增加 `model.png` 与参数表检查。生成脚本为开发仓 `tools/verification/model_sketches.py`。
- 数值验证文档（TOUGH+HYDRATE 对照）：15 个算例（平衡 6、动力学 5、定流量井 4）各增模型概念示意图 `figures/model_<case>.png`（径向 / 2D / 一维柱 / 动力学算子版式），`tough_hydrate/README.md` 新增「模型示意与参数」小节（15 例参数总表 + 15 张图）；生成脚本为开发仓 `tools/verification/model_sketches_th.py`，`test_references` 增加相应检查。
- 验证报告：开发仓 `tools/verification` 测试数 39 → 48（新增发布前自检）。

## v1.10.15 (2026-12-27)

新增可独立调用的甲烷水合物动力学反应算子，补充 TOUGH+HYDRATE 复算与井口收支检查，保持默认求解路径不变。

- `HydrateKineticOperator` 支持按名称或显式索引选择反应组分。拒步不写回，跳过禁用的反应并保护掩码外单元、盐和冰。验证初始速率、双向质量与能量收支和拒步重试。
- `zmlx/verifications/tough_hydrate` 独立复算 15 例，提供加密参考、VB 逐时刻对照、步长试验和数值回归。井格按热容混合，分开报告甲烷释放与井口产出。径向井的分解量仍偏高，验证结果目录不进入包数据。
- 规则正交二维和三维 Mesh3 变黏度 Stokes 流新增可选的 `minres_dst` 预条件求解。补充外部流量输运的分相、折半和补运回归。
- 主 ReadMe 直达验证图册、10 组报告和 TOUGH+HYDRATE 对照。界面优先打开本地文档，同名算例说明和结果图可分标签查阅。补充时序、井口收支、步长图和路线图。

## v1.10.14 (2026-12-26)

- 数值验证：`stokes_2ph` 新增「变黏度闭环 流场相对初值变化」经验判据（参考 0.197 ± 0.005，实测 0.19695；冻结黏度反馈时该值为 0 会失败），重导 `result.json`（检查 499 项）；`ReadMe`、`REPORT.md`、`report/multiphase.md`、`reference_audit.md` 同步计数与说明。
- 开发仓：`tools/verification/test_recomputed.py` 新增 4 条 Stokes 故障注入测试（三维 Mesh3 误差偏离 1e-6 → 逐级一致判据失败；二维变黏度按常黏度解 → 变黏度 MAC 判据失败；`stokes_transport` 面流量反号 → 面流量重建与独立迎风判据失败；`stokes_2ph` 冻结黏度反馈 → 新判据失败）；`tools/verification/test_stokes_benchmark.py` 新增元数据规则校验；测试总数 33 → 38。
- 数值验证：`stokes` 算例新增两组——三维 Mesh3 变黏度（μ=1+x，MINRES，4/8/16 三级，4 项检查：散度、最细网格速度/压力误差、末两级速度误差比）与 depth/无限厚度极限（n=12；等厚二维 Mesh3 与 MAC 流量相对差 7.89% 仅记录；单层三维在壁间距 0.005 m/1e10/inf 下的 u/p/q 差，其中 inf 与二维一致的 3 项作判据）；检查总数 506 项（单相流组 8 算例 85 项）；`ReadMe`、`REPORT.md`、`report/flow.md`、`verifications/ReadMe.md`、`reference_audit.md` 同步，收敛图加三维变黏度曲线。
- 规模测试：`sweep.py` 每条记录附 `environment`（zmlx 与内核版本、内核 SHA-256、平台/CPU、Python/NumPy/SciPy 版本、线程限制、开始时间）与 `reference`（运行开始前同法测得的 `mac 100000 schur`、`box2 100000 schur` 参考点 `total_s`），供机器负载不同的时段折算；`stokes/ReadMe.md` 说明折算用法；现有 56 条 `benchmark.jsonl` 旧记录不含这两个字段。

## v1.10.13 (2026-12-26)

- 数值验证新增 `stokes_2ph` 算例：两相变黏度 Stokes 方腔的显式耦合（每步按饱和度更新黏度后重解、按面流量输运两相），核对守恒、不可压、CFL、饱和度有界、等黏度与均匀两相流场不变及低 Courant 顺序迎风极限（10 项检查）；验证算例总数 52、检查 498 项。
- 文档：`KNOWN_ISSUES.md` 新增第 4 节记录 17 个旧内核快照算例（12-21/22 导出，构建 261211；当前 261226）——498 项复算全部通过，但 48 项存储数值与复算值超出 `test_recomputed` 逐项阈值（均在各自容差内）；`REPORT.md`、`tools/verification/README.md`、`reference_audit.md` 同步该说明。
- 文档：`zmlx/verifications/flow/stokes/ReadMe.md` 补 2026-12-26 17:00 同机复核——参考点显示仍比表测时段慢 1.7–1.9 倍；该时段完整 Mesh3 三维 10 万格 Schur 端到端 12.03 s、二维 4.42 s（旧表 50.72/17.16 s），规模表与 `benchmark.jsonl` 仍保留 v1.10.9 数据未替换。
- 数值验证：17 个原由旧内核（构建 261211）导出的算例（`buckley_leverett`、`co2_mass`、`conduction`、`darcy`、`hydrate_*` 六例、`hydrostatic`、`ice_water_phase`、`insulated`、`pore_cycle`、`reaction_heat`、`theis_radial`、`thermal_advection`）在当前环境（内核 261226、zmlx 1.10.13）下重新导出 `result.json` 与 `result.png`：判据参考/容差/inputs 不变，131 项数值在旧容差内更新；`test_recomputed_matches_package` 恢复通过；`KNOWN_ISSUES.md` 第 4 节、`REPORT.md`、`tools/verification/README.md`、`reference_audit.md`、`verifications/ReadMe.md` 同步为已处置记录。

## v1.10.12 (2026-12-26)

- 数值验证：`stokes` 算例新增三维 `Mesh3` 加密阶组（用 `Stokes3DOperator` 取 8/16/32 三级、5 项检查：散度、最细网格误差、速度阶及与紧凑数组三级误差的相对偏差），三维 Mesh3 误差与紧凑数组逐位一致；验证算例 51 个、检查 488 项。
- 文档：数值验证报告 `REPORT.md` 与分组报告 `report/flow.md` 同步纳入 Stokes 流与方腔输运算例（51 个算例、488 项检查，单相流组 8 个算例、78 项检查，开发仓测试 33 项）。
- 文档：`FlowSol.transport` / `Seepage.transport` 的 docstring 与 `operators/ReadMe.md` 写明输运按 Face 编号顺序逐面扫描、组分比例取当前值，结果依赖 Face 编号顺序。

## v1.10.11 (2026-12-26)

- 数值验证新增 `stokes_transport` 算例：Stokes 方腔流场经 `Seepage.transport` 推进示踪剂，核对面流量重建、截面通量平衡、单元体积与示踪剂守恒、报告 CFL 及与独立顺序迎风递推的浓度偏差（9 项检查）；验证算例总数 51、检查 483 项。
- 修正 Stokes 规模表一格取整笔误（mac 1000 格 Schur 0.0023 → 0.0022，与 `benchmark.jsonl` 一致）；开发仓新增 `tools/verification/test_stokes_benchmark.py` 逐格核对规模表与原始记录。

## v1.10.10 (2026-12-26)

- 提速：`Stokes3DOperator` 与 `Stokes2DMeshOperator` 的 Mesh3 几何读取改为内核裸函数批量读出（新增私有辅助 `zmlx.exts._mesh._raw_mesh3`），多边形面积与形心、闭合和凸性校验向量化；结果与原实现一致，10 万格算子初始化约快 10 倍（本机同一时段三维 114.6 s → 11.2 s，二维 38.9 s → 3.4 s）。

## v1.10.9 (2026-12-26)

- 数值验证新增 Stokes 流的 Donea–Huerta 基准、变黏度与三维制造解，检查速度、压力、散度及网格收敛。附 1000 至 100 万单元的求解器对比、适用范围和复算脚本。

## v1.10.8 (2026-12-26)

- 二维交错网格、二维及三维 Mesh3 Stokes 算子新增 `solver`、`rtol`、`maxiter` 和 `info`，保留原直接法默认值。变黏度可选 MINRES，均匀常黏度网格可选 Schur 补共轭梯度或 Uzawa。新增 `solve_stokes_box` 紧凑数组入口和 `zmlx.demos.operators.stokes_solvers` 示例。

## v1.10.7 (2026-12-26)

- 新增 `Stokes2DMeshOperator`，用 Mesh3 的面和边构造 XY 平面流动网格，支持逐单元厚度、黏度和配套渗流网格生成。原规则网格 `Stokes2DOperator` 保持不变。
- `Stokes3DOperator` 的单层直棱柱可指定有效壁间距 `depth`，用 `np.inf` 忽略端盖阻力，返回流量仍按实际网格截面积计算。变厚度两相输运和二维、三维对照见 `zmlx/demos/operators/stokes2d_mesh.py`。

## v1.10.6 (2026-12-26)

- 新增 `zmlx.operators.stokes3d.Stokes3DOperator`，按 Mesh3 体网格和逐单元黏度求解三维封闭域流动。支持切向移动壁面、体积力及向 Seepage 内部面的带符号流量映射，二维算子保留。
- 增加 `Mesh3.add_body5` 以构造三棱柱和四棱锥，保留原 `add_body` 的约定。两相示例见 `zmlx/demos/operators/stokes3d.py`。

## v1.10.5 (2026-12-26)

- [行为变更] 修复 `Mesh3.create_tetra` 未填满长方体、四面体之间缺少共享面的问题。更新内核后按目标轴向步长分块，每块剖成六个四面体。重新生成的网格节点和体编号会变化，依赖编号的脚本请重建映射。可用 `SeepageMesh.from_mesh3` 核对体积和内部面数量。

## v1.10.4 (2026-12-25)

- 新增 `zmlx.operators.stokes2d`。数组接口 `solve_stokes_2d` 和 `Stokes2DOperator` 支持规则矩形腔体、逐单元动力黏度、移动顶盖及体积力，算子输出可直接用于输运的 Face 流量。
- 新增两相方腔示例 `demos/operators/stokes2d.py`，逐步更新混合黏度、求解流场并输运两相。用变黏度制造解、静水压、等黏度对照和质量收支验证。

## v1.10.3 (2026-12-25)

- 新增 `FlowSol.transport` 和 `Seepage.transport`，按外部给定的 Face 总体积流量输运流体，固定步长，跳过压力求解。支持流量写回和可选重力分异，输运不足时回滚。
- 需要含 `seepage_fs_transport` 导出的内核。原有 `iterate` 接口和默认行为保留。示例见 `demos/operators/external_flow.py`。

## v1.10.2 (2026-12-25)

- 在项目首页、随包 README 和使用指南中明确 IGG-Hydrate 的发展目标，补充研究路线图与数值验证报告入口。
- 路线图新增水合物瞬态计算、耦合机制与跨平台验证的研究方向，说明如何用数值对照、实验和现场数据检验模型。

## v1.10.1 (2026-12-25)

- ReadMe 顶部新增 IGG-Hydrate 封面，并将图片同步到随包数据目录。
- `MarkdownView` 支持正文大图按视口宽度自适应：大屏最大显示宽度为 920 像素，窄窗口等比缩小，小图标和显式小尺寸图片不放大。
- 修复相对图片路径在非仓库工作目录下无法按 Markdown `base_url` 解析的问题。
- 修复首次布局完成前缩放图片导致后续文本块高度为 0、ReadMe 后半部分显示截断的问题。

## v1.10.0 (2026-12-22)

1.9 系列（v1.9.1 – v1.9.115）的发布汇总：本周期的主线是**示例中心与 demo 参数化**、
**界面 / 绘图基础设施**、**数值验证与算子化**、**文档与 AI 建模可用性**；另有一批带
`[行为变更]` 的缺陷修正（见下文），使用相关旧算例时建议复核。逐版细节（含每一步的验证
数据）已存档到发布仓的
[CHANGELOG-1.9.x.md](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG-1.9.x.md)，
主文件只保留每个发布版本一条汇总。

- **示例中心**：新增 `zmlx/scen/demo_center/`，从卡片墙收敛为「右侧栏示例浏览 + 参数界面」；
  参数界面改由 `specs/` 声明（**spec 存在 = 有界面**），新增通用参数控件 `ParamEdit`、
  参数页 `DemoParamView` 与 `gui.demo_plot`。可开参数界面的 demo 从 8 个扩到 **127** 个，
  覆盖渗流 / 水合物 / 力学 / 热学 / 化学 / 岩体力学课程案例。
- **界面与插件**：主窗口瘦身，必加载装配移入 `setups/`；内置插件改为「一层目录 + `_` 前缀
  即机制」，内置插件默认加载，菜单按任务重新归类（演示类收进「帮助 → 示例」）；
  插件管理页重做为四段式并补筛选 / 重扫 / 临时加载。新增 AI 辅助、界面桥、GUI 接口说明书、
  运行环境、实时绘图控制面板等插件；补上状态栏运行状态灯、可拖拽侧栏、标签页重启恢复、
  安全启动、文件拖放打开、控制台内嵌图片与通知页重排。
- **绘图**：`MatplotWidget` 退回 **GUI 线程**渲染（`FigureCanvasQTAgg`）并自适应暗色主题；
  修掉 Linux / macOS 中文方框与负号缺字形，新增幂等的 `zmlx.plt.ensure_chinese_font()`；
  绘图链收敛到一次 GUI 命令，新增 `realtime_plot` 插件；明确「绘图内核不要修改 figure 尺寸」。
- **数值验证**：新增 `zmlx.verifications`（v1.9.91 起），基础算例从 6 个扩展到 **49 个**，
  覆盖单相流、两相流、传热、组分扩散与对流-弥散、层状介质串联、水合物 / 冰-水相变、
  反应溶解、孔隙储量、动力学系统与有限元，并补齐理论解、参考数据、对比图与故障对照；
  v1.9.111 新增数值验证总报告与 10 个分组报告。
- **算子与 API 治理**：新增 `zmlx.operators.flow.FlowOperator`（渗流：压力场 + 相质量输运）
  与算子目录约定；新增 `python -m zmlx api` 运行时 API 索引、`python -m zmlx find_demo`
  关键词检索、`python -m zmlx gui_api` 无界面枚举；`tfc.iterate` 支持 `int` 步长，
  `tfc.create` / `iterate` / `solve` / `set_solve` 支持可选的 `strict=True` 校验，
  公开建模入口的输入校验由 `assert` 改为显式 `TypeError` / `ValueError`。
- **AI 建模可用性**：新增 `tfc.check_seepage()`（建模自检）、`tfc.summary()`（结果快照）；
  未知建模参数改为带拼写建议的警告，`prods` 缺键与 `s` 写错不再静默，无头 `solve()`
  没有终止条件直接报错；新增 `zmlx/AGENTS.md`。内置 `ai_assistant` 插件自 2026-12-20 起
  停止维护（保留现有入口）。
- **文档**：把 `tfc`、`exts`、`fluids`、`reactions`、`krs` 等层的公开 API 补成「只读文档就能
  写对模型」的契约（仅 2026-11-20 一批就改了 169 个文件、1771 处 docstring）；
  新增 `CONTRIBUTING.md`（接口 / 结果两条兼容线），全库措辞中性化（不再点名底层实现）。
- **新增能力**：CO₂ 全相态物性表 `zmlx.fluids.co2_lyx`（补上液态 / 密相区）；`zmlx.io.JsonCodec`
  （对象 ↔ 纯数据编解码）；`version_at_least()`（`zmlx.version` 改走模块级 `__getattr__` 转发）。
- **新增演示**：8 个 DynSys 演示（二维桁架、LC 电路、摆波、TDR、TMD、二维鼓面、FPU、
  时间反转）、井截面取热、隐式稳定性的教学案例、一注一采与水平井 3D、二维 Stokes `dr`
  剪切测试，以及 16 个岩体力学损伤力学课堂案例（每案配参数界面与素材交接单）。
- **行为变更（已修正缺陷）**：`[行为变更]` 条目集中在相平衡 / 物性重采样与有限元形函数梯度——
  水合物相平衡插值（v1.9.93）、`co2_hydrate` 保留 22 个原始节点（v1.9.99）、平面应力 /
  平面应变与三维实体单元的形函数梯度坐标变换（v1.9.98）、`CaOH2_deshydra` 等距重采样
  （v1.9.102），以及 v1.9.107、v1.9.113 两轮全库审计修复；使用相关旧算例建议复核。
- **工程质量**：星号导入 508 → 47（只留包的再导出层与个别历史转发层），导入顺序交给
  Ruff isort，并把规则写进 `pyproject.toml` 供 IDE 共用；修正许可证声明与打包元数据、
  删除未使用的依赖；新增全量 demo import 安全检查；修复 v1.9.55 收窄 `tfc.seepage`
  命名空间造成的 94 处属性失效，以及 6 处转发名写错与若干过期弃用提示。
- **授权与仓库边界**：`License` 及全部公开成员弃用（2027-11-16 删除），离线 USB / 序列号授权
  退役，许可查询改为上报内核构建日期（只统计、不参与判定）；地热场景与「经典分形」演示
  插件移出本仓，岩体力学教学演示迁出至独立 `teaching` 项目；界面与绘图逐步转为按需维护，
  本仓只保留通用能力，发布仓网址更新为 `https://gitee.com/geomech/zmlx`。

## v1.9.0 (2026-10-21)
插件体系定稿、包名统一为复数、界面层集中修缮、登录 / 反馈链路收敛、日志与警告体系统一；以下要点汇总本次发布周期内的全部改动。

更早的 1.8 系列逐版记录（v1.8.1 – v1.8.44）见
[CHANGELOG-1.8.x.md](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG-1.8.x.md)。

- **插件体系定稿**：用「名单 + high/normal/low 三档优先级 + 禁用」取代浮点 rank；插件一律在独立命名空间执行（`__name__` 为 `'__zml_plugin__'`，兼容老写法并有警告），内置插件下沉 `plugins/builtin/`，文件名主推 `zml_plugin.py`；一批可选功能（图片浏览、样式表、VtkView、求解器、运行环境、彩蛋等 13 个）改为插件；`zmlx.ui.exts` → `zmlx.ui.plugins`。「设置 → 插件」重做为七列表格，名称 / 描述由插件头部 `# ** name` / `# ** desc` 自报，扫描移到后台线程，刷新只更新状态、不再整表重建。
- **包名统一改为复数（11 个包）**：`ui/widget`→`widgets`、`utility`→`utils`、`alg`→`algs`、`fluid`→`fluids`、`react`→`reactions`、`geometry`→`geometries`、`mesh`→`meshes`、`seepage_mesh`→`seepage_meshes`、`script`→`scripts`、`kr`→`krs`、`demo`→`demos`，除 `demo` 外均留兼容垫片（导入即发 `DeprecationWarning`，2027-10-16 删除）；`ui/widget` 下的顶层控件迁入 `ui/tabs/`。
- **界面层修缮**：状态栏拆成独立控件、修掉暂停点自死锁导致界面卡死、后台线程被连带析构导致的进程 abort、双击单元格在 WSLg 下段错误；新增图片浏览器、「帮助 → 架构」入门页、「标签列表」入口与自动刷新、用户管理页、运行环境检测；「设置 → 系统变量」按代码实际默认值重做；线程 / 控制台规则成文并新增 `ui.utils.thread_runner`，绘图（`MatplotWidget`）改为与线程无关、重图不再卡界面。
- **登录 / 反馈链路收敛**：通信统一到一个出口，机器码字段改用 `machine_id`、登录答复解析加固；新增登录记录 / 反馈记录页（姓名在上、邮箱在下）与「帮助 → 用户 / 查询」菜单；邮件改走服务端代发，反馈记录与备注改存服务端。
- **日志与警告体系**：警告统一走 `zmlx.system.warn`（多记一条日志并留当天 tag，可查弃用项是否仍被使用），日志统一走 `zmlx.system.log`，自动反馈搬到包入口且只发最近两个月。

## v1.8.0 (2026-08-10)
install_dep 支持 conda 优先回退 pip，About 用 Markdown 显示 CHANGELOG，Memory 显示标准文档。

更早的 1.7 系列逐版记录（v1.7.1 – v1.7.24）见
[CHANGELOG-1.7.x.md](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG-1.7.x.md)。

- 帮助菜单新增「修改记录」「未来工作」「检查更新」三个入口，并新增基于 git 的安全更新（CLI + pygit2 双后端）。
- UI 优化：DemoView 改为三列布局 + 排序 + 自适应行高 + 列宽约束，desc 列支持 HTML 渲染并按 13 个文件夹分类高亮、补上作者列；环境变量页改为滚动区表单布局 + 复选框 / 下拉框 / 数字框等智能控件；About 改为分组表单 + 可点击链接 + 8 个关键依赖检测与一键安装，版本号行的「日志」按钮用 Markdown 显示 CHANGELOG，同时移除硬件码显示及按钮；Memory 支持在 GUI 里显示 Markdown 标准模式文档。
- `install_dep` 统一 conda / pip 接口：优先 `conda install`，失败回退 pip；并新增 Windows 桌面启动器与一键编译脚本。
- 文档：优化 78 个 demo 的 desc 描述，完善 16 项环境变量配置说明，新增 `ROADMAP.md`（7 项中期计划 + 开发原则）。
- 求解器体系重构：默认改为 code 字符串模式（exec 优先、eval 兜底）并支持持久化，求解器选择写入磁盘、重启保留；新增多个求解器，含 SciPy 稀疏求解器、Intel MKL 稀疏直接求解器（概念验证）与基于 CuPy 的 GPU 求解器原型。
- 求解器配置界面：新增全局单例 GUI 迭代器与可视化面板（耗时曲线 + 参数编辑），以及求解器配置面板（8 种求解器 + 参数输入 + 快速测试）。
- 控制台与内存视图：输出面板底部新增 Python 命令输入行（历史持久化 + eval 优先），内存视图按变量类型显示 17 种字体颜色。
- 其他变更与修复：`GuiApi` 由 assert 改为 if/raise RuntimeError；环境变量取值的 `ignore_empty` 默认值改为 `True`；移除 8 个菜单项。修复 DemoView 排序后运行按钮 / 点击描述执行错误 demo（Qt `setSortingEnabled` 与 cell widget 冲突），以及 DemoView 多行 HTML 换行问题。
- 新增 `python -m zmlx test` 命令（无头模式跑全部 demo 测试）；demo 批量测试脚本改用跨平台的文件打开方式，绘图工具补上参数消除警告，并移除 13 个 demo 里多余的守卫。

## v1.7.0 (2026-07-17)
发布文档体系重构、无头模式、matplotlib 工具、水合物 demo 与 Windows 编译脚本等改进。
- **无头模式**：新增 `is_headless()`（支持 `--no-gui` / `--headless` / 环境变量），
  `gui.execute()` 内置自动检测，64 个 demo 的入口因此简化；`pyqt.py` 在无头模式下跳过 Qt 加载。
- **matplotlib 工具**：新增 `set_chinese_font()`、`get_plt_save_path()`、`plot_no_gui()`；
  `plot_no_gui` 移至 `gui_buffer._plot_no_gui`，用户应改用 `gui.plot()` 或 `zmlx.ui.plot()`。
- 新增工具与 demo：AI 训练工具 `zmlx/scen/rkt/ai/`（Logit/Composition/Phase/Temp/Pres 五种变换）、
  溶解平衡 `zmlx/scen/rkt/solubility/`（GasAqueousUVEquilibrium + 数据生成/训练流程）、
  网格工具包 `zmlx/meshes/`（`create_rect_mesh` / `create_cube_mesh` / `filter_mesh`）、
  水合物 demo（注热水+降压、电加热+降压）、`test_all_demos.py` 多线程并行测试、
  Windows 编译脚本 `zmlx/exts/build.bat`（MSVC），以及 Claude Code 命令 `/commit` `/release` `/squash` `/test`。
- 变更与弃用：`dv_relative` → `cfl`（所有 demo 统一用 `cfl`），`tfc.solve(gui_mode=True)`
  与 `plt.plot_no_gui` 标记弃用（改用 `gui.execute(lambda: tfc.solve(...), ...)` 与 `zmlx.ui.plot()`）。
- 文档与修复：`CLAUDE.md`（架构/规范/API 合约）、`zmlx/ReadMe.md`、`demo/ReadMe.md`、
  `ui/ReadMe.md` 与 14 个子包 ReadMe 全面重写；修掉 `oil_disp_wat.py` 缺失 `import sys`、
  `_show.py` 误删代码，并新增 `zmlx/plt/` 包（matplotlib 可视化模块，原 v1.6.8）。

## v1.5.x 及更早
项目基础架构建立，含 THMC 多场耦合核心、PyQt6 GUI 与应用场景。
