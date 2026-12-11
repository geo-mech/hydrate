"""GuiIterator 显示与编辑控件（``GuiIteratorEdit``）+ 命令 ``gui.show_gui_iter`` + 「设置 → 迭代器」菜单项.

**本文件自含**：控件 :class:`GuiIteratorEdit`（曲线用 ``MatplotWidget``）、
入口 :func:`show_gui_iter`、菜单项与命令都在这里。

⚠️ **2026-10-31 由 ``zmlx/ui/tabs/gui_iter_edit.py`` 搬到 ``setups/``**（原模块删除、
**不留垫片**），同时把 `MainWindow.show_gui_iter` 的方法体与「设置 → 迭代器」那条
``add_action`` 原样搬到这里；2026-11-11 按用户要求把曲线改回 ``MatplotWidget`` 并默认
开在右侧栏。

为什么在 ``setups/`` 而不是 ``tabs/``
------------------------------------

判据是 ``setups/AGENTS.md`` §1 那条：**关掉它，软件还能不能正常用？**

- **不能** —— 这个页面**不是由用户点开的**：``GuiIterator._plot_timing()`` 在第一次绘图时
  **自动创建**它（见本文档下方「绘图为什么用 MatplotWidget」那段）。做成插件的话，用户关掉插件后
  ``gui.show_gui_iter()`` 就找不到命令，而**自动创建那一方根本不知道自己被关了**。
- 它同时带着**菜单项**（``设置 → 迭代器``），不是「只被装配层打开成页面」的控件。

⚠️ 由 ``setups/__init__.py`` 的 ``setup_ui()`` 统一调用（那里是**唯一**的登记点）。

菜单与命令（**与搬迁前完全一致**）
----------------------------------

=========================  ==================================================
项                          值
=========================  ==================================================
菜单                        设置 → 迭代器（``name='gui_iter'``、文字「迭代器」）
命令                        ``gui.show_gui_iter(data=None, caption=None, on_top=None, position='right')``
标签页标题                  ``caption``；不给时「迭代器」
位置                        默认**右侧栏**（窄高布局更适合）；``position='top'`` 回原顶部标签页
``gui_restore``             ``gui.show_gui_iter()``（**不回放 data**）
=========================  ==================================================

⚠️ **命令名 ``show_gui_iter`` 不能改** —— 它被至少三处按**名字**引用：

1. ``GuiIterator._plot_timing()``（``zmlx/utils/gui_iterator.py``）**自动创建**本页；
2. ``zmlx://gui/show_gui_iter`` 文档链接（``plugins/architecture.py``）；
3. ``scen/ai_assistant``（按命令名调它）。

⚠️ **菜单那一项原来传的是 ``lambda: self.show_gui_iter(on_top=True)``** —— 搬出
``MainWindow`` 后没有 ``self`` 了，现在写成 ``lambda: show_gui_iter(on_top=True)``。
语义完全一样（菜单点开时置顶），且它**仍然只是菜单的 slot**，不影响
``gui.show_gui_iter()`` 这个命令本身的默认行为（不置顶）。

下面是控件本身的说明
--------------------

GuiIterator 显示与编辑控件.

上部: MatplotWidget 绘制的迭代耗时曲线（下轴 = 迭代耗时、上轴 = 绘图耗时、
纵轴 = step。右侧栏又窄又高，所以把 step 放到纵轴）
下部: 参数编辑 (ratio、清空 history 等)

通过 set_data(iter) 设置要显示/编辑的 GuiIterator 对象，
get_data() 获取当前对象。

绘图为什么用 MatplotWidget（2026-11-11 按用户要求改回）
------------------------------------------------------
本控件最初用原生 QPainter 自绘，目的是省掉第一个 ``MatplotWidget`` 约 460 ms 的
懒加载。但右侧栏很窄，自绘图表的纵轴刻度数字被挤掉；按用户要求改回
``MatplotWidget``：matplotlib 会自动排版刻度 / 标签，代价是第一次构造约 460 ms
（仅进程首次），之后每 2 秒重绘一次（约几十 ms）。自动保存已关闭
（``set_save_folder(None)`` + ``savefig=False``）。

⚠️ ``set_data()`` **故意不重绘**：``GuiIterator._plot_timing()`` 会在**每个绘图周期**
调用它（按 ``ratio`` 节流到约 20% 的时间占比），若在那里重绘，长时间求解会以很高的频率
重绘界面。
"""

import math

from zmlx.system import execute_once
from zmlx.ui import gui
from zmlx.ui.pyqt import QtCore, QtGui, QtWidgets

#: 菜单图标：base64 内联 SVG（规格同 ``zmlx/ui/data/zml_icons/icons_src/svg/``：
#: 128px 画布、24 单位坐标、圆角底 + 白色图形；``load_icon`` 会预渲染 7 个尺寸）。
_ICON_ITERATIONS = 'base64:PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIxMjgiIGhlaWdodD0iMTI4IiB2aWV3Qm94PSIwIDAgMTI4IDEyOCI+PGcgdHJhbnNmb3JtPSJzY2FsZSg1LjMzMzMzKSI+PHJlY3QgeD0iMi41IiB5PSIzLjYiIHdpZHRoPSIxOSIgaGVpZ2h0PSIxNi44IiByeD0iMi44IiBmaWxsPSIjMEVBNUU5Ii8+PHBhdGggZD0iTTYuNiAxMmE1LjQgNS40IDAgMCAxIDkuMi0zLjgiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuNSIvPjxwYXRoIGQ9Ik0xNy40IDEyYTUuNCA1LjQgMCAwIDEtOS4yIDMuOCIgc3Ryb2tlPSIjZmZmIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiIGZpbGw9Im5vbmUiIHN0cm9rZS13aWR0aD0iMS41Ii8+PHBhdGggZD0iTTE2LjIgNS40djMuNGgtMy40IiBzdHJva2U9IiNmZmYiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIgZmlsbD0ibm9uZSIgc3Ryb2tlLXdpZHRoPSIxLjUiLz48cGF0aCBkPSJNNy44IDE4LjZ2LTMuNGgzLjQiIHN0cm9rZT0iI2ZmZiIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIiBmaWxsPSJub25lIiBzdHJva2Utd2lkdGg9IjEuNSIvPjwvZz48L3N2Zz4='

#: 没有数据时显示的提示。
NO_DATA_TEXT = '暂无迭代数据'

#: 界面可见时自动刷新图表的间隔（毫秒）。
REFRESH_INTERVAL_MS = 2000


class GuiIteratorEdit(QtWidgets.QWidget):
    """GuiIterator 可视化面板（右侧栏版）.

    ⚠️ 右侧栏又窄又高：曲线把 **step 放纵轴**、两种耗时放下 / 上横轴；界面可见时
    每 :data:`REFRESH_INTERVAL_MS` 毫秒自动拉一次最新 history（切走后停掉）。

    依赖:
        - zmlx.utils.gui_iterator: GuiIterator, get_gui_iter
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._iter = None
        self._build_ui()
        self.set_data(None)  # 默认使用全局单例

        # 右侧栏里图表不会因为切标签页而自动刷新；可见时每 2 秒拉一次最新历史
        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(REFRESH_INTERVAL_MS)
        self._timer.timeout.connect(self._on_timer)

    def set_data(self, data):
        """设置要显示/编辑的 GuiIterator 对象.

        ⚠️ 本方法**只同步参数与状态文字，不重绘图表**（见模块文档：它会被
        ``GuiIterator._plot_timing()`` 在每个绘图周期调用）。

        Args:
            data: GuiIterator 实例，None 则使用全局单例 get_gui_iter().
        """
        if data is None:
            from zmlx.utils.gui_iterator import get_gui_iter
            data = get_gui_iter()
        self._iter = data
        self._sync_from_iter()

    def get_data(self):
        """获取当前的 GuiIterator 对象."""
        return self._iter

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # ── 上部: 耗时曲线（MatplotWidget：自动排版刻度，窄栏里不会把数字挤掉）──
        from zmlx.ui.widgets.plt import MatplotWidget

        self._chart = MatplotWidget()
        self._chart.setMinimumHeight(160)
        self._chart.set_save_folder(None)  # None = 不自动存图
        layout.addWidget(self._chart, 1)
        self._chart.plot_on_figure(self._draw_empty, savefig=False)

        # ── 下部: 参数 / 操作（右侧栏很窄：分两行，避免横向滚动把状态挤掉）──
        ctrl = QtWidgets.QWidget()
        ctrl_layout = QtWidgets.QVBoxLayout(ctrl)
        ctrl_layout.setContentsMargins(8, 4, 8, 4)
        ctrl_layout.setSpacing(2)

        row1 = QtWidgets.QHBoxLayout()
        row1.setSpacing(4)

        ratio_label = QtWidgets.QLabel('比例:')
        ratio_label.setToolTip('GUI 绘图占总时长的比例 (0.001~0.3)')
        row1.addWidget(ratio_label)

        self._ratio_spin = QtWidgets.QDoubleSpinBox()
        self._ratio_spin.setRange(0.001, 0.3)
        self._ratio_spin.setDecimals(3)
        self._ratio_spin.setSingleStep(0.01)
        self._ratio_spin.setMinimumWidth(56)
        self._ratio_spin.setMaximumWidth(78)
        self._ratio_spin.setToolTip('GUI 绘图占总时长的比例 (0.001~0.3)')
        self._ratio_spin.valueChanged.connect(self._on_ratio_changed)
        row1.addWidget(self._ratio_spin)

        row1.addSpacing(6)

        interval_label = QtWidgets.QLabel('间隔:')
        interval_label.setToolTip('最大绘图间隔 (step 数)，0 = 不限制')
        row1.addWidget(interval_label)

        self._max_interval_spin = QtWidgets.QSpinBox()
        self._max_interval_spin.setRange(0, 10000)
        self._max_interval_spin.setSpecialValueText('不限制')
        self._max_interval_spin.setMinimumWidth(56)
        self._max_interval_spin.setMaximumWidth(78)
        self._max_interval_spin.setToolTip('最大绘图间隔 (step 数)，0 = 不限制')
        self._max_interval_spin.valueChanged.connect(self._on_max_interval_changed)
        row1.addWidget(self._max_interval_spin)

        row1.addStretch()
        ctrl_layout.addLayout(row1)

        row2 = QtWidgets.QHBoxLayout()
        row2.setSpacing(4)

        self._btn_clear = QtWidgets.QPushButton('清空历史')
        self._btn_clear.clicked.connect(self._on_clear_history)
        row2.addWidget(self._btn_clear)

        self._btn_refresh = QtWidgets.QPushButton('刷新图表')
        self._btn_refresh.clicked.connect(self._on_refresh)
        row2.addWidget(self._btn_refresh)

        row2.addStretch()
        ctrl_layout.addLayout(row2)

        layout.addWidget(ctrl)

        # 状态单独占一行、允许换行：右侧栏窄的时候也不会被挤没
        self._status = QtWidgets.QLabel()
        self._status.setWordWrap(True)
        self._status.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        self._status.setContentsMargins(8, 0, 8, 4)
        layout.addWidget(self._status)

    def _sync_from_iter(self):
        """将控件值同步到当前 GuiIterator."""
        if self._iter is None:
            return
        self._ratio_spin.blockSignals(True)
        self._ratio_spin.setValue(self._iter.ratio)
        self._ratio_spin.blockSignals(False)
        self._max_interval_spin.blockSignals(True)
        self._max_interval_spin.setValue(
            self._iter.max_plot_interval
            if self._iter.max_plot_interval is not None else 0)
        self._max_interval_spin.blockSignals(False)
        self._update_status()

    def _on_ratio_changed(self, value):
        if self._iter is not None:
            self._iter.ratio = value

    def _on_max_interval_changed(self, value):
        if self._iter is not None:
            self._iter.max_plot_interval = value if value > 0 else None

    def _on_clear_history(self):
        if self._iter is not None:
            self._iter._history.clear()
            self._iter._step = 0
            self._iter._step_last_plot = None
            self._refresh_chart()
            self._update_status()

    def _on_refresh(self):
        """「刷新图表」按钮：显式重绘."""
        self._sync_from_iter()
        self._refresh_chart()

    @staticmethod
    def _curve_colors(widget):
        """从控件调色板取两条曲线色（强调色 + 色相旋转）."""
        highlight = widget.palette().color(QtGui.QPalette.ColorRole.Highlight)
        iter_color = highlight.name()
        hue, sat, val, alpha = highlight.getHsv()
        if sat >= 50 and hue >= 0:
            plot_color = QtGui.QColor.fromHsv(
                (hue + 150) % 360, sat, val, alpha).name()
        else:
            plot_color = '#C76464'
        return iter_color, plot_color

    def _draw_empty(self, figure):
        """画「暂无迭代数据」."""
        figure.clear()
        ax = figure.add_subplot(111)
        ax.set_axis_off()
        ax.text(0.5, 0.5, NO_DATA_TEXT,
                ha='center', va='center', transform=ax.transAxes)
        try:
            figure.tight_layout()
        except Exception:
            pass

    def _draw_history(self, figure, history):
        """把 history 画成「纵轴 step、下轴迭代耗时、上轴绘图耗时」的图.

        Args:
            figure: MatplotWidget 的 Figure。
            history: ``[(step, t_iter, t_plot), ...]``。
        """
        figure.clear()
        steps = [h[0] for h in history]
        iter_times = [h[1] for h in history]
        plot_steps = [h[0] for h in history if h[2] > 0]
        plot_times = [h[2] for h in history if h[2] > 0]
        iter_color, plot_color = self._curve_colors(self._chart)

        ax = figure.add_subplot(111)
        ax.plot(iter_times, steps, color=iter_color, linewidth=1,
                label='Iter Time (s)')
        ax.set_xlabel('Iter Time (s)', color=iter_color)
        ax.set_ylabel('Step')
        ax.tick_params(axis='x', colors=iter_color)
        ax.grid(True, axis='y', alpha=0.35)
        # 不在图内重复写摘要：底部状态栏已经有 Step / Iter / Plot / History，
        # 窄栏里再塞一行标题只会被裁掉。
        iter_top = max(iter_times) if iter_times else 0.0
        ax.set_xlim(0, iter_top if iter_top > 0 else 1.0)
        if steps:
            lo, hi = min(steps), max(steps)
            ax.set_ylim(lo - 0.5, hi + 0.5)

        ax2 = ax.twiny()
        if plot_times:
            ax2.scatter(plot_times, plot_steps, color=plot_color, s=12,
                        label='Plot Time (s)')
            ax2.set_xlim(0, max(plot_times))
        ax2.set_xlabel('Plot Time (s)', color=plot_color)
        ax2.tick_params(axis='x', colors=plot_color)

        handles, labels = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        handles += h2
        labels += l2
        if handles:
            ax.legend(handles, labels, loc='upper right', fontsize=7,
                      framealpha=0.85)
        try:
            figure.tight_layout()
        except Exception:
            pass

    def _refresh_chart(self):
        """把最新的 history 交给 MatplotWidget 重画.

        只取最近 ``_max_history_shown`` 条：与原来 ``show_timing`` 的裁剪一致。
        """
        it = self._iter
        if it is None:
            return
        history = list(it._history[-it._max_history_shown:])
        if len(history) < 2:
            self._chart.plot_on_figure(self._draw_empty, savefig=False)
            return
        self._chart.plot_on_figure(
            lambda figure: self._draw_history(figure, history),
            savefig=False)

    def _update_status(self):
        if self._iter is None:
            return
        # 分成两行：右侧栏窄，一行放不下 4 项；显式换行比让 QLabel 自动折行更整齐
        self._status.setText(
            f'Step: {self._iter._step}    '
            f'Iter: {self._iter._time_iter:.2f}s\n'
            f'Plot: {self._iter._time_plot:.2f}s    '
            f'History: {len(self._iter._history)}')

    def refresh(self):
        """框架的被动刷新：切到本页 / 菜单「操作 → 刷新」时调用.

        ⚠️ 右侧栏的控件**等不到** ``MainWindow.refresh()``（它只刷顶部当前页），
        所以本控件在 ``showEvent`` 里另起一个 2 秒定时器；本方法只负责「显示时立即
        刷一次」。

        ⚠️ 现在用 ``MatplotWidget``，每次重绘约几十毫秒；因此**不要**把它接到
        高频路径上（每 2 秒一次是刻意节流过的）。
        """
        self._sync_from_iter()
        self._refresh_chart()

    def _on_timer(self):
        """定时器：只有**控件可见**时才拉数据、重绘.

        ``hideEvent`` 已经会停掉定时器；这里再判一次，覆盖
        「定时器已排队、随后控件被隐藏」的瞬间，避免不可见时白画一张图。
        """
        if not self.isVisible() or self.window().isMinimized():
            return
        self._refresh_chart()
        self._update_status()

    def showEvent(self, event):
        """显示时立即刷新一次，并启动 2 秒定时器."""
        super().showEvent(event)
        self.refresh()
        self._timer.start()

    def hideEvent(self, event):
        """隐藏（切到别的右侧标签 / 折叠右侧栏）时停掉定时器，避免后台白跑."""
        self._timer.stop()
        super().hideEvent(event)

    @staticmethod
    def test():
        """手工查看本控件：塞一段合成数据，让曲线有东西可看."""
        import sys
        app = QtWidgets.QApplication(sys.argv)
        try:
            from zmlx.utils.gui_iterator import get_gui_iter
            it = get_gui_iter()
            for step in range(1, 301):
                t_iter = 0.02 + 0.006 * math.sin(step * 0.07)
                t_plot = 0.004 if step % 10 == 0 else 0.0
                it._history.append((step, t_iter, t_plot))
                it._step = step
                it._time_iter += t_iter
                it._time_plot += t_plot
        except Exception as err:
            print(f'Error (when fill test data): {err}')
        w = GuiIteratorEdit()
        w.resize(900, 600)
        w.show()
        sys.exit(app.exec())


# ============================================================
# 入口：菜单「设置 → 迭代器」与命令 gui.show_gui_iter
# ============================================================

def show_gui_iter(data=None, caption=None, on_top=None, position='right'):
    """打开（或切到）「迭代器」标签页并显示给定的 GuiIterator。

    Args:
        data: 要显示 / 编辑的 GuiIterator。``None``（默认）表示取当前那个
            （``zmlx.utils.get_gui_iter()``）—— 求解时它就是正在跑的那一个。
        caption: 标签页标题；``None`` 时用「迭代器」。
        on_top: 是否置顶。
        position: 标签页位置，默认 ``'right'``（右侧栏，临时试效果）；
            传 ``'top'`` 回到原来的顶部标签页。

    Returns:
        那个 :class:`GuiIteratorEdit` 控件（``get_widget`` 的返回值）。

    ⚠️ 由 ``MainWindow.show_gui_iter`` **原样搬来**（2026-10-31）：那段代码靠「主窗口的
    公开方法被自动注册成 ``gui.xxx``」提供命令；方法搬走后那条链断了，所以本文件的
    :func:`setup_ui` 用 ``gui.add_func('show_gui_iter', ...)`` **显式补上**。

    ⚠️ **``data=None`` 时必须惰性取当前迭代器**：``GuiIterator._plot_timing()`` 会在
    **第一次绘图时自动调用本函数**（那时求解正在跑，``get_gui_iter()`` 返回的就是它）。
    提前在模块顶层 import 会在导入期就拉起求解相关的模块，所以这里是函数体内 import。
    """
    if data is None:
        from zmlx.utils import get_gui_iter

        data = get_gui_iter()

    if caption is None:
        caption = "迭代器"

    def oper(w: GuiIteratorEdit):
        w.gui_restore = "gui.show_gui_iter()"
        w.set_data(data)

    return gui.get_widget(
        GuiIteratorEdit, caption=caption, on_top=on_top,
        position=position, oper=oper
    )


@execute_once(file=__file__)
def setup_ui():
    """注册命令 ``gui.show_gui_iter`` + 菜单项「设置 → 迭代器」.

    ⚠️ **``menu="设置"`` 必须与 ``main.py`` 里那一处逐字相同**，否则 ``get_menu`` 会另建
    一个同名顶层菜单，界面上出现两个「设置」。

    ⚠️ **菜单的 slot 是 ``lambda: show_gui_iter(on_top=True)``**（与搬迁前一致）：
    从菜单打开时置顶；而 ``gui.show_gui_iter()`` 命令本身**不**置顶 ——
    因为自动创建那一方（``_plot_timing``）不应该把窗口顶到最前面。
    """
    gui.add_func('show_gui_iter', show_gui_iter)

    gui.add_action(
        menu="设置",
        name="gui_iter",
        text="迭代器", icon=_ICON_ITERATIONS,
        slot=lambda: show_gui_iter(on_top=True),
        overwrite=False,
    )


if __name__ == '__main__':
    GuiIteratorEdit.test()
