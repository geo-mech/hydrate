"""控制台内核执行器：**界面上唯一允许跑长任务的线程槽位**.

⚠️ 用之前先看 [`AGENTS.md`](AGENTS.md) §6（控制台与线程模型）—— 那里有
「什么时候用 ``gui.start`` / ``gui.call`` / ``gui.add_task``」的选型表与排查表。
本文只讲实现。

⚠️ **只跑「非常耗时」的计算任务；全进程只有一个实例（单例）**（2026-11-17 定）
--------------------------------------------------------------------------
- **任务画像**：仿真、批量计算这类**几分钟到几小时**、需要能被暂停/停止的计算。
  **不是**短任务、也不是工具性的后台动作 —— 「多个短/中任务并发」用
  :mod:`zmlx.ui.utils.thread_runner`，「稍后在 GUI 线程跑一下」用 ``gui.add_task``。
- **全局唯一**：``MainWindow.console`` 是**整个进程里唯一**的 ``Console`` 实例，
  由 ``MainWindow.__init__`` 创建一次、与主窗口同生命周期。**不是**「每个标签页一个」，
  也**不是**「每个任务一个」。
- **为什么必须唯一**：与内核有关的状态**全都只有一份** —— ``GuiApi`` 在构造时就绑定了
  这个实例的 ``BreakPoint`` / ``flag_exit``（``gui.break_point()``、工具栏的暂停 / 停止
  都走它），``gui.is_running()`` / ``is_paused()``、运行历史（``add_exec_history``）、
  输出面板（``OutputWidget``）、执行命名空间（``app_data.space``）也都只有一份。
- ⚠️ **不要在别处 ``Console(...)`` 新建第二个实例**：构造函数**不做**单例检查
  （不会报错），但周边全是按「只有一个」写的 —— 第二个实例暂停不了、停不了、
  界面上看不见，输出与运行历史还会串。这与「忙的时候再 ``gui.start`` 会被丢弃」
  是两回事：那个是单槽位，这个是**单实例**。评估见 ``ui/AGENTS.md`` §6.3 末段。

⚠️ **`Console` 仍是长任务唯一槽位**（2026-10-20 加注，别误读）
------------------------------------------------------------
「长任务」= 仿真、批量计算这类**要能被暂停/停止**、跑几分钟到几小时的工作。这句话
**不因新增工具而改变**：同一天加入的
:mod:`zmlx.ui.utils.thread_runner` 只解决「**多个短/中任务并发**」（扫描、加载、批量小
请求），**不是**本类的替代品 ——

- 它不接管工具栏的「暂停 / 继续 / 停止」（那三个按钮只对 :func:`gui.break_point` 生效）；
- 它不参与 ``Console.thread`` 的单槽位记账，两者**互不知情**；
- 反过来说，**并发短任务也不能塞进本类** —— ``start_func`` 忙时直接丢弃请求。

判据一句话：**需要「暂停/继续/停止」⇒ 本类；只是「并行做完再回写界面」⇒ thread_runner**。
详见 ``AGENTS.md`` §6.3（单任务约束）与 §6.8（thread_runner 的分工表）。

结构
----
``MainWindow`` 持有一个 :class:`Console`（``QObject``，GUI 线程），它至多持有**一个**
:class:`ConsoleThread`（``QThread``）。调用链是::

    gui.start(func, post_task=...)      # GuiBuffer.start → GuiApi.command('start', ...)
      → MainWindow.start_func           # 转发（main.py）
      → Console.start_func              # 建线程、记账、发信号
      → ConsoleThread.run               # **内核线程**里执行 func

⚠️ **单任务、不排队**：``Console.thread`` 是唯一槽位。``is_running()`` 为真时
:meth:`Console.start_func` 只 ``play_error()`` 响一声，然后**丢弃**请求 —— 不抛异常、
不返回失败标记（2026-10-20 实测：忙时第二个 ``gui.start`` 完全不执行）。所以调用方
**必须自己判** ``gui.is_running()``，并把「忙」告诉用户。

信号（都在 GUI 线程被处理）
--------------------------
- ``sig_kernel_started`` / ``sig_kernel_done`` —— 起止。``sig_done`` 由 ConsoleThread
  发出、连到 :meth:`Console.__kernel_exited`（GUI 线程的槽），``post_task`` 就在那里跑；
  普通 Exception / ``SystemExit`` 也会走到。``on_cleanup`` 更晚一步执行，且任务被拒绝时
  在 ``start_func`` 内立即执行 —— 详见 :meth:`start_func`。
- ``sig_kernel_err`` —— 异常，打印到 stderr（界面里显示成红字）。
- ``sig_refresh`` —— 让主窗口刷新状态。它同时会刷新**当前标签页**（版本按钮借它显示
  「运行中 / 已暂停」）—— 这就是「内核一结束，插件页会自动重扫」的来源。

暂停 / 停止 / 断点
------------------
三者都靠脚本里放的 ``gui.break_point()`` 生效：它在**内核线程**里阻塞等「继续」，在
**GUI 线程**里径直返回（见 :class:`zmlx.ui.utils.break_point.BreakPoint`）—— 否则
GUI 线程会自己等自己，界面冻死。不写 ``break_point()`` 的脚本停不下来，这是设计使然。

⚠️ :meth:`Console.start_func` 还会改写 ``app_data.space`` 的 ``__name__`` / ``__file__``
（即使传的是 callable），而右侧命令行与脚本**共用**这个 namespace。

Modified by Claude, 2026-08-12
Modified by DeepSeek, 2026-10-20: 补机制说明（单任务约束、信号链路、暂停语义）
Modified by DeepSeek, 2026-10-20: 文档头明确「Console 仍是长任务唯一槽位」，与 thread_runner 划清边界
Modified by DeepSeek, 2026-11-17: 文档头补两条约定（用户确认）—— 本类只执行「非常耗时、
    长时间」的计算任务；全进程只有一个实例（单例，``MainWindow.console``），不要新建
    第二个。行为未改。
"""

import os
import sys
import timeit

from zmlx.algs.base import time2str
from zmlx.system import app_data, log
from zmlx.ui.alg import add_code_history, add_exec_history, get_last_exec_history
from zmlx.ui.pyqt import QtCore
from zmlx.ui.settings import load_priority, play_error, priority_value
from zmlx.ui.utils import BreakPoint, CodeFile, SharedValue


class ConsoleThread(QtCore.QThread):
    """代码执行线程。

    在独立线程中运行用户代码，完成后通过信号通知主线程。
    """

    sig_done = QtCore.pyqtSignal()
    sig_err = QtCore.pyqtSignal(str)

    def __init__(self, code):
        """初始化执行线程。

        Args:
            code: 要执行的可调用对象。
        """
        super().__init__()
        self.code = code
        self.result = None
        self.post_task = None
        self.on_cleanup = None
        self.text_end = None
        self.time_beg = None

    def run(self):
        """在线程中执行代码，捕获 KeyboardInterrupt 和通用异常。

        ⚠️ ``sig_done`` 放在 ``finally`` 里：即使任务抛出 ``SystemExit`` 等
        ``BaseException``，也要让 GUI 线程收到「线程已结束」的通知；否则
        ``Console.thread`` 会永远非空（控制台一直显示运行中）。

        ⚠️ ``SystemExit`` **在这里被截住**，只作为错误报告，不会让 PyQt 的
        未捕获异常钩子退出整个进程 —— 否则 ``post_task`` 根本没有机会执行。
        任务里想关闭程序请调 ``gui.close()``，不要依赖 ``sys.exit()``。
        """
        try:
            if self.code is not None:
                try:
                    self.result = self.code()
                except KeyboardInterrupt:
                    print("KeyboardInterrupt")
                except Exception as err:  # noqa: BLE001
                    self.sig_err.emit(f"{err}")
                except SystemExit as err:
                    self.sig_err.emit(f"SystemExit: {err.code}")
                except BaseException as err:  # noqa: BLE001
                    self.sig_err.emit(f"{type(err).__name__}: {err}")
        finally:
            self.sig_done.emit()


class Console(QtCore.QObject):
    """控制台内核。

    管理代码执行的完整生命周期：启动 → 暂停/继续 → 停止，
    支持执行脚本文件和 Python 代码字符串。

    ⚠️ **全进程唯一（单例）**：只由 ``MainWindow.__init__`` 创建一次并挂在
    ``MainWindow.console`` 上，与主窗口同生命周期。**不要**在别处 ``Console(...)``
    再 new 一个 —— 暂停 / 停止 / ``is_running()`` / 运行历史 / 输出面板 /
    ``app_data.space`` 都按「只有一个」写（见模块 docstring 与
    ``ui/AGENTS.md`` §6.3）。

    ⚠️ **只跑非常耗时、长时间的计算任务**（仿真、批量计算，几分钟到几小时，且能被
    暂停/停止）。短/中并发任务用 :mod:`zmlx.ui.utils.thread_runner`，一次性 GUI 操作
    用 ``gui.add_task`` / ``gui.call``。

    Modified by DeepSeek, 2026-11-17: 补「全局唯一（单例）」与「只跑非常耗时的长任务」
    两条约定（用户确认），未改逻辑。
    """

    sig_kernel_started = QtCore.pyqtSignal()
    sig_kernel_done = QtCore.pyqtSignal()
    sig_kernel_err = QtCore.pyqtSignal(str)
    sig_refresh = QtCore.pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.kernel_err = None
        self.thread = None
        self.result = None
        self.break_point = BreakPoint(self)
        self.flag_exit = SharedValue(False)

    def get_pause(self):
        """返回是否处于暂停状态。"""
        return self.break_point.locked()

    def set_pause(self, value):
        """设置暂停/继续状态，触发界面刷新。"""
        if value != self.get_pause():
            if self.break_point.locked():
                self.break_point.unlock()
            else:
                self.break_point.lock()
            self.sig_refresh.emit()

    def get_stop(self):
        """返回是否处于停止状态。"""
        return self.flag_exit.get()

    def set_stop(self, value):
        """设置停止状态（停止时自动解除暂停）。"""
        self.flag_exit.set(value)
        if value:
            self.set_pause(False)
        self.sig_refresh.emit()

    def stop(self):
        """切换停止/运行状态（UI 按钮回调）。"""
        # ⚠️ 不用 f'{self}'：它的 repr 带**内存地址**，每次都不同 ->
        #    tag 每次都不同 -> 去重完全失效，还会把无意义地址刷进日志。
        log("execute <stop_clicked>", tag="execute <stop_clicked>")
        self.set_stop(not self.get_stop())

    def exec_file(self, fname=None):
        """执行 Python 脚本文件。

        Args:
            fname: 文件路径。
        """
        if not isinstance(fname, str):
            return
        if os.path.isfile(fname):
            self.start_func(CodeFile(fname), name="__main__")

    def start_func(
        self,
        code,
        text_beg=None,
        text_end=None,
        post_task=None,
        file=None,
        name=None,
        add_history=True,
        on_cleanup=None,
    ):
        """启动一个控制台任务（**只能在 GUI 线程调用；单任务、不排队**）.

        这是界面上唯一允许运行长任务的入口：创建一个 :class:`ConsoleThread`，
        记到 ``self.thread``，然后在内核线程里执行 ``code``。

        Args:
            code: 要执行的内容：
                - 可调用对象（函数 / 闭包）：在**内核线程**里调用；
                - :class:`CodeFile`：读取文件后执行其中的源码；
                - ``str``：直接作为 Python 源码 ``exec``；
                - ``None``：只清掉「最后一次运行」的历史（``add_history=True``
                  时），不启动任务。
            text_beg: 启动提示，蓝色打印到控制台；``None`` 不打印。
            text_end: 结束提示；``CodeFile`` 会统一改成 ``'Done'``；``None`` 不打印。
            post_task: **任务完成后的收尾回调**（无参数，**在 GUI 线程执行**）。
                只在任务**已被接受**时登记：正常结束、普通异常、``SystemExit``
                等都会走到这里；被拒绝（忙 / 文件不存在 / ``code=None``）不会执行。
                适合恢复按钮 / 状态栏。
            file: 记录用的文件名（只影响提示与运行历史）；同时写入
                ``app_data.space['__file__']``。
            name: 记录用的 ``__name__``；同时写入 ``app_data.space['__name__']``。
            add_history: 是否记进「运行历史」（默认 ``True``）；临时加载等传
                ``False``。
            on_cleanup: **必然执行**的清理回调（无参数，GUI 线程，最多一次）。
                与 ``post_task`` 的区别：
                - 任务被接受：任务结束（含异常 / ``SystemExit``）后执行，顺序是
                  ``post_task`` → ``on_cleanup``；
                - 任务未被接受（忙 / ``CodeFile`` 不存在 / ``code=None``）：
                  **立即执行**（此时别的任务可能还在跑）；
                - 线程启动失败：也会执行。
                ⚠️ 因此它**必须能处理「任务根本没跑」**的情形，不要假设结果 /
                控件状态属于本次任务。回调抛异常只打印，不会向外传播。
                ⚠️ 进程被强杀 / 事件循环先退出 / ``start_func`` 自身在参数准备
                阶段抛异常时，任何 Python 回调都无法保证执行。

        Returns:
            None: **没有返回值，也不表示启动成功**。忙 / 文件不存在时只是
            ``play_error()`` 响一声或直接返回；不会抛「忙」异常，也不会返回
            ``False``。调用方若关心是否真的跑起来，应在调用前判
            :meth:`is_running`，调用后也可再检查一次（注意瞬间完成的任务可能
            已经结束）。

        Raises:
            正常路径不抛异常；``QThread.start()`` 等底层失败可能抛出，
            此时 ``post_task`` / ``on_cleanup`` 仍会经过收尾路径执行。

        ⚠️ **线程约束**：必须在 **GUI（Qt 主）线程**调用 —— 本方法会创建
        ``QThread``、连接信号、改 ``self.thread``。``gui.start(...)`` 会先派发
        到 GUI 线程；**直接**调用 ``Console.start_func`` /
        ``MainWindow.start_func`` 不会派发，从内核 / 后台线程直接调是未定义行为。

        ⚠️ **单任务、不排队**：``self.thread`` 是唯一槽位。已有任务时本方法只
        ``play_error()`` 响一声就返回，请求被**静默丢弃**（不排队、不抛异常），
        ``post_task`` 不会执行；``on_cleanup`` 仍会立即执行。

        ⚠️ **这个槽位是全局的**：本类全进程**只有一个**实例（见模块 docstring），
        所以「控制台忙」= 整个界面**任何**地方都不能再起长任务。调用方必须自己判
        ``gui.is_running()`` 并把「忙」如实告诉用户；要并行做的是短/中任务时，别排队
        等这个槽位，改用 :mod:`zmlx.ui.utils.thread_runner`。

        ⚠️ ``post_task`` / ``on_cleanup`` 被调用时 ``self.thread`` **已经置为
        ``None``**（``is_running()`` 为 ``False``），``sig_kernel_done`` /
        ``sig_refresh`` 也已发出；此时可以安全地恢复按钮 / 刷新状态栏。

        ⚠️ **``post_task`` 只对「已接受」的任务执行**。以下情况不会调用它：
        - ``code is None``：只清历史，直接返回；
        - 控制台正忙（``is_running()``）：请求被丢弃；
        - ``CodeFile`` 指向的文件不存在：丢弃并清掉「最后一次」历史；
        - 窗口关闭或事件循环在 ``sig_done`` 被处理前退出；
        - 任务被 ``QThread.terminate()`` 强杀且 ``finished`` 未送达。

        这些「未接受 / 无法收尾」的情形，如果传了 ``on_cleanup``，会在
        ``start_func`` 返回前（被拒绝）或线程结束兜底路径里执行。

        Modified by DeepSeek, 2026-11-17: 文档补充「槽位是全局的（Console 为单例）」，
            未改逻辑。
        """
        cleanup_done = False

        def _cleanup_once():
            """执行 on_cleanup（最多一次；异常只打印）."""
            nonlocal cleanup_done
            if cleanup_done:
                return
            cleanup_done = True
            if callable(on_cleanup):
                try:
                    on_cleanup()
                except Exception as err:  # noqa: BLE001
                    print(err, file=sys.stderr)

        if code is None:  # 清除最后一次调用的信息
            try:
                if add_history:
                    add_exec_history(None)
            finally:
                _cleanup_once()
            return

        if self.is_running():
            try:
                play_error()
            finally:
                _cleanup_once()
            return

        if add_history:
            add_exec_history(
                {
                    "code": code,
                    "text_beg": text_beg,
                    "text_end": text_end,
                    "post_task": post_task,
                    "file": file,
                    "name": name,
                    "add_history": add_history,
                    "on_cleanup": on_cleanup,
                }
            )

        if isinstance(code, CodeFile):  # 此时，执行脚本文件
            if not code.exists():
                try:
                    if add_history:
                        add_exec_history(None)
                finally:
                    _cleanup_once()
                return
            file = code.abs_path()
            code = code.get_text()
            text_beg = f"Start: {file}"
            text_end = "Done"
            add_code_history(file)  # 记录代码历史
            log(
                f"execute file: {file}",  # since 230923
                tag=f"execute file: {file}",
            )

        self.result = None
        self.kernel_err = None

        app_data.space["__file__"] = file if isinstance(file, str) else ""
        app_data.space["__name__"] = name if isinstance(name, str) else ""

        if isinstance(code, str):
            self.thread = ConsoleThread(lambda: exec(code, app_data.space))  # noqa: S102
        else:
            self.thread = ConsoleThread(code)

        self.thread.post_task = post_task
        self.thread.on_cleanup = _cleanup_once
        self.thread.text_end = text_end
        self.thread.sig_done.connect(self.__kernel_exited)
        # 兜底：任务抛 SystemExit 等 BaseException 时 ConsoleThread.run 没发
        # sig_done；QThread.finished 仍会发出，保证控制台能收尾、post_task 能执行。
        self.thread.finished.connect(self.__kernel_exited)
        self.thread.sig_err.connect(self.__kernel_err)
        priority = load_priority()
        if text_beg is not None:
            # 蓝色（ANSI 34）：系统提示用统一的蓝，浅色主题下深蓝 / 暗色主题下浅蓝
            # （取色见 OutputWidget 的 _Ansi；控制台关掉「ANSI 颜色」时会被过滤成纯文本）
            print(f"\033[34m{text_beg} ({priority})\033[0m")
        self.thread.time_beg = timeit.default_timer()
        self.set_stop(False)
        self.set_pause(False)
        try:
            self.thread.start(priority_value(priority))
        except Exception:
            # 线程没启动成功：同样走一次收尾，避免 self.thread 永远非空、按钮永远灰着
            self.__kernel_exited()
            raise
        self.sig_kernel_started.emit()
        self.sig_refresh.emit()

    def start_last(self):
        """重新执行上一次的代码。"""
        last_history = get_last_exec_history()
        if last_history is not None:
            self.start_func(**last_history)

    def __kernel_exited(self):
        """内核线程完成后的回调：获取结果，打印耗时，执行善后任务.

        ⚠️ 有**两条触发路径**：``ConsoleThread.sig_done``（正常）与
        ``QThread.finished``（兜底：即使任务抛出 ``SystemExit`` 等没有发
        ``sig_done`` 的 ``BaseException``，线程结束时也会走到这里）。
        ``self.thread`` 是「只处理一次」的闸门：第一次进来就置 ``None``。

        ⚠️ ``post_task`` 放在 ``finally`` 里：即使前面的状态复位 / 信号处理
        抛异常，也会尝试执行它；它自己抛异常则只打印，不影响控制台收尾。
        """
        thread = self.thread
        if thread is None:
            return
        self.thread = None  # 先清槽位：重入 / 二条信号路径都只会处理一次
        post_task = thread.post_task
        on_cleanup = thread.on_cleanup
        try:
            self.result = thread.result  # 首先，要获得结果

            self.set_stop(False)
            self.set_pause(False)

            # ⚠️ 先把输出面板里**残留的半行**吐出来（2026-11-02）：输出面板的图片标记
            #    要求「整行匹配」，于是没有换行的尾巴会被行缓冲扣住。脚本正常结束、
            #    最后一句是 ``print('...', end='')`` 时，那半行不加这一步就永远看不到。
            #    放在「Done / Time used」之前，顺序与用户代码的输出一致。
            try:
                parent = self.parent()
                if parent is not None:
                    parent.get_output_widget().flush_pending()
            except Exception as err:  # noqa: BLE001
                print(err, file=sys.stderr)
            if thread.text_end is not None:
                # 与 Start 同一角色（系统提示），用同一个蓝
                print(f"\033[34m{thread.text_end}\033[0m")

            time_end = timeit.default_timer()
            if thread.time_beg is not None and time_end is not None:
                t = time2str(time_end - thread.time_beg)
                # 蓝色（ANSI 34）：浅色主题下深蓝、暗色主题下浅蓝（见 OutputWidget 的 _Ansi）
                print(f"\033[34mTime used = {t}\033[0m\n")

            self.sig_kernel_done.emit()
            self.sig_refresh.emit()
        finally:
            try:
                if callable(post_task):
                    post_task()
            except Exception as err:  # noqa: BLE001
                print(err, file=sys.stderr)
            finally:
                if callable(on_cleanup):
                    try:
                        on_cleanup()
                    except Exception as err:  # noqa: BLE001
                        print(err, file=sys.stderr)

    def __kernel_err(self, err):
        """内核线程异常回调：记录错误信息。"""
        self.kernel_err = err
        print(f"Error: {err}", file=sys.stderr)
        self.sig_kernel_err.emit(err)
        try:
            log(f"meet exception: {err}", tag=f"meet exception: {err}")
        except Exception as err2:  # noqa: BLE001
            print(err2, file=sys.stderr)

    def is_running(self):
        """返回内核是否正在运行。

        ⚠️ 因为 ``Console`` 是**全进程唯一的单例**（见模块 docstring），它问的就是
        「整个界面还有没有长任务在跑」—— ``gui.is_running()``、工具栏「运行」的
        enable 状态、关窗前的提醒都用这一个结果。

        Modified by DeepSeek, 2026-11-17: 文档说明该槽位是全局唯一的，未改逻辑。
        """
        return self.thread is not None

    def get_break_point(self):
        """返回断点控制器。"""
        return self.break_point

    def get_flag_exit(self):
        """返回停止标志。"""
        return self.flag_exit
