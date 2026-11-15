# zmlx.scen.demo_center — 示例中心

**示例的唯一入口**：主窗口**右侧栏**里的「示例」面板（列表 + 说明 + 运行 / 打开界面 /
打开代码 / 打开目录），以及**通用参数界面**（调参后运行）。

⚠️ **2026-11-10 起默认加载**：原来的「示例浏览」插件
（`zmlx/ui/plugins/demo_menu.py`）整体并入本包（面板在 `demo_view.py`）；
领域卡片墙 `view.py` 删除。现在只有一个示例插件、一个文件夹。

---

## 入口

| 怎么进 | 说明 |
|---|---|
| 菜单「帮助 → 示例」 | 日常入口，打开 / 切到右侧栏的示例面板 |
| 命令 `gui.show_demo()` | 脚本 / 控制台；重启时 `gui_restore` 重放的就是它 |
| 命令 `gui.show_demo_view(file)` | 直接打开某个 demo 的参数界面 |
| 命令 `gui.demo_plot(file, kernel, ...)` | 参数同 `gui.plot`，多一个 `demo_file`；界面已打开时画在它的标签容器里，否则退回 `gui.plot` |
| 命令 `gui.has_demo_view(file)` | 问「这个 demo 有参数界面吗」，返回 `bool` |
| `python zmlx/scen/demo_center/demo_view.py` | 单独起一个**窄**窗口自测面板 |

⚠️ 旧的 `gui.show_demo_center()` 命令已随示例中心新包一起删除，**不留别名**；
历史标签页若存了它，重启时会被跳过。

插件在「设置 → 插件」里是一行「**示例中心**」，默认加载。关掉它，示例入口与参数界面一起
消失（`show_demo` 由 `setups/plugin_placeholders.py` 的占位兜底，会提示去启用插件）。

---

## 面板（`demo_view.py`）

```
┌ 示例 ────────────────┐   ← 右侧栏标签（TabPosition.East）
│ [筛选…          ] ⟳  │
│ 最近运行 (3)          │
│  co2.py      hydrate  │
│ 全部示例 (107)        │
│  …                    │
├───────────────────────┤
│ 一维达西流动与扩散…   │   ← desc 完整显示（多行，支持 HTML 富文本）
├───────────────────────┤
│ [运行] [打开界面]     │   ← 运行与「操作 → 运行」同图标；打开界面仅 has_option 时显示
│ [打开代码] [打开目录]  │
└───────────────────────┘
```

| 操作 | 结果 |
|---|---|
| 单击 | 选中（更新说明 / 按钮；不动主界面） |
| 双击 / `Enter` | 有参数界面就打开**界面**，没有则退回打开代码（只读预览，`gui.open_code(..., read_only=True)`） |
| `Ctrl+Enter` / 运行按钮 | 交控制台线程执行（`gui.start`）；忙时给提示 |
| `Ctrl+F` | 焦点进筛选框 |
| 右键 | 运行 / 打开代码 / 打开目录 /（有界面时）打开界面 |
| 搜索框右侧 ⟳ | 强制重扫 `zmlx/demos`（平时 `showEvent` 按 `RESCAN_INTERVAL` 核对） |

- 列表**异步载入**（`DemoScanThread`，约 150 ms）；右侧栏收不到 `MainWindow.refresh()`，
  所以由 `showEvent` 自己核对。
- 删掉了序号列；只留「名称 / 主题」两列，窄于 190 px 时隐藏主题列。
- 声明 `# ** has_option = True` 的示例**文件名加粗 + 行首小图标**（图标与右键「打开界面」
  同一个）；搜索框右侧还有**「只看有界面」开关**，勾上只显示这几条。⚠️ 没界面的行用
  同尺寸透明占位图标，否则名称起始位置会参差。
- 说明区**完整显示**、不截断；desc 里的 `<b>` / `<font color>` 按 HTML 富文本渲染，
  普通文本里的 `<` 会被转义（`r<0.2` 不会被吞）。
- **设 `gui_restore`**（`gui.show_demo()`）：重启后右侧栏面板自动回来。⚠️ 副作用：上次
  隐藏了右栏也会被重新显示（2026-11-10 按用户要求改，此前刻意不设）。

---

## 参数界面（通用界面）

有些示例光靠「改源码 → 再跑」太慢，值得配一个**参数界面**。2026-11-09 起界面是**通用**的：
`demo_param_view.DemoParamView` 给一个 demo 文件路径，自动搭出「参数 / 脚本 /（可选）示意图 / 提示」。

📖 **怎么写（给 demo 适配界面）**：完整规范见本目录的 [`AGENTS.md`](AGENTS.md) ——
需要 demo 提供什么元数据、签名规则、`Options:` 全部字段与约束、两个钩子的写法、
验收步骤、报错对照。本章只讲**用**，那份讲**写**。

| 示例 | 怎么进 |
|---|---|
| `flow_1ph/two_cells.py` | 面板上的「**打开界面**」，或 `gui.show_demo_view('flow_1ph/two_cells.py')` |
| `flow_1ph/convection.py` | 同上（命令换成对应路径） |
| `flow_1ph/cylinder.py` | 同上 |
| `flow_1ph/diffusion1.py` | 同上 |

⚠️ 这张表只是**当前现状**，不是登记处：按钮有无由 demo 文件自己的
`# ** has_option = True` 决定，上表漏写的示例照样有按钮。

**怎么接起来的**：

```
面板「打开界面」按钮            ← demo 顶部声明了 # ** has_option = True 才有这个按钮
  └─ demo_view._open_demo_view(path)
       └─ demo_param_view.show_demo_view(file) → DemoParamView
            ├─ load_demo(file)：读 # ** 元数据 + import + 参数表 + draw_sketch / hint
            ├─ 左侧 ParamEdit（参数表由入口函数签名自动生成）
            └─ 右侧「脚本」+（有 draw_sketch 才加）「示意图」
                 └─ 点「开始计算」→ gui.start 调入口函数
                      └─ 运行期间 plot(...) 自动重定向到本界面
                         （gui.demo_plot(当前 demo)）
```

- **`cases.py`**：`has_view(rel)` / `get_case(rel)` 读 demo 文件的 `# **` 注释回答
  「有没有界面」（标题 `caption`、图标 `icon`（缺省 `matplotlib`）、悬停提示 `tip` 也一并
  从这里取）。**加界面 = 在 demo 顶部声明 `# ** has_option = True`（+ `caption`），
  不用改 `cases.py`**。
- **`gui.has_demo_view(file)`**：与 `show_demo_view(file)` 配对，入参写法完全一样
  （绝对路径 / 相对 `zmlx/demos` / 唯一裸文件名），返回 `bool`；文件不存在或名字不唯一时
  返回 `False`（**不抛异常**）。只读 `# **` 注释、不 import demo。脚本里的等价值是
  `cases.has_view_of_file(file)`。
- **不按示例注册命令**：所有界面统一由 `gui.show_demo_view(file)` 打开（面板按钮内部
  直接调 `demo_param_view.show_demo_view`，不经过命令表）。不要再加 `gui.show_demo_xxx()`。
- **`demo_opts.load_demo(file)`**：一次拿到「入口函数 / 参数表 / `draw_sketch` / `hint` /
  caption」；没有 `has_option` 时返回 `None`（**不 import**，脚本型 demo 不会被误执行）。
- **示例脚本**（`zmlx/demos/flow_1ph/two_cells.py`）：`main` 的签名就是参数表；
  `draw_sketch(options)` / `hint(options)` 是可选钩子（缺省函数名，找不到就不显示对应区域）；
  `draw_curves` 用 demo 自己的 `plot(...)` 画图；`python two_cells.py` 单独跑的行为不变。

⚠️ 参数界面右侧是标签页：「脚本」（只读源码）与（有 `draw_sketch` 时）「示意图」
**不可关闭**；示意图不自动存图（参数一改就重画）。**从本界面运行期间，`plot` 会被临时
重定向到本界面**：`_on_run` 备份 `gui.plot` 并换成 `demo_plot(当前 demo)`，
`post_task` 里恢复（任务被忙拒绝 / 启动失败时由 `on_cleanup` 兜底）。所以 demo 原有的
`plot(...)` 会自动画成右侧**可关闭**的结果页；
直接跑脚本 / 界面没打开时仍画到中间标签页；`fig.show(...)` / `plot_on_figure(...)` 最终也
调用这个 `plot`，所以同样会被重定向。

⚠️ **参数表由入口函数签名自动生成**（`demo_opts.load_demo`）：默认值只有签名一个来源，
界面不再维护第二份清单。界面仍会把值**显式**传给入口函数。

⚠️ 参数界面**会写** `gui_restore`（`gui.show_demo_view('<相对路径>')`）：2026-11-10 按用户
要求改为**重启后自动恢复**；右侧栏的示例面板**也**设（`gui.show_demo()`），两者各自恢复。

⚠️ 这个界面 2026-11-08 从外部项目 `igg-hydrate-works/teaching` 迁入，内核改用
`zmlx.demos` 里的脚本，本包**不依赖** `teaching`（它移除后本页照常可用）。

---

## 通用参数编辑器（`ParamEdit`）

`param_edit.py` 是一个与具体算例无关的参数编辑控件：给一份「参数定义 dict」，
它画出一张表单，再把用户编辑后的值收成一个 dict。新界面只要写参数表，不必再手摆
`QFormLayout`、逐个读值。

```python
from zmlx.scen.demo_center.param_edit import ParamEdit

edit = ParamEdit()
edit.setup({
    'dt': dict(default=1e4, type='float', unit='s', label='时间步长',
               desc='越大越容易振荡', range=(0.0, None)),
    'n_step': dict(default=20, type='int', range=(1, 100000), label='步数'),
    'explicit': dict(default=True, type='bool', label='显式格式'),
})
edit.sig_changed.connect(preview)   # 用户改任一参数；set_data / setup 不发
params = edit.get_data()            # 非法输入抛 ValueError；tolerant=True 取最后合法值
```

完整的定义格式、类型 / 样式对照表在 `param_edit.py` 的**模块文档**里（唯一来源，这里不复制）。

⚠️ 它目前住在 `demo_center`（这是它第一个使用场景），但**不依赖本包任何东西**；
等别的包也要用时，整体搬到 `zmlx/ui/widgets/editors/param_edit.py` 即可。

---

## 自动参数表（`get_demo_opts`）

`demo_opts.py` 的 `get_demo_opts(filename)` 从 demo 的**入口函数**直接推导参数表 ——
**demo 不需要写 options**：

⚠️ **前置条件**：demo 顶部必须声明 `# ** has_option = True`。没有这个标记时
`get_demo_opts` **返回 `None` 且不会 import**（脚本型 demo 不会被误执行）；调用方应回退到
「只打开脚本」。声明了但入口函数没有可生成的参数时返回 `{}`。

- 入口：`# ** entry = 'main'`（可省略，默认就是 `main`）；
- 参数：`inspect.signature` 的「名字 + 默认值」；类型由默认值推断（bool / int / float /
  str / 二元组 → int_range / float_range）；
- 描述：docstring 的 `Args:` 段（Google 风格，支持 `name (type): 说明` 与续行）；
- 跳过：`*args` / `**kwargs`、必填参数（无默认值）、默认值是 `None` / 可调用对象 /
  其它非标量的（跳过 = 不传，用内核默认值）。

**显示信息（可选）**：入口函数 docstring 里可以再加一个 `Options:` 段，补中文标签 /
单位 / 分组 / 范围，或把展示类参数藏掉；不写就回退到「参数名 + `Args:` 描述」：

```
Options:
    dt: label=时间步长 dt; unit=s; group=时间推进
    explicit: label=显式格式; group=求解格式
    color0: hide
```

每行 `参数名: key=value; key=value`；key 可用 `label` / `unit` / `group` / `desc` /
`range`（`0~1e9`）/ `style` / `step` / `decimals` / `readonly` / `must_exist` / `mode` /
`type`；单独写 `hide` 把该参数从表单里去掉。**不要**写 `default`（默认值一律来自签名）；
`type` 可写，用来覆盖自动推测的类型（例如 `n=0` 实际要浮点 → `type=float`）。

```python
from zmlx.scen.demo_center.demo_opts import get_demo_opts, load_demo

opts = get_demo_opts('flow_1ph/two_cells.py')   # 11 项（Options 段生效）
case = load_demo('flow_1ph/two_cells.py')       # DemoCase：options / entry / sketch / hint / caption
edit = ParamEdit(spec=opts)
```

`filename` 接受相对 `zmlx/demos` 的路径、绝对路径，或**唯一**的裸文件名。

`load_demo` 在参数表之外还按**约定**找两个可选钩子（缺省函数名，元数据可改名，写
`None` 可关闭）：

```python
def draw_sketch(options):      # 返回 on_figure(fig)，供 MatplotWidget 画示意图
    ...

def hint(options):             # 返回一行随参数变化的提示
    ...
```

⚠️ 调用它会 **import** 那个 demo（顶层代码会执行）：只在打开界面时调用，不要在插件加载 /
扫描阶段调用；demo 要「import 安全」（入口在 `if __name__ == '__main__'` 下）。

---

## 文件

| 文件 | 职责 |
|---|---|
| `zml_plugin.py` | 插件入口：注册 `show_demo` / `show_demo_view` / `has_demo_view`，挂「帮助 → 示例」；**默认启用** |
| `demo_view.py` | 右侧栏示例面板 + `show_demo()`：列表 / 说明 / 运行 / 打开界面 / 打开代码 / 打开目录 |
| `cases.py` | 参数界面登记：`has_view` / `get_case` 读 demo 文件的 `# ** has_option` / `caption` / `icon` / `tip` |
| `demo_param_view.py` | `DemoParamView` + `show_demo_view(file)` / `demo_plot(file, ...)`：通用参数界面与结果绘图；`get_demo_view(file)` 是内部查找（不注册命令） |
| `param_edit.py` | `ParamEdit`：通用参数编辑控件（定义 dict → 表单 → 值 dict），不绑定算例 |
| `demo_opts.py` | `get_demo_opts` / `load_demo`：自动参数表 + 可选 `draw_sketch` / `hint` 钩子 |
| `__init__.py` | 包说明（不导出任何东西） |
| `AGENTS.md` | 给 demo 作者 / AI 的规范：`has_option` / `Options:` / 钩子 / 验收 |

依赖方向：`scen`（第 5 层）→ `ui` / `demos` / `algs`。示例脚本**不知道**本页存在。

---

## 自测

```bash
python zmlx/scen/demo_center/demo_view.py       # 单独开一个窄窗口（示例面板）
python zmlx/scen/demo_center/demo_param_view.py   # 通用参数界面自测（two_cells 样板）
python zmlx/scen/demo_center/param_edit.py  # 通用参数编辑器自测（覆盖全部类型 / 样式）
python zmlx/scen/demo_center/demo_opts.py   # 自动参数表自测（解析真实 demo）
python -m zmlx.ui.plugins._alg              # 插件机制自检（不需要 Qt）
```

⚠️ 界面自测要用带 PyQt6 的解释器（本机惯例：`D:\WinPython\WPy64-31320\python\python.exe`）。
