# gui 常用接口（精选）

> 面向**外部插件、用户脚本与 AI 代理**：只列外部最常用的 `gui.*`（约 40 条），**不是全量**。
> 全量 110+ 条是运行时拼出来的：**无界面**用 `python -m zmlx gui_api`（静态扫描源码，见 §9），
> **有界面**用 `gui.list_all()`。**说明的唯一真相是源码里的 docstring**（`inspect.getdoc`
> 读到的就是它）；界面里的「帮助 → 开发 → GUI 接口」（`gui.show_api_doc()`）只是它的一层
> 图形化渲染，**不是必须打开的入口**。
>
> 入选标准：外部会调用、且**命令名发布后不能再改**。`show_xxx` 这类页面命令属于界面自己，
> 不收录。整理：2026-12-12。

## 0. 只有两层，别越界

```python
from zmlx.ui import gui        # ✅ 外部只 import 这一个
```

`zmlx/ui/__init__.py` 对外只给这 11 个接口名：`gui`、`add_action`、`break_point`、`gui_exec`、
`information`、`open_gui`、`open_gui_without_setup`、`plot`、`progress`、`question`、
`show_attrs`（另有 `get_path` 指向本包目录）。**不要** `import zmlx.ui.main`、也不要
`from zmlx.ui.gui_buffer import ...` —— 子模块不是接口。

⚠️ **同名命令与模块级函数，无头行为可能不同**：`gui.xxx(...)` 只是**派发**，没有界面时直接
返回 `None`；模块级函数（`plot` / `question` / `progress` / `show_attrs` / `information`）
自带无头处理（存文件 / 问终端 / 静默）。要「有界面用界面、没界面存文件 / 问终端」，
用**模块级**的那个。

## 1. 怎么在后台线程 / 回调里动界面

| 想要 | 用什么 | 在哪执行 | 同步 | 拿得到结果 |
|---|---|---|---|---|
| 调命令表里的命令 | `gui.xxx(...)` | GUI 线程 | ✅ 阻塞等待 | ✅ |
| 执行**任意** callable | `gui.call(func, ...)` | GUI 线程 | ✅ | ✅ 异常也带回调用者 |
| 跑**长任务**（可暂停 / 停止） | `gui.start(func, post_task=...)` | 控制台线程 | ❌ 立刻返回 | 结果在 `Console.result` |
| 只是「稍后再跑一下」 | `gui.add_task(func)` | GUI 线程 | ❌ | ❌ 异常只打印 |

⚠️ **不要 `gui.get().xxx()`**：`gui.xxx` 的属性访问本身就是派发层。
`gui.get()` 拿到 `GuiApi` 再调方法 = 绕过派发，后台线程里没有任何保证。

⚠️ **名字不在命令表里**时抛 `RuntimeError: gui function <name> not found` —— 先用
`gui.list_all()` 确认，别把拼写错误当成「环境问题」。

⚠️ **`gui.start` 是单槽位**：控制台忙时请求被**直接丢弃**（只响一声，不抛异常）。
调用前先判 `gui.is_running()`，忙就明确告诉用户。

## 2. 启动与判断

| 命令 | 用途 | 要点 |
|---|---|---|
| `gui.execute(main, close_after_done=False)` | 启动 GUI 并运行 `main` | **只能**写在 `if __name__ == '__main__'` 里 |
| `gui.exists()` | 当前有没有界面 | 无头 = `False` |
| `gui.close()` | 关闭主窗口 | 整个程序随之结束 |
| `gui.window()` | 主窗口对象（`MainWindow`） | 全仓唯一 `mark_direct`；别拿它绕 `gui` |
| `gui.in_dark_mode()` | 当前是否暗色模式 | 无头返回 `None`（当作 `False`） |

## 3. 运行控制与反馈

| 命令 | 用途 | 要点 |
|---|---|---|
| `gui.break_point()` | 暂停 / 停止的**唯一生效点** | 长循环里必须放；GUI 线程直接通过，不会自锁 |
| `gui.is_running()` / `gui.is_paused()` | 控制台状态 | |
| `gui.set_paused(True/False)` | 暂停 / 继续 | 等价于点工具栏按钮 |
| `gui.progress(label, val_range, value)` | 右侧控制台的进度条 | 无头 no-op |
| `gui.show_attrs(**attrs)` | 动态变量表（模块级 `show_attrs(clear=False, **attrs)` 多一个 `clear`） | 无头 no-op |
| `gui.status(text)` | 状态栏一行（= `show_status`） | 无头无效果 |

## 4. 对话框（`GuiApi` 标准命令，稳定）

| 命令 | 返回 |
|---|---|
| `gui.information(标题, 内容)` | 无 |
| `gui.warning(标题, 内容)` | 用户点的按钮（`StandardButton`） |
| `gui.question(内容)` | `bool`；**无头返回 `None`**（模块级 `question` 才退化成终端 `input`） |
| `gui.get_text` / `get_double` / `get_int` / `get_item` | 用户输入 |
| `gui.get_multi_line_text` | 多行文本 |
| `gui.get_open_file_name` / `get_save_file_name` / `get_existing_directory` | 路径（取消时是空串或 `None`） |

⚠️ 除 `question` 外，这些在无头下都返回 `None` —— 调用方必须能处理，不要 `len(...)` 直接用。

## 5. 插件装配（加载期只接线，不干活）

| 命令 | 用途 | 要点 |
|---|---|---|
| `gui.add_action(menu, text, slot, icon=None, name=None, overwrite=True)` | 加菜单项 | `menu` 每级标题必须与别处**逐字一致**；`text='---'` 是分隔线；插件里显式写 `overwrite=False`（只挂一次） |
| `gui.add_func(name, func)` | 注册命令 | 别与 `MainWindow` 公开方法撞名；**名字发布后不能改** |
| `gui.get_func(name)` / `gui.list_all()` | 按名取 / 列全部 | 无头返回 `None`（没有命令表） |
| `gui.get_widget(the_type, caption, oper=None, init=None, icon=None)` | 打开 / 复用标签页 | 同「类型 + 标题」才复用；`oper` **每次都跑** |
| `gui.add_file_handler(desc, exts, func)` | 注册文件类型 | 之后 `gui.open_file` 才能分派到它 |
| `gui.get_current_widget()` / `gui.count_tabs()` | 当前页 / 页数 | |

⚠️ `gui.reg_file_type(...)` / `gui.edit_in_tab(...)` **也在命令表里**（`__init_gui_api` 注册），
函数本体在 `zmlx.ui.alg`；`reg_file_type` 是「保存 / 新建 / 编辑器一起配」的完整版。

## 6. 打开与展示

| 命令 | 用途 |
|---|---|
| `gui.plot(on_figure, caption=...)` | 打开一个绘图标签页（**只在有界面时有效**） |
| `plot(on_figure, caption=...)` | 模块级同名函数：有界面开页 / 无头存 PNG —— **脚本用这个** |
| `gui.open_file(path)` | 按扩展名分派给注册过的处理器（`.py` 走代码编辑器） |
| `gui.open_image` / `open_code` / `open_url` / `open_md` | 打开图片 / 代码 / 网址 / Markdown |
| `gui.get_console()` | `Console` 对象（管理内核线程）；一般不用 |

⚠️ **`gui.plot` 在无头模式下什么都不做**（没有命令表）。要「GUI 开页、无头存图」，用
`from zmlx.ui import plot` 那个模块级函数。

## 7. 无头模式（`--no-gui`）速查

| 调用 | 行为 |
|---|---|
| `gui.execute(main)` | 直接执行 `main()` |
| `break_point` / `progress` / `show_attrs` / `status` | 无效果 |
| `add_action` / `add_func` | 无效果（没有命令表） |
| `call` / `add_task` / `start` | **就地执行** |
| `plot`（模块级） | 存 PNG，不弹窗 |
| `question`（模块级） | 终端 `input('y'/'Y')` |
| `list_all` / `get_func` / `information` | 返回 `None` |

## 8. 五条硬规则

1. 只用 `gui.xxx(...)`，不写 `gui.get().xxx()`。
2. `gui.mark_direct` 默认别用 —— 它取消的正是「派发到 GUI 线程」；目前只有 `window` 符合条件。
3. 命令名**发布后不能改**：标签页状态里存的是 `gui.show_xxx()` 原文，重启按原文重放。
4. 加载期只接线（`add_action` / `add_func`），不扫盘、不建控件、不联网。
5. 长任务单槽位：`gui.start` 前先判 `gui.is_running()`；并发短任务用
   `zmlx.ui.utils.thread_runner`，不要反复调 `gui.start`。

## 9. 查全量 / 查签名（有界面、无界面都能查）

**唯一真相是源码里的 docstring** —— GUI 页、`inspect`、`help()` 读到的都是同一份。

### 一条命令（无界面，推荐给 AI）

```bash
python -m zmlx gui_api                  # 全部命令：kind / 名字签名 / 摘要
python -m zmlx gui_api --json           # 结构化：名字 / 签名 / 摘要 / 来源
python -m zmlx gui_api --grep widget    # 按名字、签名、摘要过滤
```

静态扫描（AST 读源码，**不打开界面、不 import Qt**），和 `gui.list_all()` 同源：名字与
函数都从源码里取。⚠️ 动态注册（`add_func(变量, ...)`、f-string 名字）扫不到，输出会写明
「另有 N 处」；完整说明仍以 docstring 为准。

### 有界面时

```python
import inspect

from zmlx.ui import gui

names = gui.list_all()                     # 全部命令名（已排序）
f = gui.get_func('plot')                   # 按名字取；不存在返回 None
print(inspect.signature(f))                # 真实签名
print(inspect.getdoc(f))                   # 参数 / 返回值 / 说明 / 用例
```

也可以打开「帮助 → 开发 → GUI 接口」（`gui.show_api_doc()`）：分组、搜索、双击复制 ——
它只是上面那份 docstring 的图形化渲染，不是另一份数据。

### 无界面 / 只想读代码时

⚠️ `gui.list_all()` / `gui.get_func()` 在无头下返回 `None`（命令表随界面存在），别在脚本里
靠它们枚举；`dir(gui)` 也看不到命令（都是 `__getattr__` 动态生成的）。命令的定义都在源码里：

| 想看什么 | 去哪读 |
|---|---|
| `MainWindow` 的公开方法（绝大多数 `gui.xxx` 的来源，自动注册） | `zmlx/ui/main.py` 的 `class MainWindow`：搜 `^    def [a-z]` |
| 标准对话框（`information` / `question` / `get_*`） | `zmlx/ui/utils/gui_api.py` 的 `get_standard` |
| `GuiBuffer` 自带的方法（`call` / `start` / `add_task` / `exists`） | `zmlx/ui/gui_buffer.py` |
| 插件 / setup 注册的命令 | 全仓搜 `add_func(`，第一个字符串参数就是命令名 |

```bash
grep -n "^    def [a-z]" zmlx/ui/main.py     # 全部 MainWindow 命令
grep -n "def get_widget" zmlx/ui/main.py     # 单条：签名 + docstring 就在下面
```

命令名是稳定的（发布后不能改），所以这份「名字 → 文件」的对应关系不会随版本漂移。

---

> 维护：只在「外部会用 + 名字已发布」的命令增删时改本文件；具体说明**不要抄过来**，
> 抄了就会与 docstring 脱节。
