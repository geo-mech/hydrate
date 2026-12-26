# CHANGELOG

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
