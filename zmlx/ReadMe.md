# zmlx — 使用指南

`zmlx` 是 `IggHydrate` 的核心 Python 库（`import zmlx`），为下游应用提供 THMC 多场耦合计算能力。
本文档面向 **zmlx 的使用者**，帮助你快速了解架构、掌握建模方法、避开常见陷阱。

> **面向复杂储层多相、多组分、相变及反应过程，发展一个可编程、可组合、可验证的多物理场数值模拟平台，重点服务于天然气水合物、地质碳封存和非常规能源研究。**

了解[研究方向与开发路线图](data/ROADMAP.md)，或从[数值验证报告](verifications/REPORT.md)查阅各物理过程的参考解、误差和适用条件。

---

## 架构层次

```
Layer 5  应用场景          zmlx/scen/          hydrate, icp, frac, ...
Layer 4  耦合物理引擎       zmlx/tfc/           iterate → solve
Layer 3  工具与 GUI         zmlx/utils/, ui/    Field, GuiIterator, PyQt6
Layer 2  物理定义           zmlx/fluids/, reactions/, krs/
Layer 1  Python→内核 绑定     zmlx/exts/          内核库
Layer 0  求解内核             ZML C++ 包的 include/zml/  header-only
```

**依赖方向**：`system/` → `exts/` → 所有上层。**内核源码不可修改**（作者单独维护）。

---

## 子包速览

| 包 | 定位 | 核心 |
|------|------|------|
| `zmlx/system/` | 基础服务（无内部依赖） | `app_data`, `is_headless`, `execute_once`, `deprecated` |
| `zmlx/exts/` | 内核绑定层 | `Seepage`, `FluDef`, `Cell`, `Face`, `Vector`, `Tensor3` |
| `zmlx/tfc/` | 耦合引擎 | `seepage.iterate()`, `tfc.create()`, `tfc.solve()` |
| `zmlx/fluids/` | 流体物性 | `create_ch4`, `create_h2o`, `create_aqueous`, NIST REFPROP |
| `zmlx/reactions/` | 化学反应速率 | `create_reaction`, `add_inh` |
| `zmlx/krs/` | 相对渗透率 | `create_kr`, `create_krf` |
| `zmlx/plt/` | matplotlib 可视化 | `plot_on_figure`, `add_contourf`, `show_field2` |
| `zmlx/fig/` | Figure 构建抽象 | `axes2`, `auto_layout`, `contourf`, `tricontourf` |
| `zmlx/ui/` | PyQt6 GUI | `gui.execute()`, `MainWindow`, `MatplotWidget` |
| `zmlx/scen/` | 应用场景 | `hydrate.create/solve`, `icp.create` |
| [`zmlx/verifications/`](verifications/ReadMe.md) | 数值验证 | 达西流、两相驱替、分异与平衡、层状串联、水合物与冰-水相变、溶质扩散与对流-弥散、溶解与反应热、物性对照、孔隙储量与导流更新、DynSys 动力学、有限元刚度、拉压与纯弯响应 |
| `zmlx/utils/` | 高层工具 | `Field`, `GuiIterator`, `SaveManager` |
| `zmlx/algs/` | 通用算法 | `linspace`, `join_paths`, `create_async` |
| `zmlx/geometries/` | 几何计算 | `get_distance`, `get_angle`, `dfn2` |
| `zmlx/io/` | 输入输出 | `opath`, `json_ex`, `JsonCodec`, `read_py` |
| `zmlx/filesys/` | 文件系统 | `list_files`, `make_dirs` |
| `zmlx/meshes/`, `seepage_mesh/` | 网格生成 | `create_cube`, `create_xz` |
| `zmlx/fem/` | 有限元 | 有限元求解（开发中） |

---

## GUI 执行模式

入口规则：`gui.execute(main, close_after_done=False)` 只在 `if __name__ == '__main__'` 中调用
一次（**不要**放在函数内部）；长循环中用 `gui.break_point()` 让界面有机会暂停/终止，这些
`gui.xxx()` 在无头模式下自动变为空操作。完整说明见 `AGENTS.md` 的「GUI mode」。

无头模式：

```bash
python script.py --no-gui       # 命令行模式
python script.py --headless     # 等效
```

`gui.execute()` 内部通过 `is_headless()` 自动检测。

---

## 核心数据流

```
模型创建 → tfc.create() / hydrate.create()
         ↓
         Seepage 对象（cell, face, fluid, reaction）
         ↓
时间推进 → seepage.iterate()  或  tfc.solve()
         ↓
         iterate_flow → iterate_thermal → reactions → ...
         ↓
      时间步长自适应（cfl, check_dt）
         ↓
可视化 → show_2d_v2(), plot_on_figure(), extra_plot
```

---

## 常用开发模式

### 空间分布函数

```python
def get_k(x, y, z):      # 函数闭包定义渗透率分布
    return 1e-14 if z > -30 else 1e-15

model = tfc.create(mesh, perm=get_k, ...)
```

### 边界条件

- 定压 → 极大体积 / 极大孔隙度
- 恒温 → 极大热容（denc = 1e20）
- 生产井 → `prods=[{index, p, t}]`
- 虚拟 cell/face → `add_cell_face(mesh, ...)`

### 保存与恢复

```python
model.save('path.seepage')
model.load('path.seepage')
```

---

## 测试

运行 `python -m zmlx.verifications` 可独立复算流动、传热、组分扩散与对流-弥散、层状串联、水合物与冰-水相变、反应动力学与溶解、物性、孔隙储量、动力系统与有限元的 49 个算例。各项的物理假设、参考解和允许偏差见[数值验证](verifications/ReadMe.md)。

```bash
# 批量测试所有 demo（多线程并行）
python zmlx/demos/test_all_demos.py

# 快速测试
python zmlx/demos/test_all_demos.py --timeout 30

# 单个 demo
python zmlx/demos/flow_1ph/darcy_1d.py --no-gui
```

---

## 常见陷阱

1. **虚拟 Face 热泄漏**：`add_cell_face` 后确保 `heat_cond=0` 在附近
2. **定压边界**：用极大体积/孔隙度，别直接改压力
3. **恒温边界**：用极大热容 `denc=1e20`
4. **步长管理**：加 `check_dt` tag + 合理 `cfl`
5. **注入/加热后**：调用 `tfc.set_dt(model, 1e-3)` 重置步长
6. **饱和度之和** ≤ 1
7. **循环导入**：高依赖模块在函数内部 import
8. **相迎风**：默认按上一步分相流量选上游；给模型加 `implicit_upwind` tag 后按本步各相势差迭代选上游，并按各相自己的有符号体积输运（含重力，气水可相向流动），不再执行旧的跨相重力交换 `exchange_by_dr`；固定步长下某相流出量超过存量会报错

---

## 更多

- 命令行工具（都无需打开界面）→ `python -m zmlx --help`：`api`（公开 API 索引与完整
  docstring）、`find_demo`（按关键词检索示例）、`gui_api`（列出 `gui.*` 命令）
- 让 AI 代理建模 → `zmlx/AGENTS.md`（最短模板、自检清单、单位表、常见错误）
- 建模指南 → `zmlx/demos/ReadMe.md`
- 版本日志 → `zmlx/data/CHANGELOG.md`
- 开发者规则 → 上一级 `AGENTS.md`（本文件同级的 `AGENTS.md` 是给使用方的）
- 各子包详情 → 子包目录下的 `ReadMe.md`
