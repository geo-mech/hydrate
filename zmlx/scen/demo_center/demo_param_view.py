"""通用示例参数界面（``DemoParamView``）：给一个 demo 文件路径，自动搭出「参数 / 脚本 / 示意图」.

本控件**不针对任何具体算例** —— 它只依赖 demo 的界面配置（spec）和约定：

- **有 spec**（``zmlx/scen/demo_center/specs/<相对路径>.py``）或 demo 顶部声明
  ``# ** has_option = True``：二者至少满足一个，否则 :func:`load_demo` 返回 ``None``、
  :func:`show_demo_view` 回退到「只打开脚本」（且不会 import 该模块）；
- ``# ** entry = 'main'``：入口函数（可省，默认 ``main``）；
- ``# ** caption = '...'``：标签页标题（可省，默认 ``desc`` 首行 / 文件名）；
- ``# ** icon = '...'`` / ``# ** tip = '...'``：标签页图标（缺省 ``'matplotlib'``）与
  悬停提示（缺省无），由 :mod:`zmlx.scen.demo_center.cases` 读取；
- ``draw_sketch(options) -> on_figure``：可选的示意图（缺省函数名；``sketch = None`` 关闭）；
- ``hint(options) -> str``：可选的提示行（缺省函数名；``hint = None`` 关闭）。

参数表由 :func:`zmlx.scen.demo_center.demo_opts.load_demo` 从入口函数的签名 + docstring
自动生成；本控件只负责摆界面、起跑、关闭保护。

⚠️ **运行期间的 ``plot`` 会自动进本界面**：点「开始计算」时，本控件先备份
``gui.get_func('plot')``，临时把全局 ``plot`` 换成 :func:`demo_plot`（绑定当前 demo 文件），
在 ``post_task`` / ``on_cleanup`` 里恢复（后者保证被忙拒绝 / 启动失败时也恢复）。因此 demo 里原来的 ``plot(...)`` 不用改就会画成本界面的内部标签页
（``_tabs``，与「脚本 / 示意图」同一个 ``TabWidget``）；直接跑脚本 / 界面没打开时仍画到
中间标签页。``fig.show(...)`` / ``plot_on_figure(...)`` 最终也走这个 ``plot``，因此同样会被
重定向。本控件不实现 ``plot_on_figure``。

入口：命令 ``gui.show_demo_view('flow_1ph/two_cells.py')``；查询已经打开的界面用
:func:`get_demo_view(file)`（只查找、不创建，没有则返回 ``None``）；画结果图用
:func:`demo_plot(demo_file, kernel, ...)`（参数同 ``gui.plot``，多一个 demo 路径）。

⚠️ **支持重启后恢复**（2026-11-10 加）：打开的标签页会写 ``widget.gui_restore``，
内容形如 ``gui.show_demo_view('flow_1ph/two_cells.py')`` —— 关闭界面时
``MainWindow.__save_tabs`` 把它存进 ``tab_start_code.json``，下次启动按原文重放
（前提是「设置」里开着 ``restore_tabs``）。路径写的是**相对 ``zmlx/demos``** 的形式，
换安装位置也能对上。⚠️ 右侧栏的示例面板**也设** ``gui_restore``（``gui.show_demo()``，
见 ``demo_view.py``），两者是独立标签页、各自恢复。

Created by DeepSeek, 2026-11-09
Modified by DeepSeek, 2026-11-10: 加 ``widget.gui_restore`` —— 参数界面重启后自动恢复
    （按用户要求；此前刻意不设）。
Modified by DeepSeek, 2026-11-19: 模块文档改为「spec 优先、旧 has_option 兼容」；
    控件本身不感知配置来源（统一由 ``load_demo`` 合并）。
"""

import inspect
import os
import sys

if __name__ == '__main__':  # 直接运行本文件时，把仓库根目录加入搜索路径
    sys.path.insert(0, os.path.abspath(os.path.join(
        os.path.dirname(__file__), '..', '..', '..')))

from zmlx.scen.demo_center.demo_opts import load_demo, resolve_demo_path
from zmlx.scen.demo_center.param_edit import ParamEdit
from zmlx.system import read_text
from zmlx.ui.pyqt import QtCore, QtWidgets
from zmlx.ui.widgets.code_edit import CodeEdit
from zmlx.ui.widgets.tab_widget import TabWidget


class DemoParamView(QtWidgets.QWidget):
    """一个 demo 的通用参数界面.

    左侧是参数表单（:class:`ParamEdit`，参数表由 :func:`load_demo` 自动生成）+
    底部按钮，右侧是「脚本」与（有 ``draw_sketch`` 时才加的）「示意图」标签页，
    这两个不可关闭；运行 :func:`demo_plot` 时结果图作为**可关闭**的标签页加在这里。
    """

    def __init__(self, file, parent=None):
        """按 demo 文件搭出界面（不启动任何计算）.

        Args:
            file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。
            parent: Qt 父控件（通常由 ``gui.get_widget`` 传入标签容器）。

        Raises:
            ValueError: 文件不存在 / 没有界面配置（spec 或 ``has_option``）/ 入口函数不存在。

        Modified by DeepSeek, 2026-11-19: 错误消息改为「没有界面配置（spec 或
            ``# ** has_option = True``）」—— 两者任一存在都能建界面。
        """
        super().__init__(parent)
        self._case = load_demo(file)
        if self._case is None:
            raise ValueError(
                f'{file!r} 没有界面配置（spec 或 ``# ** has_option = True``），不能建参数界面')
        self.file = self._case.path  # 公开：gui.get_widget 的 is_ok 靠它区分同名页
        self._running_hint = False  # 收尾时是否可把提示改成「计算结束」
        self._closed = False  # 标签页是否已被关闭（关掉后收尾回调要直接返回）
        self._plot_backup = None  # 运行期间被替换掉的全局 plot 命令

        outer = QtWidgets.QVBoxLayout(self)
        split = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
        outer.addWidget(split, stretch=1)

        # ── 左：参数表单 + 提示 + 按钮 ─────────────────────────────
        left = QtWidgets.QWidget()
        left.setMinimumWidth(330)
        layout = QtWidgets.QVBoxLayout(left)

        self._form = None
        if self._case.options:
            self._form = ParamEdit(spec=self._case.options)
            layout.addWidget(self._form, stretch=1)
            self._form.sig_changed.connect(self._schedule_preview)
        else:
            layout.addWidget(QtWidgets.QLabel('（该示例没有可调参数）'))

        # 可选提示行（hint(options) -> str）：没有就隐藏
        self._hint_label = QtWidgets.QLabel('')
        self._hint_label.setWordWrap(True)
        self._hint_label.setVisible(self._case.hint is not None)
        layout.addWidget(self._hint_label)

        row = QtWidgets.QHBoxLayout()
        self._run_btn = QtWidgets.QPushButton('开始计算')
        self._run_btn.clicked.connect(self._on_run)
        reset_btn = QtWidgets.QPushButton('恢复默认')
        reset_btn.setToolTip('把参数恢复成入口函数签名里的默认值')
        reset_btn.clicked.connect(self._clear)
        code_btn = QtWidgets.QPushButton('在编辑器中打开')
        code_btn.setToolTip('在代码编辑器里打开源码（可编辑；右侧「脚本」页是只读预览）')
        code_btn.clicked.connect(self._open_code)
        row.addWidget(self._run_btn)
        row.addWidget(reset_btn)
        row.addWidget(code_btn)
        row.addStretch()
        layout.addLayout(row)
        split.addWidget(left)

        # ── 右：标签页（脚本；有 draw_sketch 才加示意图；结果图由 demo_plot 追加）──
        self._tabs = TabWidget()
        self._tabs.setTabsClosable(True)   # 结果页可关；脚本 / 示意图用 closeable=False 锁住
        self._tabs.setMovable(False)
        # 内嵌容器不需要 TabWidget 的右键菜单（「关闭 / 关闭所有」会删掉脚本页）
        self._tabs.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.NoContextMenu)

        # 用 TabWidget.get_widget 建页：closeable=False 等价于 OutputWidget 的「不可关闭」
        self._code = self._tabs.get_widget(
            the_type=CodeEdit,
            caption='脚本',
            closeable=False,
            icon='',                      # 不要默认的 python 图标
            type_kw={'read_only': True},
            init=self._init_code_tab,
            tooltip='本示例的算例源码（只读，可选中复制）',
        )

        self._sketch_canvas = None
        if self._case.sketch is not None:
            # 示意图是**持久画布**（参数一改就重画），不是一次性的结果图；
            # get_figure_widget 返回画布本身，plot 只负责「建页 + 画一次」且不返回控件。
            self._sketch_canvas = self._tabs.get_figure_widget(
                init=lambda widget: widget.set_save_folder(None),
                caption='示意图',
                closeable=False,
                icon='',                  # 不要默认的 matplotlib 图标
                tooltip='模型设置示意图：参数改了会重画，不参与计算',
            )

        split.addWidget(self._tabs)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        self._tabs.setCurrentWidget(self._sketch_canvas or self._code)

        self._status = QtWidgets.QLabel(f'参数来自 {os.path.basename(self.file)}；'
                                        '点「开始计算」运行。')
        self._status.setWordWrap(True)
        outer.addWidget(self._status)

        # 参数一改就重画示意图并刷新提示（120 ms 防抖，避免每敲一键重画）
        self._preview_timer = QtCore.QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(120)
        self._preview_timer.timeout.connect(self._refresh_preview)

        self._refresh_preview()

    # ── 右侧标签页 ──────────────────────────────────────────────────

    def _init_code_tab(self, code):
        """把只读源码填进 ``CodeEdit``（``TabWidget.get_widget`` 的 ``init`` 回调）.

        ⚠️ 只读模式由 ``CodeEdit(read_only=True)`` 保证「零副作用」：程序化 ``setText``
        触发的 ``save()`` 在只读时直接返回，不会写回源文件。
        """
        text = read_text(self.file, encoding='utf-8', default=None)
        if not isinstance(text, str):
            code.setText(f'# 读不到本示例的源码：{self.file}')
        else:
            code.setText(text)
            try:  # Qsci 下把滚动位置回到顶部（QTextEdit 回退不用管）
                code.setCursorPosition(0, 0)
                code.setFirstVisibleLine(0)
            except Exception:
                pass

    # ── 参数 / 预览 ─────────────────────────────────────────────────

    def _params(self):
        """取当前参数（``tolerant=True``：输入途中不中断预览）."""
        if self._form is None:
            return {}
        return self._form.get_data(tolerant=True)

    def _schedule_preview(self):
        """参数变化后延迟重画（防抖）."""
        self._preview_timer.start()

    def _refresh_preview(self):
        """刷新提示行与示意图（不启动计算）."""
        params = self._params()
        if not params:
            return

        if self._case.hint is not None:
            try:
                text = self._case.hint(params)
            except Exception as err:
                text = f'提示计算失败：{err}'
            self._hint_label.setText(text if isinstance(text, str) else str(text))

        if self._case.sketch is not None and self._sketch_canvas is not None:
            try:
                on_figure = self._case.sketch(params)
                if callable(on_figure):
                    self._sketch_canvas.plot_on_figure(on_figure)
            except Exception as err:
                self._status.setText(f'示意图绘制失败：{err}')

    # ── 运行 ────────────────────────────────────────────────────────

    def _on_run(self):
        """「开始计算」按钮的槽：校验参数 → 派发到控制台线程."""
        if self._form is not None:
            try:
                params = self._form.get_data()
            except ValueError as err:
                QtWidgets.QMessageBox.warning(self, '参数错误', str(err))
                return
        else:
            params = {}

        from zmlx.ui import gui

        # ⚠️ 先判忙再禁用按钮：控制台忙时 gui.start 会丢弃请求、post_task 永不触发，
        #    而按钮的恢复只发生在 post_task 里 —— 先把按钮置灰就会永久灰掉。
        if gui.exists() and gui.is_running():
            QtWidgets.QMessageBox.information(
                self, '控制台正忙', '控制台正在执行其它任务，请等它结束后再试。')
            return

        self._run_btn.setEnabled(False)
        self._status.setText('计算中……结果图由 demo 自己绘制；'
                             '可在工具栏用「暂停 / 停止」中断。')
        self._running_hint = True
        self._install_plot_redirect()
        try:
            gui.start(
                lambda: self._run(params),
                text_beg=f'开始计算：{self._case.caption}',
                text_end=f'计算结束：{self._case.caption}',
                post_task=self._on_finished,
                # 恢复全局 plot 是「必须执行」的清理：任务被忙拒绝时也执行
                on_cleanup=self._restore_plot,
            )
        except Exception:
            self._restore_plot()  # 没跑起来就别把全局 plot 留在重定向状态
            raise
        if gui.exists() and not gui.is_running():
            # 极端竞态：start 被丢弃时 post_task 永远不会执行
            self._restore_plot()

    def _install_plot_redirect(self):
        """运行期间把全局 ``plot`` 临时指向本界面：demo 里的 ``plot(...)`` 自动画到这里.

        demo 通常写 ``from zmlx import *`` 后调 ``plot(...)``；它最终走
        ``gui.plot`` 命令，所以替换命令表里的 ``plot`` 就能截获。运行结束在
        :meth:`_on_finished`（``post_task``）与 ``on_cleanup`` 两条路径里恢复
        （后者保证任务被忙拒绝 / 启动失败时也恢复；本方法幂等）。

        ⚠️ 这是**全局**替换：只在「控制台单任务」运行期间生效，正常不会与别的
        demo 并行；恢复必须无条件执行（即使标签页已关闭）。
        """
        from zmlx.ui import gui

        if not gui.exists() or self._plot_backup is not None:
            return
        backup = gui.get_func('plot')
        if not callable(backup):
            return
        demo_file = self.file

        def _redirected_plot(kernel, *args, **kwargs):
            if get_demo_view(demo_file) is None:  # 界面已被关掉：退回原来的 plot
                return backup(kernel, *args, **kwargs)
            return demo_plot(demo_file, kernel, *args, **kwargs)

        self._plot_backup = backup
        gui.add_func('plot', _redirected_plot)

    def _restore_plot(self):
        """恢复被 :meth:`_install_plot_redirect` 替换掉的全局 ``plot``（可重复调用）."""
        backup = self._plot_backup
        if backup is None:
            return
        self._plot_backup = None
        from zmlx.ui import gui

        if gui.exists():
            gui.add_func('plot', backup)

    def _on_finished(self):
        """``gui.start`` 的收尾回调（GUI 线程；``post_task`` 是尽力而为的）：恢复按钮.

        ⚠️ ``post_task`` 不保证执行（见 ``Console.start_func``）；全局 ``plot``
        的恢复另有 ``on_cleanup`` / 异常 / 关标签路径兜底，不依赖这里一定被调用。
        """
        self._restore_plot()  # 即使标签页已关，也要把全局 plot 恢复
        if self._closed:  # 标签页已关：控件删了，别再碰
            return
        self._run_btn.setEnabled(True)
        if self._running_hint:
            self._status.setText('计算结束（结果图已绘制）。')

    def _run(self, params):
        """在**控制台线程**里调用入口函数 —— 推进与绘图都只有 demo 那一份.

        ⚠️ 这里**不碰任何控件**：绘图由 ``gui`` 命令在 GUI 线程完成。

        Args:
            params: 用户在表单里编辑过的完整参数。
        """
        from zmlx.ui import gui

        args = dict(params)
        # 入口函数若接受 logger，就传 None：界面有自己的状态行，不往控制台刷每步数据
        try:
            signature = inspect.signature(self._case.entry)
        except (TypeError, ValueError):
            signature = None
        if signature is not None and 'logger' in signature.parameters:
            args.setdefault('logger', None)

        try:
            self._case.entry(**args)
        except Exception as err:
            gui.call(self._on_failed, f'{type(err).__name__}: {err}')

    def _on_failed(self, message):
        """入口函数抛异常时的提示（GUI 线程）."""
        if self._closed:  # 标签页已关：控件删了，别再碰
            return
        self._running_hint = False  # 别让 _on_finished 覆盖这条提示
        self._status.setText('计算失败：' + message)
        QtWidgets.QMessageBox.warning(self, '计算失败', message)

    def _clear(self):
        """恢复默认参数（:meth:`ParamEdit.reset`），并刷新预览."""
        if self._form is not None:
            self._form.reset()
        self._status.setText('已恢复默认参数。')
        self._refresh_preview()

    # ── 源码 / 关闭 ─────────────────────────────────────────────────

    def _open_code(self):
        """「在编辑器中打开」按钮的槽：在代码编辑器里打开本示例源码."""
        from zmlx.ui import gui

        gui.open_code(self.file, caption=os.path.basename(self.file))

    def refresh(self):
        """切回来时刷新（本控件没有可刷新的外部状态，保留方法名只为符合控件约定）."""
        return None

    def cleanup_before_tab_close(self):
        """标签页**关闭前**的收尾（``TabWidget.close_tab`` 在 ``deleteLater`` 前调用）.

        把 ``_closed`` 置真：任务可能还在控制台线程里跑，``gui.start`` 的
        ``post_task`` 稍后回到 GUI 线程时控件可能已经删了 —— 不挡就会抛
        ``RuntimeError: wrapped C/C++ object ... has been deleted``。
        """
        # 页面已经关了，全局 plot 不必再重定向到这里；提前恢复（post_task 仍会再调，幂等）
        self._restore_plot()
        self._closed = True

    def console_exec(self):
        """支持系统菜单「操作 → 运行」：等价于点「开始计算」."""
        self._on_run()


def _restore_code(path):
    """生成写进 ``widget.gui_restore`` 的那串代码（重启时按原文重放）.

    ⚠️ **路径尽量相对 ``zmlx/demos``、用 ``/`` 分隔**：重启时 ``__restore_tabs`` 只是
    ``exec(text, {'gui': gui})``，绝对路径在换机器 / 换安装位置后就对不上了。
    demo 在 demos 之外（少见）或跨盘符（``relpath`` 会抛 ``ValueError``）时退回绝对路径。

    Args:
        path: demo 文件的绝对路径。

    Returns:
        str: 形如 ``gui.show_demo_view('flow_1ph/two_cells.py')`` 的代码。
    """
    arg = os.path.abspath(path)
    try:
        from zmlx.demos import get_path
        root = os.path.abspath(get_path())
        rel = os.path.relpath(arg, root)
    except (ImportError, ValueError, OSError):
        rel = None
    if rel is not None and rel != os.pardir and not rel.startswith(
            os.pardir + os.sep):
        arg = rel.replace(os.sep, '/')
    return f'gui.show_demo_view({arg!r})'


def show_demo_view(file, icon=None, tooltip=None):
    """打开（或切到）某个 demo 的通用参数界面（命令 ``gui.show_demo_view``）.

    Args:
        file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。
        icon: 标签页图标（可选；spec 或 demo 里的 ``# ** icon``，见 ``cases.get_case``）。
        tooltip: 标签页悬停提示（可选；spec 或 demo 里的 ``# ** tip``）。

    Returns:
        DemoParamView | None: 打开的控件；没有界面配置时只打开脚本并返回 ``None``。

    ⚠️ **会写 ``widget.gui_restore``**：标签页关闭 / 程序退出时存进
    ``tab_start_code.json``，下次启动按原文重放（``restore_tabs`` 打开时）。写的是
    **相对 ``zmlx/demos`` 的路径**，所以换安装位置也能恢复；命令名
    ``show_demo_view`` 一旦发布就不能改（见 ``zmlx/ui/AGENTS.md`` §3）。

    ⚠️ 必须在 GUI 线程调用（它建控件 / 开标签页）。

    Modified by DeepSeek, 2026-11-19: 文档改为「spec 或 demo 元数据」；逻辑未变
        （配置来源统一由 ``load_demo`` 合并）。
    """
    from zmlx.ui import gui

    path = resolve_demo_path(file)
    case = load_demo(path)
    if case is None:
        gui.open_code(path, caption=os.path.basename(path))
        return None
    widget = gui.get_widget(
        the_type=DemoParamView,
        caption=case.caption,
        type_kw={'file': path},
        is_ok=lambda widget: getattr(widget, 'file', None) == path,
        icon=icon,
        tooltip=tooltip,
        on_top=True,
    )
    if widget is not None:
        widget.gui_restore = _restore_code(path)
    return widget


def get_demo_view(file):
    """返回**已经打开**的某个 demo 的参数界面（只查找，**不创建**）.

    与 :func:`show_demo_view` 的区别：本函数只用 :meth:`DemoParamView.file` 在已打开的
    标签页里找，找不到就返回 ``None`` —— **不会新建标签页**，也不会在 demo 没有
    ``has_option`` 时退化成打开脚本。

    Args:
        file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。

    Returns:
        DemoParamView | None: 已打开的控件；界面没打开、文件不存在或路径无法解析时
        返回 ``None``。

    ⚠️ 必须在 GUI 线程调用（要读标签页）；无界面时直接返回 ``None``。
    """
    from zmlx.ui import gui

    if not gui.exists():
        return None
    try:
        path = resolve_demo_path(file)
    except ValueError:
        return None
    return gui.find_widget(
        the_type=DemoParamView,
        is_ok=lambda widget: getattr(widget, 'file', None) == path,
    )


def demo_plot(demo_file, kernel, *args,
              fname=None, dpi=None, caption=None, on_top=None, icon=None,
              clear=None, tight_layout=None, suptitle=None, folder_save=None,
              position=None, **kwargs):
    """在**该 demo 参数界面自己的标签页**里绘图；界面没打开时退回 :func:`gui.plot`.

    参数与 ``gui.plot`` 基本一致，只多一个 ``demo_file``：

    1. 先用 :func:`get_demo_view` 找已经打开的参数界面；
    2. **没找到** → 直接调 ``gui.plot(...)``（与原来的行为完全一致）；
    3. **找到了** → 调 ``view._tabs.plot(...)`` —— 结果图作为新的内部标签页加在参数界面
       右侧（与「脚本」「示意图」同一个 :class:`~zmlx.ui.widgets.tab_widget.TabWidget`）。

    Args:
        demo_file: demo 文件（相对 ``zmlx/demos`` 的路径 / 绝对路径 / 唯一裸文件名）。
        kernel: 绘图回调 ``kernel(figure, *args, **kwargs)``。
        fname: 输出文件名。
        dpi: 输出分辨率。
        caption: 标签页标题。
        on_top: 是否置顶。
        icon: 标签页图标。
        clear: 是否先清除已有内容（默认由 ``TabWidget.plot`` 决定为 True）。
        tight_layout: 是否自动调整子图。
        suptitle: 图表总标题。
        folder_save: 自动保存图片的文件夹。
        position: 标签页位置；**只在没找到参数界面、退回 ``gui.plot`` 时生效**。
        **kwargs: 其余参数，透传给 ``gui.plot`` / ``TabWidget.plot``。

    Returns:
        None

    ⚠️ **必须经 ``gui.demo_plot(...)`` 调用**（插件把它注册成命令，由 GUI 线程执行）；
    不要从控制台 / 后台线程直接调本函数 —— ``view._tabs.plot(...)`` 会直接碰 Qt 控件。
    """
    from zmlx.ui import gui

    view = get_demo_view(demo_file)
    if view is None:
        return gui.plot(
            kernel, *args, fname=fname, dpi=dpi, caption=caption,
            on_top=on_top, icon=icon, clear=clear,
            tight_layout=tight_layout, suptitle=suptitle,
            folder_save=folder_save, position=position, **kwargs)
    return view._tabs.plot(
        kernel, *args, fname=fname, dpi=dpi, caption=caption,
        on_top=on_top, icon=icon, clear=clear,
        tight_layout=tight_layout, suptitle=suptitle,
        folder_save=folder_save, **kwargs)


def test_1():
    """直接运行本文件时的自测：用 two_cells 造一个通用界面（不落盘）."""
    from zmlx.demos import get_path

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    w = DemoParamView(os.path.join(get_path(), 'flow_1ph', 'two_cells.py'))
    w.resize(1100, 640)
    w.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    test_1()
