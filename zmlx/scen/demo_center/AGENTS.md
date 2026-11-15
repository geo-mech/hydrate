# AGENTS.md

**`zmlx/scen/demo_center/`（示例中心）的唯一规范来源。** 上承 `projects/zml/AGENTS.md` 与
[`zmlx/demos/AGENTS.md`](../../demos/AGENTS.md)；冲突时以本文件为准。

## 0. 这份文件回答什么

用户对你说「**给 `xxx.py` 适配示例中心 / 配一个参数界面 / 接进 demo_center**」时，
**你只需要改那一个 demo 文件**，本目录的代码**一行都不要改**。

一个 demo 要自动获得界面，要求它自己提供两样东西：

| 提供什么 | 在哪 | 作用 |
|---|---|---|
| **入口函数的签名** | 默认 `def main(...)` | 每个「有默认值的标量参数」= 表单里一行 |
| **`# ** has_option = True`** | 文件顶部注释 | 示例面板上出现「打开界面」按钮；没它一律不建界面 |

再可选加：`# ** caption / icon / tip`、入口函数 docstring 的 `Args:` / `Options:` 段、
`draw_sketch(options)` / `hint(options)` 两个钩子。

接线是**运行时读文件**做的：面板「打开界面」按钮 → `cases.has_view()`（读 `# ** has_option`）→
`demo_param_view.show_demo_view(file)` → `demo_opts.load_demo()`（读元数据 + **import** demo +
读签名）。全部界面共用一条命令：`gui.show_demo_view('<相对 zmlx/demos 的路径>')`。
绘图可以用 `gui.demo_plot('<路径>', kernel, ...)`：参数同 `gui.plot`，界面已打开时画在它
自己的标签页里（与「脚本 / 示意图」并列），没打开则退回 `gui.plot`（内部用
`demo_param_view.get_demo_view` 查找已打开的界面，不注册成 gui 命令）。

⚠️ **不要**为本目录新增「按示例注册的命令」（诸如 `gui.show_demo_xxx()`）：v1.9.34 已删除
`cases.COMMANDS`，理由见 `cases.py` 模块文档。也不要往 `cases.py` 加任何示例名/标题/图标。

---

## 1. 前提条件（不满足就先补，别硬上）

| 前提 | 为什么 | 检查 |
|---|---|---|
| 文件在 `zmlx/demos/` 下 | 示例面板只扫这个目录 | 相对路径如 `flow_1ph/diffusion1.py` |
| 顶部有 `# ** desc = '...'` | 没有 desc 的文件**根本不会出现在示例列表里**（`list_demo_files` 过滤） | `python -c "from zmlx.demos import list_demo_files; ..."` |
| 模块 **import 安全** | `load_demo` 会真 import 它（顶层代码会执行） | 顶层只有 import + 定义；入口在 `if __name__ == '__main__'` 下 |
| 入口函数**可无参调用** | `python xxx.py` 要照旧跑默认参数 | `main()` 能跑 |
| 入口函数的参数**都有默认值** | 无默认值推不出类型，不会进表单 | 见 §3 |

⚠️ `has_option = True` 等于作者承诺「本模块 import 安全」。脚本型 demo（没有 `main`、顶层就
开始算）**不要**声明它 —— 没有标记时界面会退化成「只打开脚本」，这是设计好的安全网。

---

## 2. 顶部元数据：`# **` 注释行

写法是**注释**，每行 `# ** 名字 = 值`，值必须是 **Python 字面量**（字符串要引号）：

```python
# ** desc = '单相渗流+盐度分子扩散：中心高盐区在浓度梯度下 Fick 扩散'
# ** highlight = '#4575b4'
# ** has_option = True
# ** caption = '盐度扩散：中心高盐区'
# ** icon = 'matplotlib'
# ** tip = '填参数后计算：中心高盐区的盐度向四周扩散'
```

| 名字 | 必需 | 缺省 | 作用 |
|---|---|---|---|
| `desc` | **是** | —— | 示例面板里的一句话说明；没它不进列表面板 |
| `has_option` | **是**（要界面时） | `False` | 有没有参数界面 |
| `caption` | 否 | `desc` 首行（>40 字截断）/ 文件名 | 标签页标题 |
| `icon` | 否 | `'matplotlib'` | 标签页图标，取 `zmlx/ui/data/zml_icons/` 里的**文件名（不带扩展名）**；写错**不崩**，只是没图标。常用：`matplotlib` / `demo` / `python` / `info` |
| `tip` | 否 | 无 | 标签页的悬停提示（**不是**面板按钮的提示，按钮提示是固定的） |
| `entry` | 否 | `'main'` | 入口函数名；改名才需要写 |
| `sketch` | 否 | `'draw_sketch'` | 示意图钩子的函数名；写 `None` 关闭 |
| `hint` | 否 | `'hint'` | 提示钩子的函数名；写 `None` 关闭 |
| `highlight` | 否 | —— | **「帮助 → 示例」**（右侧栏面板）的名称高亮色，与本界面无关，但**别删** |

⚠️ 所有 `# **` 行会被**先拼接、再整体 `exec` 一次**（`code_config`），所以：
- 多行字符串可以用隐式拼接：`# ** desc = 'a' 'b'`；
- 不要写需要上下文的表达式（引用模块里别的名字会失败，异常只打印不抛）。

---

## 3. `main` 的签名就是参数表

`demo_opts._spec_of()` 用 `inspect.signature` 生成参数表 —— **默认值只有签名这一个来源**，
界面不保存第二份。

### 3.1 哪些参数会进表单

| 参数形态 | 结果 |
|---|---|
| `x=1` → `int` / `x=1.0` → `float` / `flag=True` → `bool` / `s='a'` → `str` | ✅ 进表单 |
| `rng=(1, 5)` → `int_range` / `(0.0, 1.0)` → `float_range`（**只支持二元组**） | ✅ 进表单 |
| 关键字-only（`def main(*, x=1)`） | ✅ 进表单 |
| **必填**（无默认值，`def main(x)`） | ❌ 跳过（推不出类型） |
| 默认值是 `None`（`folder=None`） | ❌ 跳过（= 不传，用别的默认） |
| 默认值是可调用对象（`logger=print`） | ❌ 跳过 |
| 默认值是其它非标量（dict / list / 3 元组 / 自定义对象） | ❌ 跳过 |
| `*args` / `**kwargs` | ❌ 跳过 |

⏭ **跳过的含义是「界面不传它，用函数自己的默认值」**，不是报错。

### 3.2 硬性要求

1. **默认值必须保持 demo 原来的行为**。这次改造是「把写死的常量提到签名里」，**不是**顺手改
   物理参数 —— 默认值与改前逐项一致，`main()` 无参调用仍然跑出原来的结果。
2. **参数要有中文 `Args:` 说明**（含单位），否则表单里只有英文参数名。
3. **命名用 snake_case**，并与 zmlx 惯例一致（`p_init` / `s0` / `dt` / `cfl` / `show_every` …）。
4. **不要只在函数体里留魔法数字**：能反复调的（网格、物性、边界、步长、产物间隔）都提成参数。
5. ⚠️ **不要为了「凑参数」硬塞**：判据是「这个 demo 有值得反复调的量」。
6. **`logger` 约定**：签名里带 `logger=print` 时，界面调用会传 `logger=None`（它有自己的状态行）。
   所以打印一律写成：

   ```python
   if logger is not None:
       logger(f'step = {step}/{step_max}, dt = {time2str(dt)}')
   ```

7. **入参要校验**：界面虽然限制了范围，脚本仍可能直接调，所以用 `raise ValueError(...)`
   （**不要** `assert`，`-O` 会剥掉）。
8. 界面按**签名顺序**排列参数，再按 `group` 分节。

### 3.3 最小模板

```python
# ** desc = '一句话说明这个算例'
# ** has_option = True
# ** caption = '标签页标题'

from zmlx import *


def main(jx=50, jz=50, perm=1.0e-14, step_max=100, logger=print):
    """主函数：……

    Args:
        jx: x 方向网格数。
        jz: z 方向网格数。
        perm: 渗透率，m²。
        step_max: 总步数。
        logger: 打印函数，传 None 则不打印（参数界面就是这么调的）。

    Options:
        jx: label=x 网格数; group=网格; range=10~400
        jz: label=z 网格数; group=网格; range=10~400
        perm: label=渗透率; unit=m²; group=物性; style=log; range=1e-18~1e-12
        step_max: label=总步数; group=求解控制; range=1~10000
    """
    ...


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
```

---

## 4. `Args:` 段：参数的说明

Google 风格，`demo_opts._parse_args` 解析：

```python
Args:
    jx: x 方向网格数。
    perm: 渗透率，m²。
    obs_r (float): 障碍半径，m（也可以带类型注解，会被忽略）。
```

- 支持 `name: 说明`、`name (type): 说明`、续行（不以 `name:` 开头的行并进上一条）；
- 遇到**首字母大写、以冒号结尾**的独立行（`Returns:` / `Raises:` / `Options:` / `Examples:`）
  **停止**。所以段落顺序建议：`Args:` → `Options:` → `Raises:`；
- ⚠️ 说明文字里**不要**出现「单独一行、形如 `Note:`」的东西，会被当成段落结束。

---

## 5. `Options:` 段：显示信息（列宽 / 单位 / 分组 / 范围 / 样式）

**只描述「怎么显示」，不重复默认值和类型**。语法：每行 `参数名: key=value; key=value`。

```
Options:
    dt: label=时间步长; unit=s; group=时间推进; style=log; range=1e-3~1e6
    explicit: label=显式格式; group=求解格式
    color0: hide
```

### 5.1 可用 key

| key | 说明 | 示例 |
|---|---|---|
| `label` | 中文标签（不写就是参数名） | `label=扩散系数` |
| `unit` | 单位，显示在标签右侧 | `unit=m²/s` / `unit=Pa·s` / `unit=步` |
| `group` | 分组标题（表单分节）；不写就归到无标题的一组 | `group=物性` |
| `desc` | 覆盖 `Args:` 里的说明 | `desc=越大越慢` |
| `range` | 取值范围，见 §5.2 | `range=1e-18~1e-12` |
| `style` | 控件样式，见 §5.3 | `style=log` |
| `step` | 数字框单步（int / float） | `step=0.1` |
| `decimals` | 小数位（float，0~15）；不写按默认值与范围自动推 | `decimals=3` |
| `readonly` | 只读展示（能选中复制，不能改） | `readonly=true` |
| `must_exist` | 路径必须存在（**只对 `path` / `dir`**，其它类型忽略） | `must_exist=true` |
| `mode` | `'open'` / `'save'`（**只对 `path`**） | `mode=save` |
| `type` | 覆盖自动推断的类型（默认值仍来自签名） | `type=float` |
| `hide` | 单独写（或 `hide=true`）：从表单里去掉 | `color0: hide` |

⚠️ **禁止写 `default`**：默认值一律来自函数签名（写了会被当成未知字段直接 `ValueError`）。

### 5.2 `range` 写法

```python
range=0~1e9        # 上下界
range=0~           # 只有下界（end 留空 = 无界）
range=0, 1e9       # 也接受逗号
range=(0, 1.0)     # 也接受这种
```

- ⚠️ **默认值必须落在 `range` 内**，否则**打开界面时**抛
  `ValueError: 参数 'x'：默认值 500 大于上界 10`（`load_demo` 阶段不报，报在 `ParamEdit`）；
- `style=log` / `style=slider` **必须给完整的两端**，且 `log` 的下界必须 > 0。

### 5.3 `style` 与类型对照

| 类型 | 可用 style | **不写 style 时**（`ParamEdit.auto_style`） |
|---|---|---|
| `bool` | `check` / `toggle` / `combo` | `check` |
| `int` | `spin` / `line` / `slider` | 值域/默认值在 32 位整数内 → `spin`，否则 `line` |
| `float` | `line` / `spin` / `slider` / `log` | 只有「两端齐全、`0 ≤ lo < hi < 1e9`、跨度 ≤ 1e6」才用 `spin`，否则 `line`（1e-18 这种跨度一律文本框，推荐显式写 `style=log`） |
| `str` | `line` / `text`（多行） | `line` |
| `path` / `dir` | `line` / `button` | `line` |
| `int_range` / `float_range` | `two_spins` / `two_lines` | 见 32 位规则 |

⚠️ **`group` 缺省的参数排在最前面**（无边框的普通容器），其余分组按**首次出现的顺序**排列。

⚠️ **`combo` 目前不可用**：它需要 `choices`，而 `Options:` 段没有 `choices` 这个 key
（`demo_opts._OPTION_KEYS` 里没有），写了会报 `combo 样式必须给 choices`。
需要下拉框时只能改 `demo_opts`（那是本包的功能扩展，不是 demo 的事）。

⚠️ `int` + `spin` 的数值必须在 32 位整数范围内，超了改用 `line`。

---

## 6. 两个可选钩子

函数名就是约定（可被 `# ** sketch = 'xxx'` / `# ** hint = 'xxx'` 改名，写 `None` 关闭）。
**没有就不显示对应区域**；界面会 `try/except` 包住它们，抛异常只在状态行提示，不会崩。

### 6.1 `draw_sketch(options) -> on_figure(fig)`

画**模型示意**（区域尺寸 / 边界 / 障碍 / 网格数），**不做任何计算**：

```python
def draw_sketch(options):
    """画出模型设置示意图.

    Args:
        options: 当前参数（键是 main 的参数名，值是用户填的值）。

    Returns:
        callable: on_figure(fig)，由 MatplotWidget 调用。
    """
    def on_figure(fig):
        from matplotlib.patches import Circle, Rectangle
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        ax.set_title('模型示意（点「开始计算」查看结果）')
        ax.axis('off')
        ax.add_patch(Rectangle((0, 0), options['jx'], options['jy'], fill=False))
        ...

    return on_figure
```

- **必须自己 `fig.clear()` + 新建 axes**（画布会复用）；
- 只用 `options` 里的值，**不要**建模型 / 迭代 / 读大文件（参数一改就重画，防抖 120 ms）；
- 中文字体由 zmlx 统一配置，直接写中文即可。

### 6.2 `hint(options) -> str`

一行随参数变化的提示（临界步长、分辨率、占比、量级估计……）：

```python
def hint(options):
    """返回一行提示；参数非法时返回空串（不要抛异常）."""
    dt = float(options['dt'])
    if dt <= 0:
        return ''
    return f'当前 dt = {dt:g} s；网格 Fourier 数 ≈ {1e-9 * dt:.1e}'
```

- 返回 `str`；返回空串表示不显示；
- **不要在里面做重活**（每次改参数都会调）；
- 参数可能来自「输入到一半」的半成品，**要么容错、要么返回空串**。

---

## 7. 界面里点「开始计算」之后发生什么

1. 界面取表单的**全部**参数，**按关键字**调用入口函数：`entry(**params)`；
2. 若入口签名里有 `logger`，自动补 `logger=None`；
3. 调用跑在**控制台线程**（`gui.start`），所以 demo 里：
   - `gui.progress(...)` / `gui.break_point()` 可照常调（无界面时自动 no-op）；
   - **不要**直接碰 Qt 控件；要画图就用 `plot(...)` / `fig.show(...)`；
   - `print` 是安全的（会进右侧「控制台」标签）。
4. **结果图默认就画在参数界面里**：点「开始计算」后，界面会备份 `gui.plot` 并临时换成
   `demo_plot(当前 demo 文件)`，运行结束（`post_task`）或任务被拒绝 / 启动失败
   （`on_cleanup`）时恢复。所以 demo 里原有的
   `plot(on_figure, caption='...')` 不用改，结果图会自动成为参数界面右侧**可关闭**的标签页。
   直接跑脚本 / 界面没打开时，`plot(...)` 仍画到中间标签页；`fig.show(...)` /
   `plot_on_figure(...)` 最终也调用这个 `plot`，所以同样会被重定向。
   同一 `caption` 会复用同一页（动画/多次刷新就用固定 `caption`，需要清空时加 `clear=True`）。
5. ⚠️ **不再有 `gui.plot_on_current`**（`plot_service.py` 已删）；要显式指定画进参数界面，
   也可以直接调 `gui.demo_plot(__file__, ...)`。

---

## 8. 改完怎么验（四步，都要做）

```bash
# 1) 元数据与参数表：能否读出来、caption 对不对
python -c "
import sys; sys.path.insert(0, '.')
from zmlx.scen.demo_center.demo_opts import load_demo
c = load_demo('flow_1ph/你的文件.py')
print(c.caption, c.entry_name, len(c.options), c.sketch is not None, c.hint is not None)
for k, v in c.options.items():
    print('%-12s %-6s default=%-10r group=%r range=%r style=%r' %
          (k, v['type'], v['default'], v.get('group'), v.get('range'), v.get('style')))
"

# 2) 表单校验（range / style / 默认值越界都在这一步暴露）
python -c "
import sys; sys.path.insert(0, '.')
from zmlx.scen.demo_center.param_edit import _Spec
from zmlx.scen.demo_center.demo_opts import get_demo_opts
_Spec.normalize(get_demo_opts('flow_1ph/你的文件.py')); print('spec OK')
"

# 3) 真建一次界面（无头，不需要显示器）：参数控件数应等于 load_demo 的参数个数
set QT_QPA_PLATFORM=offscreen
python -c "
import sys; sys.path.insert(0, '.')
from zmlx.ui.pyqt import QtWidgets
from zmlx.scen.demo_center.demo_param_view import DemoParamView
app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
w = DemoParamView('flow_1ph/你的文件.py')
print([w._tabs.tabText(i) for i in range(w._tabs.count())], len(w._form._fields))
"

# 4) 按界面的调用方式跑一遍（参数全传 + logger=None），确认能算
python -c "
import sys; sys.path.insert(0, '.')
from zmlx.scen.demo_center.demo_opts import load_demo
case = load_demo('flow_1ph/你的文件.py')
args = {k: v['default'] for k, v in case.options.items()}
args.update(jx=8, jz=8, step_max=2)   # 用小算例，别跑全套
case.entry(**args); print('run OK')
"
```

另外两条硬检查：

- `git status --short` **只应有那一个 demo 文件**（`M`）—— 出现 `demo_center/` 下任何文件
  就是走错路了；
- 面板上要有「打开界面」：`python -c "from zmlx.scen.demo_center.cases import has_view; print(has_view('flow_1ph/你的文件.py'))"` → `True`。

⚠️ **验证脚本不要留在仓库里**（放系统临时目录）。⚠️ **不要跑 demo 批量测试** —— 那是独立的
「测试」流程（`zmlx/demos/test_all_demos.py`，十几分钟起），不属于适配界面。

⚠️ 改完 demo 后如果程序**已经开着**：新增/改名的参数不会立刻反映到已打开的界面 ——
包内 demo 是按模块名 `import` 的，`sys.modules` 里是旧模块对象（`caption`/`icon`/`tip` 是
重新读文件的，参数表不是）。**重启程序**（或新开一次界面）再验。

---

## 9. 明确禁止

| ❌ 不要 | 为什么 |
|---|---|
| 改 `cases.py` / `demo_view.py` / `demo_param_view.py` / `demo_opts.py` / `param_edit.py` | demo 侧信息已经全从文件读；改这些等于把配置抄回代码（v1.9.34 刚清掉） |
| 在 `cases.py` 里登记示例 / 加 `gui.show_demo_xxx()` 命令 | 统一入口是 `gui.show_demo_view(file)` |
| 在 demo 里 `import zmlx.scen.demo_center` | 依赖方向永远 `scen` → `demos`，反向会成环 |
| 改默认值「顺手调好看」 | 默认值 = demo 原来的行为，也是脚本直跑的行为 |
| 用 `assert` 校验参数 | `-O` 会剥掉；用 `raise ValueError` |
| 在模块顶层跑计算 / 建模型 | `load_demo` 会 import 它 |
| 写 `Options: ... default=...` | 默认值只有签名一个来源；写了直接报错 |

---

## 10. 参考样例（照着抄）

| 想学什么 | 看哪个 demo |
|---|---|
| 最简：网格 + 物性 + 步长，2 个示意图 | [`flow_1ph/diffusion1.py`](../../demos/flow_1ph/diffusion1.py)（15 参数 / 4 组 / sketch + hint） |
| 教学型：怎么把「稳定性临界值」讲进 hint | [`flow_1ph/two_cells.py`](../../demos/flow_1ph/two_cells.py)（11 参数） |
| 有几何示意的 sketch（圆形障碍、绕流箭头） | [`flow_1ph/cylinder.py`](../../demos/flow_1ph/cylinder.py)（14 参数 / 5 组） |
| 边界 + 密度异常 + 示意图 | [`flow_1ph/convection.py`](../../demos/flow_1ph/convection.py)（14 参数） |

---

## 11. 常见报错 → 原因

| 报错 | 原因 / 改法 |
|---|---|
| `Options 段里的参数 xxx 不在自动生成的参数表里` | 给「必填 / `None` / 可调用 / 非标量」参数写了 Options（它们没进表单）。要么给它一个标量默认值，要么删掉那行 |
| `Options 段的 'x' 有未知字段 'yyy'` | 用了 §5.1 之外的 key；注意 **没有** `default` / `choices` |
| `参数 'x'：默认值 500 大于上界 10` | 默认值不在 `range` 内（打开界面时才报） |
| `参数 'x'：log 样式要求下界 > 0` / `必须给完整的 range` | `style=log`/`slider` 要写 `range=1e-3~1e6` 这种两端齐全、下界为正的 |
| `参数 'x'：combo 样式必须给 choices` | 见 §5.3：`combo` 目前不可用 |
| `demo ... 里找不到入口函数 'main'` | 入口名不是 `main` 却没写 `# ** entry = '...'` |
| `demo 的 sketch 指定了 'nope'，但模块里没有这个可调用对象` | `# ** sketch` / `# ** hint` 写错名字（写 `None` 才是关闭） |
| `导入 demo 模块失败：...（...）` | 顶层代码抛异常 / 缺依赖 —— 这个 demo **不是 import 安全**的 |
| 面板上没有「打开界面」按钮 | 缺 `# ** has_option = True`，或缺 `# ** desc`（后者连列表面板都不会有） |
| 表单里少了一项 / 只有英文名 | 该参数没有默认值（被跳过），或忘了写 `Args:` / `label` |

---

## 12. 收尾

适配完只产生**一个 demo 文件的改动**。提交按 `projects/zml/AGENTS.md` / `GIT.md` 走
（升 patch 版本号两处、写 `zmlx/data/CHANGELOG.md`、**永远不要 `git push`**）。
本目录的 `ReadMe.md` 面向**使用者**（怎么进界面、各部分是什么），`AGENTS.md`（本文件）面向
**作者 / AI**（怎么写 demo）；两者都不重复 `param_edit.py` 的模块文档 —— 参数定义的完整字段
表以那里为准。
