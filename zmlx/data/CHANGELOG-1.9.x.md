# CHANGELOG — 1.9.x 存档

本文件保存 **v1.9.1 – v1.9.115** 的逐版修改记录，作为
[`CHANGELOG.md`](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG.md) 的
详细存档：自 **v1.10.0** 起，主 CHANGELOG 只保留每个发布版本的一条汇总，需要查「某处改动是
哪个补丁做的」时看这里。

- 内容按版本倒序排列，与移出主 CHANGELOG 前**逐字一致**
  （`v1.9.15` 有两条同名记录，是当时的历史原貌，未做合并）。
- `v1.9.0` 及更早的发布版本仍在主 [`CHANGELOG.md`](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG.md) 中。
- 上一代 1.8 系列的逐版记录见
  [`CHANGELOG-1.8.x.md`](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG-1.8.x.md)。

## v1.9.115 (2026-12-22)

发布仓网址统一由 `https://gitee.com/geomech/hydrate` 更换为 `https://gitee.com/geomech/zmlx`（仓库名与导入名 `zmlx` 一致）；软件显示名暂保持 IGG-Hydrate 不变。

- `README.md` 与 `zmlx/data/README.md` 同步替换仓库、Issue、附件与文档链接，并把安装步骤中的克隆目录名改为 `zmlx`（两份仍逐字节一致）。
- 运行时与界面链接：`zmlx.ui.alg` 的主页 / 新建 Issue、`zmlx.alg.web`、`zmlx.ui.setups.about` 的软件网址、`readme_browser`、`open_url` 默认地址、`zmlx.exts` 提示信息、`architecture` 文档页及 `md_view` 示例。
- `about._doc_name_of_link` 同时接受 `/geomech/zmlx/` 与旧的 `/geomech/hydrate/` 路径，旧链接仍能打开包内本地存档。
- 历史 CHANGELOG 中的发布仓文档链接同步更新；`open_gitee_geomech_hydrate` 等公开函数名保持不变。

## v1.9.114 (2026-12-22)

新增首个数值算子 `zmlx.operators.flow.FlowOperator`（渗流：压力场 + 相质量输运），并建立算子目录约定与验证入口。

- 新增 `zmlx.operators.flow`：`FlowOperator` 单步调用现有 `FlowSol.iterate`，支持单相/多相、重力与可选惯性分支；`cfl=None` 时直接使用给定 `dt`，给出时内核按 CFL 缩步并返回实际接受步长。`FlowResult` 含 `accepted`、`dt`、`cfl`、`dt_modify_times`、`suggested_dt`。算子不修改 `time`/`step`/`dt`/`dt_next`，也不读写 tfc 流水线账簿；现有 `tfc.iterate()` / `tfc.solve()` 默认路径不变。
- 新增算子目录约定 `zmlx/operators/AGENTS.md` 与下一步清单 `TODO.md`；`HANDOFF_operators.md` 移入 `zmlx/operators/`；`ReadMe.md` 改为可用算子索引。
- 新增算子验证脚本 `zmlx/demos/operators/flow.py`（独立测试，不进入 demo 列表）及目录 `zmlx/demos/operators/`，并在 `zmlx/demos/AGENTS.md` 登记该目录。

## v1.9.113 (2026-12-22)

按全库审计（静态审查 + 隔离环境动态复现）修复一批存量缺陷，主要涉及物性/相变、FEM/几何、插值、工具函数、UI 与测试入口；仍无法在本仓安全修复的数据问题记入 [KNOWN_ISSUES.md](KNOWN_ISSUES.md)。以下带 **[行为变更]** 的条目会改变相关旧算例的数值或返回值，升级后建议复核。

### 物性与相变

- **[行为变更]** `CaOH2_deshydra.get_dheat()` 删除多余的 CaO 质量分数因子：104.4 kJ/mol ÷ 74.093 g/mol → 1.40904e6 J/kg（原少算 24.3%）；`create()` 的 `heat` 同步由约 -1.066e6 改为约 -1.409e6 J/kg。
- **[行为变更]** `h2o_gl_kpa.create()` 的默认汽化热由误用的熔化热 336000 J/kg 改为三相点附近近似值 2.5e6 J/kg；新增末尾可选参数 `heat` 允许覆盖，旧的位置参数调用保持兼容。
- **[行为变更]** 修复 `c11h24` / `c22h46` 压缩黏度公式的 `b3 = int(0.00511938)` 截断（变成 0、丢失压力项）；重新生成 `fluids/c11h24/vis.txt`（压力依赖恢复，默认域 1~40 MPa / 280~600 K；`den.txt` 保持原表）。受影响的十一烷/二十二烷高压黏度算例需复算。
- `endothermic.create()` 对自定义 `t2q` 的 `ΔT == 0` 项强制置零，修复 `l2r=False` 时平衡点仍可能有正速率的问题；此前已修的“不就地改调用方数组”保留。
- 低压液–固平衡表 `h2o_ls_kpa` 的三相点以下数据缺陷无法由本仓可靠修复，已在模块说明和 [KNOWN_ISSUES.md](KNOWN_ISSUES.md) 中标明限制。

### 求解、插值与工具

- **[行为变更]** `Interp1.create(xmin, xmax, dx, ...)` 真正采样到 `xmax`（n+1 个点，原漏上界、有效域偏短）；`Interp2` / `Interp3` 批查询改为逐点回退，不再因批中一个域外点把整批降级为最近邻，常值/NaN 回退也保持广播形状。
- `tfc.adjust_vis.adjust()` 把备份写回 `model.temps['vis_backups']`，`restore()` 恢复粘度不再 no-op；重复 adjust 不再叠乘。
- `algs.vec.read_numpy/write_numpy` 先转 float64 连续数组并检查目标长度，消除整数数组位重解释和越界写；`change_fmt` 只有输出确实存在且更新后才报成功/删源文件（失败打印异常原因，同路径不删源）。
- `multi_thread.apply_threads` 把线程内异常收集后回主线程抛出；`_update_by_git` 的 pygit2 后备比较修正 ahead/behind 颠倒；`time2str` 负数按绝对值选单位。
- `fluids.alg.from_file`、`io.xyz.load_xyz` 支持单行数据；`tfc.summary` 对未注册 `temperature` 的低层模型不再抛 `ctypes.ArgumentError`；废弃 `TherFlowConfig.set_cell` 补 `heat_cond` 因子（默认 1.0 保持旧结果）。

### FEM、几何与动力学

- **[行为变更]** `fem.alg.compute_disp` 的密度变化重力项补乘 `body.volume`，体积 8 单元的力由 -1000 N 改为正确的 -8000 N。
- **[行为变更]** `c3d8.calc_strain_extrapolated` 改为按高斯点实际自然坐标的线性外推权重，线性应变场能精确恢复到角节点；保留 1.9.98 的逆转置梯度修复。`qua4.create_face_xy` 不再丢掉 `dv/dx`，工程剪应变两个分量相加。
- **[行为变更]** `rect_3d_intersection` 的 22 分布按四边形循环顺序配真正穿越边；共面点/边/面统一返回全局交集点/多边形，不再 `TypeError` 或返回字符串 `'相同平面'`。
- `fem.dyn.add_elements` 不再吞掉畸形/负对角刚度矩阵异常，显式失败而非返回缺项模型。

### UI、CLI、导入与测试

- `MarkdownView` 为重复标题生成唯一 `-1/-2...` 锚点并同步 HTML id；`MarkdownBrowser` 目录跳转与滚动高亮按文档块定位，不再全部落到第一个同名标题。`open_md` 的相对 `.md` 链接不再写 `gui_restore`，并支持 `zmlx://gui/<命令>`。
- 桌面快捷方式改用 `pythonw -m zmlx ui`（不再指向 wheel 中不存在的 `zml_ui.pyw`）；弹窗/导入时对缺失的 `frac.dll` / `heavy_oil.dll` 给出明确 RuntimeWarning。
- `python -m zmlx test` 与 `test_all_demos.py` 传播失败/运行错误的非零退出码（超时仍按原分类单列）；`python -m zmlx ver` 打印包版本；修复 `zmlx.find/find_all` 指向已删除 `zmlx.ui.Config`；`find_demos(case_sensitive=True)` 不再把大写关键词 casefold，非法 `--regex` 返回受控错误码 2，`resolve_api` 支持未预导入的新子模块。
- `tough_react` 的 5 个脚本把顶层读库/绘图收进 `main()` + `__main__` 守卫，import 不再因当前目录没有 ToughReact 数据库失败；旧路径转发层只再导出稳定函数/常量。`exts/check_so.py` 改为按平台在 `main()` 中加载 DLL。
- 新增回归测试 `zmlx/tests/test_audit_core.py`、`test_audit_physics.py`、`test_audit_fem.py`、`test_audit_ui.py`、`test_audit_imports.py`；`README.md` 与 `zmlx/data/README.md` 同步更新启动器说明和已知问题入口（两文件保持逐字节一致）。

## v1.9.112 (2026-12-22)

更正变密度甲烷水合物封闭单元的验证说明与数值验证总报告，补充瞬态诊断；新增数值算子子包骨架与 Python 3.15 分类器。求解器、公开算例参数、判据、随包 JSON 和图片未改。

- 新增 `zmlx/operators` 子包骨架与 ReadMe：约定按物理问题组织算子、分开数据访问与数值计算，并说明算子适用范围、读写字段、时间推进和数值验证的文档要求；当前尚未提供具体算子，现有模型仍由 `tfc.iterate()` / `tfc.solve()` 推进。
- 新增开发仓瞬态诊断工具与配套说明（不随安装包发布）：复算七级步长、比较同一物理时刻与同一步数，并用 0 MJ 静置、冻结初始气体密度、松弛系数 0.3/0.6/1.0、仅更新气相和固定质量无反应密度恢复等对照，分离每步密度松弛/隐式反应投影与密度二分停止带；给出是否进入一维变密度降压柱的建议。
- 修正变密度水合物 ReadMe 中仅凭两个时间步将末段残差归因于“迭代停止尺度”的表述，补充 0–10 s 早期差异与验收边界；水合物分组报告和总报告同步限定末段平衡验收的适用范围。
- 更正数值验证总报告：区分 0–10 s 早期瞬态步长敏感性与末 20 s 平衡数值残差，补充 0 MJ、冻结密度、松弛系数和固定质量密度恢复的对照，并明确末段平衡验收不等于全时段瞬态收敛；同步修正复算锚点、公开 CLI/开发仓隔离运行器差异、两相流措辞及导热观测阶区间。
- `pyproject.toml` 的 Python 分类器补充 3.15（`requires-python = ">=3.9"` 不变）。

## v1.9.111 (2026-12-22)

新增数值验证总报告与 10 个分组报告，汇总 49 个算例的验证方法、参数、结果对照和适用范围。

- 新增 `zmlx/verifications/REPORT.md` 与 `report/` 下分组文档，逐例给出问题、参数与数值设置、参考解、全部 454 项检查对照表、结果图和边界说明；验证总览加入报告入口，并标注验证仍在持续更新中。

## v1.9.110 (2026-12-22)

新增变密度甲烷与水合物相变封闭单元验证，独立核对末段平衡、密度自洽与守恒。

- 新增变密度甲烷与水合物相变封闭单元验证 `hydrate_variable_density`：保留甲烷密度更新，按独立重建的密度表和体积平衡方程在给定相平衡段内求根，核对 0、0.5、1 MJ 及 1 MJ 加密工况的末段分解量、压力、温度、气体密度与密度自洽性。初始化后冻结甲烷密度时四项末段平衡与自洽判据失败，初始与守恒判据仍通过。49 个算例共 454 项检查。

## v1.9.109 (2026-12-22)

完善多项物理验证的独立参考、故障对照和说明，并为水合物循环增加平衡定量判据。

- 水合物分解与再生成循环新增独立平衡对照，逐次核对十次加热的分解量、十次撤热的再生成量及加热末压力、温度，保留原六项守恒与循环回归检查。相邻高压段平衡温升缩放 −5% / +5% 时原六项仍通过，四项新判据均失败。
- 两相三组分输运保留原五项守恒与配比判据和既有样本，新增按题设独立计算的水、油 A、油 B 首步及后续累计输运量对照。仅将建模侧面传导系数降低或提高 10% 时，六项新判据均能识别，原五项仍通过。
- 两相重力分异增加准不可压解析对照，核对 10000 s 的下端水饱和度。面传导系数偏高或偏低 10% 时，新增判据均能识别。
- 水合物降压开采新增独立有限体积对照，核对累计采气、采水和净分解量。各级渗透率同时偏高 1% 时三项检查均能识别。
- CO₂ 水合物相平衡验证直接读取内核反应速率，分别核对默认和复制曲线下的单步质量变化。封闭单元验证按摩尔质量和摩尔分解热独立计算参考值。新增禁用生成、改变分解热和改变产气比例的故障对照。
- 封闭甲烷、双室采气、层状介质和两个溶质输运算例独立重建参考物性。层状导热新增两端储热变化检查，绝热吸热反应按给定速率和时间计算参考温降。48 个算例共 439 项检查。

## v1.9.108 (2026-12-21)

修复 CO₂ 物性建表和异常热容下的注热行为，增强四个物理算例的验证能力。

- **[行为变更]** `HeatInjector.work` 在启用注热且单元热容缺失、非有限或不大于零时抛出 `ValueError`，避免无提示跳过加热。请检查 `ca_mc` 对应的总热容（J/K）。有效热容下原计算公式不变，可运行 `python zmlx/tests/test_bugfixes.py` 复核。
- 可压缩气体达西验证改用线性初压，增加末段压力漂移、进出口质量流量及其平衡检查。关闭渗流或密度更新均能触发验证失败。
- 示踪剂突破按半网格边界和实测累计注入量核对前缘及注入用时，热对流按各单元实际热容核算显热，冰水相变逐相计算焓并检查温差。新增三组故障对照，48 个算例共 415 项检查。
- **[行为变更]** 修复 `nist.co2.create` 和 `co2_liq.create` 的物性偏差。`from_file(dedupe=True)` 现在合并物性相同的记录，仅排除物性冲突的坐标。CO₂ 建表启用 `align_grid=True`，对齐原表的 1 MPa、1 K 网格。8 MPa、311 K 的密度由 397.60 恢复为 306.71 kg/m³。使用旧表的算例应重建流体定义并复算，尤其是临界区附近。可运行 `python zmlx/tests/test_bugfixes.py` 逐点核对原表。

## v1.9.107 (2026-12-21)

修复一轮全库审计发现的缺陷，均不改变公开接口签名（`from_data` / `from_file` 仅新增默认关闭的可选参数）：

- **[行为变更]** `nist.co2.create`：删除饱和线上重复的 `(T, P)` 气液数据行并改用线性散点插值，消除近饱和区的负密度/负黏度（原表 295 K、5.92 MPa 给出 −436.8 kg/m³、−3.5×10⁻⁵ Pa·s）；单相节点结果基本不变，近饱和区由振荡改为两相线性过渡。密相 CO₂ 的文档推荐改指向 `co2_lyx`。`from_data` / `from_file` 新增可选 `smooth` / `dedupe`（默认值保持原结果）。
- **[行为变更]** `SeepageCellMonitor.get_prod(None)` / `get_rate(None)`：多组分合计改为逐元素相加，修复原先把列表拼接导致的时间/产量长度不匹配与数值错误；索引越界改为告警并返回 `None`（原先静默返回错误的合计）。
- `get_average_perm`：`sample_dist` 递归遇到零渗透率/零导热系数子段时返回 0，修复 `tfc.create` 含不透流隔层时的 `ZeroDivisionError`。
- `endothermic.create`：复制调用方传入的 `t2q` 后再做方向截断，不再就地修改调用方数据（复用同一 `t2q` 时逆/正向速率不再丢失）。
- 其它边界修复：`UniformProfile` 支持单行缓存、`PressureController` 零体积跳过、`HeatInjector` 零热容保护；补充 `FemModel.get_force/set_force` 与 `tfc.diffusion.add_setting` 的 `d = ρ φ D` 说明；新增回归测试 `zmlx/tests/test_bugfixes.py`。

## v1.9.106 (2026-12-21)

第二梯队经典验证算例（仍不扩展物理边界）：新增一维对流-弥散（Ogata–Banks 解）、层状介质串联（稳态渗流与导热的界面调和平均）、封闭单元溶解度平衡与析出、冰-水封闭单元绝热融化/冻结四个算例；验证算例总数 44→48，检查项 374→406。求解器与默认行为不变。

## v1.9.105 (2026-12-21)

第三批经典验证算例（仍不扩展物理边界）：新增一维溶质分子扩散（Fick 误差函数解）、绝热吸热反应的温降与能量守恒、有限元纯弯梁（线性应力场与网格收敛）三个算例，并将 Buckley–Leverett 算例推进到 1.5 PVI、增加突破后的 Welge 出口含水率与平均饱和度判据；验证算例总数 41→44，检查项 323→374。求解器与默认行为不变。

## v1.9.104 (2026-12-21)

第二批经典验证算例（仍不扩展物理边界）：新增可压缩气体一维稳态渗流（p² 线性）、径向非稳态流 Theis 解、二维瞬态导热模态收敛三个算例；验证算例总数 38→41，检查项 308→323。求解器与默认行为不变。

## v1.9.103 (2026-12-21)

第一批经典验证算例（不扩展物理边界）：新增一维局部热平衡热前沿（对流）、一维被动示踪剂突破、恒速不可逆反应动力学、二氧化碳水合物封闭单元相变四个算例；验证算例总数 34→38，检查项 279→308。求解器与默认行为不变。

## v1.9.102 (2026-12-21)

[行为变更] 修正 `CaOH2_deshydra.create_t2p()` / `create_p2t()` 的等距重采样：保留原始 100 个温度/压力节点，与 `(vt, vp)` 原表的分段线性结果一致（原重采样最大温度偏差约 1.9×10⁻³ K）。默认 `CaOH2_deshydra.create()` 直接使用原表，不受影响；显式使用这两个插值对象的旧算例建议复核。回归测试扩展到该模块。

## v1.9.101 (2026-12-21)

新增 `zmlx.verifications` 的二氧化碳水合物相平衡算例 `co2_equilibrium`，检查 22 点原表节点保留、双向插值一致性、近平衡反应方向与默认反应工厂用表；验证算例总数更新为 34。求解器与默认行为不变。

## v1.9.100 (2026-12-21)

容差来源审计后的验证完善：将 7 项接近实测误差的经验容差（darcy、mass_balance、conduction、insulated、hydrate_mass、gas_depletion）放宽到约 2 倍裕度，并补充容差来源与裕度说明；对应算例的参考数据和图已重新导出，求解器与默认行为不变。

## v1.9.99 (2026-12-21)

[行为变更] 修正二氧化碳水合物相平衡插值 `co2_hydrate.create_p2t()` 与 `create_t2p()`：去掉 300 点等距重采样，保留原始 22 个节点，与 `get_t()` / `get_p()` 的分段线性结果一致。旧对象在 1.15 MPa 附近最大温度偏差 0.627 K，可能使近平衡处反应方向反转；显式使用这两个插值对象的旧算例应复核。默认 `co2_hydrate.create()` 直接使用原始表，结果不受影响。

## v1.9.98 (2026-12-21)

[行为变更] 修复平面应力与平面应变 Quad4、Quad8 及三维 C3D8 单元形函数梯度的坐标变换。非对称雅可比矩阵下的刚度、位移、应变、应力和能量可能改变。使用旋转、倾斜或畸变网格的旧算例建议重新计算，运行 `python -m zmlx.verifications --case fem_rigid fem_affine fem_plane fem_solid` 可复核。

## v1.9.97 (2026-12-21)

新增 DynSys 自由运动、单自由度振动、多自由度组装及大质量约束验证，量化时间步对数值耗散和支座漂移的影响。统一受力系数与物理刚度的文档符号，求解逻辑保持不变。

## v1.9.96 (2026-12-21)

新增孔隙储量与导流反馈验证，覆盖封闭孔隙压缩与回弹、压力扩散、双室甲烷降压采气及固相占位对导流能力的影响。提供解析对照、守恒检查与时间步敏感性结果。

## v1.9.95 (2026-12-21)

新增甲烷、水和甲烷水合物物性对照，以及封闭单元的甲烷压力与密度自洽性验证。区分公式实现误差与物性模型偏差，说明默认甲烷密度在高压端的适用限制，保留原有物性公式和默认值。

## v1.9.94 (2026-12-21)

新增一维水合物降压开采和离散敏感性验证。用无反应压力扩散解析解检查井端边界，核算相变、渗流与传热耦合时的甲烷、水和能量收支，分别比较网格加密与时间步缩小对产量和分解前缘的影响。

## v1.9.93 (2026-12-21)

修正甲烷水合物相平衡插值，新增四个封闭单元相变验证算例。

- [行为变更] `zmlx.reactions.ch4_hydrate.create_p2t()` 和 `create_t2p()` 保留原表节点，避免等距重采样使相平衡附近的反应方向颠倒。显式使用这两个插值对象的旧算例应复核，可运行 `python -m zmlx.verifications --case hydrate_equilibrium`。默认 `ch4_hydrate.create()` 已使用原表，结果不受影响。
- 新增相平衡与反应方向、恒温浴分解与生成、绝热分解、分解与再生成循环的参考解和收支检查。

## v1.9.92 (2026-12-21)

修正驱替示例的注入相物性选择，新增六个两相流验证算例。

- [行为变更] `wat_disp_oil.create` 按 `fid_inj` 复制井位对应相的密度和黏度。使用该函数注油的旧算例（包括 `oil_disp_wat`）需复算。运行 `python -m zmlx.verifications --case injection` 可核对默认参数下注入 1 L 油的质量由 1 kg 修正为 0.05 kg，注水仍为 1 kg。
- `zmlx.verifications` 增加注入收支、组分守恒、分流量、Buckley–Leverett 水驱油、重力分异和毛管平衡的计算脚本、参考数据及对比图。

## v1.9.91 (2026-12-21)

新增 `zmlx.verifications`，提供六个可独立复算的单相流与传热算例、参考数据和对比图，并修正安装包对内部工具及资料的排除规则。

## v1.9.90 (2026-12-20)

界面与绘图逐步转为按需维护，内置 AI 辅助插件停止维护并保留入口，后续开发聚焦储层物理模型、多场耦合和数值验证。

## v1.9.89 (2026-12-15)

修复测试中发现的两个既有问题（均非 v1.9.80–v1.9.88 的新增逻辑，但 v1.9.79 就已存在）：

- **`zmlx/fluids/co2_lyx/{den,vis}.txt`**：Boost 归档版本头由 20 改为 19 —— 当前
  内核只接受版本 19，原先 `create_co2_lyx()` 必然抛 `RuntimeError: unsupported
  version`（`demos/others/fluids/co2_lyx.py --no-gui` 失败）。只改头部版本号，
  数据与节点值不变（已核对 docstring 的 NIST 节点：250 K/5 MPa→1058.86 kg/m³ 等）。
  全库归档文件复扫：11 个归档全部为版本 19。
- **`zmlx/demos/hydrate/prod_h2.py`**：新增 `step_max=None` 参数；无头模式
  （`--no-gui`）自动用 20 步作为终止条件，避免 v1.9.60 起「无界面且无终止条件
  的 solve 抛 ValueError」导致该 demo 失败；GUI 模式下仍不设上限（用户可停止）。
  实测默认网格 `--no-gui` 退出码 0。

## v1.9.88 (2026-12-15) [行为变更]

修复 `tfc.iterate(model=...)` / `tfc.iterate_until(model=..., ...)` 的关键字写法：
此前 `model=` 会落入 `**global_opts` 被静默忽略（`local_opts` 为空，直接返回 0，
模型一步也不推进）。外部 `igg-hydrate-works` 里有多处这种调用（`hydraulic-fracturing/hf3`、
`public-works/icp_xz`、`shale-oil/icp` 等），现在会真正执行迭代。

- **`zmlx/tfc/_main.py`**：
  - `iterate(*local_opts, ..., model=None, **global_opts)` 新增关键字参数 `model`：
    `tfc.iterate(model=m, ...)` 与 `tfc.iterate(m, ...)` 完全等价；`iterate_until`
    同步支持 `model=`。与位置参数同时给会抛 `TypeError`（不再静默无视）。
  - 旧选项（如外部脚本传的 `solver=` / `vis_max=`）仍按默认路径静默容忍并记录；
    `react_bufs` 仍正常生效。
- **`zmlx/tfc/tests/test_validation.py`**：新增 `test_model_keyword_iterate` 回归
  （关键字推进、旧未知选项、`iterate_until(model=)`、与位置参数同时给报错）。
- **验证**：`public-works/icp_xz` 的小网格 `create → iterate` 真实入口冒烟通过，
  step 由 0 → 1；外部调用形态兼容性冒烟通过。

## v1.9.87 (2026-12-15)

公开 README（同步 `zmlx/data/README.md`，哈希一致）补「面向脚本与 AI 代理」一段：
`zmlx/AGENTS.md` 入口、`api` / `find_demo` / `gui_api` 无界面命令，以及 `strict=True`、
`check_seepage` / `summary` 的用法；`tfc.iterate` 的选项表补上此前遗漏的
`react_bufs`（化学反应用的 `get_pointer64` 缓冲区列表）。

## v1.9.86 (2026-12-15)

`tfc.create` 的两个常见误用给出明确 `TypeError`：`mesh` 误传路径字符串等非
`SeepageMesh` 对象，以及 `fludefs` 直接传单个 `FluDef`（应放进列表）。

- **`zmlx/tfc/_main.py`**：`add_mesh` 校验 `mesh` 类型（`create(mesh='...')` 之前会在
  内部 `AttributeError: 'str' object has no attribute 'cells'`，现在直接说明要传
  `create_cube` / `create_xz` 的返回值）；`create` / `get_inited` 的 `fludefs`
  若是单个 `FluDef`，抛 `TypeError` 并给出 `fludefs=[create_h2o(name='h2o')]`
  的正确写法。
- **`zmlx/tfc/tests/test_validation.py`**：补上述两类误用的回归。

## v1.9.85 (2026-12-15)

`prods`（生产压力控制）与 `caps`（毛管压力）设置的静默失败 / 断言校验继续收紧：
补齐缺失、长度不一致、越界时的可操作提示；合法调用与数值结果不变。

- **`zmlx/tfc/_prod.py`**：`add_setting` 的 `index` 非整数 → `TypeError`（含实际值），
  `t` / `p` 不等长或长度 < 2 → `ValueError`（含两侧长度与要求；原先靠 assert，
  `python -O` 会跳过）；`index` 越界（含负值调整后仍越界）改为发 `UserWarning`
  并忽略该条（原先静默丢弃）；缺项警告在 `index` 为 None 时显示原始 `pos`；
  `model` 类型校验从 assert 改为 `TypeError`。
- **`zmlx/tfc/_cap.py`**：`add_setting` 缺 `fid0` / `fid1`、或既无 `data` 又无
  `gravity` 时发 `UserWarning` 说明该条被忽略（原先静默 return）；给了 `data`
  却没给 `get_idx`、或 `get_idx` 返回的曲线编号越界 → `ValueError`（含 Cell 号与
  有效范围，原先越界靠 assert / 缺 `get_idx` 在循环里报 `NoneType is not callable`）。
- **`zmlx/tfc/tests/test_validation.py`**：新增 `prods` / `caps` 校验回归。

## v1.9.84 (2026-12-15)

内置 AI 助手新增只读 `read_file` 动作：按 zmlx 包内路径查看文档 / 源码（支持字符
分页与单次字符上限），模型可以核对真实签名与 docstring，而不是只靠提示词里的摘要；
建模提示同步 `strict=True` 与查文档方式。

- **`zmlx/scen/ai_assistant/script.py`**：新增 `ScriptGuard.package_root` /
  `resolve_read` / `read_file` —— 只允许包内 `.py` / `.md` / `.txt` / `.json`，
  拒绝包外路径（含 `..` / 符号链接逃逸）、`_private` / `__Trash` / `__pycache__`、
  超大文件（>2 MB）；默认一次 12000 字符、最大 20000，可用 `offset` 翻页，
  返回 `text` / `total_chars` / `truncated` / `next_offset`。
- **`zmlx/scen/ai_assistant/action.py`**：`ActionSpec.ACTIONS` 加 `read_file`，
  `normalize` 校验 `path` / `offset` / `limit`；`ActionRunner.execute` 在检查界面
  之前分派它（只读、不需要界面），返回 `feedback` 交给聊天控件回喂模型；
  模块文档的「动作一览」表补全全部动作。
- **`zmlx/scen/ai_assistant/chat_view.py`**：`_retry_actions` 的 prompt 改为中性
  「有需要处理的返回信息」—— 不再把 console / read_file 的成功读取反馈说成
  「没有成功执行」，并提示模型据内容继续回答或重试。
- **`zmlx/scen/ai_assistant/_prompt_action.py` / `modeling.py`**：动作说明新增
  `read_file`；最短模板与硬规则改用 `strict=True`；提示可用 `read_file` 或
  `python -m zmlx api` / `find_demo` 核对 API 与示例。
- **`zmlx/scen/ai_assistant/tests/test_read_file.py`**（新增）：规范校验、路径逃逸 /
  禁区 / 后缀拒绝、分页、无界面下 ActionRunner 执行的回归。
- **`zmlx/scen/ai_assistant/ReadMe.md`**：补 `read_file` 说明并更新「已知限制」。

## v1.9.83 (2026-12-15)

公开建模入口的输入校验从 `assert` 改为显式 `TypeError` / `ValueError`：`python -O`
下不会再被跳过，报错信息带参数名、实际值和要求；**合法调用的行为与数值结果不变**
（非法输入原先得到 `AssertionError`，现在得到类型 / 值错误）。

- **`zmlx/tfc/_main.py`**：
  - `iterate`：位置参数 / 选项 dict 里的 `model` 类型错误 → `TypeError`（带实际类型与值）；
    `iterate_until` 在无限目标时间下 `n_loop_max` 越界 → `ValueError`。
  - `create` / `get_inited`：`gravity` 长度不是 3 → `ValueError`；`kr` 项长度不是 2/3、
    `prods` 项不是 dict、`texts` 不是 dict → `TypeError` / `ValueError`（含正确写法示例）。
  - `set_model`：`model` / `mesh` 类型与 Cell·Face 数量校验 → `TypeError` / `ValueError`；
    传入 `_AttrId` 场却没给 `mesh` → `ValueError`（不再等内部 attribute 错误）。
  - `set_cell_ini` / `set_cell` / `set_face`：`cell`·`face` 类型、`pore_modulus` 范围、
    `porosity > 1e-6`、`area` / `length` / `perm` 范围或缺失校验 → `TypeError` /
    `ValueError`（缺失时提示先 `add_mesh` 或传对应参数）。
  - `add_mesh` / `add_cell` / `add_face` / `append_cells_and_faces` / `set_solve`：
    `model`（及 `other`）类型校验 → `TypeError`。
  - `solve`：`seepage_ext` 格式 → `ValueError`；`gui_iter` 类型 → `TypeError`。
  - 上述函数的 docstring 补充修改记录，并更正「否则断言失败」等过期说明。
- **`zmlx/tfc/tests/test_validation.py`**：新增显式输入错误回归（负 `perm`、裸 Face 等）。

## v1.9.82 (2026-12-15)

新增公开 API 索引：`python -m zmlx api` 用运行时反射列出 / 检索公开函数、类、子模块与
顶层对象（`gui` 等），带签名、摘要、所属模块与源码位置；给点分路径可直接看完整 docstring。

- **`zmlx/api_index.py`**（新增）：`list_api(module='zmlx')`（`module` 支持 `tfc` /
  `fluids` 这类短名）、`match_api(items, pattern)`（正则，忽略大小写）、
  `resolve_api(name, module)` / `describe_api(name, module)`（点分路径与完整 doc）、
  `main(argv)` CLI 入口。只列 zmlx 自己定义的函数 / 类 / 子模块 / 对象（`gui` /
  `app_data`），过滤掉 numpy、os 等第三方与常量；每条含 `name` / `kind` /
  `signature` / `summary` / `module` / `source`（相对包路径）。
- **`zmlx/__init__.py`**：注册 `api` 子命令 —— `python -m zmlx api [--module tfc]
  [--grep 正则] [--json]`、`python -m zmlx api tfc.create` 查看完整 docstring；
  参数 / 正则 / 模块错误返回 2，名字不存在返回 1。
- **`zmlx/tests/test_api_index.py`** + `zmlx/tests/__init__.py`（新增）：覆盖索引字段、
  子包、正则过滤、点分路径解析与 CLI 输出 / 退出码。
- **`zmlx/ReadMe.md` / `zmlx/AGENTS.md`**：命令行工具与「找 API」的入口说明。

## v1.9.81 (2026-12-15)

新增 demo 检索：`python -m zmlx find_demo 关键词` 与 `zmlx.demos.find_demos()` 按
`desc` / 相对路径 / 模块文档 / `main`·`create` 签名 / 写法标注筛选 127 个 demo，
返回结构化结果（含绝对路径、签名与 docstring 首段），不打开界面、不 import demo。

- **`zmlx/demos/__init__.py`**：新增 `find_demos(keyword=None, *, regex=False,
  case_sensitive=False)` —— 多个词要求全部命中（不区分大小写），`regex=True` 时按正则
  整体匹配；每条结果含 `path` / `relpath` / `category` / `desc` / `doc` /
  `main_signature` / `create_signature` 及可选 `api` / `legacy` / `style`；按
  `relpath` 排序。只做 `ast.parse`，不 import demo。`list_demo_files()` 返回不变。
  另加内部 `_read_demo_details` / `_demo_info`。
- **`zmlx/__init__.py`**：新增子命令 `python -m zmlx find_demo [关键词...] [--json]
  [--regex] [--limit N]`；多个关键词全部命中；无匹配时退出码 1（stdout 为空 / JSON
  为 `[]`，stderr 说明）。`main()` 命令表与帮助同步。
- **`zmlx/demos/tests/test_find_demos.py`**（新增）：检索字段 / 多词 AND / 正则 /
  排序 / 非法参数 / CLI 退出码与 JSON 输出回归。
- **`zmlx/AGENTS.md` / `zmlx/demos/ReadMe.md`**：demo 检索改荐 `find_demos` 与
  `python -m zmlx find_demo`，写明搜索范围与返回字段。

## v1.9.80 (2026-12-15)

`iterate` / `solve` / `set_solve` 新增可选的 `strict=True` 选项键校验：未知选项直接抛
`TypeError`（带拼写建议）；默认路径保持旧行为（静默忽略），但会把未知键记进
`model.temps`，并由 `tfc.check_seepage` 提示；自检另新增 gr 的 `igr` 编号越界检查。

- **`zmlx/tfc/_opts.py`**：新增 `ITERATE_OPT_KEYS` / `SOLVE_OPT_KEYS` / `unknown_opts` /
  `check_opts` —— 列出 `iterate`（`condition / time_max / dt / slots / cond_updaters /
  diffusions / react_bufs`）与 `solve`（`time_max / time_forward / step_max /
  step_forward / save_dt_min / save_dt_max / monitor / show_cells`）认识的选项键；
  常见错写（`time_mx`、`max_time` 等）给别名提示，其余用 `difflib` 猜；把 `solve`
  的命名参数（如 `save_dt`）误写进 `**opt_sol` 也会单独说明。
- **`zmlx/tfc/_main.py`**：`iterate` / `solve` / `set_solve` 新增 `strict: bool = False`。
  `strict=True` 时未知选项（`iterate` 的全局/局部 dict，`solve` 的 `opt_sol` 与
  `opt_iter`，`set_solve` 的 `**kw`）直接抛 `TypeError`，且发生在改动模型之前；
  默认不抛，未知键记入 `model.temps['ignored_iterate_opts']` /
  `['ignored_solve_opts']`。**不传 `strict` 的调用行为与结果完全不变**。
- **`zmlx/tfc/_check.py`**：`check_seepage` 新增两项检查 —— 最近一次 `iterate` / `solve`
  的未知选项（提示它们没有生效）；配了 gr 时采样 Face 的 `igr` 编号越界（`update_cond`
  会静默跳过这些 Face）。修复 `igr` 越界只能靠肉眼查源码的问题。
- **`zmlx/tfc/tests/test_validation.py`**（新增）：覆盖三处的 strict/默认语义、报错前
  模型不变、`check_seepage` 提示与 `unknown_opts` 助手。
- **`zmlx/AGENTS.md` / `zmlx/tfc/ReadMe.md`**：最短模板与自检循环改用 `strict=True`；
  更正「选项键完全静默」的说法，补 `strict` 用法与新增自检项。

## v1.9.79 (2026-12-12)

新增「无界面枚举 gui 命令」：`python -m zmlx gui_api` 用 AST 静态扫描源码列出全部 `gui.*`
（不打开界面、不 import Qt），并新增 `zmlx/ui/gui_api.md` 整理外部最常用的接口；
示例库同步给 58 个历史 demo 加 `legacy` / `style` / `api='raw'` 写法标注。

- **`zmlx/ui/api_index.py`**（新增）：扫描四类来源 —— `GuiApi` 自带 5 条、标准对话框 12 条、
  `MainWindow` 公开方法 83 条、显式 `add_func`（`main.py` 转接 11 条 + 插件 / 场景 62 条），
  合计 173 条；每条带签名、摘要与源码位置。除 `add_func('字面量', ...)` 外还识别二元组列表、
  字典、`.items()`、模块常量等常见注册写法（`reg_file_type` / `edit_in_tab` / `rtp_*` /
  `bridge_call` 都扫得到）；3 处动态注册扫不到，输出会提示条数。
- **`python -m zmlx gui_api`**：新增子命令，支持 `--json`（结构化）与 `--grep`（按名字 / 签名 /
  摘要过滤）；`zmlx/__main__.py` 把子命令返回值当退出码（参数错误返回 2），被管道捕获时统一
  UTF-8 输出。
- **`zmlx/ui/tests/test_api_index.py`**（新增）：命令覆盖、无 Qt 依赖、`--grep` 过滤器的自测。
- **`zmlx/ui/gui_api.md`**（新增）：外部插件 / 脚本 / AI 代理最常用的约 40 条 `gui.*`，含四条
  通道、无头行为速查与「说明以 docstring 为准」的约定。
- **`zmlx/ui/ReadMe.md` / `zmlx/ui/AGENTS.md`**：`gui.xxx()` 一节改为指向源码 docstring 与新
  文档，并写明无头下 `gui.list_all()` 返回 `None`、可用 `python -m zmlx gui_api` 枚举。
- **`zmlx/demos/**`（58 个）**：历史案例加 `legacy`（36）/ `style`（24）/ `api='raw'`（8）标注，
  不删文件；31 个 `desc` 加 `【旧写法】/【旧版本】/【测试】/【未完成】/【参考】/【底层写法】`
  前缀；`demos/AGENTS.md` 与 `demos/ReadMe.md` 补「写法标注」一节（`list_demo_files` 仍只读 `desc`）。

## v1.9.78 (2026-12-12)

桌面快捷方式支持自定义图标：`create_ui_lnk_on_desktop` 新增 `icon` 参数，`tools/app.ico`
由 `zmlx/ui/data/zml_icons/app.png` 重新生成（七个正方形尺寸）。

- **`zmlx/algs/sys.py`**：`create_ui_lnk_on_desktop(name, icon=None)` 新增 `icon`，透传给
  `create_shortcut` 的 `icon_path`；显式给出但文件不存在时抛 `FileNotFoundError`（不静默
  退回默认图标），相对路径按当前工作目录解析并落绝对路径；`icon=None` 与改动前行为一致。
- **`zmlx/ui/plugins/help_links.py`**：「设置 → 创建桌面快捷方式」改用 `tools/app.ico`，
  文件缺失时回落 `icon=None`；补 `import os` —— 新闭包用了 `os.path.isfile`，而插件在独立
  命名空间里执行，不 import 就会 `NameError`。
- **`zmlx/scripts/create_ui_lnk_on_desktop.py`**：同样传入 `tools/app.ico`。
- **`tools/app.ico`**：由 `app.png`（128×128）重新生成，含 16/24/32/48/64/128/256 七个
  **正方形**尺寸（旧文件是非正方形 16×15 … 128×123、且没有 256），保留 alpha。Windows
  Shell `SHDefExtractIcon` 对每个尺寸都能取到真实 HICON（含 256×256）。
- **安装版**：`tools/` 不进 wheel，上述两处调用会因文件不存在而回落 `icon=None`，即沿用
  `pythonw.exe` 的图标。

## v1.9.77 (2026-12-11)

修掉「`zml.dll` 保存 `.bin` / `.txt` 时 access violation」的根因：预编译 Boost 是 vc142（VS2019 编），而 `build.bat` 用 VS2026 的 v14.5x 编译，两代 MSVC 对 `boost::archive` 里空基类 `interface_oarchive` 的布局差一个字节，序列化一写入就读到野指针。Windows 构建现在固定为 **v142（MSVC 14.29）**，与 Boost 库同代。

- **`zmlx/exts/build.bat`**：用 `vcvars64.bat -vcvars_ver=14.29` 强制 v142，显式链接 `vc142` 的 Boost 静态库；去掉 `-D BOOST_THROW_EXCEPTION`（一直触发 C4005 宏重定义警告）。
- **验证**：`dumpbin /headers` 显示 DLL 的 linker version 为 14.29；`Interp2` / `FluDef` 的 `.xml`、`.bin`、`.txt` 存读，以及 50 Cell / 85 Face 模型的三种格式 round-trip 全部通过。

## v1.9.76 (2026-12-11)

修复三个流体数据生成脚本里被 **SciPy 1.14 移除**的 `scipy.interpolate.interp2d`，
脚本重新可用。**仓库内已有的 `den.txt` / `vis.txt` 未替换**，物性表数值不变。

- **`fluids/{h2o_gas, ch4_lyx, co2}/create_data.py`**：`interp2d(a, b, z, kind='linear')`
  改为 `RectBivariateSpline(a, b, z.T, kx=1, ky=1)`。二者在 SciPy 内部走同一底层例程
  `bisplrep(kx=1, ky=1, s=0)`，数值等价；但 z 的形状要求**相反**（interp2d 要
  `(len(b), len(a))`，RBS 要 `(len(a), len(b))`），必须转置。此前这三个模块一导入就抛
  `NotImplementedError`。
- **`get_density` / `get_viscosity`**：由 `d(t, p)[0]` 改为 `float(d(t, p, grid=False))`。
  `grid=True` 返回 `(1, 1)` 数组，`float()` 会 `TypeError`；同时消除了原返回值（长度 1 的
  ndarray）经 ctypes 回调转 `c_double` 时触发的 NumPy「ndim > 0 数组转标量」弃用警告。
- **验证**：节点回代误差 **0**；与手写双线性插值最大差 **2.3e-13**；端点 (1 MPa, 250 K)
  与现有表逐位相同（7.1376 / 23.435 / 7.9721）；三个脚本端到端生成 `den.txt` / `vis.txt`
  成功；全库导入 **1437 → 1443** 成功、失败 **45 → 39**，`interp2d` 相关失败归零。
- **未一并替换现有表**：重跑结果与仓库内表的中间点差 0.1%~1%，来源是内核
  `Interp2.create` 的采样网格（旧表域 30.1 MPa/301 K，新表 30.0 MPa/300 K），属改结果的
  B 类改动，需单独决定。

## v1.9.75 (2026-12-08)

把**岩体力学教学演示**迁出 zmlx，交给独立教学项目
[teaching](https://gitee.com/geomech/teaching)（`teaching/damage/`）。zmlx 只保留插件机制与
所有使用者共享的核心内容；课程 / 专题演示不再进 `zmlx/`。

- **移除** `zmlx/demos/rock_mech/`：16 个损伤力学课堂演示、公共工具 `common.py` 与素材交接单
  `ReadMe.md` 一并迁走（案例代码与默认参数逐字保留，只把公共导入改成 `teaching.damage.common`）。
- **移除** `zmlx/scen/demo_center/specs/rock_mech/`：16 份参数界面配置迁到
  `teaching/damage/specs/`，改由 teaching 自己的「教学演示中心」使用；zmlx 的示例中心不再
  列出这些案例。
- **文档**：`zmlx/demos/AGENTS.md` 的目录表去掉 `rock_mech` 并注明去向；
  `zmlx/ui/plugins/AGENTS.md` 增加「加内置插件前先判该不该进 zmlx」的提示；仓库根与
  `projects/zml/AGENTS.md` 新增「仓库边界」规则（核心留在 zmlx，非核心做成外部插件）。
- **验证**：`python -m zmlx.scen.demo_center.spec` 111 个 spec 全部通过；`list_demo_files()`
  不再返回 `rock_mech` 条目；迁移后的 16 个案例在 teaching 项目中逐个无界面运行通过。

## v1.9.74 (2026-12-08)

修复 ReadMe 里的文档链接：CHANGELOG 改为发布仓绝对地址，并在应用内用 `gui.open_md`
打开本地副本；CONTRIBUTING.md / LICENSE 改为发布仓绝对地址；ReadMe 里的
`zmlx/demos` 在「示例中心」插件被禁用时退回打开 Gitee 的 demos 页面，不再静默无反应。
**没有改计算逻辑。**

- **链接识别**：`_ReadMeContent._on_link` 复用 `about._doc_name_of_link`，凡指向
  `zmlx/data/*.md` 的 Gitee 绝对地址 / `file://` / 相对链接都走 `gui.open_md`；
  其它本地 `.md` 也走 `gui.open_md`，无 GUI 时再回退 `open_url`。
- **README**：根 `README.md` 与 `zmlx/data/README.md` 同步改链接，两份 hash 相同。
- **示例中心**：`_show_demo` 先检查 `gui.show_demo` 是否占位；插件禁用时抛错，
  `_on_link` 回退 `open_url` 打开 Gitee 的 demos 页面。
- **恢复语义**：`open_md(auto_restore=False)` 不再删除已有 `gui_restore`，避免从
  ReadMe 复用「修改记录」标签页时把 `gui.show_changelog()` 清掉。
- **验证**：点击 CHANGELOG 在应用内打开「修改记录」；CONTRIBUTING / LICENSE 交给
  `open_url`；`zmlx/demos` 打开右侧「示例」面板；`zmlx/demos/ReadMe.md` 打开本地
  「Demo ReadMe」；两份 README 的链接不再有缺失的本地目标。

## v1.9.73 (2026-12-08)

新增通用 Markdown 打开命令 `gui.open_md(path, caption=None, on_top=True, toc=False,
restore=None, auto_restore=True, link_callback=None)`（`zmlx/ui/setups/open_md.py`）：
用 `MarkdownView` 渲染任意本地 `.md`，`toc=True` 时使用新的通用目录控件
`zmlx/ui/widgets/markdown_browser.py::MarkdownBrowser`；同时把 `.md` / `.markdown`
注册给文件处理器，「文件 → 打开」与拖放也会走渲染。**没有改计算逻辑。**

- **命令**：接受 `str` / `PathLike`；`base_url` 设为文件所在目录，相对图片 / 链接可解析；
  默认写 `gui_restore`，`auto_restore=False` 时不写；路径非法 / 不存在时只打印提示、不抛异常。
- **链接**：相对 `.md` 继续开新标签，图片走 `gui.open_image`；`#锚点` 与外部网址交给
  `MarkdownView` 默认动作；绝对路径 / `file://` 也支持；`link_callback` 可覆盖默认处理。
- **目录**：新增通用控件 `MarkdownBrowser`（左目录 + `MarkdownView` 正文）；
  `toc=True` 直接用它。`ReadMeBrowser` 改为它的 ReadMe 专用子类并**标记弃用**
  （2027-12-08 删除），只为外部兼容保留；目录 / 滚动同步逻辑不再重复。
  `MarkdownView.get_headings()` 上移到控件层，供任意文档建目录。
- **统一**：`about._show_md`（修改记录 / 路线图）、`_show_demo_readme`、架构页
  `_open_markdown`、以及 `show_readme` 都改走 `gui.open_md`；ReadMe 通过
  `content_factory=_ReadMeContent` + `keep_link_callback=True` 保留专用正文 / 链接 / 右键，
  不再直接建 `ReadMeBrowser`。
- **高级参数**：`content_factory` / `keep_link_callback` 供 ReadMe 这类专用正文使用；
  `icon` / `tooltip` 控制标签页外观。
- **注册**：`setups/open_md.py::setup_ui()` 注册 `gui.open_md` 与
  `gui.add_file_handler('Markdown 文档', ['.md', '.markdown'], ...)`；在
  `setups/__init__.py` 登记，启动即有。
- **文档**：`setups/AGENTS.md` 的 setup 清单 17 → 18；架构页「通用开页」示例补 `gui.open_md`。
- **验证**：`toc=False` / `toc=True` 各开一个标签页；相对 `.md` 链接开新标签；
  `gui.open_file('.md')` 走同一命令；ReadMe / Changelog / Demo ReadMe / 架构页文档链接
  均能打开；`gui_restore` 可重放；启动无 Qt 导入错误。

## v1.9.72 (2026-12-07)

从 git 历史找回 1.7.x 的逐版修改记录，整理为
[`CHANGELOG-1.7.x.md`](CHANGELOG-1.7.x.md)：v1.7.1 – v1.7.24 的原文（原 1.7.x 段有跳号），
并在主 CHANGELOG 的 v1.8.0 条目与 1.8.x 存档头部加上链接。**只新增一个 Markdown 文件与
链接，没有改代码逻辑。**

- **来源**：旧根 `projects/zml/CHANGELOG.md` 在 v1.8.44 时点的版本（git `3a20fc0af`），
  从 `## v1.7.24` 截到 `## v1.7.0` 之前，逐字保留。
- **缺口说明**：原 1.7.x 段本身有合并 / 跳号 —— `v1.7.8` – `v1.7.9`、`v1.7.11` –
  `v1.7.12`、`v1.7.14` – `v1.7.17`、`v1.7.19` – `v1.7.22` 没有独立标题；本档不补写。
- **文档地图**：`architecture.py` 的修改记录表补上 1.7.x 存档入口。
- **核对**：恢复正文与 git 原文逐字一致；`## v1.7.*` 标题 12 个，与原文相同。

## v1.9.71 (2026-12-07)

从 git 历史找回 1.8.x 的逐版修改记录，整理为
[`CHANGELOG-1.8.x.md`](CHANGELOG-1.8.x.md)：v1.8.1 – v1.8.38 的原文（v1.8.39 – v1.8.44
当时并入 v1.8.38 条目），并在主 CHANGELOG 的 v1.9.0 条目加上链接。
**只新增一个 Markdown 文件与链接，没有改代码逻辑。**

- **来源**：旧根 `projects/zml/CHANGELOG.md` 在 v1.8.44 时点的版本（git `3a20fc0af`），
  从 `## v1.8.38` 截到 `## v1.8.0` 之前，逐字保留。
- **缺口说明**：原 1.8.x 段本身有合并 / 跳号 —— `v1.8.2` – `v1.8.4`、`v1.8.36`、
  `v1.8.39` – `v1.8.44` 没有独立标题；本档不补写、不重排。
- **文档地图**：`architecture.py` 的修改记录表补上 1.8.x 存档入口。
- **核对**：恢复正文与 git 原文逐字一致；`## v1.8.*` 标题 34 个，与原文相同。

## v1.9.70 (2026-12-07)

把 `markdown` 加入核心依赖：`pyproject.toml` 的 `dependencies` 与
`zmlx/data/dep.py` 的清单同步，`pip install .` / `install_dep` 都会带上它；
「设置 → 运行环境」里它从「可选」移到「必需」。ReadMe / 修改记录 / 架构页等
`MarkdownView` 页面因此默认走第三方库的 HTML 渲染（表格 / 代码块效果更好），
不再要求用户自己装。**没有改计算逻辑；缺库时的 Qt 回退路径保留。**

- **依赖清单**：`pyproject.toml` 增加 `markdown`；`dep.py` 的 `package_names` /
  `import_names` / `package_notes` 同步；`runtime_env.py` 从可选清单移除并补进
  `FALLBACK_PACKAGES`；Windows 上必需项由 13 增至 14，可选由 14 减至 13
  （非 Windows 必需 13）。
- **文档**：`README.md` 与 `zmlx/data/README.md` 的安装依赖示例补上 `markdown`；
  `zmlx/ui/ReadMe.md` 的 `MarkdownView` 说明与运行环境清单更新，删掉过期的
  「必需 16 / 可选 14」计数；`architecture.py` 的同一处计数同步。
- **AI 辅助**：`env_check.py` / `ReadMe.md` / `markdown.py` 的说明改为
  「`requests` 仍是插件可选；`matplotlib` / `markdown` 已是核心依赖」；缺失时
  内置 Markdown 渲染与 Qt 回退仍然可用。
- **核对**：`markdown` 3.11.2 在 WinPython 环境可导入；`core_dependencies()` /
  `dependency_list()` 计数与清单一致；两份 README 的 `git hash-object` 相同。

## v1.9.69 (2026-12-07)

把 `zmlx/data/常见岩石的比热、密度、热导率.jpg` 中的表格转录为文字版
[`常见岩石的比热、密度、热导率.md`](常见岩石的比热、密度、热导率.md)：空气、水、冰
与常见岩石 / 土 / 回填材料的比热、密度、热导率、热扩散率，共 22 行；数值逐格对照，
单位、空白格与可辨认的 `*` 脚注标记按原表保留。**只新增一个 Markdown 文件，没有改代码
与计算逻辑。**

- **表格内容**：22 行 × 5 列（岩石名称 / 比热 / 密度 / 热导率 / 热扩散率）；空白格用
  `—` 表示，范围用 `a~b` 表示，均与原表一致。
- **单位照录**：`J/kg℃`、`kg/m³`、`w/m℃`、`m²/d`；文中注明 `w/m℃` 即 `W/(m·K)`、
  `J/kg℃` 即 `J/(kg·K)`。
- **脚注**：原表底部被裁切 —— 「湿页岩」「干页岩」及最后五种回填材料名称后的上标标记、
  以及 `*` 的脚注原文均不可见，md 里已如实说明「未转录」；`*` 本身保留在名称后。
- **原始图片**：`常见岩石的比热、密度、热导率.jpg` **保留未删**，md 末尾有相对链接，
  方便逐格核对。
- **核对**：逐行比对 22 行 × 5 列；最后两行（10% / 30% 膨润土）热导率区间在原表中相同
  （均为 `2.08~2.42`），已按原样转录并在 md 里注明。

## v1.9.68 (2026-12-07)

「修改记录 / 未来工作」页的文档链接改为**在应用内开新标签**：`_show_md` 由裸
`TextBrowser` 改为 `MarkdownView`，并新增发布仓链接识别 —— 命中本包
`zmlx/data/*.md` 且本地存在时，用本地副本开新标签；`#锚点` 与其它外链仍走默认动作。
**只改 `zmlx/ui/setups/about.py`（`_show_md` + 两个 helper + docstring），没有改计算逻辑。**

- **`_show_md` 改用 `MarkdownView`**：`set_markdown(text, base_url=zmlx/data)` +
  `set_link_callback(on_link)`；主 CHANGELOG 里的 Gitee 绝对链接保持原样，线上照常可点。
- **新增 `_doc_name_of_link(url, folder)`**：识别 `gitee.com/geomech/zmlx` 的
  `blob` / `raw` 地址、`file://` 地址与同目录相对链接；要求 `zmlx/data/<name>.md`
  真实存在，否则返回 `None`（回退到 `open_url`）。
- **标签页**：`CHANGELOG-1.8.x.md` → 「修改记录 1.8.x」；回链 `CHANGELOG.md` 复用
  「修改记录」。`gui.get_widget` 按「类型 + 标题」复用，重复点击不叠页；由链接打开的
  存档页不设 `gui_restore`（与 ReadMe 的「Demo ReadMe」一致）。
- **验证**：链接识别 12 个用例全过；WinPython 3.13 + offscreen 实开界面，点存档链接
  生成对应标签，重复点击不叠页，回链复用原标签。

## v1.9.67 (2026-12-06)

新增 `zmlx/demos/rock_mech/damage/`：岩体力学课堂的 16 个**损伤力学**交互案例（本构沙盘、蠕变寿命、
本构标定、RVE 尺度效应、卸载法测损伤、密度法与 CT 对照、泊松比悖论、能量法、脆性模型谱系、
三种极限情形、损伤与渗透率、疲劳累积、Gurson 孔洞软化、软化段网格敏感性、Mazars 拉压、
微孔洞贯通），配套 `common.py` 提供统一样式与逐帧播放器。

- **按章/专题分层**：`rock_mech/` 只放课程公共工具（`common.py`：样式、`play`、`grid_axes`），案例按专题进子目录 —— 目前只有 `rock_mech/damage/`（损伤力学）；后续断裂力学、渗流力学、数值计算等各建一个同级子目录，specs 的路径同步镜像。每个案例的 `# ** desc` 与标签页标题都以「损伤力学」开头，示例列表中可直接按关键词筛。
- **按课件补齐三个新案例**（对着《09 岩石损伤力学概述》的 91 页逐页核过）：
  `d09_brittle_models`（二次式 / Loland / 分段线性 / 分段曲线 四条演化方程同屏，P46–55）、
  `d10_limit_cases`（无损伤 Hoff / 无蠕变 / 耦合三条路，补上 P68 那句「需由数值积分计算」的结果）、
  `d11_damage_permeability`（微剪切 → 开度 → k=a³/12 → 卸载残留残余开度，P26 通向第 10 章）。
- **再补五个（对着整章 91 页逐页筛「不动手就只能背」的地方）**：
  `d12_fatigue`（P24 疲劳：变幅谱 D 阶梯、Miner 线性 vs Marco-Starkey 非线性）、
  `d13_gurson`（P44 孔洞体积分数如何让 Gurson 屈服面塌陷）、
  `d14_localization`（P46「软化段网格敏感性」→ 按断裂能正则化，σ–ε 随网格变、σ–w 不变，
  给第 9 章下断裂力学铺路）、`d15_mazars`（P49–51 拉压双损伤与加权）、
  `d16_void_coalescence`（P18 微孔洞长大→韧带架桥→贯通的示意动画）。
- **两个案例补温度维度**：`d02` 增 `T_c` / `Q_kj`，第四条子图画 log tR–1/T 直线（P56 的
  `ε̇ ∝ exp(−Q/RT)`）；`d08` 增 `T_c`，围压—破裂能画出 25 ℃ 基准与当前温度两条线，
  并给出「常压 −25%、220 MPa −10%」的数值（P84、P85 的「温度影响随围压减弱」）。
- **每份 spec 的 tip 写上「放映时机」**（如「讲完 P42 的 D=1-Ẽ/E0 后放」），
  课堂鼠标悬停就知道该点哪个，不必记 16 个文件名。
- **新增 `rock_mech/damage/ReadMe.md`（素材交接单）**：给负责把演示插进课件的人/Agent 用 ——
  16 个案例的页码映射、图上内容、可调参数与默认/范围、图注原文、截图文件名、
  32 张截图的统一裁切框（`x 606–2096, y 60–1266`）、现场演示操作路径，
  以及明确列出「不要硬凑演示」的页。此文件不参与运行，只作交付文档。
- **页码按现行课件重标**：原 docstring 里的页码是旧版编号（如 d01 P39–41 → 现 P40–42、
  d07 P62–65 → 现 P69–72、d08 P71–79 → 现 P79–86）。
- **播放改用仓库设施**：绘图只走 `plot(...)`（有界面进主窗口标签页，无界面存 PNG），
  播放循环每帧 `gui.break_point()` + `gui.progress(...)`，主窗口工具栏的「暂停 / 继续 /
  停止」因此有作用点；不再各自 `FuncAnimation + plt.show()`。
- **不再改全局 `rcParams`**：中文字体、配色、前景色都包在单次绘制的 `plt.rc_context` 里
  （原来的写法一 import 就把整个进程的 matplotlib 样式改掉）。前景色**必须**一并钉死 ——
  主窗口切暗色主题时 `MatplotWidget._apply_theme()` 会套 `dark_background`（深底白字），
  只钉底色就成了白底白字、图例文字整块消失。
- **import 安全**：顶层只有 import / 常量 / 函数定义，图与随机数据生成全部挪进 `main()`；
  9 个模块（8 个 demo + `common.py`）通过 `test_import_all_demos.py --isolate`。
- **课堂上一律直接跑界面**：`play()` 只在有界面时逐帧播放、无界面时出末帧 PNG，
  **不提供视频导出**（原脚本的 `FuncAnimation` + MP4 那条路已删除，也不再依赖
  `imageio-ffmpeg`）。
- **参数进 `main()` 签名**（E0 / σc / εc / 帧数 / 停留时间…），`main()` 仍可无参调用；
  原脚本的 matplotlib 滑块删除 —— 它与 `plot(clear=True)` 每帧重建 figure 直接冲突，
  需要参数界面请走 `scen/demo_center/specs/`。
- **接入示例中心**：新增 `zmlx/scen/demo_center/specs/rock_mech/damage/` 十六份 spec（与 16 个案例一一对应）。参数按
  「本构参数 / 荷载 / 几何 / 统计 / CT 口径 / 对照点 / 温度 / 播放控制」分组，带单位、范围与
  小数位；两个可选钩子都写了：`draw_sketch` 按当前参数画形状预览（纯闭式采样，不迭代、
  不积分），`hint` 实时给出派生量（a/b 系数、Kachanov 寿命、温度因子、真实孔隙率、
  卸载模量范围、双标量 ν、峰后 Wd/W、k0 与倍数）。点「开始计算」后的结果图自动落在
  参数界面内（`plot` 重定向），逐帧播放期间「暂停 / 停止」照常可用。
- **`common.grid_axes()`：按画布宽高比排版**。同一张图要在主窗口标签页（约 12–13 英寸）
  和参数界面（约 8.5 英寸）两处显示，三个面板挤一行时窄画布会把坐标标签、对数刻度、
  图例压到叠字甚至裁掉 —— 现在宽画布排一行、窄画布自动折成两行（多余格子隐藏），
  边距也由它统一给，不再各处 `subplots_adjust`。
- **示意图与结果图统一「白纸黑字」**：`specs` 里的 `draw_sketch` 一律包一层 `_paper`
  （`rc_context` 钉住前景/背景色），否则暗色主题下示意图是黑底 + 深灰线，而结果图是
  白底。示意图里的颜色也改成显式色值 —— `'C0'`..`'C3'` 是 `prop_cycle` 别名，界面主题
  会换掉整条色环，实测 `C0` 变成了浅青。
- **顺带修正的教学数值 / 标注**：阶梯加载史的色带边界改由 `steps` 累加（原写死 3600 h，
  与实际 σ 段累计 3700 h 不符）；有效应力由 `σ/(1−D)` 改为代数等价的 `E0ε`（D→1 附近
  数值稳定）；07 的拉梅系数统一用 GPa（原柱高是 MPa、刻度却除过 1000、轴标签写 MPa）；
  SimHei 缺字形的 `− ² ³ ½ Ê` 改用 ASCII / mathtext，避免图例与刻度出现方块。
- **d04 课堂要点更正**：原写「L 增大 10 倍，波动约降为 1/√10」，把「标准差 ∝ 1/√V」与
  L 和 V 的关系弄混了 —— 取样窗口是二维方形，V = L²，所以标准差 ∝ 1/L，边长增大 10 倍
  （体积增大 100 倍）时波动降为 1/10。文件头「课堂要点」注释与 `main()` 的 `print`
  两处同步更正，图与数值结果不变。

## v1.9.66 (2026-12-03)

修一处插件里的弃用调用，并纠正几处**过期的弃用提示**（都不改逻辑）。

- **文件工具 → 添加时间标签**：`zip_files.py` 原先 `from zmlx.exts import print_tag`，
  触发 `DeprecationWarning: zmlx.exts.print_tag is deprecated ... use
  zmlx.algs.fsys.print_tag`；改为从 `zmlx.algs.fsys` 导入。这段是 `admin_menu` 时期
  留下的旧写法（2026-12-03 拆分时原样搬过来的）。
- **纠正弃用提示里指向“不存在的替代”**（只改提示文字 / docstring）：
  - `fem/xy.create_dyn`：原提示让用 `create_model`，该名字不存在 → 改为 `FemModel` 类；
  - `fem/xy.get_matrices`：原提示让用 `create_matrices`，该名字不存在 → 改为
    `create_face_matrices`（link 的矩阵用 `create_link_matrices`）；
  - `Seepage.get_attrs` / `set_attrs`：补一句「新接口直接写/读调用方给的
    `pointer`，不再收发 `Vector`」，避免被当成同名替换；
  - `License.get_serial(export_all=...)`：提示里点明弃用的是**参数**（且已被忽略），
    不是整个方法。

## v1.9.65 (2026-12-03)

内置插件全面整理：**17 个内置插件（含 `scen/` 下的自包含插件）现在全部默认加载**，
菜单按任务重新归类 —— 演示类收进「帮助 → 示例」子菜单，「帮助」里只留帮助 / 账号 / 开发 /
链接 / 演示。全部改动落在 `plugins/`、`scen/`、`setups/`，**没有动 `main.py` 的逻辑**。

- **插件拆分 / 合并**：`admin_menu` 拆成 `dev_tools`（开发调试，命令名与行为不变）与
  `help_links`（外部链接）；`doc_view` 并入 `setups/about.py`（它只注册
  `show_changelog` / `show_roadmap` 两条命令、从来没有自己的菜单项，可关性没有意义）；
  `zip_files`（显示名「文件工具」）收编「添加时间标签」「播放图片」。
- **显示名规范化**（17 个）：判据是「不看 `desc` 也能猜出这个开关管什么」，满足后尽量短 ——
  `VtkView` → `3D 演示`、`小型查看器` → `内置信息页`、`零碎文件处理` → `文件工具`、
  `样式表` → `窗口样式表` 等；`setups/plugin_placeholders.py` 的提示文字同步。
- **菜单重排**（只改插件的挂载点）：
  - 演示类收进「帮助 → 示例」子菜单（不单开顶层菜单）：示例中心 / 示例数据 /
    3D 球体 1·2 / 压裂测试 / Quick Look / 彩蛋；
  - 「文件」只剩 `main.py` 自己挂的条目（示例数据 → 示例、浏览 → 显示），`退出` 回到最后；
  - 「帮助」由 16 项收成 9 项：关于 / ReadMe / 登录 / 反馈 / ▸用户 / ▸示例 / ▸开发 /
    ▸链接 / AI辅助；「▸文档」并入「▸开发」（架构 + GUI 接口也是开发者内容，且「命令列表」
    本来就直通 GUI 接口页）。
  - 「创建桌面快捷方式」从「帮助」一级移到「设置」（桌面集成类；放「文件」会落到
    「退出」之后 —— 插件只能往菜单末尾追加）。
- **菜单图标**（2026-12-03）：补齐「设置」「帮助 → 开发」「帮助 → 示例」「显示」里缺图标
  的条目，并消掉「多项共用一个图标」：原先没给 `icon` 的条目会回落到默认图标（= python），
  现在「设置」9 项各有独立图标（系统 / 样式表 / 求解器 / 运行环境 / 迭代器 / 路径 / 插件 /
  界面桥 / 创建桌面快捷方式），「开发」9 项也各不相同。
  新图标用 `base64:` 内联 SVG 表示（18 个），**分别定义在使用它的那个插件文件里**
  （不建共享模块）；规格与 `zml_icons/icons_src/svg/` 一致（128px 画布、24 单位坐标、
  圆角底 + 白色图形），`load_icon` 对 SVG 预渲染 16/24/32/48/64/128/256 七个尺寸。
- **`setups` 顺序**：`plugin_placeholders` 回到**最前**（`AGENTS.md` 一直这么写，代码此前
  排在最后），「关于」提到「ReadMe」之前。
- **插件机制**：`_registry` 新增 `_retired_paths()` —— 插件被并进 `setups/`、不再是插件时，
  名单里的旧记录**直接丢弃**（否则「设置 → 插件」永远留一行「缺失」）；`admin_menu` 的
  勾选 / 优先级迁给 `dev_tools`（`_relocated_paths()`）。
- ⚠️ **已知遗留**：「帮助」里「用户」排在最前，仍由 `main.py` 在建「帮助」时就建好该子菜单
  决定；菜单栏顺序与各菜单内部顺序也仍由建菜单 / 登记顺序决定 —— 要调整得改 `main.py`，
  本次按约定未动。

## v1.9.64 (2026-12-01)

本版修复 v1.9.55（`b0d40ffcd`）引入的回归：`zmlx/tfc/_main.py` 当时把
`from zmlx.tfc._base import *` 收窄成 27 个显式名字，导致 `tfc.seepage`（`_main`
的历史别名）不再暴露 `_base` 的其余公开 API，`seepage.get_cell_mask` / `get_attr` /
`get_p` 等 16 个名字全部失效；仓内 4 个文件、外部 igg-hydrate-works 19 个文件共
94 处引用在调用时报 `module 'zmlx.tfc._main' has no attribute ...`。

- **部分回退 `zmlx/tfc/_main.py`**：恢复 `from zmlx.tfc._base import *`，重新把
  `_base` 的公开名字整体带出；`tfc.seepage.get_cell_mask` / `get_attr` / `get_p` /
  `get_t` / `get_v` / `get_x` / `get_y` / `get_z` / `get_time_str` / `get_cell_pos` /
  `get_cell_pre` / `get_cell_temp` / `get_cell_fv` / `get_cfl` / `list_fludefs` /
  `create_copy_task` 共 16 个名字恢复可用。
- **规则例外写进配置**：`pyproject.toml` 的 `[tool.ruff.lint.per-file-ignores]` 给
  `zmlx/tfc/_main.py` 加 `F401` / `F403` / `F405`（该文件是历史再导出层，与包的
  `__init__.py` 同类）。
- **验证**：全库属性链审计中 `zmlx.tfc._main.*` 失效引用 94 -> 0（其余 8 条为无关的
  Qt / 老 API 问题）；`prod_v2` 小模型端到端跑通且不再打印
  "Error when run the extra plot"；`demo` 导入安全 170/170；pyflakes + symtable 两套
  检查确认仓内（不含 `__Trash`）无未定义名字。
- 版本号 1.9.63 -> 1.9.64（`pyproject.toml` 与 `zmlx/__init__.py` 两处一致）。

## v1.9.63 (2026-11-30)

本版新增二维 Stokes 流动的 `dr` 剪切测试（`zmlx/demos/tests/Stokes/`），并验证
二维双向 `dr` + 完整 Laplacian 的固定点就是稳态 Stokes 方程。

- **`channel_parallel.py`**：把 `xxx.py` 的平行通道束整理成 demo（`n=10`，
  `dr=q/cond+ss*二阶差分`），与离散抛物线 `u_i=(i+1)(n-i)Δp/(2ss)` 对比。
- **`channel_2d_layers.py`**：二维平行层；每层一个 `dr_j`，加到该层**所有** x-Face；
  固定点为离散 Poisson 方程，和 `(j+1)(n-j)` 抛物线一致（`center/wall≈3`）。
- **`channel_cylinder.py`**：50×30 通道圆柱绕流，左右定压、上下封闭；
  压力/流线 + 速度矢量场两幅图；`ss=0.2`（物理粘性）、`cond=0.01`（数值辅助）、
  `omega=0.5`（外层欠松弛）。
- **`channel_shear.py`**：10×10、`vis=cond=1` 的早期 `alpha` 方案，保留作对照。
- **`xxx.py`**：收录原始的平行通道测试（无 `desc`，不进入 demo 列表）。
- **结论**：`dr=q/cond+ss∇²u` 在 `μ=1` 时消去 `q`，得到 `-ss∇²u+∇p=0`、`∇·u=0`；
  `ss` 是物理粘性，`cond` 只影响迭代稳定性和收敛速度；降低 `cond` 可抑制发散但会减慢收敛。
- 版本号 1.9.62 -> 1.9.63（`pyproject.toml` 与 `zmlx/__init__.py` 两处一致）。

## v1.9.62 (2026-11-28)

本版合并两项改动：新增 `zmlx.io.json_codec.JsonCodec`（带类型注册的对象 ↔ 纯数据
编解码器）；`json_ex.write` 暴露 `ensure_ascii` 参数（默认输出与旧版逐字节一致）。

- **新模块 `zmlx/io/json_codec.py`**：`JsonCodec.add_type()` 登记类型（缺省取类上的
  `to_dict` / `from_dict`，也可显式传 `encode=` / `decode=`）；`encode()` 产出可直接交给
  `json.dump` 的纯数据，`decode()` 按 `"__type__"` 标记还原对象。
- **嵌套对象递归处理**：`to_dict` 返回的 dict 里可以直接放其他已登记对象（或含它们的
  list / dict）；编码自动递归，解码先递归还原 payload 再交给 `from_dict`。
- **`tuple` 默认登记**：`JsonCodec()` 在 `__init__` 里 `add_type(tuple, ...)`，把 tuple
  编码成 `{"__type__": "tuple", "items": [...]}`，解码还原 tuple（含空 / 嵌套）；
  `namedtuple` 等子类按普通 tuple 处理。⚠️ 每条 tuple 多一层包装、文件会变大，
  不需要保真时请先转成 list。
- **契约收紧**：dict 的键必须是 `str`；`"__type__"` 在所有层级都是保留字；未登记的
  标量子类（`IntEnum`、`np.float64`、str 子类等）归一化为原生 `int` / `float` /
  `str`，保证 `encode()` 的输出只含 JSON 原生类型；`bool` / `int` / `float` / `str` /
  `list` / `dict` 本身不能登记（子类可以）。
- **`zmlx.io` 导出 `JsonCodec`**：`from zmlx.io import JsonCodec`。
- **测试**：新增 `zmlx/demos/tests/io/test_json_codec.py`（24 个用例：递归 / 嵌套、
  tuple、dict 键与保留键、错误契约、落盘往返）。
- **`zmlx.io.json_ex.write` 新增 `ensure_ascii=True` 参数**：原实现直接调
  `json.dump(obj, file, indent=indent)`，用标准库默认的 `ensure_ascii=True`，于是中文一律
  写成 `\u88c2\u7f1d` 这种转义（`"裂缝"`），读回来完全等价、但文件不可读，而调用方
  无法改变这一点。现在参数透传给 `json.dump`：不传时输出**字节不变**，传 `False` 则中文
  原样写入 UTF-8 文件。
- **既有调用方一律未动**：`ptree` / `fig` / `AttrKeys` / `ui` 等处的输出保持原样（仍转义）。
  要让某个文件可读，在那一处显式传 `ensure_ascii=False` —— 这是有意为之的行为变更，
  不顺手改。
- ⚠️ `ensure_ascii=False` 时目标编码必须能表示这些字符：默认 utf-8 没问题；显式传
  `ascii`、或表示不了 emoji 的 `gbk` 之类窄编码会在写入途中失败（仍只发警告，不抛），
  失败处之后的内容不会写入。
- **文档**：`zmlx/io/ReadMe.md` 新增 `json_codec.py` 小节并更新 `json_ex.write` 签名；
  `zmlx/ReadMe.md` 与 `zmlx/ui/plugins/architecture.py` 的 io 清单 / API 表同步。
- 版本号 1.9.61 -> 1.9.62（`pyproject.toml` 与 `zmlx/__init__.py` 两处一致）。

## v1.9.61 (2026-11-28)

新增 CO₂ 的**全相态**物性表 `zmlx.fluids.co2_lyx`：每个 (P, T) 节点取 NIST 给出的稳定相
（气相 / 液相 / 超临界），补上既有 `zmlx.fluids.co2` 只有气相侧的空白。**既有流体定义与
计算路径一律未动** —— 新模块只在显式 `from zmlx.fluids import co2_lyx` 时生效。

- **新增 `zmlx.fluids.co2_lyx.create(name=None)`**：读本子包的 `den.txt` / `vis.txt`
  （`Interp2` 序列化表，各约 1.9 MB 的 ASCII 文本），压力 0.1~60 MPa（步长 0.1 MPa）、
  温度 250~380 K（步长 1 K）；`specific_heat` 固定 2844.8 J/(kg·K)。`create` 的签名与
  比热都和 `zmlx.fluids.co2.create` 相同，可直接互换，例如
  `hydrate.create(..., co2_def=co2_lyx.create(name='co2'))`。域外查询同其它流体表：
  夹到最近的边界值，不报错、不外推。
- **与 `zmlx.fluids.co2` 的差别**：那张表整张是气相支，液态 / 密相区的密度只有真实值的
  0.2~0.7 倍（范围也只有 1~30 MPa、250~301 K）；本表在 281.5 K / 18.5 MPa 给出 980.0
  kg/m³（气相侧表给 469.3），250 K / 5 MPa 给 1058.9（气相侧表 227.4）。
- **饱和线**：温度低于临界温度（304.13 K）时，饱和压力落在相邻两个压力节点之间，两个节点
  各取自己一侧的稳定相，所以跳变在 0.1 MPa（沿温度方向 1 K）以内线性过渡 —— 这一窄带里的
  值是两相插值，不对应真实状态（模块 docstring 已写明）。
- **新增 demo `demos/others/fluids/co2_lyx.py`**：沿几条等温线画两张表的密度、粘度对比
  （实线 = 全相态，虚线 = 气相侧），并打印 4 个典型状态点。
- 版本号 1.9.60 -> 1.9.61（`pyproject.toml` 与 `zmlx/__init__.py` 两处一致）。

## v1.9.60 (2026-11-27)

面向「AI 代理 / 新用户自己建模」的一组可用性改进：把三类**不抛异常的错误**变成可见
（缺 `p`、参数名拼错、`solve` 没有终止条件），并补上建模自检与结果快照。
**计算逻辑没有改动** —— `check_seepage` / `summary` 只读模型；`iterate` 对合法调用
（float 步长）的结果与旧版逐位一致。

- **新增 `tfc.check_seepage(model)`**（顶层 `zmlx.check_seepage` 同样可用）：建模后自检，
  返回「现象 + 原因 + 修法」清单（空 list = 通过）。检查 Cell/Face 数量、宏观模型重力、
  `fluid_vol` 是否停在哨兵 1e-100（= 没给 `p`）、所有 `cond` 是否为 0（= 没写 `perm`）、
  `dt` 是否合法、配了 `gr` 时 `fv0`/`g0`/`igr` 键是否齐全、有无被忽略的建模参数、
  有无流体定义；大模型只采样 64 个 Cell/Face。
- **新增 `tfc.summary(model)`**：一次调用返回 JSON 友好的快照 dict —— `time` / `step` /
  `dt` / `cell_number` / `face_number`、`p` 与 `t` 的 min/mean/max（有 Cell 时）、
  各相体积（`fluid_names` / `fluid_volume`）。只做统计、不做物理判断（判断仍用
  `check_seepage`），供「建完看量级、跑完确认时间/步数在动」使用。
- **`tfc.iterate(dt=...)` 接受 int**：`dt=3600` 原先断言失败（且该断言在 `python -O` 下
  会被去掉），现在转成 `float` 使用，与 `dt=3600.0` 结果一致；非实数改抛 `TypeError`。
- **`tfc.solve()` 不再能无头无限跑**：`time_max` / `time_forward` / `step_max` /
  `step_forward` 一个都没给、且不会开界面时，直接抛 `ValueError` 并给出三种正确写法 ——
  原先它会以 `time_max=1e100` 一直推进，脚本永不返回。确实要无限推进时显式传
  `forever=True`（新增参数）。已在界面里 / 旧 `gui_mode` 路径的调用不受影响。
- **`tfc.create` 的未知参数**：原先只往 stderr `print` 一行（模块名还写着已弃用的
  `zmlx.config.seepage`），现在发 `UserWarning`、用别名表 + difflib 给出
  「`permeabilty` → 应写 `perm`」「`fludef` → 应写 `fludefs`」这类提示，并把名字记进
  `model.temps['ignored_kwargs']` 供 `check_seepage` 复查。默认**仍然不抛异常**
  （不破坏既有脚本）；新增 `strict=True`（`create` / `set_model`）让未知参数直接抛
  `TypeError`，给 AI 生成的脚本、或「宁可报错也不要错模型」的场景用。
- **`prods` 缺键不再静默**：`_prod.add_setting` 在 `index`（或 `pos`）/ `t` / `p` 缺一时
  原先静默 `return`（表现为「井不产也不报错」），现在发 `UserWarning` 并给出正确写法；
  仍然不添加该条设置，所以正确调用者的结果不变。
- **`s` 的流体名写错改为 `ValueError`**：`get_sat` 的两处 assert（饱和度表里有未知流体名、
  FluDef 没给 name）改成 `ValueError`，消息里给出「未知的是哪些名字 / 当前模型的名字 /
  怎么给 FluDef 命名」。原先在 `python -O` 下 assert 会被剥掉，名字写错就静默按 0 处理。
- **新增 `zmlx/AGENTS.md`**：给 AI 代理的建模指南 —— 最短可运行模板、三条硬规则、
  无头运行约定、`check_seepage` / `summary` 自检循环、SI 单位表、边界与井的写法、
  文档地图，以及用 `list_demo_files()` 按关键词找 demo / 直接 import demo 复用 `create()`。
  其中 §6 的示例已补成**自包含**（原稿缺 import 与 `mesh`，单独复制会 `NameError`）；
  文件头注明「每个 Python 示例都在无头模式下逐字跑过」。
- **新增内部校验脚本** `zmlx/_private/verify_agents_examples.py`（不随包发布）：抽出
  AGENTS.md 里所有 python 代码块原样执行，另测 §4 的六步流程、§6 的注入 / 生产井写法、
  §3 的 `--no-gui` 约定；任何一项失败则退出码非 0，改了示例后跑一遍即可。
- **AI 辅助插件注入建模知识**：新增 `scen/ai_assistant/modeling.py`，把同一份「最短模板 +
  三条硬规则 + 单位 + 井 + 自检」拼进每次请求的 system prompt。此前该插件不告诉模型任何
  zmlx 私有知识，写建模脚本只能靠猜 API。
- **文档**：修正多处会让读者（人和 AI）写错的示例 —— `prods` 示例漏了必需的 `t`
  （`demos/ReadMe.md` / `scen/ReadMe.md` / `demos/AGENTS.md`）、注入速率写成 `kg/s`
  （实际是 m³/s，`demos/ReadMe.md`）、`ai_assistant/ReadMe.md` 默认模型名
  `deepseek-chat` → `deepseek-flash` 及「不执行任何生成的代码」等过期表述；
  `tfc/ReadMe.md` 补 `check_seepage` / `summary` / `solve` 终止条件与新提示；
  `zmlx/ReadMe.md` 架构表的 `react/` / `kr/` 改为实际包名 `reactions/` / `krs/`。
- **配置**：版本号 1.9.59 → 1.9.60。

**验证**：`python -m compileall zmlx` 通过；`zmlx/demos/test_import_all_demos.py`
161/161 通过；`flow_1ph/darcy_1d.py --no-gui`、`flow_2ph/wat_disp_oil.py --no-gui`
端到端跑通；`AGENTS.md` 的最短模板与 `prods` / `injectors` 写法各自实跑；
`check_seepage` 在「好模型 / 没给 p / 参数拼错 / 删掉 gr 键」上分别给出 `[]` 与对应提示；
`summary` 在 50-cell 两相模型上实测（`p_mean = 10 MPa`、各相体积 900 / 600 m³，跑 5 步后
time/step 推进）；`create(strict=True, poro=0.3)` 抛 `TypeError`、默认路径仍只有一条
`UserWarning`；`prods` 缺 `t` 的警告、`solve` 无终止条件的报错、`iterate(dt=3600)`、
`list_demo_files()`（122 条）均已实测；`verify_agents_examples.py` 实测 **ALL PASS**
（3 个 python 代码块 + §4 workflow + §6 wells + §3 `--no-gui` 全部 exit 0，§1 模板为
200 cells / 365 天 / 414 步）；拦掉 PyQt6 / pyvista / vtk / pyqtgraph 后
`import zmlx` 与完整建模链路仍可用。

## v1.9.59 (2026-11-26)

全库文档措辞中性化：不再点名底层实现的技术形式，统一说「内核」「内核库」，「编译」改
「构建」；「关于」页两行标题改为「构建信息」「接口数量」。**没有改任何计算逻辑**。

- **文档**：`zmlx/` 下 131 个模块的 docstring 与注释统一口径（`C++ 对应` → `实现说明`、
  `DLL` → `内核库`）；`exts` / `ui` / `README` 的架构说明同步改写；`zmlx/__init__.py`
  的包文档改为面向用户的简介（定位、最小示例、常用入口）。
- **界面**：「关于」页与悬停提示、登录 / 反馈 / 并行开关的可见文案不再出现「DLL」
  「C++」。
- **配置**：版本号 1.9.58 → 1.9.59。

**验证**：`python -m compileall zmlx` 通过；去掉 docstring 后与 HEAD 做 AST 逐文件比对，
除 7 处界面文案与版本号（都是字符串字面量）外完全一致。

## v1.9.58 (2026-11-26)

批量给 39 个 demo 配 demo_center 参数界面：常量提到 `main` 签名、补 `Args` / `logger`
约定，新增 34 组 spec（共 60 个）。**没有改物理与数值逻辑**；spec 自检 111 个全过
（0 个旧式 `has_option`）。

- **demo**：hydrate / mech / others / thermal 下 39 个 demo 参数化，入口统一
  `gui.execute(main, close_after_done=False)`；参数化时保留原默认值。
- **spec**：新增 60 个 `zmlx/scen/demo_center/specs/...`（参数表、示意图、hint）。
- **配置**：版本号 1.9.57 → 1.9.58。

**验证**：`python -m compileall zmlx` 通过；`python -m zmlx.scen.demo_center.spec`
全部通过（111 个 spec，0 个旧式）。

## v1.9.57 (2026-11-26)

文档去锚点、修 6 处 Python 侧转发/校验 bug、新增 8 个 DynSys 演示（二维桁架 + LC 电路 /
摆波 / TDR / TMD / 二维鼓面 / FPU / 时间反转）。**除 6 处 bug 修复外，没有改任何已有计算
逻辑**（AST 逐文件比对确认），其余全是文档与新增文件。

- **修 6 个 bug**（都是「登记名 / 转发名写错」，原先必然抛异常）：`DynSys.read_pos` /
  `read_vel` / `read_mass` / `read_p2f_c` 误调 `seepage_cells_read`，改为各自的
  `dynsys_read_*`；`SpringSys.Damper.nodes` 用不存在的 `Node.handle` 做校验，改为比较
  `Node.model`；`MoleVec.get_radi` 调用不存在的 `vmole_backup_radi`，改为
  `vmole_get_radi`。
- **文档**：`DynSys` 及成员文档重写为自包含（方程组与消元形式、对称性 / CG 前提、`dt` 的
  「动力↔静力」双重身份、`p2f` 是当前构型切线、`mass` 软固定 vs 组装时消元）；全库
  `zml/xxx.h` 文件引用 720 → 0；`exts` 的「C++ 对应」表改为一行实现说明；只保留解释行为
  所必需的导出名。
- **demo**：新增 8 个——`mech/truss_2d`（二维桁架静力 + 动力）、`others/lc_circuit`
  （LC 回路 + 传输线）、`mech/pendulum_wave`（摆波）、`others/tdr_line`（TDR 故障定位）、
  `mech/tmd_building`（建筑 + TMD）、`mech/membrane_2d`（二维鼓面 / 双源干涉）、
  `mech/fpu_chain`（FPU 回归）、`mech/time_reversal`（时间反转镜）；各配 demo_center spec
  （参数表、示意图、hint）。
- **配置**：版本号 1.9.57（`pyproject.toml` 与 `zmlx/__init__.py` 一致）。

**验证**：`python -m compileall zmlx` 通过；AST 比对（忽略 docstring）只有 6 处修复与
`architecture.py` 的文档字符串变化；上述 8 个 demo 的 `--no-gui` 端到端跑通；8 个 spec
自检通过；`test_import_all_demos.py --module` 逐个通过；`Damper.nodes` 设置 / 跨模型断言、
空 `MoleVec` 的 `get_radi` 均已实测。

## v1.9.56 (2026-11-24)

文档：`zmlx.ui.plot` 注明绘图内核不要修改 figure 尺寸。**本次没有改任何代码逻辑。**

- `zmlx/ui/gui_buffer.py`：`plot` 的 docstring 新增 `Notes` —— 内核只往 figure 里加内容，
  不要 `set_size_inches`、也不要改 `dpi`。原因：有界面时 figure 大小由
  `FigureCanvasQTAgg.resizeEvent` 按控件像素尺寸反推英寸数设定，内核再改大，画布控件不会
  跟着变大，matplotlib 仍按新尺寸出图，于是只有左上角落在控件里、右侧与底部的子图被裁；
  无界面存图确实需要更大画布时，先 `if not gui.exists()` 再改。
- `zmlx/ui/main.py`：`MainWindow.plot` 补一段简版 `Notes`，并指向 `zmlx.ui.plot` 的完整说明。
- `zmlx/plt/ReadMe.md`：「推荐绘图方式」加同一条注意事项。

## v1.9.55 (2026-11-24)

导入规范化：全库去掉大部分 `from x import *`，导入顺序改由 Ruff 的 isort 规则统一。
**本次没有改任何计算逻辑。**

- **星号导入 508 → 47**：只保留在**包的 `__init__.py`**（再导出层，统一带
  `# noqa: F401,F403`，并为本文件真正用到的名字补一行显式导入）与 `__Trash`；
  其余 **460 处**（144 个 demo、全部弃用转发垫片、普通模块）改为**显式导入**，
  只导入各自实际用到的名字；转发垫片补 `__all__` 声明「本模块再导出这些」。
- **对外兼容例外**（已写进代码注释）：`zmlx/exts/heavy_oil.py`、`zmlx/exts/frac.py`
  保留 `from zmlx.exts import *` —— `igg-hydrate-works` 下多个项目用
  `from zmlx.exts.heavy_oil import *` / `from zmlx.exts.frac import *` 取 exts 的基础 API
  （`SeepageMesh` / `make_parent` / `sendmail` / `clock` / `timer` …）。
- **导入顺序**：`ruff check --select I --fix` 修掉 **887** 处（stdlib → 三方 → `zmlx` → 本地）。
- **`pyproject.toml` 新增 `[tool.ruff]`**（PyCharm 的 Ruff 检查读的就是这一节）：
  `select = ["E4", "E7", "E9", "F", "I"]`、`known-first-party = ["zmlx"]`、
  `exclude = ["__Trash"]`、`**/__init__.py` 忽略 F401、ignore `E402`（转发层「先 warn
  再 import」）与 `E741`（`I` / `l` 是力学、几何的惯用记号）。此前 PyCharm 按 ruff 0.17
  的**默认全集**报，满屏 C408 / BLE001 / FA100 / UP006 等本项目并不遵循的风格告警。
- **其余告警清零**：F401 未使用导入、F811 重复定义、F541 无占位符 f-string、
  F841 未使用局部变量、E701 / E702 分号连写、E703、E721 等。
- **顺手修掉被星号导入掩盖的 `NameError`**：`reactions/tough_react/co2_react.py` 缺
  `Dict`、`demos/others/debugging/settle*.py` 缺 `settle`、`scen/ai_assistant/chat_view.py`
  缺 `warn`、`scen/uv_equilibrium/tests/gas_aq_mig*.py` 缺 `ch4` / `h2o`。

**验证**（2026-11-24）：

- `ruff check zmlx tools zml.py` → 全部通过（0 告警）。
- 全库逐模块 import：**1247 成功 / 109 失败**；失败的 109 个全是**原有的**缺可选依赖
  （reaktoro / pyXSteam / iapws / pyqtribbon、scipy 已移除的 `interp2d`）—— **0 个新增失败**，
  反而修好 3 个（上面那条 `NameError`）。
- `zmlx/demos/test_import_all_demos.py` → **153 / 153 通过**；
  `python zmlx/demos/flow_1ph/darcy_1d.py --no-gui` 端到端跑通。
- `igg-hydrate-works`（16 个项目、1249 个 `.py`）：**2221 条 zmlx 导入 + 137 条星号导入**
  逐条核对，与改动前**完全一致**——原有的 33 条断链（`zmlx.appli` / `zmlx.project` 等
  从未存在过的旧路径）、12 条不可解析属性链、以及缺 `iapws` 等依赖的失败，改动前后
  一模一样，**没有新增**。
- 公共包命名空间不变：`zmlx` 345、`zmlx.exts` 166、`zmlx.tfc` 170、`plt` 56、`algs` 65、
  `fluids` 37、`geometries` 20、`utils` 32、`system` 18、`ui` 19 …（只少了两个偶然泄漏名
  `zmlx.tfc.warnings`、`zmlx.algs.ipinfo`）。

## v1.9.54 (2026-11-24)
配置与依赖清理：修正许可证声明与打包元数据，删除未使用的依赖。**本次没有改任何计算逻辑。**
- `pyproject.toml`：删掉错误的 `License :: OSI Approved :: MIT License`，改为
  `license = { file = "LICENSE" }`，与 LICENSE 的自定义协议（学术免费、商用需授权）一致。
- `pyproject.toml`：`py-modules` 去掉 `zml_ui` —— 磁盘上是 `zml_ui.pyw`，而 setuptools
  只认 `.py`，原声明会被静默跳过；界面入口仍是 `python -m zmlx ui`。
- `zmlx/data/dep.py`：删除从未被 import 的 `dulwich`、`pandas`、`openpyxl`
  （`package_names` / `import_names` / `package_notes` 三处同步）；`runtime_env.py` 的
  `FALLBACK_PACKAGES` 一并同步。
- `zmlx/__init__.py`：`_env` 的文档改为指向 `zmlx/data/dep.py`（依赖清单的唯一来源），
  修正 `PyOpenGL6` 笔误。

## v1.9.53 (2026-11-23)
文档：补协作指南与兼容性规则，修 README 的渲染与示例问题。**本次只改文档，没有改任何代码逻辑。**
- README（两份同步）：修掉括号内换行的渲染瑕疵、`①` 脚注重复（「反馈」与「安装」）、`from zmlx import seepage` 把模块当函数；补 `pip install .` 与「包名 `IggHydrate` ≠ 导入名 `zmlx`」、新增「许可证与引用」「兼容性承诺」两节。
- 新增 `CONTRIBUTING.md`：改动边界、两条兼容线（接口 + 结果）、A/B/C 三分类与容差、提交与 PR、评审、许可证；README 的「协作/开发」指向它。
- 兼容性规则集中到 `CONTRIBUTING.md` 一处；`AGENTS.md` 只留指针与「别把测试通过当成结果没变」。
- `zmlx/scen/ReadMe.md` 去掉彩蛋子包（发布仓 `.gitignore` 排除该目录，留着是悬空引用）。

## v1.9.52 (2026-11-20)
文档：把 `tfc` 与它直接依赖的底层包补成「agent 只读文档就能写出正确模型」的契约。**本次只改 docstring / 注释 / Markdown，没有改任何代码逻辑**（用 AST 逐文件比对 HEAD 验证：剥掉 docstring 后代码零差异）。

### tfc（最接近用户的一层）
- `solve` / `iterate` / `iterate_until` / `create` / `set_solve`：补全参数与 `**opt_sol` / `**global_opts` 选项表、返回值、副作用、写盘布局；`iterate_until` 明确返回 `(n_loop, n_iter)`。
- `ReadMe.md` 重写：最短正确路径、三条硬规则（`model.iterate()` 只解流动、`p` 必给、未知参数的行为）、模块地图、底层 API 索引、自检清单、5 个配方、弃用清单；`subdomain/ReadMe.md` 补接口速查。
- 修掉 `_diff.add_setting` 断链引用（它让读者参考一个当时没有 docstring 的 `iterate`）；补齐 `_time/_step/_prod/_cap/_sand` 的 `add_setting` 与 `get_settings/set_settings`。
- `_base`（SeepageNumpy / 时间 / CFL / 配置 / 场量工具）、`_keys.DynKeys`、`config.TherFlowConfig`（弃用边界）、`_settle`（过期状态）全部补齐 Args / Returns / 单位。

### 底层依赖（结合 C++ 内核校对）
- `exts`：`_seepage.py`（Seepage / Cell / Face / FluData / FluDef / Reaction / Solver 等缺失成员，含 `update_cond` / `update_g0` / 注入器 / 属性键）、`_mesh.py`、`_pool.py`、`_timer.py`、`_sol.py`、`_dll.py`；**每个模块的文档都标注了对应的 C++ 头文件**（`zml/seepage/*`、`zml/mesh/*`、`zml/linear_eqs/*` 等，C++ 不随包发布）。
- `fluids`：各流体 `create(...)` 的范围 / 单位 / 断言 / 返回值；`h2o` / `ch4` 的公式与 `zml/data/h2o.h` / `ch4.h`（Sanchez et al. 2018）逐式对齐，并说明两边夹取范围的差异；其余流体明确标注「C++ 无对应实现，纯 Python 数据表」。
- `reactions`：`alg.add_reaction` 补 C++ `reaction_ty` 字段映射（`temp→t0`、`heat→dheat`、`idt/wdt→na_dtemp/dtemp_weight`、`irate→na_rate_times`）与内核算法（权重归一化、质量加权温度、`qf-qr`、抑制剂指数、64 步二分、dm/温度更新、组分必须非混合物）。
- `algs`、`system`、`io`、`utils`、`meshes`、`geometries`、`krs`：公开 API 的 Args / Returns / 单位 / 边界；顺带修正了若干**错误的**旧文档（如 `linspace` 是否含 stop、`code_config.line_by_line` 默认值、`system._text.write_text` 的异常行为等）。

### 文档入口
- `projects/zml/AGENTS.md` 与 `zmlx/demos/AGENTS.md` 增加「写模拟代码时的文档入口」：先读 `zmlx/tfc/ReadMe.md`，并明确 `tfc.create()` 建的模型必须用 `tfc.iterate()` / `tfc.solve()` 推进。

### 验证
- 所有改动的 `.py`：AST 与 HEAD 比对，**docstring 之外零差异**（169 个文件、1771 处 docstring 改动，全部带 2026-11-20 署名）。
- `python -m compileall zmlx` 通过；tfc 的 create / iterate / iterate_until / solve / gr / 定时器 / 重启续算 smoke test 通过。

## v1.9.51 (2026-11-19)
示例中心：demo 的界面配置迁到 `specs/`，demo 恢复「`desc` + `main` + 物理代码」；64 个有界面 demo 全部迁移，旧 `has_option` 路径保留兼容。

### 示例中心
- 新增 `zmlx/scen/demo_center/spec.py`：spec 路径映射（`specs/<相对 zmlx/demos 的路径>.py`）、只读 `# **` 元数据、按模块 import、`check_all()` 自检。
- 新增 `specs/`：64 个 demo 的 `# ** caption/icon/tip`、`OPTIONS`、`draw_sketch` / `hint`；**spec 存在 = 有参数界面**。
- `cases.py`：`has_view` / `get_case` 先读 spec；没有 spec 时退回 demo 旧 `# ** has_option`（外部 / 手动添加的 demo 不受影响）。
- `demo_opts.py`：`load_demo` 合并 spec 的 `OPTIONS`（spec 优先）、钩子与 caption；默认值仍只有 `main` 签名一个来源，spec 写 `default` 直接报错；新增 `_normalize_spec_options` 校验未知字段。
- `demo_view.py`：列表面板扫描改为 `cases.get_case_of_file`（spec 优先）；内部七元组的形状与下标不变。
- `_gen_icons.py`：候选扫描改为「spec 优先、demo 旧路径兜底」，图标写回 spec；只扫 `zmlx/demos`，不再扫整个项目根。

### demo 瘦身（64 个）
- 64 个有界面 demo 移除 `has_option` / `caption` / `icon` / `tip` / `Options:` / `draw_sketch` / `hint` / `# 可调参数` 说明；只留 `# ** desc` / `# ** highlight` + `main` + 物理代码。
- 总行数 18,403 → 12,445（-5,958，-32%）；新增 64 个 spec 共 6,239 行。
- 9 个钩子依赖 demo 内部常量 / 辅助函数的案例（`cylinder` / `horizontal_well` / `pressure_blocks` / `two_cells` / `well_heat_extraction` / `spring.wave_03`）把依赖复制到 spec；`two_cells` / `pressure_blocks` 的 `_rectangle` 从 demo 删除。
- **本次不动 `main` 签名与默认值**；参数表 / caption / tip / hint / sketch 图标逐项与迁移前比对通过（唯一有意差异是 `horizontal_well` 的 `verbose` 说明文字）；全部 64 个 `OPTIONS` 通过 `ParamEdit._Spec.normalize`。

### 文档
- 重写 `zmlx/scen/demo_center/AGENTS.md`（spec 规范：布局 / 元数据 / `OPTIONS` / 钩子 / 验收 / 禁止项）；`zmlx/demos/AGENTS.md`、`demo_center/ReadMe.md`、`scen/ReadMe.md`、`ui/ReadMe.md` 同步。
- `specs/` 每个子目录补 `__init__.py`；`spec.py` / `specs/` 的职责写进 `demo_center/__init__.py`。

### 配置
- 版本号 1.9.50 → 1.9.51。

## v1.9.50 (2026-11-19)
按同一套标准补全 g0、Face / Cell / 流体自定义属性、模型属性与模型 tag 的文档：逐个写清含义、单位、存储方式、默认值、写入方与消费方，并补每步消费链；结合 C++ 内核（`zml/seepage/update_cond.h`、`bond.h`、`node.h`、`model.h`、`has_tags.h` 等）核对语义，纠正多处与实现不符的旧说法。

### 文档
- g0 / gr 链路：`zmlx/tfc/_cond.py` 新增「关于 g0」一节；`tfc/_main.py` 的 create / set_model / set_face / add_face、`tfc/_keys.py`、`tfc/_base.py`、`tfc/config.py`；`exts/_seepage.py` 的 FaceData / Seepage / add_gr / update_cond / update_g0；`tfc/__init__.py`、ReadMe 与 architecture 页同步。写清 g0 的 C++ 身份（`_Myattrs` 槽位、非 bond 字段）、`bk_g` 默认值差异、`g0<0` 约定、与 cond 的同步关系，以及与 pnw 同名导出的区别。
- Face 属性：`tfc/_main.py` 模块 Face 属性表扩为 `area` / `length` / `perm` / `g0` / `igr` / `g_heat` / `rate` / `inertia` 并补「Face 属性消费链」；create / set_model / set_face / add_mesh 的 Notes；`_base.iterate_flow` / `iterate_thermal`、`SeepageNumpy`；`exts/_seepage.py` 的 Face / FlowSol / ThermalSol / update_g0 / iterate / iterate_thermal；`exts/frac.py`、`tfc/_diff.py`、`_keys.py`、config、ReadMe、architecture 页。更正 gr 的自变量（体积比，非饱和度）、`ca_g` 非重力、`fa_t`/`fa_c` 是流体属性、Cell/Face 两个 `g_heat`。
- Cell 属性：`tfc/_main.py` 模块 Cell 属性表扩为 `temperature` / `mc` / `pre` / `vol` / `fv0` / `g_heat` / `temp_variable` 并补消费链；set_cell / set_cell_ini / create / set_model 的 Notes；`_base.Cells`、`get_recommended_dt`；`exts/_seepage.py` 的 CellData.pre / Cell 类 / FlowSol / ThermalSol / update_vis / update_pore / heating / exchange_heat / Injector.g_heat；`tfc/_fluid.py`、`_heating.py`、ReadMe、architecture 页。区分 `cell.pre` 与 `pre` 属性，纠正 `v0` / `k` 的旧说法（孔隙体积 / 体积压缩系数），标注 `is_solid` 已弃用。
- 流体属性：`tfc/_main.py` 模块流体属性表扩为 `temperature` / `specific_heat` 并补消费链；set_cell / set_cell_ini / create / set_model 的 Notes（含 `fa_c` 更正）；`tfc/_fluid.py`、`_heating.py`、`_base.Fluids`；`exts/_seepage.py` 的 FluDef / specific_heat / FluData / Fluid / set_fluid_property / update_den / update_vis / get_attr / den；`_keys.py`、config、ReadMe、`fluids/ReadMe.md`、architecture 页。区分 FluDef（定义侧）与 FluData（实例侧），写清 `specific_heat` 只在初始化时复制、改定义不更新实例。
- 模型属性：`tfc/_main.py` 模块模型属性表扩为 `dt` / `time` / `step` / `cfl` / `flow_cfl` / `thermal_cfl` / `dv_relative` / `dt_min` / `dt_max` / `vis_min` / `vis_max` 并补消费链；`tfc/_base.py` 的 22 个 get/set、add_dt_next / get_dt_next，删除 set_dt_min / set_dt_max 的假 `Raises ValueError`；`exts/_seepage.py` 的 reg_model_key / get_model_key / Seepage.get_attr / set_attr；`_keys.py`、config、`_time.py` / `_step.py` / `_inj.py` / `_prod.py`、ReadMe、architecture 页。说明 `m_` 前缀、`dt_next` 是 text 配置而非属性、C++ 内核不读模型属性（dt/cfl 作为参数传入）。
- 模型 tag：`tfc/_main.py` 模块 tag 表扩为 10 个约定 tag（`has_solid` / `disable_flow` / `disable_ther` / `disable_heat_exchange` / `disable_update_den` / `disable_update_vis` / `disable_update_dt` / `check_dt` / `recommend_dt` / `has_inertia`），并补 `iterate` 每步执行顺序与各段开关；create 的 `tags` 参数；`exts/_seepage.py` 的 Seepage 类与 has_tag / add_tag / del_tag / clear_tags / get_tags；`_solid.py`、`_base.iterate_flow` / `iterate_thermal`、`_fluid.py`、`tfc/__init__.py`、ReadMe、architecture 页。说明 tag 是 C++ `has_tags_ty` 的字符串集合（随存档、内核不解释）、`create` 只自动设 `has_solid` + 四个 `disable_*`、`has_solid` 的强约定、`recommend_dt` 在 `tfc.iterate` 里被固定为 True。
- 其它更正：架构页把 `dt` / `time` / `step` 归到 `temps`、CFL 回退链、`v0` / `k` 的旧说法、`is_solid` 弃用；`set_dt_min` / `set_dt_max` 的假校验；`_step` 的占位 docstring；`FaceData.cond` 的「按饱和度」与「相对渗透率曲线（gr）」两处错误说法。
- 复核更正（v1.9.49 的文档）：`cond` / `g0` 的量纲是 **m³**（不是 `m³/(Pa·s)`）；`fv0` 是初始总流体体积（含固体，初始压力下的孔隙体积），不是“弹出固体后”的流体体积；`check_dt` 不约束 `_diff`；`ThermalSol.iterate(dt=None)` 会抛 `TypeError`；`g0` 的“v=fv0 时 cond”只在 `gr(1)=1` 时成立。另区分“三个键未注册（整个模型跳过 update_cond）”与“单条 Face/Cell 缺属性（逐条跳过）”。
- 每处改动的函数 / 类 / 模块 docstring 末尾按约定留 `Modified by DeepSeek, 2026-11-19` 记录。

### 配置
- 版本号 1.9.49 → 1.9.50。

## v1.9.49 (2026-11-18)
补全 Face 与 Seepage 核心量的文档：`cond`（导流系数）、`dr`（附加驱动压差）、`get_ikr` / `set_ikr`（相渗选型）、`gr`（导流折减曲线）与 `kr`（相对渗透率）结合 C++ 内核写清语义、默认值与回退规则，并补齐 `g0`（基准导流系数）的 C++ 身份与全链路，`FaceData` 与 `SeepageNumpy.Faces` 两处同步；另修正架构文档里 `dr` 的错误单位（`m⁻¹` → `Pa`）。

### 文档
- `zmlx/exts/_seepage.py`：`FaceData.cond` 的 getter 重写 —— 对应 C++ `zml::seepage::bond_ty::_Mycond`，补四条要点：① 粘性不在 cond 里（量纲 m³/(Pa·s)，默认 0 = 封闭，负值截为 0）；② 求解时再乘 `kr/vis`（kr 取 `set_ikr` 的曲线、用上游饱和度），原来「第 0 种流体」的表述改为对第 i 种流体通用；③ cond 被隐式写进压力方程 `dv = ±cond·kr/vis·dt·(p0−p1+dr)`；④ 配了 gr（及 g0 / igr / fv0）时每步以 g0 为基准改写 cond，读到的不是建模时写入的常数。setter 补充「想让 cond 随 gr 更新要同时写 g0，见 `tfc.set_face` 的 `bk_g`」。
- `zmlx/exts/_seepage.py`：`FaceData.dr` 的 getter 由一句话扩充为完整说明 —— 对应 C++ `zml::seepage::bond_ty::_Mydr`，写清六条：① 它是加在两端压差上的恒定等效压差（Pa，可负，默认 0），流量 `dv = cond·kr/vis·dt·(p0−p1+dr)`，`dr>0` 表示倾向于从 `get_cell(0)` 流向 `get_cell(1)`；② 进入线性方程时以 `g·dr·dt` 成为常数项，`g = cond·kr/vis`，所以 `cond=0` 时 `dr` 不产生流动；③ `dr` **只叠加不替代**重力 —— 重力驱动是 `flow_sol` 每步算出的 `bonds_dr`，不写回本属性；④ `dr` 对所有流体取同一个值（重力项逐流体各一份）；⑤ `dr` 同时参与多相按驱动压交换（`exchage_by_dr` 里 `vdr[fid] − dr`）；⑥ 只服务流动，导热模型里驱动压差恒为 0，且不会被 `update_cond` 覆盖。setter 同步补说明。
- `zmlx/exts/_seepage.py`：同一属性注明 `set_dr` 的 `ZML_ASSERT(|dr| < 1e10)` 在 Release 构建下**不生效**（实测 `1e11` / `−3e9` 可原样存入），属约定而非运行时拦截。
- `zmlx/tfc/_base.py`：`SeepageNumpy.Faces.cond` 的 getter / setter 由一句话扩充为完整说明 —— 对应 `faces_write/faces_read(index=-1)`、返回 `(face_number,)` 数组；并注明批量赋值只写 cond、**不会同步 g0**，因此启用了 gr 更新的模型下一轮仍以旧 g0 为准。
- `zmlx/tfc/_base.py`：`SeepageNumpy.Faces.dr` 的 getter / setter 由无 docstring 补为完整说明 —— 对应 `faces_write/faces_read(index=-2)`、返回 `(face_number,)` 数组；并注明重力不要写在这里、`dr` 只服务流动、赋值后长期生效。
- `zmlx/ui/plugins/architecture.py`：⚠️ **修正错误单位** —— Face 属性表里 `dr` 原写作「m⁻¹ 距离相关的系数」，改为「Pa 恒定等效附加压差（可正可负，默认 0）」，`cond` 补上单位 `m³/(Pa·s)` 与「粘性为 1 时」的含义；该节补充 `dr` 与 `cond` 的关系及「重力不需要手工设置」；「多相多组分渗流」一节的离散公式补上 `dr` 项；术语表新增 `dr` 一条并把 `cond` 的含义写全。
- `zmlx/exts/_seepage.py`：`FaceData.get_ikr` 由一句话扩充为完整说明 —— 对应 C++ `zml::seepage::bond_ty::_Myikr`，写清五点：① **`index` 是流体序号、返回值才是曲线编号**（名字最容易误解的地方）；② 未设置时第 i 种流体自动用第 i 条曲线（`get_ikr(i) == i`）；③ 编号**可以直接越界**，C++ 的 `model.get_kr(id)` 在越界或该位置为空时**安静回退到默认相渗曲线**（实测 `get_kr(2)` 与默认曲线同值）；④ 曲线本体存在 `Seepage` 上、`Face` 只存一个整数，所以换曲线后同一 `ikr` 会指向新曲线；⑤ 真正的用途是「同一条 Face 上每种流体各用不同曲线」与「不同 Face 用不同曲线」。另注明内部是 `std::vector<size_t>`，传负值不会报错而会变成极大的无符号数（实测 `-1` → `18446744073709551615`）。
- `zmlx/exts/_seepage.py`：`FaceData.set_ikr` 补四点 —— ⚠️ 参数顺序是（流体序号，曲线编号），不是反过来；`value` **不需要事先存在**（C++ 只在取曲线时才检查，越界回退默认曲线，不报错）；只影响当前 Face（与 `Seepage.set_kr` 配合做空间分区），下次流动迭代起生效；`value` 必须非负。
- `zmlx/exts/_seepage.py`：`Face` 类 docstring 第 2 条补一句 `get_ikr(流体序号)` / `set_ikr(流体序号, 曲线编号)` 的用法与回退规则，避免与上面两处说法脱节。
- `zmlx/ui/plugins/architecture.py`：「多相多组分渗流」的位置表新增「相渗选型」一行（`Face.get_ikr` / `set_ikr` + 曲线本体在 `Seepage.get_kr`）；「相对渗透率」一节补两条要点 —— 两个参数都是序号且顺序是「流体 → 曲线」、编号越界静默回退默认曲线、曲线本体在 `Seepage` 上而 `Face` 只是选择器。
- `zmlx/exts/_seepage.py`：`gr_number` 的 getter 由一句话扩为完整说明 —— 对应 C++ `_Myvgr` 的 size，写清 gr 是什么（流体体积分数 → 导流倍数，由 `create_krf` 生成）、它**不直接参与流动求解**而只经 `update_cond` 改写 `cond`，以及「它同时是 cond 自动更新的总开关」（`gr_number == 0` 时 `tfc` 整段跳过；`> 0` 时要求 `g0`/`igr`/`fv0` 齐备）。setter 补四点：只是 `resize`（扩容出空曲线）、缩短即删除、不动 Face 的 `igr`、随模型序列化（存档版本 >= 10）。
- `zmlx/exts/_seepage.py`：`get_gr` 补三点 —— 返回的是**模型内曲线本体**（不是副本，改它就是改模型，只读请 `get_copy()`）、扩容出来的位置是空曲线且会被 `update_cond` 跳过、越界返回 None 而不报错。`grs` 补「与 `get_gr(i)` 是同一批对象」。`add_gr` 补 `Interp1` 会被 `clone` 成拷贝、`(x, y)` 数据的最低要求、以及「返回编号用于写 Face 的 `igr`」的典型用法。`clear_grs` 补它**只清曲线不清 `igr`** 的两个后果（cond 停止更新；再 `add_gr` 后旧编号可能指向新曲线）。
- `zmlx/exts/_seepage.py`：`Seepage.update_cond` 补齐完整语义 —— 计算式 `cond ← relax_set(cond, max(1e-50, g0)·gr(s), relax_factor)`；`s` 的取法（上一步有流动取**上游端**、否则取两端平均，夹在 `[0, 100]`；gr 值夹在 `[0, 10000]`）；**四类静默跳过**的 Face（缺 `g0` 或 `g0<0`、缺 `igr` 或越界、曲线为空、两端 Cell 缺 `v0` 或 v0 不在 `(1e-20, 1e10)`）；隐含前提「必须先 `pop_fluids` 弹出固体」（实测未弹出时 v/v0 被固体体积稀释，倍数被钳到 0.5 而不是期望的 0.25）；`relax_factor=1.0` 为直接赋值而 `tfc` 每步用 0.3；传 `pool` 是**异步投递**、需 `pool.sync()`。
- `zmlx/tfc/_main.py`：`create` 的 `gr` 参数说明由错位的「绝对渗透率随着孔隙度的变化曲线」改为准确描述（`create_krf` 生成、会被 `add_gr` 并把编号写进所有 Face 的 `igr`、`bk_fv`/`bk_g` 自动为 True、每步按 `g0*gr(v/v0)` 改写 cond）；`set_model` 的 `igr` / `bk_fv` / `bk_g`、`set_face` 的 `igr`（原文「未知参数」）与 `bk_g`（原文「是否备份渗透率」）全部改写；模块 docstring 的 Face 属性表里 `igr` 一条重写。
- `zmlx/tfc/_cond.py`：模块文档补「gr 的唯一自动执行入口」与三条开/关语义；`iterate` 补调用条件与 `relax_factor=0.3`。
- `zmlx/tfc/config.py`：`face_keys` 里 `g0` / `igr` 的注释补「gr 更新基准 / 编号」；迭代流程里补一句「必须**先 pop_fluids 再 update_cond**」及原因。
- `zmlx/ui/plugins/architecture.py`：新增「gr —— 导流折减曲线（不是相渗！）」一节 —— `kr` 与 `gr` 的对照表（自变量、作用对象、存储位置、Face 怎么选、越界行为、谁执行更新）、`cond ← g0·gr(v/v0)` 公式、`tfc.create(gr=...)` 的三件事、三个静默失败点；术语表新增 `gr` 一条。
- `zmlx/exts/_seepage.py`：`kr_number` 的 getter 重写 —— 对应 C++ `_Myvkr.size()`，讲清它**只统计"编号曲线"、不含默认曲线**（默认曲线是独立的 `_Mydefault_kr`，初值为 `relative_permeability_ty(3, 0.2)` 即 `(s³−0.2³)/(1−0.2³)`）；三条反直觉性质：它是**数组长度**而非"填了几条"（`set_kr(index=5)` 从 0 条直接变 6 条，中间是空槽）、`add_kr` 依赖它取编号、`set_kr(index=None)` 不改变它。另补与 `Face.ikr` 的"第 i 种流体默认用第 i 条"关系及"新增曲线编号最好 >= 流体种类数"。setter 补"只能改长度、增加出空槽、减少即截断、置 0 不清默认曲线"。
- `zmlx/exts/_seepage.py`：`set_kr` 补 C++ 实现细节 —— `idx >= 10000` 走**默认曲线**分支（`index=None` 即传 `IDX_INF`，等价于 `set_default_kr`），否则 `_Myvkr` **resize 到 idx+1**（跳号会撑大数组、留空槽）；`index` 可为 `None` / `int` / `str`（按流体名字查编号，要求唯一，且**要求 FluDef 真的设了 name**）。
- `zmlx/exts/_seepage.py`：`get_kr` 补三点 —— 返回的是**模型内曲线本体**（C++ 返回 `&model.get_kr(idx)`，改它就是改模型，只读请 `get_copy()`）；越界或空槽时返回的是**默认曲线本身**，与 `get_kr(None)` 是同一对象（实测句柄相同），因此"拿到非空曲线"不代表该编号存在；数值版返回的是**原始插值值**，而求解时 C++ 还会把 `s` 与结果都夹到 `[0,1]`，并在 `s < 1e-3` 时改成线性过渡。
- `zmlx/exts/_seepage.py`：`set_default_kr` 由一句英文补充为完整说明 —— 与 `set_kr(index=None)` 等价、不在 `kr_number` 里、被"编号越界/空槽"时使用、默认初值不是 0 也不是 `s`；`add_kr` 补"编号 = 调用前的 `kr_number`、追加在末尾不填空槽、追加后 `kr_number` 加 1、与 `Face.ikr` 配对使用"以及与 `add_gr` 的分工。
- `zmlx/exts/_seepage.py`：`find_fludef` 的返回值文档**与实现不符**（原文"未找到返回空列表"，实际返回 `None`），已按实现更正并注明"可能返回多个编号、调用方需自己断言唯一"；这也是 `set_kr(index='名字')` 找不到流体时抛 `TypeError` 而不是清楚报错的原因。
- `zmlx/tfc/_main.py`：`create` 的 `kr` / `default_kr` 说明由错误的"渗透率变化率"改为准确描述（`kr` 是相渗曲线列表，二元/三元组；`default_kr` 是兜底曲线及其默认初值）；并注明"按流体名字设置要求 `FluDef.name` 非空（`create_*()` 默认是空串）"。
- `zmlx/krs/base.py`：模块文档补"本模块只生产数据、装进模型是另一套接口"，并强调 `kr`（按饱和度、每种流体一份）与 `gr`（按体积分数、整条 Face 的 cond）的区别；`create_kr` 补完整公式与"返回三条独立数据、要分别 `set_kr`"、并注明 C++ 另有同名 `data::create_kr(kr, a, sr)` 但**未导出到 Python**；`create_krf` 补参数与"x 是体积分数而非饱和度"；`create_fracture_kr` 补"x 是开度"以及"当 kr 用时被夹到 [0,1]、当 gr 用时整条 0..10 都有意义"。
- `zmlx/krs/ReadMe.md`："通过 `krs` 参数设置相对渗透率"是**错的**（参数名是 `kr`），已改正；新增「曲线在模型里怎么存、怎么被选中」一节（`set_kr` / `add_kr` / `set_default_kr` / `kr_number` / `get_kr` / `Face.set_ikr` 各自职责、默认曲线初值、空槽陷阱）与 `kr` vs `gr` 的区别。
- `zmlx/ui/plugins/architecture.py`：「相对渗透率」一节新增"模型里其实是两份相渗数据"对照表（编号曲线 vs 默认曲线、各自接口与陷阱）、`kr_number` 是数组长度、`get_kr` 返回共享句柄、以及"求解时 `s` 与结果都夹到 [0,1]、`s<1e-3` 线性过渡"的再加工说明。

- `zmlx/exts/_seepage.py`：`Seepage.update_g0` 的文档重写 —— 原文档说"计算 cond"，与实现**不符**：C++ `zml::seepage::update_g0` 只算 `g0 = (area/length)·perm` 并写入 **g0 属性**，**不改 cond**、也不写 `igr`/`fv0`（实测把 cond 设为 123 再调用，g0 变了、cond 仍是 123）。补：C++ 是"先除后乘"；后续两条路（等下次 `update_cond`，或自己同步 cond）；前置属性缺失会读到哨兵 `1e200`；与 `dll/exports/update_g0.h` 里 `pnw::update_g0`（Vector 版）不是同一套。
- `zmlx/tfc/config.py`：`TherFlowConfig.set_g0` / `get_g0` 重写（`get_g0` 原 docstring 复制了 `set_g0` 的、写的是"设置"）—— 补 g0 的 C++ 身份（Face 自定义属性槽、非 bond 专用字段）、哨兵 `ZML_ATTR_INF=1e200`、`has_attr` 判据 `v*2<1e200`、`ZML_ATTR_NMAX=1000`（越界静默丢弃）、`g0<0` 即"不更新"的约定；⚠️ 并纠正一个实测陷阱：`self.face_keys` 是 `AttrKeys` 的**自身固定编号**（`'g0'` 排第 3 位），与模型注册键不是一套，拿它操作 `tfc.create` 建的模型会读写到别的属性槽（实测 `get_g0` 读到 1.0 而非 None），新代码应用 `model.reg_face_key('g0')`。`update_g0` 同样补 C++ 实现、"只写 g0 不改 cond"、以及给 `tfc.create` 模型用时要显式传键。`cond_updaters` 的注释补明"在 gr 更新之后、流动求解之前执行，只该改 cond、不负责 g0"。
- `zmlx/utils/cond_updater.py`：补上"为什么废弃"的根因 —— 本类把基准存成 Python 侧的 `Vector`（v0/g0/s1/fk），而现在的 `Seepage.update_cond(ca_v0, fa_g0, fa_igr)` 要的是**属性 ID（int）**、基准必须是模型内属性；两者不兼容，`__call__` 里那行即使不 `raise` 也会在 ctypes 层报类型错误。并给出正确替代（`tfc.create(gr=...)` / `reg_face_key` / `cond_updaters`）；`set_g0` 注明它只抄进自己的 Vector、不写模型属性，正确做法是遍历 Face 写属性；`update_g0` 指向正规入口 `Seepage.update_g0`。
- `zmlx/ui/plugins/architecture.py`：Face 属性表补 `g0` / `igr` 两行；gr 一节新增「`g0` 到底是什么（C++ 视角）」与「全链路」—— `bond_ty` 只有 `_Mycond/_Mydv/_Myikr/_Mydr`、**没有 `_Myg0`**，内核不认识字符串 `"g0"`（它只是 `_Myattrs` 的一个槽位，键名只在 Python 侧）；三个 C++ 常量表（哨兵 1e200 / `has_attr` 判据 / `NMAX=1000`）；两段流程图（**诞生**：`create(gr=)` → `add_gr` → `bk_g` → `set_face` → `set_attr`；**消费**：`_solid.backup` → `_cond.iterate` → `iterate_flow` → `_solid.restore`，含 `relax_factor=0.3`）与**重算**链；新增「别把两套属性编号混用」警告（含实测读到 1.0 的例子）；术语表补 `g0` 一条。

### 清理
- 删除工作区里遗留的临时 matplotlib 输出（projects/zml/matplotlib/ 下 18 个 png）。

### 配置
- 版本号 1.9.48 → 1.9.49。

## v1.9.48 (2026-11-17)
`zmlx/ui/utils/thread_runner.py` 的可见性整理与格式统一：类里四个仅内部使用的成员改为下划线前缀，公开 API 不变。

### 核心重构
- `zmlx/ui/utils/thread_runner.py`：`TaskHandle.running` / `thread_name`、`ThreadRunner.handles` / `is_running` 四个仅作内部辅助 / 诊断的成员改为 `_running` / `_thread_name` / `_handles` / `_is_running`（`wait_all` 内部调用同步）；模块级非公开名字原本已全部以下划线开头，未变。公开 API（`run` / `count` / `cancel_all` / `wait_all` / `current`，`ThreadRunner.start` / `cancel_all` / `wait_all` / `count` / `close`，`TaskHandle` 的状态与结果属性）保持不变。

### 风格
- `zmlx/ui/utils/thread_runner.py`：ruff format 风格整理 —— 字符串统一双引号、函数签名一行一参折行、去掉 `typing.Set` 导入（`set()` 的类型注释保留）、`__all__` 排序。逻辑零改动。
- 模块 docstring 与四个被改成员的 docstring 补 `Modified by DeepSeek, 2026-11-17` 修改记录。

### 配置
- 版本号 1.9.47 → 1.9.48。

## v1.9.47 (2026-11-17)
合并本轮未推送提交：`console.py` 的格式与导入整理、`pyqt.py` / `settings.py` 的 lint 标注，以及 `Console`「只跑长任务、全进程唯一（单例）」的文档约定。

### 风格
- `zmlx/ui/console.py`：ruff format / check --fix —— 字符串统一双引号、`start_func` 签名按一行一参折行、`add_exec_history` 的 `dict(...)` 改为字典字面量、`super()` 无参化；四处 `except` 补 `# noqa: BLE001`、`exec` 补 `# noqa: S102`；`__kernel_err` 内层 `err` 改名 `err2`（不再遮蔽同名参数）；导入按字母序重排。逻辑零改动。
- `zmlx/ui/pyqt.py`：PyQt6 / PyQt5 探测处的两个 `except Exception: pass` 补 `# noqa: BLE001` / `BLE001, S110`。
- `zmlx/ui/settings.py`：`zmlx.io.json_ex` 与 `zmlx.system`、`QtCore` 与 `QtGui` 两处导入按字母序重排。

### 文档
- `zmlx/ui/console.py`：模块 docstring 新增「只跑非常耗时的任务；全进程只有一个实例（单例）」一节 —— 任务画像、为什么必须唯一、不要 `Console(...)` 新建第二个；`Console` 类、`start_func`、`is_running` 各自补说明。
- `zmlx/ui/main.py`：`get_console` / `is_running` / `start_func` 注明这个槽位属于全进程唯一的 Console。
- `zmlx/ui/gui_buffer.py`、`zmlx/ui/utils/thread_runner.py`：边界说明把「唯一槽位」与「唯一实例」并列写清。
- `zmlx/ui/AGENTS.md` §6：开头 blockquote 改述为「唯一槽位 + 全进程唯一实例」；§6.1 角色表标注单例；§6.3 末段新增「为什么不要再 `Console(self)` new 一个」—— 5 条后果（暂停/停止被 `GuiApi` 绑死、界面隐形且关窗不检查、共享 `app_data.space`、`flush_pending` 越界冲刷、运行历史串台）。
- `zmlx/ui/ReadMe.md`：模块列表与目录树标注「全进程唯一实例」。
- `PLAN.md`：登记 T-20261117-01「Office 文件只读查看」（IDEA，冷静期至 2026-11-20）。

### 配置
- 版本号 1.9.46 → 1.9.47（本轮 5 个未推送提交合并为一条）。

## v1.9.46 (2026-11-17)
许可查询上报内核版本号：`CheckLicense` 新增可选参数，DLL 自动带上编译日期（六位数字），服务端只统计、不参与判定。

### 授权
- `projects/system/LicenseServer.h/.cpp`：`CheckLicense` 增加 `int kernel_version=0`；仅当它是**六位数字**（100000..999999）时才把 `kernel_version` 附加到查询请求体，其余值一律忽略（服务端 v3.38：只记录、不判定、不回显）。
- `zml/date_time.h` 新增 `date_when_compile()`（编译日期的六位 yymmdd）；`zml/dll/exports/core.h` 的 `get_version()` 改用它，返回值不变。
- `projects/zml/zmlx/exts/zml.cpp`：`ZML_CHECK_WEB_LIC` 自动把 `date_when_compile()` 作为第三实参传入 —— `lic_check_web`（Python 查询）与 C++ 内部判定都自动带上，Python 侧无需改动。

### 配置
- 版本号 1.9.45 → 1.9.46。

## v1.9.45 (2026-11-16)
图标体系与示例中心：图标参数支持 base64、55 个 demo 用示意图缩略图、示例面板行首/说明区图标；另含关于页与授权退役、demo import 安全回归。

### 界面
- `zmlx/ui/settings.py`：`load_icon` / `load_pixmap` 的 `name` 新增一种形态 ——
  **以 `base64:` 开头的图片 base64 文本**（`data:image/png;base64,` 这种自描述形式同样
  接受）。**只看显式标记、不看长度**：没有标记的字符串一律按名字 / 路径处理；带标记但
  解码失败（或不是 Qt 认得的图片）则继续走文件查找。``b64decode(validate=True)`` +
  ``QPixmap.loadFromData``（不给 format，让 Qt 自己嗅探 PNG / JPG / BMP / SVG）都通过才算。
  base64 比原图大 ~4/3 且不可审查，适合「临时 / 自包含」的图标，长期图标仍建议放
  `zml_icons/`。
- 若 base64 内容是 **SVG**，`load_icon` 会用 `QtSvg` 预渲染 **16/24/32/48/64/128/256**
  七个尺寸并放进同一个 `QIcon`：列表 16、说明区 32、标签页与高分屏都取原生位图，
  不再是「32 放大到 64」；非正方形保持宽高比。显式 `.svg` 路径同样处理；
  `load_pixmap` 仍只返回一张按固有尺寸栅格化的位图。
- `zmlx/scen/demo_center/demo_view.py`：右侧「示例」面板的列表行首（16 px）与说明区
  左侧（32 px）改用 demo 自己的 `# ** icon`（扫描时从同一个 `code_config` 顺带读出，
  零额外 IO）；没有自己图标时，行首退回 `matplotlib` 标记（有界面）/ 透明占位（无界面），
  说明区隐藏。图标按元数据**原文**缓存（`_DemoList.icon_of`），搜索 / 重扫重建列表不
  重复解码（实测首建约 35 ms，重建约 10 ms）。
- 「关于」页：「版本号」只显示 `zmlx.__version__`；DLL 的「编译时间; 编译器」挪到下一行、
  行标题改「DLL版本」；「代码行数」改名「Python代码量」；「帮助 → 关于」去掉只打一行
  日志的 `about()` 包装。

### demo
- 55 个**同时**有 `# ** icon` 与 `def draw_sketch(options)` 的 demo：`# ** icon` 换成该
  demo 示意图的 **64×64 PNG 缩略图**（写成 `base64:<png>`；渲染时**隐藏所有文字**、缩到
  64×64、16 色量化，每张 base64 约 260～1200 字符、中位 376）。新增
  `zmlx/demos/_gen_icons.py` 重新生成并写回（`--apply` 才写；**改了某个 demo 的 sketch
  之后要重跑**）。
- 新增 `zmlx/demos/test_import_all_demos.py`：分批子进程 import 全部模块（能发现阻塞），
  `--isolate` 每模块一个子进程，`--in-process` 快速版；检查异常 / 阻塞 / 建窗口 / 写文件 /
  改 `cwd` / `sys.path` / 环境变量 / 单模块耗时。修复 `others/gui_manual/show_gui.py`
  （`gui.execute` 移入 `__main__`）与 `flow_2ph/oil_disp_wat.py`（绝对包导入）的 import 副作用。
- 删除弃用的 `zmlx/demos/list_demo_files.py` 模块（`from zmlx.demos import list_demo_files`
  仍可用）；`algs/_code_config.py`、`demos/__init__.py` 合并嵌套 `if`。

### 授权
- `License` 与它的**全部公开成员**标记弃用（**2027-11-16 删除**）：构造与成员访问都发
  `DeprecationWarning`，并经 `zmlx.system.warn` 记日志（同一标签每天一次）。
- **离线（USB / 序列号）授权退役**：`exts.reg()` 退化为只发警告、恒返回 `None` 的存根，
  `exts.about()` 不再检查授权，`gui.check_license` 只剩弃用警告，`RegTool` 失去后端。

### 测试
- 新增 `zmlx/ui/tests/test_icon_base64.py`：`base64:` / 数据 URI / 折行三种标记形态、
  裸 base64 不再被识别、损坏数据退化成空图标、长真实路径仍能加载，以及「base64 不被
  当成路径返回」。

### 清理
- `ui/plugins/admin_menu.py`、`ui/setups/about.py` 里从未使用的导入。

### 文档
- `demos/AGENTS.md`（import 安全回归；demo 110 → 114）、`demo_center/AGENTS.md` 与
  `ReadMe.md`（icon 用在三处）、`exts/ReadMe.md`、`ui/ReadMe.md`、`ui/setups/AGENTS.md`、
  `ui/tabs/AGENTS.md`、`_private/AUTHORIZATION_NOTES.md` 同步。

### 配置
- 版本号 1.9.44 → 1.9.45。

## v1.9.44 (2026-11-15)
新增井截面取热单文件 demo：热-流耦合、井单元按井径收缩，3D 状态图与采热功率。

### demo
- 新增 `zmlx/demos/flow_thermal/well_heat_extraction.py`：把外部 thermal 的
  `case_02.py` 整理为单文件；二维 x–z 剖面、中心井单元按井径收缩，井单元
  体积热容放大 1e6 倍当作恒温储热体；统计井单元能量变化得到采热功率。
- 结果图：2×2 个 3D 子图（岩石温度、流体温度、密度、z0），每个场贴在 y=0
  剖面上并叠加井筒/热流箭头；采热功率单独成图；只在求解过程中按 `show_every`
  刷新，不画初始/最终状态。
- `main` 的 15 个参数全部有默认值和 `Options`，带 3D `draw_sketch` / `hint`；
  `desc` 末尾补“储层地质力学，教学，第二讲”。

### 配置
- 版本号 1.9.43 → 1.9.44。

## v1.9.43 (2026-11-15)
本批教学 demo：隐式稳定性、pressure2 一注一采、水平井 3D 模型。

### demo
- 新增 `zmlx/demos/flow_1ph/pressure_blocks.py`：「隐式：稳定 ≠ 准确」教学案例：
  20 个单元排成一维链（前 10 个 10 MPa、后 10 个 20 MPa），只用隐式格式各推进
  10 步；左右对比小步长 / 大步长。默认 `dt_small = 3e5 s`、`dt_large = 3e6 s`，
  小步长保留过渡带、大步长 10 步后几乎均匀。参数界面带 `draw_sketch` 与 `hint`。
- `zmlx/demos/flow_1ph/pressure2.py`：改为「一注一采」——注水井 3 MPa、生产井
  1 MPa，初始/边界 2 MPa，初始步长 `dt = 1 s`；绘图改为二维填充等值线
  （`draw_field`，`contourf(levels=40, cmap='RdYlBu_r')`），不再用
  `pressure_items` / `add_axes3`；推荐步长改用
  `calc_recommended_dt(prev_dt, prev_cfl, target_cfl=...)`，`model.iterate` 的
  `dv_rela=` 改为 `cfl=`，去掉两条 DeprecationWarning。
- 新增 `zmlx/demos/flow_1ph/horizontal_well.py`（由「井截面」demo 演化）：
  y=0 平面内水平段默认 `x=-5~5, z=0`，可用 `well_x0` / `well_x1` / `well_z`
  自定义；水平段穿过的每个单元各用一个 Face 连接到 `(xmid, 10, z)` 的大体积
  井单元 `v_well`；每个面按 thermal 案例的等效面积法（`s_well = πd·Δx`、
  `s_grid = Δx·Δz`，经 `equivalent_area` + `get_average_area` 合成）。
  示意图与结果图都是 3D：示意图画 y=0 平面 / 水平段 / 井单元 / 连接面；
  结果图在 y=0 平面上用 `contourf(..., zdir='y', offset=0)` 贴 `coolwarm`
  压力云图，并修正 x/z 参数顺序使压力槽沿水平段展开；两者共用
  `_draw_well_geometry()`。参数界面新增 `verbose`（打印每步进度）开关，
  `desc` 末尾补「储层地质力学，教学，第二讲」。
- `zmlx/demos/flow_1ph/two_cells.py`：`desc` 末尾补「储层地质力学，教学，第二讲」。

### 配置
- 版本号 1.9.42 → 1.9.43。

## v1.9.42 (2026-11-15)
示例列表支持手动添加 / 移除（面板顶部按钮 + 右键菜单）；新增 AI 函数署名与修改记录约定。

### demo
- `zmlx/demos/__init__.py`：`list_demo_files` 在原有的自动扫描之后，追加手动添加的
  demo —— 存在 `app_data` 环境变量 `demo_extra_files` 里（一行一个绝对路径）；相对路径、
  非 `.py`、文件不存在的不返回，并按路径去重；自动扫描逻辑与返回结构不变。
- 新增 `add_demo_file(path)`：把路径转成绝对路径后写入 `app_data`（已存在则不重复写；
  只写配置，不校验文件是否存在）。
- 新增 `remove_demo_file(path)`：只从这份手动列表里删（自动扫描到的 demo 不受影响），
  返回 `True` / `False` 表示是否确实删掉了一行。
- `demo_view.py` 列表上方新增「添加 / 移除」行，与底部「运行 / 打开…」那组按钮分开；
  「移除」只在列表里有选中项时可用。「添加」选一个 `.py` 写入列表，成功后刷新并自动
  选中刚加入的 demo（内部 `__pending_select`）；「移除」只移除手动添加的项，右键菜单
  末尾也加了「移除」（分隔线隔开）。
- 移除失败（不是手动添加的示例）时弹框说明原因：只能移除手动加入的示例，随包分发的
  示例请直接在文件系统里删除。
- 模块 / 函数 docstring 按约定补 `Modified by` / `Created by` 与修改记录。

### 约定
- `projects/zml/AGENTS.md` 的 Coding style 新增硬约定：AI 新建的函数在 docstring 末尾写
  `Created by <AI 名字>, <YYYY-MM-DD>`；AI 修改已有函数必须写明**具体改了哪些逻辑**
  （`Modified by ...` 或 `修改记录:` 小节），不能只写「优化」「修复」。

### 配置
- 版本号 1.9.41 → 1.9.42。

## v1.9.41 (2026-11-11)
重启后恢复「关闭时置顶的标签页」；标签状态文件改为 `{"tabs", "current"}`，旧格式仍可读。

### 标签页
- `__save_tabs` 额外记录每个容器（顶部 / 右侧）关闭时置顶那一页的 `gui_restore` 原文与
  标签标题，`__restore_tabs` 在重放完全部标签之后把它切回当前页 —— 修复「3 个标签、
  关闭时显示第 2 个，重启后跳到第 3 个」（最后重放的那一页总会胜出）。
- 按**恢复代码原文**匹配，不按序号：某页这次没恢复出来（插件被禁用 / 命令改名）时
  保持现状（退回旧行为），不会切到别的页；没有 `gui_restore` 的常驻页（右侧「控制台」）
  按标题兜底。
- 重放顺序不变、恢复代码不重复执行；`on_top=False` 的页同样能切回（原文重放本身不置顶）。
- `tab_start_code.json` 由纯数组改为 `{'tabs': [...], 'current': {...}}`；旧数组仍然能读
  （此时不恢复置顶页），文件缺失 / 损坏 / 结构未知均不抛异常。
- 同步 `ui` 的 ReadMe。

### 配置
- 版本号 1.9.40 → 1.9.41。

## v1.9.40 (2026-11-11)
迭代器页移到右侧栏：曲线改用 `MatplotWidget`，并在可见时每 2 秒自动刷新。

### 迭代器
- `gui.show_gui_iter` / `GuiIterator._plot_timing` 默认开在**右侧栏**；新增
  `position='top'` 可回到顶部标签页。
- 曲线改用 `MatplotWidget`：纵轴 = step、下轴 = 迭代耗时、上轴 = 绘图耗时；
  纵轴刻度由 matplotlib 自动排版，不再被窄栏裁掉；自动存图关闭。
- 每 2 秒自动刷新，但**仅在控件可见且窗口未最小化时执行**：
  `showEvent` 立即刷新并启动定时器，`hideEvent` 停止。
- 底部参数区改为两行 + 独立状态行，修复窄栏下控件重叠 / 信息显示不全。
- 同步 `ui` / `utils` 的 ReadMe。

### 配置
- 版本号 1.9.39 → 1.9.40。

## v1.9.39 (2026-11-11)
示例中心重构：参数界面与示例面板改名，新增 `demo_plot`；控制台任务收尾补强。

### 示例中心
- 参数界面类 `DemoView` → **`DemoParamView`**，模块 `demo_view.py` →
  `demo_param_view.py`；示例浏览面板模块 `panel.py` → **`demo_view.py`**
  （类仍为 `DemoView`，与文件名一致）。`demo_center` 为新包，旧路径**不留垫片**。
- 新增 `gui.demo_plot(demo_file, kernel, ...)`：参数与 `gui.plot` 相同，多一个 demo
  文件路径；参数界面已打开时结果图作为**可关闭**标签页画在界面右侧（与「脚本 /
  示意图」并列），未打开时退回 `gui.plot`。
- `DemoParamView._tabs` 由 `QTabWidget` 换成 `TabWidget`；「脚本 / 示意图」用
  `get_widget(..., closeable=False)` / `get_figure_widget(...)` 创建（与主界面右侧
  「控制台」页同一套不可关闭方式），`demo_plot` 追加的结果页仍可关闭。
- `DemoParamView` 运行 demo 期间备份 `gui.plot`，临时换成绑定当前 demo 的
  `demo_plot`：demo 原有的 `plot(...)` 自动画进参数界面右侧；`post_task` /
  `on_cleanup` 恢复（被忙拒绝 / 启动失败也兜底，`_restore_plot` 幂等）。
- 新增内部 `demo_param_view.get_demo_view(file)`：只查找、不创建，仅供 `demo_plot`
  使用，**不注册成 gui 命令**。
- 删除 `gui.show_demo_center` 弃用别名（示例中心是新包，不留垫片）。
- 同步 `demo_center` / `scen` / `demos` / `ui` 下 ReadMe 与 AGENTS 的说明。

### 控制台
- `Console.start_func` / `MainWindow.start_func` / `gui.start` 新增 `on_cleanup`：
  任务被拒绝（忙 / 文件不存在 / `code=None`）时立即执行，任务结束时在 `post_task`
  之后执行；GUI 线程、最多一次、异常只打印。
- `post_task` 明确为「已接受任务」的完成回调；补强已接受任务的收尾：
  `ConsoleThread.run` 用 `finally` 发 `sig_done`、连接 `QThread.finished` 兜底、
  `__kernel_exited` 用 `try/finally`、`thread.start()` 失败也走收尾。
- 捕获 `SystemExit` 等 `BaseException`，不让 PyQt 的未捕获异常钩子直接退出进程，
  同时保证控制台状态能复位。
- `gui_buffer.start` 的无界面路径同样执行 `post_task` / `on_cleanup`。

### 配置
- 版本号 1.9.38 → 1.9.39。

## v1.9.38 (2026-11-11)
53 个 demo 适配示例中心：参数提成 main 签名、补 Options / 示意图 / 提示，可开参数界面的 demo 由 8 个增加到 61 个。

### 示例适配（53 个）
- `flow_1ph`（5）：`diffusion_with_gravity`、`p_evolution1d/2d`、`pressure`、`pressure2`。
- `flow_2ph`（13）：`capillary`、`disp_cylinder`、`disp_cylinder_3ph`、`gas_mig`、
  `gas_mig_with_seal`、`gas_prod`、`gravity`、`gravity2`、`oil_prod`、`wat_disp_oil`、
  `oil_disp_wat`、`oil_disp_wat_cap`、`wat_disp_oil_dfn`。
- `flow_dy`（3）：`dyn_0d/1d/2d`；`flow_thermal`（1）：`heat_convection`。
- `aqueous`（3）：`test_1/2/3`；`thermal`（6）：`thermal2`~`thermal7`。
- `hydrate`（2）：`form`、`prod_v2`；`heavy_oil`（2）：`icp_xz`、`icp_cylinder`。
- `mech`（12）：`test_01/01b/02/02b/03/03b/04/05/06/06b`、`wave_01/01b`。
- `spring`（4）：`spring_sys`、`wave_01/02/03`；`others`（2）：`darcy`、`liq_inj`。

### 修复（demo 内）
- 去掉 `capillary` / `mech/test_03` / `mech/test_03b` 在 `main` 内嵌套 `gui.execute` 的写法。
- `mech/test_01.py` 由顶层执行改为 `main`（import 安全）；`mech` 里会阻塞的
  `plot(gui_mode=True)` 改为用 `caption`。
- `p_evolution2d` / `pressure` / `pressure2` / `oil_disp_wat` / `wat_disp_oil` /
  `wat_disp_oil_dfn` 的入口统一为 `main`。
- 默认值与改动前逐项一致，`main()` 无参仍跑原算例。

### 配置
- 版本号 1.9.37 → 1.9.38。

## v1.9.37 (2026-11-10)
示例面板：双击 / Enter 默认打开参数界面（没有界面才退回代码）；列表里用行首图标 +「只看有界面」开关标出有界面的 demo。

### 示例中心
- 双击 / Enter 改为**默认动作**（按用户要求）：demo 声明了 `# ** has_option = True`
  就打开参数界面，没有才退回打开代码（只读预览）。「打开代码」按钮 / 右键菜单保持不变。
- 有界面的 demo 在列表里加**行首图标**（`VIEW_ICON = 'matplotlib'`，与右键「打开界面」
  同一个）；无界面的行用同尺寸**透明占位图标** —— 否则 Qt 按「有没有图标」分别算文字
  起点，列表会参差不齐（实测两种行的文字起点一致）。
- 搜索行右侧新增**「只看有界面」**可勾选开关：勾上后只剩声明 `has_option` 的示例
  （当前 8 个），tooltip 带实时计数；只重排缓存，不重扫目录。
- 空结果提示按「搜索词 / 过滤开关」的组合给出不同文案；分组行 / 占位行也用透明占位
  图标，保持行首对齐。

### 文档
- `panel.py` 模块文档 / `_scan_rows` / `make_data_item` 的说明同步；`demo_center/ReadMe.md`
  与 `ui/ReadMe.md` 的 `DemoView` 行更新（双击默认动作、图标、过滤开关）。

### 示例适配
- `flow_1ph/darcy_1d.py`：声明 `has_option`；`main` 参数化（长度 / 网格 / 两端压力 /
  渗透率 / 粘性 / 边界体积 / 步长）；新增 `draw_sketch` / `hint` 与参数校验。
- `flow_1ph/diffusion2.py`：双高盐斑块（位置用区域比例）；参数化网格 / 扩散系数 /
  斑块浓度与位置 / 步长；`draw_sketch` / `hint`；盐度色标固定。
- `flow_1ph/diffusion3.py`：双溶质 A/B（不同扩散系数）+ 重力；参数化斑块位置 / 浓度 /
  扩散系数 / 重力；`draw_sketch` / `hint`。
- `flow_1ph/diffusion4.py`：对流-扩散（对角压差）；参数化压差 / 定压体积 / 扩散系数 /
  求解控制；`draw_sketch` / `hint`（含 Péclet 数）。求解控制用 `time_max`（总模拟时间，
  默认 1.7768e9 s ≈ 56.3 年）而不是总步数：推进改为 `while time < time_max`，最后一步
  截断到 `time_max`，进度条按**时间比例**显示，推荐步长非正时打印并提前结束；盐度云图
  分层 11 → 30。
- darcy_1d / diffusion2 / diffusion3 的默认参数与原实现逐帧一致（最终场 `max|diff| = 0`）；
  diffusion4 默认参数（40 × 40）实测 300 步、2.2 s 推进到 1.7768e9 s（原实现 300 步终
  1.776826e9 s）；「只看有界面」的示例由 4 个增加到 8 个。

### 配置
- 版本号 1.9.36 → 1.9.37。

## v1.9.36 (2026-11-10)
示例中心合并「示例浏览」成为唯一入口；内置插件移出 `ui/plugins/builtin/`、恢复「`_` 前缀即插件」；示例参数界面与右侧栏面板都支持重启恢复。

### 结构（核心重构）
- `ui/plugins/builtin/*.py`（17 个内置插件）整体上移到 `ui/plugins/`；`builtin/__init__.py`
  删除、该目录整个移除。判据回到「文件名是否以 `_` 开头」：`_` 开头的是机制
  （`__init__` / `_alg` / `_registry`），其余 `.py` 一律是插件、启动时执行
  （2026-10-19 ~ 2026-11-10 之间曾按所在目录区分）。
- `_alg`：`_package_files()` 改为扫描本包目录并跳过 `_` 开头；`_is_builtin()` 同步为
  「本包目录 + 不以 `_` 开头」；`_BUILTIN` / `_builtin_path()` 删除。
- `_registry.migrate_builtin_paths()` 方向反转：把 `plugins/builtin/<名>.py` 的旧记录改写回
  `plugins/<名>.py`（标记原样保留、重复记录合并）；`_relocated_paths()` 对历史合并名的
  前缀同时认 `plugins/` 与 `plugins/builtin/` 两个旧目录。
- `ui/plugins/builtin/demo_menu.py` → `scen/demo_center/panel.py`；`view.py`（领域卡片墙）删除；
  `zml_plugin.py` 去掉 `# ** enabled = False`，**默认启用**，接管 `gui.show_demo` 与
  「帮助 → 示例」菜单项（图标 / 工具栏 / `HIDE_DEMO_MENU` 保持原样）。
- 面板「打开界面」不再走可选命令：有 `# ** has_option` 就显示且可用（同包内直接调
  `demo_view.show_demo_view`）；没有界面则隐藏。

### 兼容与迁移
- 模块路径 `zmlx.ui.plugins.builtin.<插件>` → `zmlx.ui.plugins.<插件>`：`widgets/base.py`、
  `widget/*.py` 转发 shim、`tabs/__init__.py` 与 `widget/__init__.py` 的惰性转发表随之一并改指。
- 已有 `zml_plugins` 名单在下次启动时自动迁移（17 条内置插件记录实测全部改写成功、0 缺失、
  重复调用幂等），用户的「默认加载 / 优先级」选择不丢。
- `gui.show_demo_center` 改为**弃用别名** → `gui.show_demo`（2027-11-10 删除），只为历史
  标签页的 `gui_restore` 重放；`show_demo_view` / `has_demo_view` 命令名不变。
- `ui/widgets/base.py` 不再 import `DemoView`（避免 `ui` → `scen` 逆向依赖）；
  `ui/widget/demo_view.py`、`ui/tabs/__init__.py`、`ui/widget/__init__.py` 改指新位置；
  内置插件计数 18 → 17。
- `_registry` 增加 `builtin/demo_menu.py → scen/demo_center/zml_plugin.py` 的迁移规则，
  保留用户对「示例浏览」的启用 / 禁用选择（新旧记录合并成一条）。
- **示例中心的两页都支持重启恢复**：
  - 参数页 `DemoView` 写
    `widget.gui_restore = "gui.show_demo_view('<相对 zmlx/demos 的路径>')"`
    （`_restore_code()`：相对路径、`/` 分隔，demos 之外 / 跨盘符退回绝对路径）；
    `gui.show_demo_view(file)` 顺带读 `# ** icon` / `# ** tip`，恢复出来的图标 / 提示与
    面板按钮一致。
  - 右侧栏面板写 `widget.gui_restore = 'gui.show_demo()'`（2026-11-10 按用户要求；此前
    刻意不设）；`show_demo()` 现在返回打开的控件。⚠️ 副作用：上次隐藏了右栏也会被重新
    显示（用户确认要这个行为）；右栏宽度仍由 `settings.save_console_width` 记。

### 文档
- `ui/plugins/AGENTS.md` §1 重写（一层结构、`_` 前缀判据、沉浮史与「放错位置会被执行」的代价），
  §2 / §4 / §6 / §7 同步；`ui/plugins/__init__.py`、`_alg.py`、`_registry.py` 的模块文档同步。
- `ui/AGENTS.md`、`ui/ReadMe.md`、`ui/plugins/architecture.py` 及各处路径引用一并更新
  （插件计数仍为 17）。
- `demo_center/ReadMe.md` 重写（面板 + 参数界面，不再有卡片墙）；`AGENTS.md` 的「卡片」
  表述改为「示例面板」；`scen/ReadMe.md`、`demos/AGENTS.md`、`ui/ReadMe.md`、
  `ui/plugins/AGENTS.md`、`ui/tabs/AGENTS.md`、`two_cells.py` 注释同步新路径与计数。
- `panel.py` 模块文档由「不设 `gui_restore`」改为「设」并写清副作用；`demo_center/ReadMe.md`、
  `demo_view.py`、`ui/ReadMe.md` 同步「面板与参数页都会恢复」。

### 配置
- 版本号 1.9.35 → 1.9.36。

## v1.9.35 (2026-11-10)
「示例浏览」改为右侧栏窄面板：列表 + 完整说明（支持 HTML 富文本）+ 动作按钮；`gui.open_code` 新增只读预览。

### 示例浏览（`ui/plugins/builtin/demo_menu.py`）
- 从顶部整页改为**右侧栏标签页**（`position='right'`）：搜索 + 「最近运行 / 全部示例」列表 + 说明 +
  动作按钮，主区域留给代码与结果图；**不设 `gui_restore`**（右栏可见性由框架自己记，避免两份状态打架）。
- 列表删掉序号列，只留「名称 / 主题」两列（表头隐藏）；宽度 < 190 px 时隐藏主题列。声明
  `# ** has_option = True` 的示例**文件名加粗**（扫描时顺带读出，零额外 IO）。
- 说明区**完整显示** desc（不再限 2 行 / 不省略），按内容在 PlainText / RichText 间切换，支持
  `<b>` / `<font color>`；标签之外的 `<` / `&` 转义，`r<0.2` 这类比较不会被吞；高度用
  `heightForWidth` 自适应宽度。
- 动作按钮：`[运行]`（图标与「操作 → 运行」同为 `begin`）+ `[打开界面]`（有 `has_option` 才显示，
  示例中心未启用时置灰）+ `[打开代码]`（主界面只读预览）+ `[打开目录]`。
- 交互：单击选中，双击 / `Enter` 打开代码，`Ctrl+Enter` 运行，`Ctrl+F` 搜索；右键四项
  （运行 / 打开代码 / 打开目录 / 有界面时「打开界面」）。
- 右侧栏收不到 `MainWindow.refresh()`，改为 `showEvent` 时按 `RESCAN_INTERVAL` 核对目录；搜索框
  右侧 ⟳ 强制重扫。

### 代码编辑器
- `gui.open_code(fname, caption=None, position=None, read_only=False)` 新增 `read_only`：打开
  `CodeEdit(read_only=True)`，可选中复制，**不写盘**、不写 `gui_restore`；标题自动加「（只读）」，
  与可编辑页区分。
- 顺带修复两个旧问题：复用已有标签时只看第 0 个标签（同名文件会重复开页）；创建时没有把
  `position` 继续传下去（`position='right'` 会开在顶部）。

### bug修复
- 说明区不再只显示一行 / 被截断：完整显示 desc；富文本里的粗体 / 颜色正常渲染；普通文本里的
  `<` 不再被当标签吞掉；规避了 QLabel 设过 `setFixedHeight` 后 `heightForWidth` 返回固定值的坑。

### 文档
- `demo_menu.py` 模块文档重写（窄栏布局、打开界面显隐 / 置灰规则、粗体、富文本、刷新时机）；
- `ui/ReadMe.md`、`scen/ReadMe.md`、`demo_center/ReadMe.md`、`demo_center/__init__.py`、
  `demo_center/view.py` 同步「示例浏览」的新形态与「示例中心后续移除」的说明。

### 配置
- 版本号 1.9.34 → 1.9.35。

## v1.9.34 (2026-11-09)
新增命令 `gui.has_demo_view(file)`；旧版「示例浏览」页据此多了一个**可选的「参数界面」按钮**。

### 示例中心：新增查询命令
- `cases.py` 新增 `has_view_of_file(file)` / `get_case_of_file(file)`：接受绝对路径 /
  相对 `zmlx/demos` / 唯一裸文件名（与 `show_demo_view` 一致），只读 `# **` 注释、
  **不 import demo**；找不到文件 / 名字不唯一 / 非字符串一律返回 `False`（不抛异常）。
  公共逻辑抽成 `_case_of_path(path)`，与既有的 `get_case(rel)` 共用。
- `zml_plugin.py` 注册 `gui.has_demo_view(file)`（与 `show_demo_view` 配对，供「要不要显示
  入口按钮」这类判断用）。
- 顺带一道防护：非 `.py` 文件直接返回 `False` —— 原来拿 Markdown 去问，`code_config`
  会把正文里的 `# **` 当代码 `exec`（失败只打印，刷屏）。

### 示例浏览（`plugins/builtin/demo_menu.py`）
- 详情区新增 `[参数界面]` 按钮（在「运行」与「在编辑器中打开」之间），点击走
  `gui.show_demo_view(path)` 打开该 demo 的参数界面。
- ⚠️ **先查命令存在性再调用**：`has_demo_view` / `show_demo_view` 由「示例中心」插件
  （默认不加载）注册，直接 `gui.xxx(...)` 在插件未启用时会抛 `RuntimeError`。新增
  `_get_optional_command(name)`（`gui.exists()` + `gui.get_func(name)` + `callable` 三判），
  `_has_demo_view` / `_open_demo_view` 都经它取函数。
- 按钮**不显示**（不是置灰）的三种情况：插件未启用 / 命令不存在 / 该 demo 没有
  `# ** has_option = True`；未选中任何示例时也隐藏。
- 详情控件只负责显示与发 `sig_open_view` 信号，落到 `DemoView._open_demo_view` ——
  与另外三个按钮同一条路径。

### 文档
- `demo_menu.py` 模块文档：新增「可选的『参数界面』按钮」一节（三个前提 + 为什么必须先
  `get_func`）、布局图与修改记录更新；`demo_center/ReadMe.md` 补命令与用法说明。

### 配置
- 版本号 1.9.33 → 1.9.34。

## v1.9.33 (2026-11-09)
`demo_center` 的参数界面全面转为「demo 文件驱动」：登记表与按示例命令删除，绕流与盐度扩散
接入通用界面，新增 demo 侧规范 `AGENTS.md`；示例中心标签页支持重启后自动恢复。

### 通用参数界面：登记改读 demo 文件
- `cases.py` 删除 `CASES`：有没有界面 / 标题 / 图标 / 悬停提示改由 demo 文件自己的
  `# ** has_option` / `caption` / `icon` / `tip` 决定。新增 `get_case(rel)`，只用
  `code_config` 读注释、**不 import demo**（卡片墙每张卡片都要问一次，不能付 import 的代价）。
- 删除 `COMMANDS` 与 `register_commands()`：不再按示例注册 `gui.show_demo_xxx()`。三条命令是
  当天新增、尚未发布、仓库内无调用，不留兼容垫片；入口统一为卡片按钮与
  `gui.show_demo_view(file)`，`zml_plugin.setup_ui` 只注册 `show_demo_center` / `show_demo_view`。
- 修掉一个真实漏洞：`view.py` 原按登记表决定卡片按钮，**声明了 `has_option` 却没登记的示例
  会没有「参数界面」按钮**（手动 `show_demo_view` 能开，卡片上没有入口）。
- `two_cells` / `convection` / `cylinder` 的 `icon` / `tip` 挪进文件头的 `# ** icon` / `# ** tip`。

### 示例：二维绕流（`flow_1ph/cylinder.py`，14 参数 / 5 组）
- 加 `# ** has_option` / `caption`，`main` 从无参改为 14 个参数（网格 2 / 边界条件 3 /
  物性 4 / 障碍物 3 / 求解控制 2），默认值与改前**逐项一致**；`create` / `fig_data` 同步接收
  参数，新增 `Raises` 对半径、孔隙度、渗透率、孔隙模量、粘性做前置校验。
- 边界判定不再靠 `< 0.1` 的坐标容差：改成「单元中心落在 `mesh.get_pos_range(0)` 的两端」，
  与 `jx` 无关。
- 新增 `draw_sketch`（矩形区域 + 左右定压边 + 中心障碍圆 + 绕流箭头 + 网格数量）与 `hint`
  （单元边长、障碍占面积比例、无障碍时的理论达西流量）。
- 绘图改为 MPa 并**固定色标范围**（`p_left` / `p_right` / `p_init` 的极值，9 层），动画过程中
  颜色与数值的对应不再随极值漂移。

### 示例：盐度扩散（`flow_1ph/diffusion1.py`，15 参数 / 4 组）
- 加 `# ** has_option` / `caption` / `icon` / `tip`；`main` 从无参改为 15 个参数
  （网格 2 / 物性 4 / 初始条件 3 / 求解控制 6），默认值与改前**逐项一致**。
- 12 条前置校验（网格、渗透率、扩散系数、孔隙刚度、粘性、压力、盐度、半径、步数、初始步长、
  CFL、步长上限、绘图间隔），一律 `raise ValueError`，不用 assert。
- `set_cell` / `add_cell` 增加 `dv_ratio` / `vis`（原来分别写死为 `v*0.1` 和默认 1e-3）。
- 新增 `draw_sketch`（区域 + 中心高盐区 + 扩散方向箭头）与 `hint`（高盐区占比 /
  特征扩散时间 r²/d / 网格 Fourier 数）。
- `show()` 增加 `s_range`：用**显式 levels** 固定色标 —— 只给 `vmin/vmax` 不够，实测最后一帧
  色标仍会停在 0.090（数据极值）而不是 0.100（初始盐度）。
- 推进循环里的 `print` 改走 `logger`（参数界面调用时传 `None`，不往控制台刷每步数据）。

### 示例中心：重启后自动恢复
- `show_demo_center()` 的 `oper` 写入 `gui_restore = 'gui.show_demo_center()'`：关闭界面时由
  `MainWindow.__save_tabs` 存进 `tab_start_code.json`，下次启动由 `__restore_tabs` 按原文重放。
  原来刻意不设，现按用户要求改为默认恢复。前提：`restore_tabs`（「设置 → 恢复关闭时的标签」）
  开着 —— 默认开；且本插件仍启用。
- `refresh()` 自带 30 秒节流、扫描在后台线程，恢复时不会拖慢启动。
- 参数界面（`demo_view.DemoView`）**仍然不设** `gui_restore` —— 那是「想调参时打开」的页。

### 文档
- 新增 `scen/demo_center/AGENTS.md`：一个 demo 要有自动参数界面，**需要 demo 文件自己提供
  什么** —— 顶部元数据全表、`main` 签名→参数表的生成/跳过规则、`Args:` / `Options:` 的格式与
  全部字段约束（含「默认值必须落在 range 内」「log 必须给两端」「combo 不可用」等实测边界）、
  `draw_sketch` / `hint` 钩子写法、「开始计算」之后的调用约定、四步验收脚本、常见报错对照。
- `demos/AGENTS.md`、`demo_center/ReadMe.md` 各加一条指向它的链接；`ui/ReadMe.md`、
  `scen/ReadMe.md`、`demo_center/__init__.py`、`zml_plugin.py` 同步更新界面与命令的说法。

### 配置
- 版本号 1.9.32 → 1.9.33。

## v1.9.32 (2026-11-09)
`demo_center` 的参数界面由「每个示例一个专用控件」改为**通用界面**：一个 demo 文件即可生成
「参数 / 脚本 / 示意图 / 提示」，参数表从入口函数签名自动生成；`TwoCellsView` 退役，
绘图交回 demo 自己。同时接入「单相水自然对流」。

### 核心重构：通用参数界面
- 新增 `demo_view.py`：`DemoView` + `show_demo_view(file)`；右侧是**不可关闭**的标签页
  （「脚本」+ 有 `draw_sketch` 时的「示意图」），可选 `hint` 提示；运行走 `gui.start`，
  `logger=None` 约定，关闭标签页有 `cleanup_before_tab_close` 保护。
- 新增 `demo_opts.py`：`get_demo_opts(filename)` 用 `# ** entry`（默认 `main`）的签名 +
  docstring 生成 `ParamEdit` 参数表；类型由默认值推断，跳过 `*args` / `**kwargs`、必填、
  `None` / 可调用 / 非标量。`load_demo` 一次返回 `DemoCase`（options / entry / sketch /
  hint / caption）。
- **先筛元数据再 import**：没有 `# ** has_option = True` 时返回 `None` 且**不 import**
  （脚本型 demo 不会被误执行）；声明了但没有可生成参数时返回 `{}`。
- 入口函数 docstring 支持可选 `Options:` 段：`label` / `unit` / `group` / `desc` / `range` /
  `style` / `step` / `decimals` / `readonly` / `must_exist` / `mode` / `type` / `hide`；
  不许写 `default`（默认值来自签名），`type` 可覆盖推断类型。
- 钩子按约定发现：缺省函数名 `draw_sketch` / `hint`，可用 `# ** sketch` / `# ** hint` 改名，
  `None` 关闭；标题可用 `# ** caption`。
- `cases.py` 退化为登记表（标题 / 命令 / 图标 / 提示），`open_view` 走 `show_demo_view`；
  注册 `gui.show_demo_view(file)`，`gui.show_demo_two_cells()` 保留为别名。
- 删除 `two_cells_view.py`（460 行，手写 `SPEC` / `check_params` 一并删除）；
  `two_cells.py` 新增 `draw_sketch` / `hint` 与 `# ** caption`，参数表由签名自动生成（11 项）。

### 绘图：结果交回 demo
- `two_cells_view.py`（删除前）去掉「运行结果」页与 `plot_on_figure`；点「开始计算」后本页
  任务结束，结果由 demo 自己 `plot(...)` / `fig.show(...)` 画到**中间**标签页。
- 删除 `plot_service.py`，`zml_plugin.py` 不再注册 `gui.plot_on_current`；`two_cells.py` 的
  `draw_curves` 去掉该分支，无条件走 `plot(kernel, caption=..., clear=True)`。

### 新界面：单相水自然对流
- `convection.py` 加 `# ** has_option` / `caption` / `Options:` / `draw_sketch`；`main` 加
  14 个参数（网格 / 时间 / 物性 / 密度异常，默认值维持原行为），`create` / `fig_data` 增加
  可选参数，示意图随参数变化。
- `cases.py` 登记 `flow_1ph/convection.py`，命令 `gui.show_demo_convection()`。

### bug修复
- 参数界面补 `cleanup_before_tab_close()`：关闭标签页后 `gui.start` 的 `post_task` 与失败
  回调直接返回，避免 `RuntimeError: wrapped C/C++ object ... has been deleted`。

### 文档
- `demos/AGENTS.md` 第 9 条：`Options:`、`has_option`、`draw_sketch` / `hint` / `caption` 约定。
- `demo_center/ReadMe.md`、`scen/ReadMe.md`、`ui/ReadMe.md`、`__init__.py` 同步。

### 配置
- 版本号 1.9.31 → 1.9.32。
## v1.9.31 (2026-11-09)
新增**通用参数编辑控件** `ParamEdit`（`zmlx/scen/demo_center/param_edit.py`），并把「两控制体
渗流」参数界面改成用它搭；参数改为**显式**传给内核，`check_params` 增加默认值一致性核对。

### 新增：通用参数编辑器（`zmlx/scen/demo_center/param_edit.py`）
- 公开接口：`setup(spec)`（定义参数表并重建表单）、`set_data(dict)`（推值，**不发信号**）、
  `get_data()`（默认严格校验，`tolerant=True` 取最后合法值）、`reset()` / `clear()`、
  `sig_changed`（**只有用户改值时才发**）+ `sig_changed_key`（带参数名与新值）。
- 类型：`bool` / `int` / `float` / `str` / `path` / `dir` / `int_range` / `float_range`。
- 样式（逐参数 `style=`；不写则按值域自动挑）：`line` / `spin` / `slider` / `log`（对数滑块，
  用于渗透率、粘性这类跨数量级参数）/ `check` / `toggle` / `combo` / `text` / `button` /
  `two_spins` / `two_lines`。
- 定义键：`default`（必需）、`type`、`desc`（含 `description` / `tip` / `tooltip` 别名）、
  `label`、`unit`、`range`、`ext`（含 `exts` 别名）、`style`、`group`、`choices`、`step`、
  `decimals`、`readonly`、`must_exist`、`mode`。
- 校验与语义：定义**先整体校验再建界面**（类型 / 样式写错即报错，未知字段只警告）；
  `set_data` 先整体校验再落地、任一项非法则一项不改；数值框留空 = 默认值。
- 排版：`group` 分节、`columns` 多列、`label_position='top'` 标签在上、`hints` 常显描述、
  `scrollable`；路径字段带浏览按钮并支持拖放；标签列宽跨分组统一。
- 文档：模块 docstring 是定义格式 / 类型 / 样式表的唯一来源；`demo_center/ReadMe.md` 增加
  一节，`__init__.py` 目录表补一行。

### 重构：两控制体参数界面改用 `ParamEdit`
- `two_cells_view.py` 删掉手写的 `QFormLayout`（以及 `_UnitSuffix` / `_format_number` /
  `_edits` / `_collect` / `_effective`），左侧表单改由 `ParamEdit(spec=SPEC)` 生成，
  按「时间推进 / 模型参数 / 流体与界面 / 求解格式」分 4 组；参数仍为 11 个、顺序不变。
- 参数表由 `PARAMS` 元组改为 `SPEC`（`ParamEdit` 的定义格式：`type` / `default` /
  `label` / `unit` / `desc` / `group`）。
- 取值语义变化：旧版是「留空 = 不传，用内核默认值」，现在**全部参数显式传给 `main`**；
  因此 `check_params()` 由「名字 + 类型」升级为**名字 + 类型 + 默认值**三重核对，
  自测（`python zmlx/scen/demo_center/two_cells_view.py`）会打印不一致项。
- 示意图 / 临界步长提示改用 `get_data(tolerant=True)`（输入途中退回最后合法值）；
  「开始计算」仍走严格校验，非法输入先弹「参数错误」。
- 文档：`demo_center/ReadMe.md` 与 `__init__.py` 同步说明。

## v1.9.30 (2026-11-08)
新增**「示例中心」插件**（`zmlx/scen/demo_center/`）：按物理领域浏览 `zmlx/demos` 的卡片墙 +
一键运行，并接入第一个**参数界面**（两控制体渗流，从 `teaching` 项目迁入、内核改调本仓脚本）；
同批把 `denc` / `dist` 与边界条件的注释统一改准。示例中心**默认不加载**。

### 新增：示例中心（`zmlx/scen/demo_center/`）
- `zml_plugin.py` 只做装配：注册 `gui.show_demo_center` 与「帮助 → 示例中心」菜单项；
  实现放在 `view.py`（`DemoCenterView`），另有 `__init__.py` / `ReadMe.md`。
- **按物理领域组织**：左栏「全部示例 / 最近运行 / 13 个领域（带条数）」，右侧卡片墙
  （名称 / 领域微标 / 一句话说明 / 相对路径 / 「▶ 运行」）；「全部示例」时按领域插分组标题，
  单领域视图不重复插；列数随宽度自适应（最窄一列）。
- 顶部搜索（`Ctrl+F`，匹配名称 / 说明 / 路径 / 领域名）与「刷新」；扫描在后台线程
  （110 多个示例约 150 ms），切标签页有 30 s 闸门。
- 交互：单击选中（「操作 → 运行」/ `Ctrl+R` 跑它）、双击打开代码、右键菜单
  （运行 / 在编辑器中打开 / 打开所在目录 / 复制路径）。运行走 `gui.start`，**先判**
  `gui.is_running()` 并如实提示，`post_task` 恢复按钮（抛异常也恢复）。
- 「最近运行」与「帮助 → 示例」（`ui/plugins/builtin/demo_menu.py`）**共用同一份记录**
  （`app_data.temp('demo_recent_files.json')`），在哪一页跑过的另一页都认。
- ⚠️ 与「示例浏览」**并存**，没有搬动 `demo_menu.py`：那边是文件视角（读代码），
  这边是问题视角（挑一个跑起来）。

### 新增：两控制体参数界面（从 `teaching` 项目迁入）
- `two_cells_view.py`（`TwoCellsView`）：左侧参数表单 + 右侧实时曲线，**调
  `zmlx.demos.flow_1ph.two_cells.main`** —— 不再依赖外部项目 `teaching`（其内核独有的
  `pause` 参数本仓 `main` 没有，已不传）。
- `plot_service.py`：`gui.plot_on_current` 的实现 —— 把图画到「当前控件」上，当前页画不了
  就自己退回 `gui.plot` 开标签页；跨插件的约定名，由本插件注册。
- `cases.py`：**参数界面登记表**（示例相对路径 → 控件模块 / 类 / 标题 / `gui` 命令），
  纯数据、不 import Qt；加界面 = 一行登记 + 一个控件模块。
- 卡片上多一个「**参数界面**」按钮（**只给登记过的示例显示**），命令
  `gui.show_demo_two_cells()`；参数界面**不做参数记忆**、不设 `gui_restore`。
- `demos/flow_1ph/two_cells.py`：`draw_curves` 优先走 `gui.plot_on_current`（界面靠它接收
  每一帧），没有这条命令 / 无界面时照旧 `plot(...)`（标签页 / 存文件）—— `python two_cells.py`
  与 `--no-gui` 的行为完全不变，`main` 的签名未改。

### 定位与路线图：为每个 demo 配参数界面（2026-11-08 用户定方向）
- 方向：插件后续的主要作用，是给 `zmlx/demos/` 的**每一个** demo 配一个界面 —— 界面里调
  这个 demo 可调的参数、然后运行，方便测试（现状：demo 只能按源码里的默认参数跑，
  界面只是**监控**）。
- 实测底数：111 个 demo 里 70 个有 `main`，但**62 个 `main` 不带参数**；只有 8 个有参，
  且大多是 `folder` / `jx,jy`。⇒ 瓶颈不是界面代码，而是 **demo 的参数入口**。
- 文档：`scen/demo_center/ReadMe.md` 新增「定位」一节（四阶段路线）；`demos/AGENTS.md` 新增
  第 8 条约定 —— 可调参数写成 `main` 的命名参数，**默认值只有签名这一个来源**，`main()`
  仍要能无参调用。

### 示例
- `demos/flow_1ph/two_cells.py` **补回并改写**（v1.9.28 撤销时被删掉过）：两个弹性控制体的
  完全显式推进，用 `omega = k*cond*dt/vis` 讲清显式格式的稳定性（单调收敛 / 等幅振荡 /
  发散），与隐式 `model.iterate()` 对照；开算前打印 `omega` 与临界步长，docstring 给出
  四个 `dt` 的课堂演示建议。

### 注释更正：`denc` / `dist` 与边界条件
- `denc` 统一更正为「**体积热容**（密度 × 比热），单位 J/(m³·K)」：`tfc/_main.py` 的
  `set_model` / `set_cell_ini` / `set_cell` 三处 docstring，以及 24 个 demo 的注释。
  此前写成「密度」「热容密度」「存储系数」，与它真正的含义不符。
- 上下边界 `denc = 1e20` 的注释由「模拟封闭 / 绝热边界」改为「使边界温度保持在初值」——
  它固定的是**温度**，不是流动；相应地把边界条件描述改准（如「底部为定温封闭边界」）。
- `dist` 的注释由「热扩散率」更正为「**换热距离**」（3 个 demo）：`tfc` 里它表示土体与流体
  的换热距离（值越大换热越慢），与扩散率无关；只改注释，不动代码。

### 配置：示例中心**默认不加载**
- `zml_plugin.py` 的 `# ** enabled = True` → **`False`**：示例中心还在成长期，不该默认挂进
  菜单。要用的人在「设置 → 插件」里勾选「示例中心」并重启（「临时加载」也可以当场试）。
- ⚠️ 只影响「启动时自不自动加载」：已经勾选 / 取消过的机器仍以本地记录为准。

### 文档
- `scen/demo_center/ReadMe.md`：「定位」「参数界面」两节 + 入口 / 交互表 / 文件表 / 自测。
- `scen/ReadMe.md`、`ui/ReadMe.md`：示例中心的入口、默认不加载、参数界面与 `plot_on_current`。
- `demos/AGENTS.md`：参数化绘图的约定（`plot_on_current` 的写法与回退）+ 第 8 条参数约定。
- `zmlx/data/CHANGELOG.md`：合并成这一条；版本号两处同步为 1.9.30。


## v1.9.29 (2026-11-08)
「经典分形」演示插件**搬出本仓**（控件回归它的来源项目 `igg-hydrate-works/fractal-crack`）；
「Admin 功能」插件菜单**扁平化**，`api_doc` 的菜单 slot 改走 `gui.show_api_doc()`。

### 移除：「经典分形」搬出本仓
- `ui/plugins/builtin/fractal_demo.py`（「演示 → 经典分形」，`FractalEvolutionView` 分形演化
  查看器，91 KB）**整体移出**，内置插件数 19 → 18。
  ⚠️ 这个控件 2026-10-19 本是**从 `fractal-crack` 搬进 zmlx 的**，2026-10-21 那边删掉后
  只剩 zmlx 一份；现按用户要求搬回原处：
  - 控件 → `fractal/widgets/fractal_evolution_view.py`（该项目的 `widgets/` 包）
  - 菜单与命令 → 该项目 `fractal/zml_plugin.py` 的 `setup_ui()`
- `ui/plugins/__init__.py`、`ui/plugins/AGENTS.md`、`ui/ReadMe.md`：插件清单与计数
  （19 → 18）、「完全自含」代表里的 `fractal_demo` 一并删去。
  ⚠️ 顺带修正了 `plugins/__init__.py` 里早已过时的「现有的 14 个」措辞。

### 对用户的影响（经典分形）
- 菜单「演示 → 经典分形」与命令 `gui.show_classic_fractal()` **不再由 zmlx 提供**。
  要用它，请把 `fractal-crack` 项目装进 zmlx 的插件搜索路径，并在「设置 → 插件」里
  勾选「裂缝分形扩展」（该项目插件默认不加载）后重启。
  ⚠️ 搬回去之后，该项目把入口挂在自己的**一级菜单「分形」**下（「分形 → 演示经典分形」
  与「分形 → 修改记录」），**不再占用 zmlx 自带的「演示」菜单**；标签页标题仍是
  「经典分形」，命令名 `show_classic_fractal` 未变。
- 插件名单 `zml_plugins` 里可能残留 `builtin/fractal_demo.py` 那条记录：文件已不存在，
  启动时按「文件缺失」跳过（不报错），可在「设置 → 插件」里「从列表移除」。

### Admin 功能（`plugins/builtin/admin_menu.py`）
- 菜单项改用 `menu=['一级', '二级', '文字']` 的写法（2026-10-28 起 `add_action` 支持
  「多级 `menu` 的最后一级充当 `text`」），于是不再需要把文字重复写成 `text=...`。
- 顺带统一了各处菜单路径：
  - 「操作 → 其它 → 播放图片」「操作 → 其它 → 创建桌面快捷方式」
  - 「文件 → 添加时间标签(在当前路径)」
  - 「帮助 → 打开 → 已发表文章 / 新建Issue / 中科院地质地球所 / 主页 / 工作路径 /
    数据目录 / AppData」
  - 「帮助 → 显示 → 日历 / GUI 接口 / Action列表 / Setup日志 / 系统路径」
- 多条原来内联注册的 `slot` 改成**先 `gui.add_func` 注册命令、菜单再 `slot=lambda: gui.xxx()`**：
  `print_funcs` / `print_actions` / `print_gui_setup_logs` / `print_sys_folders` /
  `open_cwd` / `open_opath`。于是这些动作也能从脚本或控制台直接调用。
- 去掉逐个 `add_action` 上的 `overwrite=False`（`@execute_once` 已保证只挂一次）。
- `print_funcs` 改为：`gui` 上有 `show_api_doc` 命令时直接打开「GUI 接口」页，否则退回
  旧的「命令列表」表格。

### GUI 接口（`plugins/builtin/api_doc.py`）
- 变量名 `_gui` → `gui`（与其它插件一致），菜单参数顺序调整为 `menu` / `text` / `name`。
- 菜单 `slot` 由 `_open` 改为 `lambda: gui.show_api_doc()`。
  ⚠️ 命令表里注册的仍是 `_open`，所以 `gui.command('show_api_doc')` 不会自递归；
  但**注意**该段注释仍写着「slot 用 `_open` 而不是 `show_api_doc`」，与当前代码**不一致**，
  下次改动时需一并核对（点菜单会多经一次 `gui.command` 派发，行为正确、只是多一跳）。


## v1.9.28 (2026-11-08)
按用户要求**撤销 v1.9.27 之后的「示例浏览迁入 scen」改动**：`zmlx/scen/demos/` 整体撤回，
「示例浏览」插件回到 `zmlx/ui/plugins/builtin/demo_menu.py`；`zmlx/demos/flow_1ph/two_cells.py` 一并移除。

### 撤销的内容
- `zmlx/scen/demos/`（`zml_plugin.py` / `demo_view.py` / `__init__.py` / `ReadMe.md` / `AGENTS.md`）
  **整体删除**，「示例浏览」回到 `ui/plugins/builtin/demo_menu.py`（默认启用，行为与此前一致）。
- `zmlx/demos/flow_1ph/two_cells.py`（单相渗流显式格式演示）**移除**。
- `ui/plugins/_registry.py` 里那条 `builtin/demo_menu.py → scen/demos/zml_plugin.py` 的路径迁移规则**撤销**。
- 三个 `DemoView` 老路径的垫片（`ui/tabs` / `ui/widget` 的包级转发、`ui/widget/demo_view.py`）
  一并回到 v1.9.27 的写法：仍指向 `zmlx.ui.plugins.builtin.demo_menu`。
- 相关文档（`plugins/AGENTS.md`、`ui/ReadMe.md`、`ui/tabs/AGENTS.md`、`zmlx/demos/AGENTS.md`、
  `scen/ReadMe.md`、`main.py` 注释、`setups/plugin_placeholders.py`）同步回到撤销前的表述。

⚠️ **版本号说明**：v1.9.28 是**新的**版本号（对应这次撤销），与已推送的 `3566e1efe`
（当时也叫 v1.9.28、内容是那次搬迁）**不是同一份改动** —— 后者已在远端历史里，按约定不改写。

⚠️ **对用户的影响**：插件入口从 `scen/demos/zml_plugin.py` 回到 `builtin/demo_menu.py`。
插件名单 `zml_plugins` 里若已记下 `scen/demos/zml_plugin.py`，该文件已不存在，启动时按
「文件缺失」跳过（不报错）；`builtin/demo_menu.py` 会被自动发现并按**插件自报的默认值**恢复启用。
「帮助 → 示例」菜单与 `gui.show_demo()` 命令未变。

## v1.9.27 (2026-11-07)
`CodeEdit` 新增**只读模式**（`read_only=True` / `set_read_only()`）：只读时 `save()` 直接返回，不写盘、不留编辑历史；示例浏览页的代码预览改用它，从此有语法高亮与行号。

### 代码编辑器只读模式
- 纯增量 API：`CodeEdit(parent, read_only=False)`、`set_read_only()`、`is_read_only()`。
- 只读时 `save()` **直接返回**：`textChanged` 在程序化 `setText()` 时同样触发，不挡就会覆盖原文件、
  并在 `editing_history/` 下留副本。
- ⚠️ 只读状态由控件自己的标志决定，**不能只问 Qt**：`QsciScintilla.setText()` 换文本时会临时
  关掉只读（实测 `SCI_GETREADONLY` 从 1 变 0，换完恢复），而 `textChanged` 正在那个窗口期发出。
- 只读时右键菜单收掉「运行 / 编辑历史 / 在主线程执行」，只留复制 / 全选（没有 Qsci 时保留安装提示）。
- `QTextEdit` 回退分支的 Tab 缩进在只读时不再执行 —— 它走程序化 `insertText`，Qt 的只读挡不住。

### 示例浏览
- 右侧代码预览由裸 `QPlainTextEdit` 换成只读 `CodeEdit`：语法高亮 + 行号 + 不换行，仍然零写盘
  （只走 `setText()`，从不 `open()`）。
- 预览**不设字体**，与「正常打开一个标签页」看到的完全一致；此前强行换成 Courier New 9pt，
  比编辑页的 Verdana 10pt（关键字加粗）又小又细。

## v1.9.26 (2026-11-06)
「设置 → 插件」与「帮助 → 示例」两个页面**重做**：从「一张占满全宽的表格」改成「顶部说明 + 列表 + 右侧详情」；插件页补筛选与菜单联动，Git 工作流约定独立成 `GIT.md`。

### 插件管理页
- **四段式**：说明 + 全局动作 + 四列表格 + 右侧详情 + 底栏统计。描述、来源、临时加载按钮
  移出表格（长文本、只与「移除」有关、每行一个按钮噪音最大）。
- 全局动作新增**「重新扫描」**：此前重扫目录只能用「恢复默认」，会连带清掉设置。
- **筛选**：只看未加载 / 只看有问题 / 搜索（名称、描述、路径）。只隐藏行、不重建表。
- 右栏「启动时自动加载」改为**滑动开关**；表格第一列仍是勾选框（批量扫视对比更强）。
- **菜单「设置 → 临时加载」**（挂工具栏）：新增 `load_selected_plugin()` 与
  `is_selected_plugin_loaded()`，只在插件页且选中项未加载时出现。
- ⚠️ 类名 / 命令名 / action name 未变（`PluginListEdit`、`gui.edit_setup_files`、
  `name='setup_files'`）；插件机制侧逻辑一行未改。

### 示例页
- **导读条 + 左半宽列表 + 右侧详情**：列表一屏 20+ 条（原 6~8 条），带搜索框。
- **四个运行入口统一走同一条路**：详情按钮、右键菜单、`Ctrl+Enter`、「操作 → 运行」。
- **响应式**：宽度不足时收起右侧详情，列表永远保留（唯一导航手段）。
- ⚠️ 对外契约未变（`gui.show_demo`、`DemoView.CAPTION` 等）；删掉只服务旧表格的 `HtmlDelegate`。

### Git 工作流约定独立成 `GIT.md`
- 完整约定原本只在**仓库根** `AGENTS.md`，但工作目录不是仓库根，那份不会被默认加载 ——
  实际后果是「提交」「合并」后按直觉行事（直接 push、不升版本号、`-m` 写多行描述），
  全部违规且当时并不知道。不能写进 `projects/zml/AGENTS.md`（随包发布），故单独成文。

### bug修复
- 被禁用的插件一律显示警告图标（`is_normal` 把「已禁用」当异常），会被误读成「失败」。
- 整页最小宽度被累加到 653 px，塞进标签页后拖不窄；改用 `setSizePolicy(Ignored)` 降到 22 px。
- 拖动分隔条后表格列宽不跟随：拖动只改变左栏容器宽度，页面自身尺寸没变。连带修掉事件
  过滤器方法名写错（Qt 回调固定虚名 `eventFilter`，换个名字就永远不调用）、列索引错位
  （各列下限按非名称列排列，实际是 0 / 1 / 3）。
- 临时加载菜单一直不显示：Qt 不会在菜单弹出时重算可见性，`Action.update_view` 只在
  `add_action` 那一次被调用过。改为在状态变化处主动刷新，且只刷这一个 action。
- 示例页：分组行 / 占位行显示成「最…」「全…」；首屏选不中；外层标签页被撑到 573 px 拖不窄；
  导读条白占 191 px。

## v1.9.25 (2026-11-06)
地热场景插件包 `zmlx/scen/geothermal/` **移出本仓**，整体迁至 `https://gitee.com/geomech/thermal` 仓库的 `geothermal/` 目录；本仓只保留通用能力。

- **移出的内容**（13 个文件）：插件入口（`zml_plugin.py`，一级菜单「地热」）、建模 / 网格 / 绘图
  （`_well_cross_section.py`、`_mesh.py`、`_show.py`、`_fludefs.py`）、参数界面（`widgets/`）、
  算例（`cases/case_02.py`），连同该包自己的 `AGENTS.md` 与 `CHANGELOG.md`。
- **本仓不再自带「地热」菜单**：菜单与命令随插件移出，需要从该仓库装载。
- **文档**：`v1.9.23` / `v1.9.24` 两条里的路径指向改为仓库地址 `https://gitee.com/geomech/thermal`，
  不写本机路径（`igg-hydrate-works/...` 会随工作区变化，发布版里也解析不了）。

## v1.9.24 (2026-11-04)
`https://gitee.com/geomech/thermal` 的 `geothermal/` 新增**参数界面**与**实时模型示意图**，并把建模里几处写死的常量改成可自定义参数。菜单栏「地热」下现在有四个入口：**井截面取热**（交互式）、**测试 → 高渗 / 近不可渗**（固定工况）。

- **参数界面**（`widgets/well_cross_section.py`，`WellCrossSectionWidget`）：把
  `create` 的参数摆成表单，填完点「开始求解」走与算例**完全相同**的路径
  （`create(**params)` → `solve(...)`）。控件不复制任何物理逻辑，全部复用
  `_well_cross_section` 与 `_show`，因此不会与算例漂移。
- **实时模型示意图**（`widgets/well_cross_section_sketch.py`）：界面右侧的 x–z 剖面图，
  画出计算域（`xr`/`zr`）、网格（`jx`/`jz`，示意）、井位（`well_pos`）与井筒圆（`well_d`），
  参数一改就跟着动（120 ms 防抖）。两处特别处理：**井落在计算域外时仍把井画出来**并显著
  标注（否则井画到画面外，用户查不出原因）；**输入填错或填到一半时回落默认值并标注**
  （校验是提交时的事，示意图不该打断输入）。
- **参数记忆**：界面参数存到 `app_data.temp('geothermal_widget.json')`，重开不用重填。
  存各框的**原始文本**而非解析后的数值，填得不合法也原样保留；输入防抖 400 ms。
  「结果保存目录」另记一项「保存时的工作目录」，于是换过工作目录后默认目录会跟着变，
  而手动填过的自定义路径仍原样记住。
- **单位显示**：单位不写进标签，改为输入框**内部右侧的只读后缀**
  （`QLineEdit.addAction` 放一个置灰的 `QAction`）—— 左列因此能对齐、框里看得到单位，
  且 `text()` 里仍只有数值。
- **`create` 新增可自定义参数**：`porosity`（原写死 0.2）、`xr` / `zr`（原写死
  `(-50, 50)`；传更长序列则当作网格节点位置，可用于井附近的局部加密）。
- **`solve` 新增 `folder`**：透传给 `tfc.solve(folder=...)`。⚠️ 若 `folder` 落在
  **zmlx 包目录内部**会强制改为 `None` 并告警 —— 一次求解会写出成百上千个快照，
  不该混进源码 / 发布目录。判定用 `realpath` + `commonpath`，而不是字符串 `startswith`
  （后者会把带 `..` 的等价路径与同名前缀目录判错）。
- **算例命名**：`case_02` 的 `test` / `test_02` 改名为 `test_high_perm` / `test_low_perm`
  （按渗透率，不用纯编号），两者各占一个菜单项，便于对比对流补热的影响。
- **新增 `widgets/` 子包**：控件集中放置，与建模代码分开；`__init__.py` 写明后续加控件的约定。

## v1.9.23 (2026-11-04)
新增**地热场景插件包**（现位于 `https://gitee.com/geomech/thermal` 的 `geothermal/`）：模拟水平井一个横截面附近的取热（岩石向井筒传热），在菜单栏挂**一级菜单「地热 → 测试 → Case2」**，默认不加载。

- **插件入口**（`zml_plugin.py`，`# ** enabled = False`）：一级菜单 `'地热'`，
  命令 `gui.show_geothermal_case_02()`。求解经 `gui.start` 进控制台线程
  （`tfc.solve` 是分钟级长任务，直接放进 `slot` 会冻住界面，走 `start` 才能用暂停/停止）；
  点菜单前先查 `gui.is_running()`，避免控制台单槽位把请求**静默丢弃**。
- **建模 / 求解**（`_well_cross_section.py`）：`create(...)` 建 x–z 剖面模型，
  井取离 `well_pos` 最近的单元并按井筒直径收缩其与相邻单元的导流面积；
  岩石物性按花岗岩典型值（2650 kg/m³ / 790 J/(kg·K) / 3.0 W/(m·K)），
  密度、比热、热导率、渗透率、最大时间步均可参数化。
  `solve(...)` 求解并实时绘图；`update_power(model)` 每步统计采热功率。
- **网格**（`_mesh.py`）：`mesh_xz(*, jx, jz, xr, yr, zr)` 只负责几何，参数全部为
  仅关键字（避免 `jx` / `jz` 写反却无提示），`xr` / `zr` 支持两元组等分或直接给节点序列；
  另含 `equivalent_area`（两段线性变截面的**对数平均**等效面积）与
  `get_average_area`（两段常量面积的**加权调和平均**），两者数值不等、不可互替。
- **绘图**（`_show.py`）：`show(model, jx, jz, *, circles=None)` 画岩石温度 / 流体温度 /
  密度 / 流体 z0 四张子图，并可叠加任意多个参考圆（元组或字典两种写法，
  字典的额外键原样传给 matplotlib 的 `plot`）。
- **精度**：模型里记录的时间与能量用 `repr()` 存储 —— `f"{x:.10f}"` 是定点格式，
  会把 `1.2e-12` 写成 `0.0000000000` 使精度全失，而 `repr` 保证 `float(s)` 与原值逐位相同。
- **文档**：按发布级标准编写，模块与全部函数（含嵌套）都有 docstring，统一
  `Args:` / `Returns:` / `Raises:` 三段式；并对反直觉处显式标注（`dist` 是流体与固体的
  换热距离而非热扩散率；`h2o.create` 的 `t_min` / `t_max` 是查表**钳制边界**而非算例温度区间）。

## v1.9.22 (2026-11-03)
`open_gui_without_setup()` 改为真正的**安全启动**：启动时的每一项「要不要加载」统一由 `gui_buffer.start_option()` 决定，安全启动下不再恢复控制台输出历史、不加载插件 / 标签页 / 初始检查与界面状态（`setups` 仍默认执行）。

- **统一取值链**：新增 `gui_buffer.start_option(key, default)` —— **显式内存键 > 安全启动 >
  持久化 env > default**。`main.py` 里不再各处直接 `app_data.get(...)` 判断，只有一条链，
  排查「这次为什么没加载」只需看一处。
- **安全启动（`open_gui_without_setup()`）写下的开关**：`safe_start=True` 总开关，外加
  `restore_console_output` / `run_plugins`（旧名 `run_setup` 同步写）/ `restore_tabs` /
  `init_check` / `restore_ui_state` 全为 `False`（清单是 `gui_buffer._Startup.SKIP_IN_SAFE_START`）；
  `run_setups` **默认 `True`**（清单是 `_Startup.KEEP_IN_SAFE_START`）—— 安全启动仍要 setups。
- **不新增文件级全局名**：键名与清单都收进 `gui_buffer._Startup` 这个私有命名空间类
  （`SAFE` / 各键 / `SKIP_IN_SAFE_START` / `KEEP_IN_SAFE_START`），模块级只留
  `is_safe_start()` 与 `start_option()` 两个函数；`main.py` 侧直接用字面量键名
  （`start_option('restore_console_output')`），与设置页里的持久化开关同名、一眼对应。
- **不再恢复控制台历史**：`__restore_history()` 在安全启动下连历史文件都不读（这是 v1.9.21
  那个「卡在启动画面」所在的位置：启动画面还挡着时解析 HTML、解码图片、生成预览缓存）。
- **setups 默认照常执行**（2026-11-03 按用户要求定）：通知、变量浏览器、设置页、插件面板、
  登录页、反馈都在 `setups.setup_ui()` 里，是「用界面把东西修好」的前提。新增 `run_setups`
  开关（与插件开关是两回事），只有显式传 `run_setups=False` 才会跳过。
- **不再恢复界面状态**：`__on_show()` 在安全启动下不读窗口尺寸 / 侧栏宽度 / 可见性 / 样式表；
  `keep_cwd=True` 也不读上次的工作目录。
- **每一项都可单独覆盖**：`open_gui_without_setup(restore_console_output=True, ...)`
  的具名参数与键同名，`None` = 沿用安全启动默认；「安全启动但想看历史」这类诊断场景写得出来。
- **一眼可见**：安全启动时控制台首行多一句灰色提示「=== 安全启动：未加载 插件 / 输出历史 /
  标签页 / 窗口样式 ===」，免得用户以为界面坏了。
- 实测（用户那份带 8 张图的历史数据）：正常启动 `__on_init` 0.12 s、内核 0.47 s、恢复 9 张图；
  安全启动 `__on_init` 0.04 s、内核 0.02 s、0 张图、setups 命令照常注册；真实入口
  `zmlx/scripts/open_ui_safe.py` 4 秒内窗口可用。

## v1.9.21 (2026-11-03)
两个修复：一是「在这台电脑上退出」之后登录页停在「更新信息」形态、不发验证码就没法重新登录（退出后立刻切回登录形态，并补上「服务端明确说本机没登记」这一判定）；二是恢复输出历史时预览缓存写盘失败被反复重试、导致 GUI 线程死循环、启动卡在启动画面（缓存目录改为自己创建并校验可写，失败即放弃）。

### 登录页：退出后切不回登录形态
- **根因**：`_prefill` 只把 `Yes` 开头当成有效答复，服务端回答的
  `Please register with your email first.`（= **确定**本机没登记）被归进了「查不到」，
  于是**刻意不动形态** —— 退出之后形态一直停在「更新信息」，「发送验证码」与验证码那一行
  都不回来；关掉标签再打开才恢复（那时才走到切形态那一步）。
- **判据收敛成三份、共用一处**：`lic_utils` 新增 `NO_LICENSE_REPLY` 与 `is_unregistered()`；
  登录页的 `_prefill` / `_show_status` 与状态栏 `license_button._classify` 全部用它，
  不再各写一遍（状态栏原先自己有一份常量，现改为别名）。
- **退出要当场切形态**：`_after_logout` 在 `Unbound` 之后立刻
  `_apply_mode(MODE_REGISTER)` + `_show_status(未登录)`，不再等那一趟最长 60 秒的联网复核；
  断网时也不会卡在旧结论上。
- **横幅措辞顺带修正**：「服务端明确说本机没登记」原先显示成「登录无效或查询失败」，
  现在显示「尚未登录：这台电脑还没有登录。」（首次打开一台未登录的机器也看得到）。
- ⚠️ **没有把「断网」也当成未登录**：`SocketException` / 超时 / 已过期仍走「形态不动」，
  免得一次网络抖动就把已登录的界面翻成登录形态。

### 启动卡在启动画面
- **根因（实测复现）**：`load_text()` → `set_html()` → `_rebind_images()` 会对历史里每张
  需要缩小的大图调 `_cached_image_size()`，把预览写到
  `app_data.temp('console_images')`。这个目录**只在该函数被调用时才顺带创建**，而
  `_cached_image_size()` 只算路径、不建目录 ⇒ `QImage.save()` 目标目录不存在而失败，紧接着
  `setCharFormat()` 触发文档重绘、又一次请求同一张图 —— **GUI 线程在 `set_html` 里死循环**，
  启动画面永远不消失（实测：CPU 满核、内存涨到 2.1 GB、只能强杀）。
  数据目录里只要有一份**带图片**的历史（`output_history/20261102T1828*.html` 里 8 张），
  启动就必然卡住；清空该目录即恢复 —— 与现场完全一致。
- **缓存目录自己建、且真的可写**：新增 `_ensure_folder()`（`makedirs` + 写一个探针文件），
  不再依赖「谁先调 `app_data.temp()`」；新增 `_cache_ready()`，0 字节 / 半截文件不再算命中。
- **失败即放弃、本次进程不重试**：`_cached_image_size()` 任何一步失败都记进
  `OutputWidget._CACHE_FAILED` 并返回 `None`，调用方直接沿用原图路径；
  `_CACHE_BUSY` 防重入（同一个路径在计算途中再次被请求时直接返回）—— 两个死循环入口都堵上。
- **只重新绑定「读得出来的图片」**：`_rebind_images()` 先用 `_image_size()` 确认文件头能说出
  宽高；指向 `.exe` 等非图片文件的 `<img>`（历史被改坏）原样不动 —— 实测在编辑块里重新设置
  这类图片的格式会让 `QTextDocument` 无限重排。
- **所有耗时计算移出编辑块**：先收集「位置 + 新格式」，再在一个编辑块里写回，每张图仍只写一次。
- **启动路径加三层保险**：`set_html()` 重绑失败就回滚成刚 `setHtml` 的文档（图片按原图显示）；
  `__restore_history()` 出任何异常都清空面板照常启动；启动画面改由 `__finish_splash()`
  在**事件循环启动后的第一个定时器**里关闭，即使后续显示流程出错也不会一直挡着界面。
- 实测：`load_text` 首次 0.50 s（自动建目录并生成 4 个预览）、二次 0.01 s；真实启动 3 s 内
  窗口可用；`console_images` 被同名文件占住、历史里塞进非图片的 `<img>` 等异常场景均不再卡住。

## v1.9.20 (2026-11-02)
控制台内嵌图片改为「只限文件大小（30 MB）+ 解码尺寸封顶 1000×1000」，大图不再因像素多而整张不显示，而是缩成预览显示、双击打开原图；图片**记录的一律是原图**，预览路径由原图纯函数推导，不依赖任何 json。

- **判据从「像素」改成「文件大小」**：原先超过 3200 万像素就整张丢弃（只留一句「图片过大，
  未显示」），8K 截图、相机原图这些本来完全能看的东西全被挡住。现在 `_ImageFit.MAX_FILE_BYTES
  = 30 MB` 是唯一的「能不能显示」判据：**≤ 30 MB 一律显示**，`MAX_PIXELS` / `MAX_BYTES` 已删除。
- **显示前先缩小**：`QTextImageFormat.name` 指向哪个文件，`QTextDocument` 就按那个文件
  **原分辨率解码** —— 缩小显示并不省内存（一亿像素仍要 400 MB 位图）。所以像素数超过
  1000×1000 的图，先用 `QImageReader.setScaledSize`（**解码时就按目标尺寸解**，不是先解全图
  再缩小）缩到长边 1000，写成缓存文件，渲染时指向缓存。小图**一个字节都不碰**，
  仍然是原来的「超链接」。
- **记录原图、显示才用缓存**：图片字符格式上新增自定义属性 `IMAGE_PROP` 记录**原图绝对路径**，
  「这个位置是哪张图」以它为准；只有渲染用的 `name` 才写预览路径。双击 / 右键「在新标签页中
  打开原图」/「复制图片路径」全部从 `IMAGE_PROP` 取原图，不从缓存文件名反推。
- **不依赖 json**：缓存路径是原图路径的**纯函数**（`sha1(原图绝对路径 + 大小 + 修改时间 +
  目标边长)` 前 16 位）—— 删了能重建、原图改了自动换新哈希，不需要任何失效逻辑。
  ⚠️ 曾实现过一份 `_index.json` 清单 + `_origin_of()` 反查，**已整段删除**：那等于维护第二份
  状态，丢了就还原不出原图。
- **历史 HTML 的两处改写（必须成对）**：`toHtml()` 只写 `name`、自定义属性不落盘（实测），
  所以存的时候 `get_html()` 把 `src` 从缓存路径**改写回原图路径**；读的时候 `set_html()` →
  `_rebind_images()` 再把 `src` 当原图、重算缓存并写回 `name`。删任一个都会出问题：
  前者让历史里只剩哈希文件名，后者让大图按原分辨率解码。旧版历史 HTML（`src` 就是原图、
  无自定义属性）由同一条链路正确接管。
- 预览缓存放在 `app_data.temp('console_images')`，格式取文件头里的真实格式，先写 `.tmp` 再
  `os.replace`；灰色说明行注明「预览：已缩放到长边 1000 像素，双击打开原图」。
- ⚠️ 修 `needs_cache`：不能拿 `decode_size` 的结果去比 `MAX_CACHED_PIXELS` ——
  那个值已被夹到 1000 以内，判断恒为假、分支永远不生效（实现时踩到并改掉）。
- ⚠️ 修 `_rebind_images` 的两处实测缺陷：① PyQt6 **没有** `QTextImageFormat(QTextCharFormat)`
  这个构造重载（报 `argument 1 has unexpected type`），拷贝格式要先 `.toImageFormat()`；
  ② `IMAGE_PROP` 必须**无条件**写回 —— 小图的预览路径就等于原图，只在「路径不同才写」会让
  恢复后的小图没有原图属性，双击拿到的是渲染路径。
- 实测 37 项断言全过：大图缩到 1000×750 且保持 4:3、缓存远小于原图、小图仍走原路径、
  重复显示不新增缓存、31 MB 文件被拒并提示、原图改动后缓存哈希自动变、历史 HTML 的 `src`
  是原图路径（全文不含缓存目录名）、缓存目录里没有任何 json、缓存全清后恢复仍自动重建、
  恢复后双击打开原图、旧版 HTML 兼容、`w=` 上限仍生效、无图片时 `get_html()` 与原输出一致。

## v1.9.19 (2026-11-02)
控制台图片补齐三种打开方式，并修掉图片菜单把控制台右键菜单整体顶掉的问题；图片浏览改为默认只看当前目录（可调到 2 层）、路径可点击换目录、默认帧率 5。

- **修掉控制台右键菜单整体消失**（v1.9.16 引入）：图片菜单的兜底跳到了 Qt 基类实现，绕过了
  `TextBrowser` 自己的实现。现象是在输出面板文本上右键**菜单不再出现**（实测 6 项 → 0 项）。
  改为「替换前先把原函数存下来、非图片处原样交还给**它**」—— 这也正是同一处更早那版
  「调自身导致 `RecursionError`」的反方向错误所指向的同一个答案。实测恢复 13 项，图片处两者并存。
- **控制台图片的三种打开方式**：新增面板右键「打开图片…」（选图**追加显示**，与已有渲染
  走同一个 `_add_image`）、**双击图片**打开原图、图片右键打开原图。⚠️ 双击**非图片**处必须
  原样交还默认行为（选中一个词）。图片文件已被删除时不调 `gui.open_image`，改为原位补一句
  `[图片] 已不存在：<路径>`。
- **图片浏览的子目录深度可调（默认 0、最大 2）**：路径下方新增「子目录深度」数字框，`0` 只看
  给定目录这一层（**新的默认行为**，原先固定递归 2 层），`1` / `2` 再往下收；改完立即重扫。
  API 侧 `set_depth` / `get_depth`，越界夹到 `[0, 2]`、非法值退回默认且不抛错。深度改为
  **调用时传参**（`_walk(folder, depth, token)`）而非类常量，并与 `_scan_target` 一起记成
  `_scan_depth` 参与校验 —— 扫描是异步的，途中改深度时在途结果仍然有效。
- **图片浏览左上角路径可点击换目录** + 右侧新增「…」按钮，两者走同一个 `_choose_folder`。
  ⚠️ 人工选目录**会退出「跟随工作路径」模式**；API 侧 `follow_cwd()` 不变。取消或目录不可读
  ⇒ 什么都不做。默认播放帧率 `2.0 → 5.0`。
- **长路径不再撑宽窗口**：只靠 `Ignored` 尺寸策略 + `_fit` 截断**挡不住** —— 布局算不可压缩
  下限时看 `minimumSizeHint()`、**不看 sizePolicy**，`QLabel` 拿到长文字后它等于那行文字宽度
  （实测 624 px 把宿主顶宽）。现在 `maximumWidth` + `Ignored` + `_fit` 三条一起生效，右下
  `info_label` 有同样隐患一并补上。另修掉「…」按钮被子布局拉成 640×640、把左栏顶成柱子的问题。
- 文档：`ui/AGENTS.md` §6.5 把「兜底必须调 `QtWidgets.QTextBrowser.contextMenuEvent`」这条
  错误写法改成「调用替换之前存下来的那个原函数」，并列清两种错误写法的不同后果；
  `ui/ReadMe.md` 的 `ImageBrowser` 一行同步（深度 0~2、可点击换目录、5.0 fps、长路径不撑宽）。
- 实测：控制台回归 11/11 与 13/13（选图追加 / 取消不追加 / 双击与右键均调 `open_image` /
  非图片处双击交还默认 / 菜单项与替换前逐项一致）；图片浏览 30 项断言全过（深度 0/1/2 的
  收取范围、隐藏目录与 `__pycache__` 跳过、深度框夹取与回环防护、后缀文案、布局位置），
  长短路径的最短窗口宽度均为 438 px（与路径长度无关）。

## v1.9.18 (2026-11-02)
修掉绘图中文的两处老毛病（Linux/macOS 上控件里的中文一律是方框、「自己建 figure」时报
`Glyph ... missing from font(s) DejaVu Sans`），并让 Linux 的 `build.sh` 在 Boost ≥ 1.90 上能过依赖探测。

- **控件中文方框（Linux / macOS）**：`MatplotWidget._ensure_chinese_font` 自带了一份按平台挑字体的
  副本，用了 `in_macos()` 却没导入 —— `in_windows()` 为假后紧接着就抛 `NameError`，被自己的
  `except` 吞成一句 `Error when ensure chinese font`，字体**从未被设上**。那份副本已删掉，改为转接
  `zmlx.plt.ensure_chinese_font()`（判断逻辑只留一份）。
- **自行建 figure 时中文缺字形**：`zmlx.fig.add_to_figure` / `add_to_axes` 是公开入口，调用者常
  自己 `plt.figure()` 再塞项目，绕开 `zmlx.ui.plot`，`rcParams` 一直是 `DejaVu Sans`；而
  `tight_layout` 属于「排版时刻」，警告就落在它的 `func(...)` 行上。现在两个入口在添加元素前先
  兜一次字体。
- **新增 `zmlx.plt.ensure_chinese_font()`**（附带 `list_chinese_fonts()`）：**幂等**，每次只比较
  `rcParams`，已经对就什么都不改、被 `plt.style.use('default')` 重置过就补回来。`set_chinese_font()`
  带 `@execute_once`、重置后补不回来，这是「设过一次仍报 DejaVu Sans」的根因。
- **字体名改读字体管理器缓存**：原先扫盘逐个字体文件建族名集合，而 `.ttc` 里打包了多个字族，
  `FontProperties(fname=...).get_name()` 只返回最前的一个 —— 实测 `Noto Sans CJK SC` 永远匹配不上，
  Linux 下中文退到楷体 `AR PL UKai CN`。`DejaVu Sans` 也从候选里移出、只作最后兜底。
- **`build.sh` 去掉 `-lboost_system`**：Boost 1.69 起 Boost.System 已是 header-only，Boost ≥ 1.90 的
  发行版（如 Ubuntu 26.04）不再提供 `libboost_system`，写进 `LIBS` 会直接 `cannot find -lboost_system`；
  源码里也没有任何地方调用它。
- **`build.sh` 缺库探测改为试链接**：原先用 `ldconfig -p | grep libboost_*.so` 判断，而只装了运行时包
  （如 `libboost-filesystem1.83.0` 没有 `-dev`）时它照样列得出来 —— 探测通过，构建到一半才报
  `cannot find -lboost_filesystem`。现在每个库都拿 `int main(){}` 真链一次，缺就是缺。

## v1.9.17 (2026-11-02)
文件可以直接**拖进窗口**打开：按扩展名交给已注册的处理器，与「文件 → 打开」走同一条分派路径。

- **拖放即打开**：从资源管理器把一个或多个文件拖到窗口任意位置松手，等同对每个文件执行
  `gui.open_file(...)` —— 打开方式完全由 `gui.add_file_handler(...)` / `alg.reg_file_type(...)`
  的注册表决定，**插件注册的新类型自动支持拖放**，拖放本身不认识任何扩展名。
  新增命令 `gui.drop_files(paths)`，返回 `{'opened', 'unknown', 'dirs', 'skipped'}`。
- **落点全覆盖**：事件由装在 `QApplication` 上的 `FileDropHandler` 拦截，因此拖到**编辑器正文 /
  控制台输出区 / 命令行输入框**上同样生效（这些控件本来会接受文件拖放并把路径当文本插进去）。
  判据三条同时成立才接管：拖放事件 + 落在主窗口内 + 至少一个本地文件 URL；标签页内部拖动、
  拖选文字、往输入框拖文本一律走 Qt 原生行为。模态子对话框不参与。
- **批量策略**：多义扩展名（同一后缀注册了多种类型）**每类只问一次**；未知扩展名
  **不弹窗**，汇总成一句状态栏提示（`类型未注册: a.xyz 等 5 个`）；单个文件失败不影响其余
  （明细打印在控制台）。重复拖入的同一路径自动去重。
- **目录**：沿用 `gui.open_file` 的既有语义 —— **切换工作目录**（不是打开它），多个目录只切最后一个。
- 拖入过程中状态栏提示「松开以打开 N 个文件」，打开期间显示等待光标，完成后 5 秒内显示结果摘要。
- 内部：`FileHandler` 抽出私有 `_resolve(filepath, cache)` 供单文件/批量共用，新增公开
  `open_files(filepaths, *, set_cwd=True)`；`open_file` 的签名与行为**未变**。

## v1.9.16 (2026-11-02)
控制台输出支持内嵌图片（`print('[[image: path="a.png", w=640]]')`），并把「显示 → 通知」页重排为带常驻工具条的表格控件、修掉长消息只显示一行的问题。

- **控制台内嵌图片**：`print` 里**独占一行**的 `[[image: path="a.png", w=640]]` 被渲染成图片；
  `path` 可省引号（`[[image: a.png]]`），`w` / `width`、`caption` / `title` 为可选键。
  只认整行 —— 行内出现一律按普通文本显示，不误吞用户输出。
- **图片就是一个超链接**：控件只把**绝对路径**填进 `QTextImageFormat.name`，不 `addResource`、
  不编码、不缓存、不复制；图片文件由 `print` 的调用者负责。保存历史仍是 `toHtml()`、恢复仍是
  `setHtml()`，**图片路径零特殊处理**（实测 `toHtml()` 写出的 `src` 就是裸绝对路径，
  `setHtml()` 直接能加载）。
- **显示尺寸**：等比缩放进「面板宽 × 面板高」包围盒，保证**整张可见**（宽图按宽度适配、
  高图收窄）；高的下限 240 px（极端细长图允许滚动，不缩成一条细线）；显式 `w=` 只是上限，
  且**任何情况下都不撑开面板**（最后统一夹到可用宽度）。
- **异常一律退化为文本**：文件不存在 / 不是图片 / 超过 32 MPix 时不插入图片，原位只留一行
  灰字 `[图片] <路径>`；语法错误按普通文本原样显示。不弹窗、不报错、不画裂图。
- **行缓冲**：`print(..., end='')`、`\r` 进度输出会把半行交给输出面板，因此按 `\n` 逐段处理；
  `Console.__kernel_exited` 与 `save_text` 会冲刷残留半行，最后一段不会丢。
- **`_trim()` 零改动**：图片在字符计数里只算 1 个字符，裁剪行为与没有图片时完全一致。
- 输出面板右键新增勾选项「显示图片」（`console_image`，与「ANSI 颜色」同构），关掉后整行标记
  原样显示；图片上右键可「在新标签页中打开原图 / 复制图片路径」。
- **修：控制台右键必抛 `RecursionError`**（同日引入、同日修复）：图片菜单的兜底分支调用了
  `browser.contextMenuEvent(event)`，而实例上的这个方法已被替换成兜底分支自身 ⇒ 无限递归。
  现改为显式调用 `QtWidgets.QTextBrowser.contextMenuEvent(browser, event)`。
- **「显示 → 通知」页重排**（`ui/setups/message.py`）：控件由裸露的 `QTableWidget` 改为组合控件
  （顶部工具条「共 N 条通知 + 复制全部 / 刷新 / 清空」→ 消息表格），新增「复制」能力
  （每行复制按钮 / 复制全部 / 右键复制选中）。⚠️ 类名 `MessageEdit`、命令名 `gui.show_messages`、
  标签页标题「通知」均未变（`gui_restore` 靠它们恢复历史标签页）。
- **修：通知页长消息只显示一行**（原有缺陷）：行高原本锁死在一行，多行通知被截断。现在按消息列
  的真实宽度逐行计算行高，窗口缩放后经 `resizeEvent` + `singleShot` 重算。
- **修：通知页行高被撑到近两倍**：`ResizeToContents` 按自动换行 `QLabel` 的 `sizeHint` 定高，
  与真实换行结果不符（实测 126 px 的内容占 196 px）。改用 `Fixed` + `QFontMetrics.boundingRect` 自行计算。
- **修：通知页时间列宽出三四倍**：`ResizeToContents` 按中文表头 `时间` 算宽度。序号 / 时间改为固定宽度。
- 通知页正文补 `TextSelectableByKeyboard`（单元格文本默认「可选中、不可聚焦」，Ctrl+C 到不了它）；
  序号 / 时间单行文本垂直居中，正文与行内按钮顶对齐。
- **示例浏览按「最近运行」分组**（`ui/plugins/builtin/demo_menu.py`）。

## v1.9.15 (2026-11-02)
`zmlx/ui/` 代码整理、`gui` 调用出口统一，以及**命令表文档补全**（**不升版本号**）。

- `ui/pyqt.py`：Qt 探测的两个 `if qt_name is None: if "PyQtX" in sys.modules:` 嵌套合并成
  `if qt_name is None and ...:`；裸 `except Exception` 标注 `# noqa: BLE001`。
- `ui/GuiBuffer.py`：`__all__` 改为一个名字一行的排序形式。
- `ui/alg.py`：函数内局部 import 按字母序排列、补空行。
- `ui/main.py`：补一处空行。
- **`gui` 调用一律走 `gui.xxx(...)`**：`plugins/builtin/api_doc.py` 里的
  `gui.get().list_all()` / `gui.get().get_func(name)` 改为 `gui.list_all()` /
  `gui.get_func(name)` —— 这两条命令经 `GuiBuffer.__getattr__` → `Agent` →
  `command(...)` 派发到 GUI 线程执行，先 `gui.get()` 取 `GuiApi` 再调方法是绕过派发层，
  跨线程时没有线程保证。同款写法一并改掉：`plugins/builtin/architecture.py`、
  `ui/setups/readme_browser.py`、`scen/ai_assistant/script.py`，含 `architecture.py` 里
  教用户这么写的一句文档。无界面时 `GuiBuffer.command` 返回 `None`（不抛异常），
  `api_doc` 的降级提示据此把「没有界面」与「命令表是空的」分开报。
- **`api_doc.py` 不再依赖 `zmlx.ui.alg.create_action`**：新增本文件的 `_make_action`
  （`QAction` + `load_icon`，图标取不到就退化成纯文字）。`create_action` 执行完会
  `gui.refresh()` 整窗刷新并写一条 `log`，而本页的动作全是本地的（复制命令名、回首页、
  刷新列表）；工具栏与右键菜单因此合并成一份实现。
- **修 `api_doc.py` 右键菜单丢项**：`view.context_actions` 由赋值改为 `extend`。
  `TextBrowser.__init__` 自带一条「清除内容」（绑它自己的 `clear`），赋值会把它顶掉，
  而状态栏文案还写着「右键「清除内容」清空正文」。
- `api_doc.py` 模块文档新增「除 `gui.xxx` 之外，本文件还调用了什么」清单：`execute_once`
  （插件入口）、Qt 三个模块（自建控件）、`TextBrowser`（统一正文控件）、`load_icon`
  （图标资源，命令表里没有图标命令）、`app_data`（记录上次看的条目）、`inspect` 与
  `html`/`re`/`json`/`textwrap`（读签名、拼 HTML）—— 没有一条是在碰主窗口。
- **给全部 `gui` 命令补 docstring**（144 条命令，含插件注册的那些）：改前 52 条没有说明、
  `Args:` 段只有 14 条、`Returns:` 8 条、带用例 0 条；改后 **无 docstring 的为 0**，
  `Args:` 84 条、返回值 71 条、用例 81 条。「帮助 → GUI 接口」页因此从「名字 + 签名」
  变成了能读懂的说明书 —— 那页的说明文字全部运行时从 docstring 现读，不补文档它就只剩骨架。
- **`window` / `is_maximized` / `show_maximized` 由 lambda 改为公开方法**（`main.py`）：
  lambda 挂不了 docstring；改后走「公开方法自动注册」，来源标记也从「闭包」变成「主窗口」。
  ⚠️ `gui.mark_direct("window")` 登记的是**命令名**，不受影响。
- **`close` / `resize` / `device_pixel_ratio` / `set_style_sheet` / `get_style_sheet`**
  （`gui_api.py`）：这五个是 Qt 的 C++ 内建方法（`__doc__` 只读），在注册处**包一层命名闭包**
  并写文档，签名与行为不变。
- **7 个 `open_*` 的说明按类型生成**（`alg.py`）：`reg_file_type` 里它们本是同一个闭包，
  改为在注册前赋值 `open_file.__doc__`，各自带上描述 / 扩展名 / 命令名。
- **`api_doc._first_line` 剥离行内标记**：列表摘要那一列是纯文本（只有正文走 RST→HTML），
  不剥离就会显示 `` ``MainWindow`` ``、`**重点**` 这种字面符号。
- 已有详细文档的方法（`add_action` / `plot` / `get_widget` / `find_widget` / `reset_layout` /
  `set_side_tabs_visible` / `console_state` / `update_system_state` …）**保留原文**，只做增补。

## v1.9.15 (2026-11-01)
新增内置插件「GUI 接口」（菜单 → 帮助 → GUI 接口），把 `gui` 命令表做成可搜索的图形化说明书。

- **`plugins/builtin/api_doc.py`**（默认启用，完全自含）：三栏说明页 —— 左侧按用途分组
  （显示窗口 / 标签页 / 对话框 / 绘图 / 运行控制 / 打开文件 / 插件 / 自省 / 基础），
  中间是命令列表（名字 · 签名摘要 · 来源），右侧是详情（签名 / 参数表 / 返回值 / 说明 /
  用例 / 注意事项）。顶部可搜索（空格分词全部命中）、按用途与来源筛选、只显示带示例的。
- **命令 `gui.show_api_doc(name=None)`**：`name` 给具体命令名时直接定位到那一条。
- **信息全部运行时读取**：名字来自 `gui.list_all()`、函数来自 `gui.get_func()`、签名与
  说明用 `inspect` 现读；别名（如 `status` ↔ `show_status`）按函数身份自动识别，
  来源标记（主窗口 / gui_api / 内建 / 插件 / 外部）也运行时判定。文件内自带的
  `_PREBUILT_CATALOG_TEXT` 只存「名字 → 分组」，供名字规则没覆盖到的新命令兜底分组，
  不存任何说明文字 —— 所以库怎么变都不会丢命令。
- **刷新时机只有两处**：打开标签页、点顶部「刷新」。刻意不接 `refresh()` 钩子 ——
  `MainWindow.refresh` 会在每个菜单动作之后被调，说明页没必要跟着重扫。
- 双击一行把 `gui.名字(` **复制到剪贴板**，参数表里也有「复制」；本页只写剪贴板，
  **不执行**任何命令。带源码位置的命令可一键用代码编辑器打开。

## v1.9.14 (2026-11-01)
依赖表的列宽交给优先级分配（依赖包按名字取宽、空间不够就藏备注），安装输出改走界面控制台。

- **列宽按优先级分配**（`_layout_columns` / `COLUMN_WIDTHS` / `COLUMN_PRIORITY`，挂在
  自己的 `resizeEvent` 上）：不再用 Qt 的 `Stretch` —— 那会让第一列把富余全吃掉。
  「依赖包」用 `QFontMetrics` 实测最长包名来定宽（只求「够显示名字」，本机 206 px，
  换字体 / 改 DPI 会跟着变）；「操作」恒保 64 px；富余只给「备注」，**空间不够时备注
  整列隐藏**（实测 760 px 尚显示、640 px 起隐藏，宽回来自动恢复）。
- **安装输出改走 `print` 进界面控制台**：删掉控件底部的「安装日志」`QPlainTextEdit`，
  `InstallThread` 去掉 `sig_output`，改为逐行 `print` —— 控制台本来就支持 ANSI 颜色，
  且有滚动历史与右键复制。pip / conda 自己的彩色输出**原样透传**（不 strip）；线程边界
  的几行自己上色（青=开始 / 绿=成功 / 黄=回退 / 红=失败），用 SGR 基础色以便控件按
  明暗主题换算。好处之一：安装几分钟期间用户可以同时看别的页面。
  右键菜单相应去掉「清空日志」。

## v1.9.13 (2026-11-01)
「运行环境」插件改为默认加载、依赖清单按扫描补齐，表格支持点标题排序且不再撑宽上级控件。

- **「运行环境」改为默认启用**（`plugins/builtin/runtime_env.py`：`# ** enabled = False`
  → `True`）：这是「装完软件就该看得见」的入口 —— 依赖缺失时它是用户的第一落点，
  藏在「设置 → 插件」里等于让最需要它的人找不到它。取消勾选「默认加载」仍可关掉。
- **可选依赖 12 → 14 项**：新增 `requests`（`scen/ai_assistant/chat.py`，AI 辅助插件的
  必需项）与 `torch`（`scen/uv_equilibrium` 的训练脚本）—— 它们此前只被 `scen/ai_assistant`
  自己的 `env_check` 知道，运行环境页看不见。
- **新增 `IMPORT_TO_PACKAGE`**（导入名 → 发行包名的映射：`cv2 → opencv-python`、
  `PIL → pillow`、`sklearn → scikit-learn` 等）。扫描只能拿到导入名，而「装没装 / 怎么装」
  问的是发行包名，直接拿导入名去 pip 装有时能撞对、有时会装错（`sklearn` 装到的是个空的
  占位包）。
- **`check_dependency` 加固**：`package` 缺省时不再 `KeyError`，而是走 `package_of(name)`
  从导入名反推发行包名；`dependency_list()` 的去重键也一并规范化。
- 清单口径写进了 `OPTIONAL_DEPENDENCIES` 上方的注释（不列核心依赖、不列 `_Trash/`、
  不列 `zmlx` 自己的模块、不列 PyQt5 兼容分支），以后加第三方 import 时照着同步。

**依赖表：点标题排序 + 不再撑宽上级控件**

- **新增「备注」列**（2026-11-01，按用户要求）：一句话说清这个包在 zmlx 里干什么。
  文字来自依赖条目自己的 `note` 字段 —— 可选依赖写在 `OPTIONAL_DEPENDENCIES`，必需依赖
  新增 `zmlx/data/dep.py` 的 `package_notes`（**唯一来源**，16 个核心包各一句，查不到时
  退回「zmlx 的核心依赖」）。「操作」列随之后移到第 7 列；`_copy_list` 原来写死「第 5 列
  是按钮」，改为按 `COLUMN_KINDS` 找「操作」列，以后再加列不会错位。
- **七列都能点标题排序**。排序键与显示文字**分开存**：新增 `_SortItem`
  （`QTableWidgetItem` 子类，自己覆写 `__lt__`）。⚠️ 不覆写不行 —— PyQt6 的默认实现对
  **自定义角色**不比较，会把值转成字符串（实测版本号退化成字符串序，`0.4.10` 排在
  `0.46.4` 后面）；而塞进 `DisplayRole` 又会顶掉显示文字。
- **按语义排，不按字形排**：「状态」列未安装 → 已安装（不是按汉字编码），「分组」列
  必需 → 可选，版本号按**数值**（`2.3.3 < 2.14.1`、`3.1.5 < 3.1.10 < 3.11`）。版本号
  补零到定长再比 —— Python 元组是「逐项先比、长度只在前缀相同时才生效」，不补零时
  `(3, 11)` 会排到 `(3, 1, 10)` 后面。无版本号的 `-` 排在最前（那通常就是没装的包）。
- **铺表时先关排序再开**（`_fill_table`）：开启排序时每 `setItem` / `setCellWidget`
  都可能触发重排，行号铺到一半就变，按钮会挂到别的行上（重排后验收：未安装的行有按钮、
  已安装的没有）。同时显式 `removeCellWidget`，避免重建时残留旧按钮。
- **宽度不再撑大上一级控件**：去掉了 220 px 的固定首列；各列可被压到 40 px
  （`setMinimumSectionSize(40)`）；竖向滚动条常驻（否则它出现 / 消失会让整页最小宽度
  抖动）；状态标签允许被压窄（完整文字进 tooltip，列被截断时靠 tooltip 看全文）。
  实测控件最小宽 **396 → 262 px**。工具栏文案同时缩短（「只显示未安装」→「只看未安装」，
  「一键安装缺失(必需)」→「安装缺失项」），按钮加 `setMinimumWidth(56)`。
- **列宽按优先级分配**（新增 `_layout_columns` / `COLUMN_WIDTHS` / `COLUMN_PRIORITY`，
  挂在自己的 `resizeEvent` 上）：不再用 Qt 的 `Stretch` —— 那会让第一列把富余全吃掉。
  - **依赖包**只为「显示名字」取宽度：用 `QFontMetrics` 实测最长的包名（本机 206 px），
    换字体 / 改 DPI 会跟着变，而不是写死一个偏大的像素值；
  - **操作**列恒保 64 px，与依赖包一起构成「优先保证」的两列；
  - 富余空间**只给备注**；**空间不够时备注整列隐藏**（实测 760 px 尚显示、640 px 起
    隐藏，宽回来自动恢复），而不是被压成一条看不懂的窄缝。
  - 顺带修正：整页最小宽从 262 px 降到 **~200 px**（因为依赖包的最小宽度按名字放宽到
    110 px 之外不再多占），窄窗口下溢出交给横向滚动条。
- **安装输出改走 `print` 进界面控制台**（2026-11-01，按用户要求）：删掉控件底部的
  「安装日志」`QPlainTextEdit`，`InstallThread` 去掉 `sig_output` 信号，改为逐行 `print`
  —— 控制台（`OutputWidget`）本来就支持 **ANSI 颜色**且有滚动历史 / 右键复制，单开一个
  只读文本框是重复造轮子。细节：
  - pip / conda 自己的彩色输出**原样透传**（不 strip ANSI，实测子进程的 `\033[32m` 在
    控制台里渲染成绿色）；
  - 线程边界那几行自己上色：青色=开始安装 / 命令回显（亮黑），绿=成功，黄=回退，红=失败
    （`ANSI_INFO` / `ANSI_DIM` / `ANSI_OK` / `ANSI_WARN` / `ANSI_ERROR`）。用 SGR **基础色**
    而不是 256 色 / 真彩，控件会按明暗主题自动换算成合适色值；
  - 好处之一：安装可能几分钟，用户可以同时看别的页面，输出也不会随控件关掉而消失。
  - 右键菜单去掉「清空日志」（控件没有自己的日志了，清控制台用控制台自己的入口）。
- 每一格都补了 tooltip（窄窗口下是看全文的唯一出路）。

## v1.9.12 (2026-11-01)
绘图链收敛到「一次 GUI 命令」并清掉由此失去前提的两层防御；新增插件「实时绘图」，把绘图从计算线程里挪出去。

**`gui.plot` 回退：删掉三段式派发**

- 10-18（v1.11.4）为配合「渲染搬到调用者线程」的 `MatplotWidget`，新增了 `GuiBuffer.plot`：
  先 `command('get_plot_widget')` 建页、再在调用线程 `make_on_figure` + `plot_on_figure`
  渲染、最后 `savefig` 导出。10-31（v1.9.10）画布改回 `FigureCanvasQTAgg`、绘制回到 GUI
  线程之后，这三段全落在 GUI 线程里，跨界变成纯粹的多余往返（`plot_on_figure` 的
  `_run_in_gui` 还会再派发一次）。
- 现在**删除 `GuiBuffer.plot`**（`gui_buffer.py` −73 行）：`gui.plot(...)` 恢复成命令代理
  —— `GuiBuffer.__getattr__` → `Agent` → `command('plot')` → `MainWindow.plot`。建页、
  跑 `kernel`、`canvas.draw()`、按需存图都在**一次** GUI 命令里顺序执行，调用线程只阻塞一次。
- 对外行为不变：`zmlx.ui.plot` / `plot_on_figure` 的签名、返回值（`Figure`）以及
  `clear` / `suptitle` / `tight_layout` / `fname` / `dpi` / `savefig` / `position` 的语义都照旧。
  唯一差别是**无界面时直接调 `gui.plot`** 不再退化成写文件（命令没有接收方，返回 `None`）；
  `zmlx.ui.plot` 与 `plot_on_figure` 仍按原逻辑走 `_plot_no_gui`，不受影响。
- 同步修正四处过时说明（都还写着「渲染在调用者线程」）：模块级 `plot()`、
  `MainWindow.get_plot_widget`、`TabWidget.make_on_figure`、`scen/ai_assistant/chart.py`。

**`MatplotWidget` 精简：删首帧覆盖层**

- 删掉只服务「建页与首绘分属两次 GUI 命令」的整套覆盖层（`_cover` / `_blank_layer` /
  `paintEvent` / `showEvent` / `resizeEvent` / `_needs_cover` / `_frame_ready` /
  `_fill_first_frame` / `_has_white_area` / `_is_white`）。上面那条回退之后这个前提已不存在
  （实测：一次 `gui.plot` 期间 **0 次**事件循环轮转，`QTimer.singleShot(0, ...)` 要等返回
  之后才触发），覆盖层因此是纯冗余。
- 改为**构造时套一次主题**（`__init__` 里 `_apply_theme()`）：`FigureCanvasQTAgg` 首次自绘时
  `rcParams` 已是目标主题，画面不会再先白一下；之后每次绘制前仍重判一次，暗色自适应完整保留。
  并去掉 `_render` 里重复的第二次 `_prepare_frame`（`style.use` 在回调前已生效，
  回调里 `add_subplot` 新建的 axes 会直接继承当前 `axes.facecolor`）。
- 连带修两处：① `_in_dark_mode` 原来遍历 `app.topLevelWidgets()` 猜主窗口 —— matplotlib 的
  `FigureManagerQT` 内部也有一个**同样叫 MainWindow** 的 QMainWindow（构造一个
  `MatplotWidget` 就多出一个），会挑错窗口把暗色判成 `#ffffff`，改为向 `gui.window()` 要；
  ② `plt.style.use(...)` 会把 `set_chinese_font()` 设的 `axes.labelsize` / `legend.fontsize`
  重置回 `medium`（该函数只有 `@execute_once`，补不回来），`_ensure_chinese_font` 一并恢复。

**`MatplotWidget` 去掉跨线程投递层**

- 删除 `_run_in_gui` / `_in_gui_thread`（v1.9.10 为「渲染可能在调用者线程」加的防御层），
  以及只为投递而拆的 `_savefig` / `_savefig_by_dlg` / `_copy_to_clipboard`（三者合并回公开方法）。
  判据是穷举而非"觉得"：本仓 `plot_on_figure` 的 4 处调用点全在 GUI 线程；外部
  `igg-hydrate-works` 的 24 处里，**同时出现 `MatplotWidget` 与线程 API 的文件数 = 0**。
- **行为变化**：从非 GUI 线程直接调控件方法不再被自动投递，而是就地执行（Qt 控件离开 GUI
  线程属未定义行为，应当报错暴露而不是被悄悄兜住）。跨线程绘图请用
  `gui.call(lambda: widget.plot_on_figure(...))` 或 `gui.start` 的 `post_task`；
  「后台线程绘图」这条能力由 `gui.plot`（`GuiApi.command` 派发）提供，控件不必重复一遍。
- `test_1()` 的示例从「后台线程推帧」改为「`QTimer` 定时推帧」（定时器本来就在 GUI 线程）。

**新增插件「实时绘图」**

- 新增 `plugins/builtin/realtime_plot.py`（默认加载，单文件自含）。模型：**`caption`
  （= 队列名 = 标签页标题）→ 独立 `queue.Queue` → 一个常驻 daemon 泵线程**；泵线程从各队列
  弹帧，再走**一条** `gui.plot(kernel, data, caption=…, clear=…)` 命令在 GUI 线程画完。
- 新命令（都带 `rtp_` 前缀，且登记 `mark_direct`）：`gui.rtp_push(kernel, data, caption=None,
  *, clear=True, suptitle=None, tight_layout=None, max_pending=None)`（压一帧，返回待绘帧数）、
  `gui.rtp_queue_n` / `gui.rtp_queue_clear` / `gui.rtp_queue_stat`；另有 `gui.show_rtp_panel()`
  （不直连：它建控件）。⚠️ 前缀不是审美：`gui` 命令表是全局命名空间，`MainWindow` 公开方法会
  自动注册进来，**重名时后注册者静默顶掉先注册者**。
- 节流**按标签各算**：同一标签两次绘制间隔 ≥ 0.1 s（可调）、队列空则轮询 0.02→0.5 s 翻倍退避、
  **新数据压入当场唤醒**、每标签积压上限默认 8 帧、超出**丢最旧**（实时要最新，不要完整）。
  实测单次 push 0.03–0.19 ms（最坏 2.1 ms，GIL 争用）。
- `mark_direct` 的判据：这四个函数**一行 Qt 代码都没有**（只碰 `queue.Queue` 与一把
  `threading.Lock`）。走派发的话，界面正在画重图那 200 ms 里每次 push 都要等着，
  正好抵消本插件存在的意义。
- 入口：菜单**「显示 → 实时绘图控制面板」**——右侧标签页里的 `RtpPanel`：状态行（线程 /
  目标与实测帧率 / 待绘·累计·丢弃）、三个旋钮（目标帧率、空闲休眠、积压上限，**直接写
  `_pump` 字段**，泵线程每轮现读）、三个按钮（重启线程 / 清空队列 / 演示）、每标签统计表、
  「最近绘制了哪些帧」（帧序号 + 耗时 + 时刻，**跳号即被丢掉**）。面板 200 ms 刷新，
  只在可见时刷。`_PlotPump.restart()` 每代线程带自己的 `Event` 且**不 join**（按钮在 GUI
  线程，泵线程可能正阻塞在 `gui.plot`，一 join 就死锁）。
- 演示（`show_demo`）走 `gui.start`（长任务占 `Console` 槽位），循环里 `gui.break_point()`、
  每 20 帧 print 一行进度；它是面板上的按钮，**不单独占菜单项**。

## v1.9.11 (2026-10-31)
修复 v1.9.10 引入的绘图字体回归：中文标签变方框（`Glyph ... missing from font(s)
DejaVu Sans`）、坐标轴刻度上的负号变方框。

- 二者同一根因：`plt.style.use(...)`（`MatplotWidget` 每次绘制前按主题调一次）会把
  `font.sans-serif` 整个重置成 DejaVu Sans 打头、把 `axes.unicode_minus` 重置回 `True`；
  而 `set_chinese_font()` 被 `@execute_once` 包着，进程内只真正执行一次，之后补不回来。
- 负号：`axes.unicode_minus=True` 时负号写成 `U+2212`，而 **SimHei 没有这个字形**
  （实测字形覆盖：SimHei 缺 `U+2212` 与 `³`，YaHei 齐备，DejaVu 缺中文）。
  故每次绘制前统一把负号切回 ASCII `-`。
- 新增 `MatplotWidget._ensure_chinese_font()`：在 `style.use` 之后、以及 `_prepare_frame`
  开头各调一次，把中文字体名排到 `font.sans-serif` 队首并关掉 Unicode 减号。
  字体是否存在用 `fm.get_font_names()` 读缓存判断（实测 0.041 ms/次，不扫盘）；
  已经正确时什么都不改，也不覆盖用户自己设的其余选项。
- 字体恢复与主题判断**分开兜底**：主题判断抛异常时不会连带跳过字体设置。

## v1.9.10 (2026-10-31)
`MatplotWidget` 的绘制退回 **GUI 线程**（`FigureCanvasQTAgg`），修好暗色主题自适应，
并让暗色下新建绘图标签页不再先闪一下白。

- 画布由「Agg 渲染 + 位图自绘」改回 `FigureCanvasQTAgg`：`plot_on_figure` 把「回调 + 绘制」
  投递到 GUI 线程执行并**等它画完**才返回（已在 GUI 线程则直接调用）。于是 figure 只在
  GUI 线程被碰，不需要加锁、也不要求调用方先 `copy()` 数据；代价是重图期间界面会停住。
  `figure` / `canvas` 现在返回真正的 matplotlib 画布；公开签名一字未改，
  `Interp1Edit` / `Interp2Edit` / `DataEdit` / `quick_look` 不受影响。
- 暗色主题：原来按**控件自己的** `palette()` 判断，而样式表（「设置 → 样式表」写的
  `zml_window_style.qss`）**不改 palette** —— 实测无论先建控件还是先套样式表，读到的都是
  浅色（亮度 239），暗色永远判不出来。改为看 `QApplication` 调色板 / 主窗口调色板 /
  主窗口样式表里的背景色，任一为暗即用暗色，并且**每次绘制前**重判一次：换主题后下一次
  绘图自动跟上，切回浅色时把 figure 与各轴底色显式还原成白（不会残留深色）。
- 新建标签页闪白：`FigureCanvasQTAgg` 一建好，matplotlib 就把**一整幅白底**画进了它的
  像素缓冲，而它带 `WA_OpaquePaintEvent` —— Qt 一要显示它就直接把这块缓冲送屏；
  `draw()` 只是把同一块屏幕像素重涂一遍，所以屏幕仍是「先白后暗」。改为**第一次绘制成功
  之前**用一层与主题同色的覆盖层挡在画布上方（无系统背景、不参与布局、不接鼠标事件，
  `showEvent` 里先判主题再上色），`draw()` 成功后收起，此后完全走 matplotlib 原来的
  贴图路径；另加两道兜底（绘制前把 Agg 缓冲也填成暗色、`paintEvent` 在尚未 ready 时
  自己垫同色底），窗口放大触发的重排与重绘同样不会露白。
- 顺带修掉 `FigureCanvasQTAgg(figure, parent=...)` 在本仓 matplotlib 3.10 下抛
  `unexpected keyword argument 'parent'`（父子关系改由布局接管）。

## v1.9.9 (2026-10-31)
示例浏览（`DemoView`）的说明列宽度变化时重算行高，窗口缩小后描述文字不再显示不全。

- 原来只在「打开那一刻」量一次行高：宽窗口打开、再缩小窗口时，缩窄的说明列里文字被截掉
  （反而是「先缩小再打开」正常）；
- 改为盯住**说明列的宽度**（`sectionResized` + 自身 `resizeEvent`），宽度真的变了才让各行
  重新测量；宽度没变时什么都不做，避免拖动窗口时为 110 行重建「运行」按钮；
- `HtmlDelegate.sizeHint` 改用说明列的**真实列宽**测量（原来整行测量时拿到的是默认 100 px），
  量出来的行高与实际绘制宽度一致。

## v1.9.8 (2026-10-31)
主窗口瘦身、目录重整，并新增「界面桥」插件、去掉后台改界面的并发上限。

**主窗口瘦身（22 个入口搬出）**

- 「显示 → 变量 / 通知」、「设置 → 系统 / 插件 / 迭代器」、「帮助 → ReadMe / 登录 / 反馈 / 关于」，
  以及 `show_code_history` / `show_output_history` / `show_string_table` / `show_text_in_tab` /
  `open_url` / `check_license` 等入口，连同控件一起搬进 `ui/setups/`。
- 判据只有一条：**关掉它，软件还能不能正常用？** 不能 → `setups/`；能 → 插件。
  「用户管理」三个页面按同一判据重判后归插件。
- **命令名一字未改**，历史标签页照常恢复；控件跟着入口走。

**目录重整**

- `extra_setups/` 改名为 `setups/`：`extra_` 意为「额外」，可它装的是**必加载**的装配，名字与语义相反。
  老路径直接失效、不留垫片。

**新增「界面桥」插件（实验，默认关闭）**

- 「设置 → 界面桥」打开后，本机其它程序（脚本、另一个实例）可以查询界面状态、列出页面、截图、
  打开指定页面；只提供只读操作，写操作不开放。
- 只监听 `127.0.0.1`，端口与口令每次启动随机生成；修掉连续请求时连接错乱的问题
  （鉴权失败等早退响应后，同一条连接上的后续请求全部出错）。

**界面命令通道更稳**

- 后台线程从脚本改界面不再有 20 个并发通道的上限，忙时不会被静默丢弃；
  `gui.channel_n()` 随之弃用（2027-10-30 删除）。
- 通道握手改用信号量，不再依赖「非属主线程解锁」这种未文档化的行为；对外行为不变。

**其它**

- 图片浏览并入「图片浏览」插件；新增「帮助 → AI辅助」（可写脚本、执行脚本并读回控制台输出）。
- 主菜单顺序在最后一个提交里才固定下来（此前「设置」可能排到「帮助」后面）。
- 删除三处从来没有生效过的内部通道，界面代码更简洁。

## v1.9.7 (2026-10-30)
图片浏览器 `ImageBrowser` 由 `ui/tabs/image_browser.py` 整体并入插件 `plugins/builtin/image_browser.py`，原模块删除、不留转发垫片。

- 插件从此**单文件自足**（控件 + 3 个后台线程 + 菜单入口都在一处），关掉「图片浏览」插件时它的代码也一并关掉；
- **命令名与控件的公开接口均未变**：`gui.show_image_browser()`、action name `image_browser`、`set_folder` / `follow_cwd` / `rescan` / `play` / `pause` / `step` 照旧，历史标签页能正常恢复；
- 删除前已核实全仓与外部工作区都没有别处 import 该模块（唯一引用就是本插件）；
- 新路径：`from zmlx.ui.plugins.builtin.image_browser import ImageBrowser`。

## v1.9.6 (2026-10-29)
AI 辅助可写脚本、执行脚本并读回控制台输出（可自己调试代码）；用户气泡底色改为按主题取色；控制台输出可通过 `MainWindow.get_output_text()` 读取。

## v1.9.5 (2026-10-29)
新增场景侧插件包 `scen/ai_assistant`：与 DeepSeek 对话的右侧标签页（「帮助 → AI辅助」）。

## v1.9.4 (2026-10-29)
弃用 `zmlx.version`（LazyImport 改由模块级 `__getattr__` 转发），并新增 `zmlx.version_at_least(version)` 按数字比较版本号。

## v1.9.3 (2026-10-28)
删除从未执行过的「启动即打开欢迎页」分支，并修好标签页重启恢复时带字符串参数会生成坏代码的问题。

- **删除欢迎页**：`MainWindow` 构造期一直在找 `welcome` 图标，而 `zml_icons/` 里从未有过这个文件（git 历史也查不到），该分支永久不执行；整段移除，相关解释移到 `open_image` 的 docstring。
- **修复 `gui_restore` 生成**：`open_image` / `open_code` / `open_text` 保存重启参数时没加 `!r`，`caption` 等字符串被拼成不带引号的裸值（路径里的反斜杠也会被写坏），重启重放时抛 `NameError`。

## v1.9.2 (2026-10-26)
菜单项的注册体系一次收敛：`add_action` 不再受 `name` 摆布 —— 名字缺省时按「菜单路径 + 文字」自动生成，`overwrite` 撞名时真正**就地覆盖**，分隔线改用 `text='---'` 声明；`get_action` 不再凭空造空 action，且只认 `add_action` 创建的菜单项。

- **自动命名与判重**：`name` 缺省时按「菜单路径 + 文字」生成（文字是函数则按其身份，不调用它），「同菜单 + 同文字」的重复注册会得到同一个名字，判重对所有调用方式一致生效；文字传函数时标识里带上定义行号与绑定实例，不再把不同的函数认成同一个（此前后注册的会静默覆盖前一条）。
- **`overwrite`**（原 `overwritable`，旧名保留为弃用别名、2027-10-27 删除）：`True`（默认）撞名时就地覆盖已有那条并留在原位置，菜单里始终只有一条；`False` 只注册一次，撞了发警告并跳过。覆盖时没给 `icon` / `tooltip` / `shortcut` / 动态回调就保持原值。
- **`text`**：必填（`str` 或返回 `str` 的 callable），类型不符抛 `TypeError`；多级 `menu`（`list` / `tuple`）可省略它，直接弹最后一级当文字；分隔线用 `text='---'` 声明，没给 `menu` 时不再凭空建「其它」菜单。
- **`get_action` / `list_actions`**：只查 `add_action` 创建的菜单项；`get_action` 的 `create_empty` 已弃用（2027-10-26 删除），找不到一律返回 `None`，`trigger` 找不到时明确告警。
- **菜单分组**：「操作」菜单按内核控制 / 控制台栏 / 历史与页面分成三段，「文件」菜单按打开新建 / 数据操作 / 退出分成三段，分别加了分隔线 —— 11 项平铺在一栏里太乱，误点的后果也完全不同。
- 重复注册不再让一次点击跑多个历史槽（点击改为转发到 `Action.slot_func`，覆盖时整体替换）；新建条目后立即刷新一次视图，文字传函数时首帧不再为空。
- 顺带清理：删除从未被调用的 `MainWindow._push_sub_menus_to_end`，几处多余的嵌套 `if` 合并，`add_action` 签名改为紧凑排版。

## v1.9.1 (2026-10-26)
界面、菜单与控制台的一组改进。

**界面**

- 状态栏新增「运行状态灯」（○ 空闲 / ● 运行中 / ⏸ 已暂停），点它即可显示控制台。
- 右侧栏（控制台）宽度可拖动调整，并记住位置与是否显示；「显示 → 重置布局」可一键恢复默认，不影响窗口大小和样式表。
- 版本号按钮只显示版本号（`版本: 1.9.1`），内核编译时间移到提示里。
- 工具栏图标全部重绘为扁平风格，透明底、更清晰。
- 「帮助 → 架构」：配图改内嵌、排版自动适配，打开速度约快十倍。
- 「关于」页新增「架构」按钮；「文件 → 浏览」下新增「工作目录」与「图片」。

**菜单与快捷键**

- 菜单顺序重新梳理：文件、帮助两个菜单按原来的习惯排列；「刷新」归入「操作」。
- 修复快捷键冲突（运行 / 暂停 / 继续 / 停止 / 再次运行各占一个）。
- 「设置 → 插件」第一列改名「默认加载」；插件新增依赖声明，可随依赖自动加载。

**控制台**

- 输出历史改存 HTML，重启后颜色与粗体不再丢失；旧历史仍可打开。

**编辑器控件**

- 全部编辑器控件集中到 `zmlx.ui.widgets.editors`（旧路径仍可用，2027-10 前不删）。
- 修好 `MatplotWidget` 缩放变形、`zmlx.plt` 旧路径垫片的若干调用错误。
- 编辑器的 `sig_changed` 只在用户改值时发出，代码赋值不再误触发。
