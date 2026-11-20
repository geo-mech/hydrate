"""计时器绑定 —— C++ ``cputime_log`` 的 Python 外壳 + :func:`clock` 装饰器.

C++ 对应：

- ``zml/cputime_log.h``：``cputime_log_ty`` = ``std::map<std::string,
  std::pair<std::size_t, double>>``（键 → ``(调用次数, 累计秒数)``）**外加
  一把 ``std::mutex``**；全局实例在 ``ZML_APP_STATES.cpu_log``；
- ``zml/timer.h`` / ``zml/timer_ty.h``：``ZML_TIME`` 区域计时宏与
  ``timer_ty``（``boost::timer::cpu_timer``，无 boost 时退化到 ``std::clock``）；
- ``zml/dll/exports/core.h``：``timer_summary`` / ``timer_reset`` /
  ``timer_log`` / ``timer_enabled`` / ``timer_enable`` 五个 C 导出。

启用状态**没有单独的 bool**，而是用「表是否为空」表示：
``timer_enable(true)`` 在表为空时插入哨兵键 ``"enable"`` → ``(1, 0.0)``；
``timer_enable(false)`` **清空整张表**；``timer_enabled()`` 返回「表非空」。
因此：

- 停用时 ``timer_log`` **什么都不记**（C++ ``cputime_log`` 里
  ``if (!log.empty())`` 才写）；
- 停用时 ``timer_reset`` 也是空操作（``cputime_reset`` 只在表非空时清空并
  重新插入 ``enable``）；
- ``timer_summary()`` 返回一段形如
  ``{"enable": [1, 0], "foo": [3, 0.123], }`` 的**字符串**（C++ 用
  ``ostringstream`` 拼的、近似 Python 字面量的文本）；
  :attr:`Timer.key2nt` 用 ``eval`` 解析它。

Python 侧
---------
- :class:`Timer` 是薄包装：``summary()`` 读内核字符串、``log()`` 追加一条
  「键 + 秒数」、``clear()`` / ``enabled()`` 转发内核开关；
- 模块级单例 :data:`timer` 与装饰器 :func:`clock` 使用它；``clock`` 的默认键
  是 ``f"{func.__module__}.{func.__qualname__}"``，函数抛异常时也会记一次；
- ``beg`` / ``end`` 之间的耗时由 Python 的 ``timeit.default_timer()`` 量，
  再调 ``timer_log`` 记进内核（内核再按 key 累加次数与总时长）；
- ``zmlx/exts/__init__.py`` 导入时用 ``app_data.getenv('disable_timer')``
  读开关（系统环境变量优先，其次缓存里的持久化设置），为 ``"Yes"`` 就
  ``timer.enabled(False)``（清空表 = 停用）。

线程安全
--------
- C++ 侧每次读写 ``cpu_log`` 都加 ``std::mutex``，多个线程 ``timer_log``
  是安全的；
- Python 侧的 ``Timer.__key2t`` 是**普通 dict、没有锁**：同一个 key 的
  ``beg`` / ``end`` 不要跨线程并发（后一次 ``beg`` 会覆盖前一次的起点，
  计时偏小）；不同 key 之间互不影响。``clock`` 的 key 是函数全名，所以
  **同一个被装饰函数被多个线程同时调用**也有这个问题。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 计时表结构、enable 哨兵键
与停用/清空语义、summary 的字符串格式与 eval 解析、clock 的默认键、C++ 与
Python 两侧线程安全的差别。
"""
import functools
import timeit
from ctypes import c_char_p, c_double, c_bool
from typing import Callable, Dict, Tuple, Optional

from zmlx.exts._dll import DllCore, core, make_c_char_p


class Timer:
    """函数耗时统计工具：Python 侧记起点，内核侧累加「次数 + 总秒数」。

    两个数据来源要分清：

    - **内核**（C++ ``ZML_APP_STATES.cpu_log``）：全局的
      ``map<键, (次数, 累计秒数)>``，由 :meth:`log` 写入、:meth:`summary`
      读出，带锁、跨线程安全；
    - **Python**（``self.__key2t``）：只存「这个 key 的开始时刻」，由
      :meth:`beg` / :meth:`end` 维护，无锁、只适合单线程用法。

    支持三种用法：:meth:`__call__`（``timer('key', func, ...)``）、
    :func:`clock` 装饰器、以及手动 ``beg`` / ``end`` 配对。

    Attributes:
        co (DllCore): 与底层 C++ 核心模块交互的接口实例（构造时会在它上面
            注册 ``timer_summary`` / ``timer_log`` / ``timer_reset`` /
            ``timer_enabled`` / ``timer_enable`` 五个导出）。

    Modified by DeepSeek, 2026-11-20: 补两个数据来源（内核全局表 + Python
    起点表）、三种用法与构造时注册的导出。
    """

    def __init__(self, co: DllCore):
        """初始化计时器实例并注册内核的 5 个 ``timer_*`` 导出。

        Args:
            co (DllCore): 必须为 DllCore 类型实例，用于底层 C++ 交互。
                通常是模块级单例 ``_dll.core``。

        Raises:
            AssertionError: 当 ``co`` 不是 :class:`DllCore` 实例时抛出。

        Note:
            每次构造都会 ``co.use(...)`` 一遍；同一个 ``core`` 上重复构造
            第二个 ``Timer`` 会触发 ``function <timer_...> already exists``
            警告（注册保留第一次，功能不受影响，但没必要）。

        Modified by DeepSeek, 2026-11-20: 补"构造时注册哪 5 个导出"与重复
        构造同一 ``core`` 的警告行为。
        """
        assert isinstance(
            co, DllCore), f'the type of <co> should be {type(DllCore)}'
        co.use(c_char_p, 'timer_summary')
        co.use(None, 'timer_log', c_char_p, c_double)
        co.use(None, 'timer_reset')
        co.use(c_bool, 'timer_enabled')
        co.use(None, 'timer_enable', c_bool)
        self.__key2t = {}
        self.co = co  # core

    def __call__(self, key: str, func: Callable, *args, **kwargs):
        """执行函数并记录耗时（异常直接传播，但**不会**记这次耗时）。

        等价于 ``beg(key)`` → ``func(*args, **kwargs)`` → ``end(key)``。

        Args:
            key (str): 函数标识符，建议使用 ``__name__`` / 函数全名
            func (Callable): 要计时的可调用对象
            *args: 传递给 func 的位置参数
            **kwargs: 传递给 func 的关键字参数

        Returns:
            Any: 被调用函数的返回结果

        Raises:
            异常类型: 传播被调用函数抛出的任何异常。

        Note:
            - ⚠️ 实现里没有 ``try/finally``：``func`` 抛异常时不会调用
              :meth:`end`，这次耗时**不会**被记录，且 ``key`` 的起点会一直
              留在 ``__key2t`` 里（下次 ``beg`` 覆盖）。
            - 需要"异常也计时"请用 :func:`clock`（它用 ``try/except`` 保证
              两条路径都 ``end``），或自己写 ``try/finally``。

        Modified by DeepSeek, 2026-11-20: 补"没有 try/finally：异常时不记
        耗时、起点留在表里"这一实际行为，并指向 ``clock`` 的差异。
        """
        self.beg(key)
        r = func(*args, **kwargs)
        self.end(key)
        return r

    def __str__(self) -> str:
        """生成耗时统计摘要。

        Returns:
            str: 格式化字符串，包含各函数累计耗时和调用次数的统计信息
        """
        return self.summary()

    def summary(self) -> str:
        """读取内核的耗时统计摘要（原始字符串，未解析）。

        来自 C++ ``timer_summary()``（``cputime_get_summary``）：把
        ``cpu_log`` 整张表拼成 ``{"键": [次数, 累计秒数], ... }`` 的文本，
        停用时是 ``"{}"``。

        Returns:
            str: 上述格式的字符串；键 ``"enable"`` 是启用哨兵，值为
            ``[1, 0]``（C++ 侧是 ``(1, 0.0)``，见模块文档）。

        Note:
            这是**文本**，不是 dict；要结构化数据用 :attr:`key2nt`。
            键里的引号 / 反斜杠没有转义，键名特殊时 ``eval`` 会失败。

        Modified by DeepSeek, 2026-11-20: 补字符串格式、``enable`` 哨兵项、
        停用时为 ``"{}"``，以及键未转义导致 ``eval`` 可能失败。
        """
        return self.co.timer_summary().decode()

    @property
    def key2nt(self) -> Dict[str, Tuple[int, float]]:
        """把内核摘要 ``eval`` 成 Python 字典。

        Returns:
            Dict[str, Tuple[int, float]]: 键 → ``(n 次调用, 总秒数)``。
            ⚠️ 值实际是 **list**（``[n, 秒数]``）而不是 tuple —— 源文本里
            写的就是方括号，``eval`` 不会转成 tuple；类型注解沿用历史写法。
            计时器停用、解析失败或没有 DLL 时返回 ``{}``。

        Note:
            - 会 ``pop('enable')`` 去掉启用哨兵，所以正常结果里只有真正
              记录过的键；
            - 用 ``eval`` 解析 C++ 拼的文本：键里含引号 / 反斜杠等特殊字符
              时会解析失败并**静默返回 ``{}``**（实现如此）；
            - 解析失败不抛异常（``try/except Exception``）。

        Modified by DeepSeek, 2026-11-20: 改正值的实际类型（是 list 不是
        tuple）、补 ``pop('enable')`` 与解析失败静默返回 ``{}``。
        """
        try:
            tmp = eval(self.summary())
            tmp.pop('enable', None)
            return tmp
        except Exception:
            return {}

    def log(self, name: str, seconds: float):
        """向内核追加一条耗时记录（同名的会累加）。

        转发 C++ ``timer_log(key, seconds)``（``cputime_log``）：键不存在就
        插入 ``(1, seconds)``，已存在则 ``次数 +1``、``总秒数 += seconds``。

        Args:
            name (str): 过程名称标识符（UTF-8 传给内核）。
            seconds (float): 耗时秒数。

        Note:
            - **停用时是空操作**：C++ 只在 ``cpu_log`` 非空（启用）时记录，
              所以这里不报错、也不计数；
            - 名称里含引号等特殊字符不会影响写入，但会让
              :attr:`key2nt` 的 ``eval`` 解析失败（见 :meth:`summary`）。

        Modified by DeepSeek, 2026-11-20: 补内核累加规则（同名 +1 / 时间累加）
        与"停用时是空操作"。
        """
        self.co.timer_log(make_c_char_p(name), seconds)

    def clear(self):
        """
        清空计时器已累计的统计记录（调用内核 ``timer_reset``）。

        清空后 :meth:`summary` / :attr:`key2nt` 从空表重新开始累计；计时器的启用
        状态会被保留（原本启用则仍启用；原本停用则本次调用为空操作 —— 内核在停用
        状态下既不记录也不重置）。

        Notes:
            只清内核侧的统计，不会清 Python 侧由 :meth:`beg` 记录、尚未 :meth:`end`
            的开始时刻，所以正在计时的过程仍能正常结束并写入新记录。

        Modified by DeepSeek, 2026-11-20: 补清空范围、启用状态的保留语义，以及与
        ``beg`` / ``end`` 正在进行的计时互不影响。
        """
        self.co.timer_reset()

    def enabled(self, value: Optional[bool] = None) -> bool:
        """控制或查询计时器开关状态。

        转发内核 ``timer_enable`` / ``timer_enabled``。内核没有单独的开关
        变量，而是用「``cpu_log`` 表是否为空」表示启用（见模块文档）。

        Args:
            value (bool|None):
                当为 None 时返回当前状态；
                当为 bool 时设置启用状态：
                  - ``True``：表为空时插入哨兵键 ``"enable"``；
                  - ``False``：**清空整张表**（已累计的统计一并丢失）。

        Returns:
            bool: 设置/查询之后内核报告的启用状态（``timer_enabled()``）。

        Note:
            - DLL 未加载时 ``timer_enabled`` 不存在，调用会因
              ``None`` 不可调用而抛 ``TypeError``；
            - 想"停用但不丢统计"做不到：内核没有这个状态（停用即清空）。

        Modified by DeepSeek, 2026-11-20: 补内核用"表非空"表示启用、True 插
        ``enable`` 哨兵 / False 清表，以及设置后返回实际状态。
        """
        if value is not None:
            self.co.timer_enable(value)
        return self.co.timer_enabled()

    def beg(self, key: str):
        """记录指定键的**开始时刻**（只在 Python 侧，不碰内核）。

        Args:
            key (str): 计时标识符（同 :meth:`log` 的键名）。

        Note:
            - 时刻用 ``timeit.default_timer()`` 取（Windows 上是
              ``time.perf_counter``，单调、适合测耗时，不是墙钟时间）；
            - 同一个 key 重复 ``beg`` 会**覆盖**旧起点，不报错；
            - ``__key2t`` 是普通 dict、无锁：跨线程用同一个 key 会互相覆盖。

        Modified by DeepSeek, 2026-11-20: 补"只在 Python 侧、不碰内核"、
        时刻来源（``timeit.default_timer``）与重复 beg 覆盖旧起点。
        """
        self.__key2t[key] = timeit.default_timer()

    def end(self, key: str):
        """结束指定键的计时，把「本次耗时」追加到内核统计。

        Args:
            key (str): 已启动计时的唯一标识符。

        Returns:
            None: 无返回值。

        Note:
            - ⚠️ **没有对应的起点时静默返回**，不抛 ``KeyError``（实现用的是
              ``dict.get`` 后判空）；旧文档写的 ``KeyError`` 与实现不符。
            - 起点**不会**被删除：``end`` 之后 ``__key2t[key]`` 仍是那个
              时刻，再次 ``end`` 会把「从那个起点到现在」的更大耗时再记一笔；
              重新计时请先 ``beg``。
            - 实际写入内核的是 ``timeit.default_timer() - t0``（秒）；
              计时器停用时 ``log`` 是空操作，所以也不会出现在统计里。

        Modified by DeepSeek, 2026-11-20: 改正"没有起点会抛 KeyError"的旧说明
        （实现是静默返回）、补起点不会删除 / 重复 end 会重复记，以及停用语义。
        """
        t0 = self.__key2t.get(key)
        if t0 is not None:
            assert isinstance(t0, (float, int)), f"t0 must be float|int, but got {type(t0)}"
            cpu_t = timeit.default_timer() - t0
            self.log(key, cpu_t)


timer = Timer(co=core)


def clock(func: Callable, *, key=None) -> Callable:
    """函数耗时统计装饰器（支持异常传播）。

    通过模块级单例 :data:`timer` 记录被装饰函数的执行耗时；包装函数在
    ``functools.wraps`` 之后仍带 ``__wrapped__`` 等元信息。

    键的选择（实现如此）：
        - ``key`` 是**非空 str** → 用它；
        - 否则用 ``f"{func.__module__}.{func.__qualname__}"``
          （注意不是裸 ``__name__``，所以同名不同类/不同模块不会混）。

    计时路径：``timer.beg(name)`` → 执行 → ``timer.end(name)``；
    正常返回与抛异常两条路径都会 ``end``（异常在 ``end`` 之后原样 ``raise``），
    所以抛异常的那次**也会**计入统计。

    Args:
        func (Callable): 需要计时的函数
        key (str|None): 自定义计时键名；None 或空串时用函数全名

    Returns:
        Callable: 装饰后的函数

    示例:
        >>> @clock
        ... def function_a():
        ...     pass

        >>> @clock(key='My function')
        ... def function_b():
        ...     pass

    Note:
        - 用的是**全局** ``timer``，开关由 ``timer.enabled(...)`` 控制；
          停用时只量时间、不写统计（见 :meth:`Timer.log`）。
        - 同一个 key 被多个线程并发调用时，``beg`` / ``end`` 会互相覆盖起点
          （见模块文档的「线程安全」）。

    Modified by DeepSeek, 2026-11-20: 补 key 的选择规则（非空 str 才用，否则
    ``module.qualname``）、正常/异常两条路径都 end，以及全局 timer 与线程约定。
    """

    @functools.wraps(func)
    def clocked(*args, **kwargs):
        """``clock`` 返回的计时包装函数（内部使用）。

        负责 ``beg`` / ``end`` 配对；``functools.wraps`` 会把本 docstring 覆盖为
        被装饰函数的 docstring。

        Modified by DeepSeek, 2026-11-20: 补 docstring。
        """
        if isinstance(key, str) and len(key) > 0:
            name = key
        else:
            name = f"{func.__module__}.{func.__qualname__}"

        timer.beg(name)
        try:
            result = func(*args, **kwargs)
            timer.end(name)
            return result
        except Exception as e:
            timer.end(name)
            raise e

    return clocked
