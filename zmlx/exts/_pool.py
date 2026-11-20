"""线程池（ThreadPool）—— ``zml::thread_pool_ty`` 的**句柄**封装.

C++ 对应：

- ``zml/thread_pool.h``：``thread_pool_ty``，内部是
  ``boost::asio::thread_pool``，另有 ``post`` / ``sync`` / ``parallel_for``；
- ``zml/dll/exports/thread_pool.h``：``new_thread_pool`` /
  ``del_thread_pool`` / ``thread_pool_join`` / ``thread_pool_wait`` /
  ``thread_pool_stop`` / ``thread_pool_sync`` 六个 C 导出。

⚠️ **Python 侧不能提交任务**：本模块只暴露「创建 / 等待 / 停止 / 销毁」，
没有 ``post`` / ``parallel_for`` 的绑定（它们是 C++ 模板）。它的用途是当
**句柄**交给内核：``Seepage.iterate(..., pool=pool)``、
``tfc.iterate(..., pool=pool)`` 等导出接收 ``pool.handle``，由 **C++** 把
整步任务 post 进池里并**立即返回**（那些 API 于是返回 ``None``）；Python 侧
随后用 :meth:`ThreadPool.sync` / :meth:`~ThreadPool.wait` /
:meth:`~ThreadPool.join` 等待。线程的创建、调度与回收全部在内核。

四个等待/停止方法（很容易混）
------------------------------
=========================  =============================================  ================
方法                       C++ 调用                                       之后还能用池？
=========================  =============================================  ================
:meth:`~ThreadPool.sync`   ``thread_pool_ty::sync``（内核自实现屏障）       ✅ 能
:meth:`~ThreadPool.wait`   ``wait()``：等任务完成，**不** join 线程         ⚠️ 以 ``sync`` 为准
:meth:`~ThreadPool.join`   ``join()``：等任务完成并回收线程                 ❌ 视为终止
:meth:`~ThreadPool.stop`   ``stop()``：只发停止信号，不等待                 ❌ 不应再依赖
=========================  =============================================  ================

- ``sync`` 是内核在 ``boost::asio::thread_pool`` 之上**自己加**的：
  ``post`` 时 ``_Mylevel++``、任务结束 ``_Mylevel--``，``sync`` 自旋等它回到
  0（``boost::this_thread::yield()``）。C++ 注释明确写「不停止线程池，因此，
  线程池在后续还可以再使用」。
- ``wait`` / ``join`` / ``stop`` 是 ``boost::asio::thread_pool`` 的原义；
  C++ 侧只在 ``sync`` 上承诺可复用，所以"等完还要继续用"请一律用 ``sync``。
- ``stop`` 不会阻塞到当前任务结束，也不保证排队任务都被执行；要等任务跑完
  请接着调 ``wait`` / ``sync``。

构造与生命周期
--------------
- ``ThreadPool(num_threads=0)``：``num_threads > 0`` → 指定线程数；``<= 0``
  → C++ 走默认构造（线程数由 boost 决定，内核自己的分块数 ``_Mycount`` 取
  ``max(hardware_concurrency, 1)``）。
- 继承 :class:`~zmlx.exts._utils.HasHandle`：构造时 ``new_thread_pool``，
  Python 对象被回收时 ``__del__`` → ``del_thread_pool`` → ``delete``。建议在
  销毁前先 ``sync()``（或 ``wait()``）把任务等完。
- 传 ``handle=...`` 构造时只保存引用、**不**负责释放（借用语义）。

线程、GIL 与回调
----------------
- 池里的任务在 **C++ 工作线程**上执行；ctypes 调用期间 GIL 已释放，所以
  ``sync()`` 阻塞的是调用它的 Python 线程，其它 Python 线程仍可运行。
- 内核 post 的 lambda 只调用 C++。**不要在池任务里回调 Python**：若把
  Python 求解器（``scipy_sol`` / ``cuda_sol`` 的 ``fn``）与 ``pool=`` 一起
  用，求解回调会落在 C++ 工作线程上 —— 能跑，但要自己承担 GIL 争用与线程
  安全风险，见 ``_dll`` 模块文档的「线程与 GIL」。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— Python 侧不能提交任务、
sync/wait/join/stop 与 boost::asio::thread_pool 的对应表、构造与句柄生命周期、
线程/GIL 约定。
"""
from ctypes import c_void_p, c_int
from typing import Optional

from zmlx.exts._dll import core
from zmlx.exts._utils import HasHandle


class ThreadPool(HasHandle):
    """
    内核线程池（C++ ``zml::thread_pool_ty``）的 Python 句柄。

    本类**不提供提交任务的接口**：把实例传给
    ``Seepage.iterate(..., pool=pool)`` / ``tfc.iterate(..., pool=pool)`` 后，
    由内核把任务 post 进池并立即返回；再用 :meth:`sync` / :meth:`wait` /
    :meth:`join` 等待。四个等待/停止方法的区别、线程与 GIL 的约定见
    ``zmlx/exts/_pool.py`` 的模块文档。

    Note:
        继承 :class:`~zmlx.exts._utils.HasHandle`：自建实例在回收时自动
        ``delete``（析构会销毁池），``handle=`` 传入的实例只是借用、不释放。

    Modified by DeepSeek, 2026-11-20: 补类职责（不能提交任务、只作句柄）、
    与 ``HasHandle`` 的所有权关系，并指向模块文档的四个等待方法对比。
    """
    core.use(c_void_p, 'new_thread_pool', c_int)
    core.use(None, 'del_thread_pool', c_void_p)

    def __init__(self, num_threads: int = 0, handle: Optional[c_void_p] = None):
        """
        创建线程池（或包装已有的句柄）。

        Args:
            num_threads (int, optional): 工作线程数。默认为 0：
                - ``> 0``：C++ 用 ``thread_pool_ty(num_threads)``；
                - ``<= 0``（含 0 和负数）：C++ 用默认构造，线程数由
                  ``boost::asio::thread_pool`` 决定（通常为硬件并发数），
                  内核分块数 ``_Mycount = max(hardware_concurrency, 1)``。
            handle (c_void_p, optional): 已有的 C++ 句柄。给定时**忽略**
                ``num_threads``，且该对象只借用句柄、不负责释放。

        Note:
            DLL 未加载时 ``new_thread_pool`` 返回 ``None``，``HasHandle`` 会
            因此拿到空句柄（此时本对象不可用，但构造不会抛异常）。

        Modified by DeepSeek, 2026-11-20: 补 num_threads 三种取值（>0 / 0 /
            负数）对应的 C++ 构造、handle 的借用语义，以及无 DLL 时的行为。
        """
        super().__init__(
            handle,
            lambda: core.new_thread_pool(num_threads),
            core.del_thread_pool)

    core.use(None, 'thread_pool_join', c_void_p)

    def join(self):
        """
        等待所有已提交任务执行完毕，并回收（join）线程池中的工作线程。

        直接转发到 C++ 的 ``zml::thread_pool_ty::join``（即
        ``boost::asio::thread_pool::join()``）。工作线程被回收后线程池通常应视为
        不可再用；只想等任务结束、之后还要继续提交任务时，请用 :meth:`sync`
        （C++ 侧明确承诺 ``sync`` 不停止线程池、后续还可以再使用）。

        Returns:
            None: 无返回值（C++ 侧返回 void）。

        Modified by DeepSeek, 2026-11-20: 补与 ``wait`` / ``sync`` 的区别、底层
        C++ 接口以及返回值说明。
        """
        return core.thread_pool_join(self.handle)

    core.use(None, 'thread_pool_wait', c_void_p)

    def wait(self):
        """
        等待所有已提交任务执行完毕（不 join 工作线程）。

        直接转发到 C++ 的 ``zml::thread_pool_ty::wait``（即
        ``boost::asio::thread_pool::wait()``）。与 :meth:`join` 相比它不回收线程；
        但"等待之后还要继续复用线程池"的语义请以 :meth:`sync` 为准 —— C++ 侧只在
        ``sync`` 上承诺"不停止线程池，因此线程池在后续还可以再使用"。

        Returns:
            None: 无返回值（C++ 侧返回 void）。

        Modified by DeepSeek, 2026-11-20: 区分 ``wait`` 与 ``join``（不 join 线程），
        并指向内核明确保证可复用的 ``sync``。
        """
        return core.thread_pool_wait(self.handle)

    core.use(None, 'thread_pool_stop', c_void_p)

    def stop(self):
        """
        请求停止线程池（不等待队列中的任务完成）。

        直接转发到 C++ 的 ``zml::thread_pool_ty::stop``（即
        ``boost::asio::thread_pool::stop()``）。它只发出停止信号：不会阻塞到
        当前任务结束，也不保证排队中的任务都被执行；要等任务跑完请用
        :meth:`wait` 或 :meth:`sync`。

        Returns:
            None: 无返回值（C++ 侧返回 void）。

        Modified by DeepSeek, 2026-11-20: 补"只发停止信号、不等待任务"的语义，
        以及与 ``wait`` / ``sync`` 的配合方式。
        """
        return core.thread_pool_stop(self.handle)

    core.use(None, 'thread_pool_sync', c_void_p)

    def sync(self):
        """
        同步等待当前存在的任务 (不停止线程池，因此，线程池在后续还可以再使用)

        直接转发到 C++ 的 ``zml::thread_pool_ty::sync``：内核在
        ``boost::asio::thread_pool`` 之上自己维护「未完成任务数」
        ``_Mylevel``（``post`` 时 +1、任务结束时 -1），本方法自旋
        （``boost::this_thread::yield()``）等到它回到 0，是**真正的屏障** ——
        返回时所有 post 过的任务都已执行完。

        与 :meth:`join` / :meth:`wait` 的区别：C++ 侧只在本方法上承诺
        「不停止线程池，因此，线程池在后续还可以再使用」；等完还要继续用池
        就一律用它。

        Returns:
            None: 无返回值（C++ 侧返回 void）。

        Note:
            - 阻塞调用线程；ctypes 调用期间 GIL 已释放，其它 Python 线程
              仍可运行。
            - 只等**当前已 post** 的任务；返回后再 post 的任务需要再次
              ``sync``。
            - 没有超时 / 取消参数：任务不结束就一直等。
            - 池任务里的 C++ 异常由 ``post`` 的包装捕获、压进内核错误队列
              （``thread_pool.h`` 的 ``ZML_ERROR``），不会从 ``sync`` 里抛出；
              之后任意经 ``DllCore.run`` 的调用会按 ``_dll`` 的规则把它打印
              或抛成 ``RuntimeError``（本方法自身也是 ``run`` 包装的，所以
              等待期间新压入的错误会在返回前被 ``check_error`` 抛出）。

        Modified by DeepSeek, 2026-11-20: 补内核自实现屏障的机制、与
        join/wait 的区别、返回值与阻塞语义。
        """
        return core.thread_pool_sync(self.handle)
