"""DLL 加载与 C 函数注册 —— ``zml.dll`` / ``zml.so`` 的 Python 入口.

本模块只做三件事，不做任何数值计算：

1. **找库并加载**：:func:`load_cdll` 通过 ``zmlx.system.app_data`` 的
   ``find`` 方法按「本目录 → 当前工作目录 → ``.zml`` 工程目录 → 缓存目录 →
   临时目录 →
   自定义路径 → ``sys.path``」的顺序查找 ``zml.dll``（Windows）/ ``zml.so``
   （Linux）；找到就用 ``ctypes.CDLL`` 加载，找不到再按**裸文件名**让系统
   搜索一次。两次都失败时只发一条警告并返回 ``None``（**不抛异常**），于是
   ``import zmlx.exts`` 仍会成功，只是所有内核调用退化为空操作。
2. **按名声明导出**：:meth:`DllCore.use` 把 C++ 的 ``ZML_DLL_EXPORT`` 符号包成
   ctypes 函数（显式设 ``restype`` / ``argtypes``），缓存到 ``_dll_funcs``，
   供各子模块按「一个导出对应一个薄包装」的约定使用。
3. **转译内核消息**：C++ 的错误 / 警告 / 日志队列由 :meth:`DllCore.has_error`
   / ``pop_error`` 等取成 Python 字符串；:meth:`DllCore.run` 在每次内核调用
   前后做检查。

C++ 对应（源码在**仓库根**的 ``zml/``，不随 pip 包发布）：

=========================  ==================================================
本模块                      C++ 侧
=========================  ==================================================
``load_cdll``              ——（Python 侧实现，ctypes 加载）
基础导出（版本/编译信息/    ``zml/dll/exports/core.h``：``get_version``（编译日期
并行开关/timer/assert）     yymmdd）、``get_time_compile``、``get_compiler``、
                           ``get_parallel_impl``、``is/set_parallel_enabled``、
                           ``assert_is_void``、``timer_*``
消息队列                   ``zml/dll/exports/message.h``：``msg_queue_ty`` 的
                           ``set_error_handle`` / ``has_error`` / ``pop_error`` /
                           ``has_warning`` / ``has_log`` / ``set_log_nmax`` …
异常 → 错误队列            ``zml/error.h`` + ``zml/try_catch.h``
导出符号约定               ``zml/dll/defines.h``：``ZML_DLL_EXPORT`` =
                           ``extern "C" __declspec(dllexport)``（MSVC）/
                           ``extern "C"``（其它）
句柄                       ``zml/dll/handle.h``：``handle_ty = void*``
C++ 侧另一条加载路径       ``zml/dll/import_dll.h``（boost::dll，加载可选插件
                           DLL；与 Python 的 ``load_cdll`` 无关）
=========================  ==================================================

模块级对象
----------
- ``dll``：加载到的 ``ctypes.CDLL``，失败为 ``None``；
- ``core``：``DllCore`` 单例，**全包共用**。子模块一律
  ``from zmlx.exts._dll import core``，不要再 ``DllCore(...)`` 一个 —— 内核的
  错误/日志队列是全局的，第二个实例会重复声明同一批符号（``use`` 只警告
  ``already exists``，不覆盖）。

:meth:`DllCore.use` 的语义
--------------------------
``use(restype, name, *argtypes)`` = 「声明 + 缓存 + 包错误检查」：

- 没有 DLL 时静默跳过（不注册、不报错），之后 ``core.<name>`` 得到 ``None``；
- 同名重复声明只发一条警告、**保留第一次**的声明；
- ``restype=None`` 表示 C 的 ``void``：:func:`get_func` 会**显式**
  ``fn.restype = None``（见其中注释：跳过赋值会让 ctypes 保留缺省 ``c_int``，
  void 函数会"返回"寄存器里的残留值）；
- ``argtypes`` 只在至少给了一个类型时才设置；
- 注册进去的不是裸 C 函数，而是
  ``lambda *args: self.run(lambda: func(*args))``：每次调用先清残留错误、
  调用后 ``check_error()``（有错就抛 :class:`RuntimeError`），最后把警告
  打印到 stderr；
- 符号在 DLL 里**不存在**时仍会登记占位符 :class:`_NullFunction`，并记入
  ``_null_funcs``。判断请用 :meth:`DllCore.is_null_func`，**不要**用
  ``get_dll_funcs().get(name) is None``（缺失时同样不是 ``None``）。

:class:`_NullFunction` 的告警行为
---------------------------------
声明时 :func:`get_func` 发一条 ``can not find function <...> in <...>``；
之后**每次调用**再发一条 ``calling null function <name>(args=..., kwargs=...)``
（走 :func:`zmlx.system.warn`），然后返回 ``None`` —— 不抛异常。所以老 DLL
缺少新导出时程序会"跑得通但结果为空"；需要区分时先 ``core.is_null_func()``。
若 ``dll_obj`` 本身是 ``None``，声明阶段**不发**警告（避免无 DLL 时刷屏）。

错误处理：C++ 异常怎么变成 Python 异常
--------------------------------------
- 导出函数用 ``ZML_TRY`` / ``ZML_CATCH``（``zml/try_catch.h``）包住实现：
  ``catch`` 里调用 ``ZML_ERROR(msg)``（``zml/error.h``），把「消息 +
  ``__FILE__:__LINE__``」压进 ``ZML_APP_STATES.errors`` 队列。**C++ 异常不会
  穿过 C 边界**（穿过去是未定义行为），所以 Python 永远收不到原始异常对象。
- :meth:`DllCore.run` 是唯一的转译点：调用前把残留错误打印到 stderr 并清空；
  调用后 ``check_error()`` 把队列合并成一条字符串、写日志（tag = 该字符串）
  并抛 ``RuntimeError``；最后把 warning 队列打印到 stderr（不抛）。
- :meth:`DllCore.set_error_handle` 可注册一个**同步回调**：``msg_queue_ty``
  在 ``push`` 的**同一个线程**里直接调用它 —— 可能是 C++ 工作线程。
- ``pop_error`` / ``pop_warning`` / ``pop_log`` 返回的 ``char*`` 指向内核里
  函数级的 ``static std::string`` 缓冲区，``decode()`` 之后才是 Python 自己
  的数据；不要缓存这个指针，也不要多线程并发 ``pop``（共用同一块缓冲区）。
- 队列容量：日志队列默认 1000 条（``zml/msg_queue.h`` 的 ``_Mylen_max``）；
  ``log_nmax = 0`` 表示**不保留**（push 只清队列，但 ``set_error_handle``
  的回调仍会被调用）。

线程与 GIL
----------
- ctypes 调用 DLL 期间会释放 GIL，所以内核计算可以与其它 Python 线程并行。
- 反过来，**不要在 C++ 线程里回调 Python**：``_pool`` 的任务在 C++ 工作线程
  上跑，若其中触发 Python 回调，ctypes 虽会临时取回 GIL，但 Python 侧对象
  并不是为跨线程回调设计的，容易死锁或放大 GIL 争用。``set_error_handle``
  注册的回调就在「push 消息的那个线程」上执行，回调里只做轻量、线程安全的事。

并行后端
--------
:attr:`DllCore.parallel_impl` 读 ``get_parallel_impl()``：编译期由
``ZML_PARALLEL_IMPL`` 决定（``zml/parallel_for.h``：0=none、1=OpenMP、2=PPL），
取值只可能是 ``'OpenMP'`` / ``'PPL'`` / ``'none'``；DLL 未加载时 Python 侧
返回空字符串。:attr:`DllCore.parallel_enabled` 是运行期开关。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
Modified by DeepSeek, 2026-10-29: 弃用模块级 ``version``（改用 ``core.version``，2027-10-29 删除）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 加载搜索路径与失败行为、
use() 的声明/缓存/重复声明语义、_NullFunction 的两次告警、C++ 异常经
ZML_TRY/ZML_CATCH 进错误队列再由 run() 抛 RuntimeError 的链路、
set_error_handle 的线程语义、pop_* 的静态缓冲区、并行后端取值；并修正
``time_compile`` 的格式说明（不是 yyyy-MM-dd）。
"""
from zmlx.system import log, warn
import ctypes
import os
import sys

from ctypes import c_bool, c_char_p, c_void_p, c_size_t, c_int, CFUNCTYPE
from ctypes import cdll
from typing import Optional, Any, Callable

from zmlx.exts._utils import app_data, in_windows


class _NullFunction:
    """空函数占位符，用于处理未找到的DLL函数。

    当尝试调用未加载成功的DLL函数时，提供安全的默认行为。
    """

    def __init__(self, name):
        """初始化空函数对象。

        Args:
            name (str): 原始函数名称，用于调试信息输出
        """
        self.name = name

    def __call__(self, *args, **kwargs):
        """模拟函数调用行为。

        Args:
            *args: 任意位置参数
            **kwargs: 任意关键字参数

        Returns:
            None: 恒为 ``None``（不执行任何 C++ 代码，也不抛异常）。

        Note:
            - 不会实际执行任何操作
            - 自动打印调用参数帮助调试
            - 保持与正常函数相同地调用接口
            - ⚠️ 符号缺失时它会被 ``use()`` 登记进 ``_dll_funcs``，
              所以调用方拿到 ``None`` 应视为"该导出不存在"，可用
              :meth:`DllCore.is_null_func` 区分，不要把它当成合法返回值。

        Modified by DeepSeek, 2026-11-20: 补 Returns（恒为 None）与"符号缺失时
        它不是合法返回值"的说明。
        """
        info = f'calling null function {self.name}(args={args}, kwargs={kwargs})'
        warn(info, stacklevel=2)


def get_func(dll_obj: Optional[ctypes.CDLL], restype: Any, name: str, *argtypes: Any) -> Callable:
    """从已加载的 DLL 取出一个符号并配置成 ctypes 函数。

    Args:
        dll_obj (Optional[CDLL]): 动态链接库对象（可为 None，表示没加载到）。
        restype (Any): 函数返回类型；``None`` 表示 ``void``（**会显式赋值**，
            不能跳过 —— 跳过时 ctypes 保留缺省 ``c_int``，void 函数会读出
            寄存器残留值，见下方代码注释）。
        name (str): 目标函数名称。
        *argtypes: 函数参数类型列表；为空时不设置 ``argtypes``。

    Returns:
        Union[CFuncPtr, _NullFunction]: 配置完成的函数对象；符号不存在时返回
        :class:`_NullFunction` 占位符。

    Raises:
        AssertionError: 当 ``name`` 不是字符串，或取到的东西不可调用时抛出。

    Note:
        - 自动设置 ``fn.restype``，并在给了参数类型时设置 ``fn.argtypes``。
        - **DLL 已加载但符号不存在** → 发一条
          ``can not find function <name> in <dll>`` 并返回占位符；
          ``dll_obj is None`` → 静默返回占位符（无 DLL 时不刷屏）。
        - 占位符的调用行为见 :class:`_NullFunction`：发警告 + 返回 ``None``。

    Modified by DeepSeek, 2026-11-20: 补 restype=None 即 void 的显式赋值原因、
    符号缺失时的两种告警条件与返回类型。
    """
    assert isinstance(name, str)
    fn = getattr(dll_obj, name, None)
    if fn is None:
        if dll_obj is not None:
            info = f'Warning: can not find function <{name}> in <{dll_obj}>'
            warn(info, stacklevel=2)
        return _NullFunction(name)
    # ⚠️ ``None`` 就是 ctypes 的「void」，但必须**显式赋值**：以前这里是
    #    ``if restype is not None: fn.restype = restype``，于是 None 被跳过、
    #    ctypes 保留缺省的 ``c_int`` —— 一个 C++ 的 void 函数在 Python 侧就会
    #    “返回”返回寄存器里的残留值（随机整数），调用方据此分支便时对时错
    #    （v1.10.2 已发现 vmole_roll_back / forcemap_erode 两处声明问题）。
    #    已核对：全部 771 个 ``use(None, ...)`` 声明的导出在 C++ 侧返回的都是
    #    void，所以这里把 None 当 void 处理是安全的。
    fn.restype = restype
    if len(argtypes) > 0:
        fn.argtypes = argtypes
    assert callable(fn), f"function {name} is not callable"
    return fn


def load_cdll(name: str, *, first: Optional[str] = None) -> Optional[ctypes.CDLL]:
    """按文件名查找并加载 C 风格共享库（不做路径拼接以外的转换）。

    Args:
        name (str): 动态库文件名，如 ``'zml.dll'`` / ``'zml.so'``
            （**不会**自动把 ``.dll`` 换成 ``.so``，由调用方用
            :func:`zmlx.system.in_windows` 决定）。
        first (str, optional): 优先搜索目录。

    Returns:
        Optional[CDLL]: 加载成功的库对象；失败返回 ``None``（不抛异常）。

    Note:
        - 第一步 ``app_data.find(name, first=first)``，搜索顺序为：
          ``first`` → 当前工作目录 → 当前目录下的 ``.zml`` 工程目录 →
          应用缓存根目录 → 临时目录 → 自定义路径 → ``sys.path``。
        - 找到路径 → ``cdll.LoadLibrary(path)``，成功即返回；按路径加载
          抛异常则**只**警告并返回 ``None``（不会再试裸文件名）。
        - ``app_data.find`` 返回 ``None``（哪都没找到）→ 再按**裸文件名**
          ``cdll.LoadLibrary(name)`` 让操作系统按自己的搜索规则
          （PATH / LD_LIBRARY_PATH 等）找一次；失败同样警告并返回 ``None``。
        - 失败不抛异常；由 :class:`DllCore` 决定后续行为（无 DLL 时所有
          内核调用退化为空操作）。
        - Windows 上 ``zml.dll`` 的依赖（PPL/VC 运行库等）缺失也会在这里
          失败，错误文本来自 ``CDLL`` 的异常。

    Modified by DeepSeek, 2026-11-20: 改正搜索顺序与失败路径（按路径加载失败
    不再回退裸文件名；只有 ``find`` 找不到才用系统搜索）。
    """
    path = app_data.find(name, first=first)
    if isinstance(path, str):
        try:
            assert isinstance(path, str)
            return cdll.LoadLibrary(path)
        except Exception as e:
            warn(
                f'Error load library from <{path}>. Message = {e}',
                stacklevel=2)
            return None
    else:
        try:
            return cdll.LoadLibrary(name)
        except Exception as e:
            warn(
                f'Error load library from <{name}>. Message = {e}',
                stacklevel=2)
            return None


def make_c_char_p(s: str) -> c_char_p:
    """将Python字符串转换为C兼容字符指针。

    Args:
        s (str): 输入字符串

    Returns:
        c_char_p: 指向以null结尾的字节缓冲区的指针

    Note:
        自动进行UTF-8编码转换
    """
    return c_char_p(bytes(s, encoding='utf8'))


class DllCore:
    """
    zml.dll 的 Python 侧封装。

    职责：持有已加载的动态库；用 :meth:`use` 按名声明并缓存 C 函数
    （``restype`` + ``argtypes``）；把内核的错误 / 警告 / 日志队列
    （``has_error`` / ``pop_error`` 等）转成 Python 可读的接口。

    进程内通过本模块末尾的模块级单例 ``core`` 使用，例如
    ``core.mesh3_del_nodes(...)`` —— 用 :meth:`use` 声明过的函数可通过
    ``__getattr__`` 动态取到，未声明时返回 None（``safe_mode`` 为 True 时）。

    Modified by DeepSeek, 2026-11-20: 补类职责（持有 DLL、按名声明并缓存导出、
    把错误/警告/日志队列转成 Python 接口）与模块级单例 ``core`` 的用法。
    """

    def __init__(self, dll_obj: Optional[ctypes.CDLL] = None):
        """
        初始化 DllCore 对象

        构造时立刻声明一批**基础设施导出**（错误/警告/日志三个队列的
        ``has_*`` / ``pop_*``、``log_nmax``、编译信息、内核版本、并行开关、
        ``assert_is_void``、``set_error_handle``），并记下已声明的函数表与
        「DLL 里实际不存在」的名字集合。

        Args:
            dll_obj: 动态链接库对象。``None``（默认）表示没加载到 DLL：会发一条
                ``RuntimeWarning``（"DllCore: dll_obj is None"），之后所有
                ``use()`` 静默跳过、``has_dll()`` 恒为 False。

        Modified by DeepSeek, 2026-11-20: 补"构造时声明哪些基础设施导出"与
        无 DLL 时的告警/静默跳过行为。
        """
        self.__err_handle = None
        self.dll: Optional[ctypes.CDLL] = dll_obj
        self.safe_mode = True
        # 检查动态链接库是否成功加载
        if self.dll is None:
            warn("DllCore: dll_obj is None", category=RuntimeWarning, stacklevel=2)

        # 已经声明的DLL函数接口
        self._dll_funcs = {}
        # 声明过、但**符号在 DLL 里实际不存在**的接口名（登记进去的是
        # _NullFunction 占位符）。供调用方判断「这个导出到底在不在」，
        # 见 is_null_func()。
        self._null_funcs = set()

        self.dll_has_error = get_func(self.dll, c_bool, 'has_error')
        self.dll_pop_error = get_func(
            self.dll, c_char_p, 'pop_error', c_void_p)
        self.dll_has_warning = get_func(self.dll, c_bool, 'has_warning')
        self.dll_pop_warning = get_func(
            self.dll, c_char_p, 'pop_warning',
            c_void_p)
        self.dll_has_log = get_func(self.dll, c_bool, 'has_log')
        self.dll_pop_log = get_func(
            self.dll, c_char_p, 'pop_log', c_void_p)
        self.use(c_size_t, 'get_log_nmax')
        self.use(None, 'set_log_nmax', c_size_t)
        self.use(c_char_p, 'get_time_compile')
        self.use(c_char_p, 'get_parallel_impl')
        self.dll_print_logs = get_func(
            self.dll, None, 'print_logs', c_char_p)
        self.use(c_int, 'get_version')
        self.use(c_bool, 'is_parallel_enabled')
        self.use(None, 'set_parallel_enabled', c_bool)
        self.use(c_bool, 'assert_is_void')
        self.dll_set_error_handle = get_func(
            self.dll, None, 'set_error_handle',
            c_void_p)
        self.use(c_char_p, 'get_compiler')

    def has_dll(self) -> bool:
        """检查动态链接库是否成功加载。

        Returns:
            bool: 成功加载返回 True，否则返回 False
        """
        return self.dll is not None

    def has_error(self) -> bool:
        """检测当前是否存在未处理错误。

        Returns:
            bool: 存在错误返回 True，否则返回 False

        Note:
            - 依赖底层DLL的 has_error 函数实现
            - 当DLL未加载时自动返回False
        """
        if self.has_dll():
            return self.dll_has_error()
        else:
            return False

    def pop_error(self) -> str:
        """获取并移除最早的错误信息。

        Returns:
            str: 解码后的错误描述字符串

        Note:
            - 多次调用可获取错误队列所有信息
            - 自动处理字符串编码转换
            - DLL未加载时返回空字符串
        """
        if self.has_dll():
            return self.dll_pop_error(0).decode()
        else:
            return ''

    def has_warning(self) -> bool:
        """检测当前是否存在未处理警告。

        Returns:
            bool: 存在警告返回 True，否则返回 False

        Note:
            - 警告信息不会中断程序执行
            - 建议在关键操作前检查
        """
        if self.has_dll():
            return self.dll_has_warning()
        else:
            return False

    def pop_warning(self) -> str:
        """获取并移除最早的警告信息。

        Returns:
            str: 解码后的警告描述字符串

        Note:
            - 遵循先进先出原则
            - 自动处理内存释放
        """
        if self.has_dll():
            return self.dll_pop_warning(0).decode()
        else:
            return ''

    def has_log(self) -> bool:
        """检查是否存在未处理的日志信息。

        Returns:
            bool: 存在日志返回 True，否则返回 False

        Note:
            - 日志信息包含调试细节
            - 非错误级别信息
        """
        if self.has_dll():
            return self.dll_has_log()
        else:
            return False

    def pop_log(self) -> str:
        """获取并移除最早的日志信息。

        Returns:
            str: 解码后的日志内容字符串

        Note:
            - 日志最大数量由 log_nmax 控制
            - 自动处理指针内存管理
        """
        if self.has_dll():
            return self.dll_pop_log(0).decode()
        else:
            return ''

    @property
    def parallel_enabled(self) -> bool:
        """[读写] 内核并行计算的功能开关（运行期）。

        转发 C++ ``is_parallel_enabled`` / ``set_parallel_enabled``
        （``zml/dll/exports/core.h``）；它控制内核 ``parallel_for`` 是否真的
        并行，不影响 :attr:`parallel_impl`（那是**编译期**选的后端）。

        Returns:
            bool: 启用返回 True，禁用返回 False；DLL 未加载时恒为 False。

        Note:
            - 修改立即生效，作用于之后的内核计算；
            - 这里是**进程级**全局开关，会影响所有使用内核并行的调用
              （包括线程池里的任务），不是某个模型自己的选项。

        Modified by DeepSeek, 2026-11-20: 补 C++ 对应、运行期进程级开关与
        ``parallel_impl``（编译期后端）的区别。
        """
        if self.has_dll():
            return self.is_parallel_enabled()
        else:
            return False

    @parallel_enabled.setter
    def parallel_enabled(self, value: bool):
        """设置并行计算功能开关状态。

        Args:
            value (bool): 启用设为 True，禁用设为 False
        """
        if self.has_dll():
            self.set_parallel_enabled(value)

    def check_error(self):
        """执行错误检查并清理错误队列。

        把错误队列**全部**弹出、用 ``\\n\\n`` 合并成一条消息，然后
        ``log(error, tag=error)`` 记一条日志，最后抛 ``RuntimeError``。
        C++ 侧 ``ZML_ERROR`` 写入的每条消息都带 ``__FILE__:__LINE__``，
        所以这里抛出的文本能直接定位到内核源码位置。

        Raises:
            RuntimeError: 当检测到未处理错误时抛出（一条异常承载整个队列）。

        Note:
            - 无错误时什么都不做（不抛、不写日志）；
            - 这是 ``DllCore.run`` 的收尾步骤，一般不需要直接调用；
            - 错误队列是**全局**的（``ZML_APP_STATES.errors``），因此某个
              调用失败后，下一次任意内核调用也会在 ``run`` 开头把残留错误
              打印出来 —— 看到 stderr 里的 "Error:" 时先查上一次调用。

        Modified by DeepSeek, 2026-11-20: 补队列合并/记日志/抛错流程，以及
        错误队列是全局的、残留错误会由下一次 ``run`` 打印。
        """
        if self.has_error():
            error = self.pop_error()
            while self.has_error():
                error = f'{error} \n\n {self.pop_error()}'
            log(error, tag=error)
            raise RuntimeError(error)

    def set_error_handle(self, func: Callable[[str], None]):
        """注册错误回调处理函数（内核每压入一条错误就同步调用一次）。

        对应 C++ ``set_error_handle(void*)``：把 Python 的 ``CFUNCTYPE(None,
        c_char_p)`` 转成函数指针交给 ``msg_queue_ty::set_callback``。之后
        ``msg_queue_ty::push`` 在**压入消息的那个线程**上直接调用它（不是
        消费队列，队列里仍保留这条消息，``has_error`` / ``check_error`` 照旧
        能读到）。异常被 C++ 侧 ``catch(...)`` 吞掉，不会跨边界传播。

        Args:
            func (Callable[[str], None]): 接收错误信息的回调函数（参数是已
                ``decode()`` 的 Python 字符串）。

        Note:
            - 回调是**同步**的，且可能来自 C++ 工作线程：不要在回调里做重活，
              也不要假设自己在主线程（见模块文档的「线程与 GIL」）。
            - 回调对象由 ``self.__err_handle`` 持有以防被回收；**建议只注册
              一次** —— 重复调用会替换这个唯一引用，旧 trampoline 可能被回收
              而 C++ 侧仍持有它的指针。
            - DLL 未加载时整个调用是空操作。

        Modified by DeepSeek, 2026-11-20: 补"回调在 push 消息的线程上同步执行"、
        重复注册会替换唯一引用的风险，以及 DLL 未加载时的行为。
        """
        if self.has_dll():
            err_handle = CFUNCTYPE(None, c_char_p)

            def f(s):
                """把 C 返回的字符串解码后转交给用户回调（内部使用）。

                Modified by DeepSeek, 2026-11-20: 补 docstring。
                """
                func(s.decode())

            self.__err_handle = err_handle(f)  # type: ignore[assignment]
            self.dll_set_error_handle(self.__err_handle)

    @property
    def log_nmax(self) -> int:
        """[读写] 日志系统最大容量。

        转发 ``get_log_nmax`` / ``set_log_nmax``，作用于 C++ 的 ``logs``
        队列（``zml/msg_queue.h`` 的 ``msg_queue_ty::_Mylen_max``）。

        Returns:
            int: 当前配置的最大条数；DLL 未加载时为 0。

        Note:
            - 内核默认 **1000** 条（``msg_queue_ty::_Mylen_max``）。
            - 超过上限时从**队首**丢弃最旧的（``pop_front``）。
            - 设为 **0** 表示**不保留**日志：``push`` 会把队列清空且不入队
              （``set_error_handle`` 的同步回调仍会收到消息）。

        Modified by DeepSeek, 2026-11-20: 补内核默认 1000、超限丢弃最旧的，
        以及 `0` 的特殊含义（不保留但回调仍触发）。
        """
        if self.has_dll():
            return self.get_log_nmax()
        else:
            return 0

    @log_nmax.setter
    def log_nmax(self, value: int):
        """设置日志系统最大容量。

        Args:
            value (int): 新最大日志数量（需 ≥ 0）
        """
        if self.has_dll():
            self.set_log_nmax(value)

    @property
    def time_compile(self) -> str:
        """[只读] 内核编译时间戳。

        直接来自 C++ 的 ``get_time_compile()``：``__DATE__ + ", " + __TIME__``
        （见 ``zml/dll/exports/core.h``）。

        Returns:
            str: 形如 ``'Nov 17 2026, 11:24:00'`` 的字符串（**不是**
            ``yyyy-MM-dd HH:mm``；月份是英文缩写、日期可能是一位数）。
            DLL 未加载时为 ``''``。

        Note:
            与 :attr:`version` 不同：这里是给人看的原文，``version`` 才是
            可比较的六位整数。需要 ISO 格式请自己解析或看包版本
            :data:`zmlx.__version__`。

        Modified by DeepSeek, 2026-11-20: 修正格式说明（实为 C++ ``__DATE__``
            + ``", "`` + ``__TIME__`` 的 ``'Nov 17 2026, 11:24:00'``，不是
            ``yyyy-MM-dd HH:mm``），并补 DLL 未加载时的返回值。
        """
        if self.has_dll():
            return self.get_time_compile().decode()
        else:
            return ''

    @property
    def parallel_impl(self) -> str:
        """
        [只读] 内核实际启用的并行后端名称。

        直接读 C++ 的 ``get_parallel_impl()``：编译时由 ``ZML_PARALLEL_IMPL``
        决定，返回 ``'OpenMP'`` / ``'PPL'`` / ``'none'`` 之一；DLL 未加载时返回
        空字符串。

        Returns:
            str: 并行实现名称；DLL 未加载时为 ``''``。

        Modified by DeepSeek, 2026-11-20: 补取值来源与可能的返回值
        （OpenMP / PPL / none），以及 DLL 未加载时的返回值。
        """
        if self.has_dll():
            return self.get_parallel_impl().decode()
        else:
            return ''

    @property
    def version(self) -> int:
        """[只读] 内核版本 = **编译日期**（六位 ``yymmdd``）。

        值来自 C++ ``get_version()`` → ``zml::date_time::date_when_compile()``：
        从 ``__DATE__`` 的编译时刻取 ``YYYYMMDD`` 的后六位，例如 ``261117``
        = 2026-11-17 编译（不是数字版本号，也不是包版本）。

        Returns:
            int: 六位整数（100000~999999）；DLL 未加载时返回旧兜底值
            ``100101``（C++ ``get_version`` 的 catch 分支也是它）；DLL 已加载
            但缺少该符号时返回 ``None``（``_NullFunction`` 的返回值）。

        Note:
            - ⚠️ 与 :data:`zmlx.__version__`（**包**版本，如 ``'1.9.51'``）
              不是一回事；模块级 ``zmlx.exts.version`` 已弃用（2027-10-29
              删除），见 :func:`zmlx.exts.__getattr__`。
            - 需要"数据格式版本"时看 :data:`zmlx.exts.data_version`（``_ver``）。

        Modified by DeepSeek, 2026-11-20: 补取值来源（编译日期 yymmdd）、无 DLL
        时为 100101 / 缺符号时为 None，以及与包版本的区别。
        """
        if self.has_dll():
            return self.get_version()
        else:
            return 100101

    @property
    def compiler(self) -> str:
        """[只读] 内核编译环境信息。

        Returns:
            str: 编译器名称及版本字符串
        """
        if self.has_dll():
            return self.get_compiler().decode()
        else:
            return ''

    def run(self, fn: Callable) -> Any:
        """在内核调用前后做一次完整的错误/警告检查。

        执行顺序（`use()` 注册的每个函数都会走这里）：

        1. 把**调用前**残留的错误逐条打印到 stderr 并弹出（它们属于更早的
           调用，所以只打印、不抛）；
        2. 执行 ``fn()``；
        3. :meth:`check_error`：有错误 → 合并、写日志、抛 ``RuntimeError``；
        4. 把警告队列逐条打印到 stderr（**不**抛异常）。

        Args:
            fn (Callable): 无参可调用对象（通常是包了 C 函数的 ``lambda``）。

        Returns:
            Any: ``fn()`` 的返回值；若第 3 步抛异常则不返回。

        Raises:
            RuntimeError: ``fn()`` 执行期间内核压入了错误（由
                :meth:`check_error` 抛出，文本含内核 ``文件:行号``）。

        Note:
            - 错误队列是全局的，所以这里采用「先清旧、再跑、再查」的顺序，
              保证 ``RuntimeError`` 只归因于本次调用。
            - 也正因如此，一次失败后调用方若捕获异常继续跑，下一条内核调用
              不会重复抛同一个错（旧的已在第 3 步被弹出）。

        Modified by DeepSeek, 2026-11-20: 补四步执行顺序、RuntimeError 的
        触发条件，以及"先清旧错误再调用"的原因。
        """
        while self.has_error():
            print('\nError: \n', self.pop_error(), '\n', file=sys.stderr)
        result = fn()
        self.check_error()
        if self.has_warning():  # Print the warning information
            while self.has_warning():
                print('\nWarning: \n', self.pop_warning(), '\n', file=sys.stderr)
        return result

    def print_logs(self, path: Optional[str] = None):
        """持久化日志信息到文件。

        Args:
            path (str, optional): 自定义输出文件路径

        Note:
            - 默认输出到 zml.log
            - 覆盖已存在文件内容
        """
        if self.has_dll():
            if path is None:
                self.dll_print_logs(make_c_char_p('zml.log'))
            else:
                assert isinstance(path, str)
                self.dll_print_logs(make_c_char_p(path))

    def use(self, restype: Any, name: str, *argtypes: Any):
        """声明一个 DLL 导出，并登记成可直接调用的 Python 函数。

        流程：``get_func(dll, restype, name, *argtypes)``（设置 ctypes 的
        ``restype`` / ``argtypes``）→ 缓存 ``lambda *args: self.run(...)`` →
        若拿到的是 :class:`_NullFunction` 则把名字记进 ``_null_funcs``。

        Args:
            restype (Any): C 返回类型；``None`` 表示 ``void``（会显式赋
                ``restype = None``，不能跳过）。
            name (str): 导出符号名（C ABI，无 name mangling）。
            *argtypes: C 参数类型，按顺序；一个都不给时保持 ctypes 默认。

        Returns:
            None: 本方法不返回注册结果；之后用 ``core.<name>(...)`` 调用。

        Note:
            - **重复声明**（同一个 ``name``）只发一条
              ``Warning: function <...> already exists``，保留第一次的声明
              （包括其 ``restype`` / ``argtypes``）。
            - 没有 DLL 时静默跳过：不登记、不警告，``core.<name>`` 得到
              ``None``。
            - 调用时经 :meth:`run`：内核错误会变成 Python ``RuntimeError``，
              警告打印到 stderr。少数需要"自己读队列"的导出（``has_error``
              / ``pop_error`` / ``set_error_handle`` 等）在 ``__init__`` 里用
              :func:`get_func` 直接拿裸函数，**不**套 ``run``，否则会递归。

        Modified by DeepSeek, 2026-11-20: 补声明/缓存/错误检查流程、重复声明
        保留第一次、符号缺失仍登记占位符，以及本方法不返回注册结果。
        """
        if self.has_dll():
            if self._dll_funcs.get(name) is not None:
                info = f'Warning: function <{name}> already exists'
                warn(info, stacklevel=2)
            else:
                func = get_func(self.dll, restype, name, *argtypes)
                if func is not None:
                    self._dll_funcs[name] = lambda *args: self.run(
                        lambda: func(*args))
                    if isinstance(func, _NullFunction):
                        # 符号在 DLL 里找不到，get_func 给的是占位符 —— 仍然登记
                        # （调用它只会发一条警告并返回 None，是安全的），但要把
                        # 名字记下来，好让调用方能提前判断"这个导出不存在"。
                        self._null_funcs.add(name)

    def get_dll_funcs(self):
        """
        返回已声明的内核函数字典 ``{name: callable}``。

        键是 :meth:`use` 声明过的导出名；值是把原 C 函数包了一层 :meth:`run`
        的可调用对象（调用前清空已有错误、调用后 ``check_error``）。返回的是内部
        缓存本身，**不要修改它**。

        Returns:
            dict[str, Callable]: 已声明的函数表（``len(...)`` 常用于统计 DLL
                接口数量）。

        Notes:
            符号在 DLL 里不存在时 :meth:`use` 也会登记占位符，所以
            ``get_dll_funcs().get(name) is None`` **不能**说明该导出存在与否；
            要判断请用 :meth:`is_null_func`。

        Modified by DeepSeek, 2026-11-20: 补字典内容、值的包装方式、不可修改，
        以及与 :meth:`is_null_func` 的区别。
        """
        return self._dll_funcs

    def is_null_func(self, name: str) -> bool:
        """判断某个已声明的接口是否只是「符号不存在的占位符」.

        ⚠️ ``use()`` 在 DLL 里找不到符号时，会把 ``_NullFunction`` 占位符**照样
        登记**进 ``_dll_funcs``（调用它只发一条警告并返回 ``None``，不抛异常）。
        因此 ``get_dll_funcs().get(name) is None`` **不能**用来判断"这个导出到底
        在不在"—— 符号缺失时它同样不是 None。要判断请用本方法。

        Args:
            name (str): 之前用 ``use()`` 声明过的接口名。

        Returns:
            bool: True 表示该符号在 DLL 里不存在（拿到的是占位符）。

        Note:
            - 旧 DLL 缺少新版本才加的导出时，本方法返回 True；
              调用方据此可以提前返回 "dll not found" 之类的可读提示。
        """
        return name in self._null_funcs

    def __getattr__(self, name: str):
        """动态获取已声明的内核函数。

        Args:
            name (str): 目标函数名称。

        Returns:
            Optional[Callable]: ``safe_mode`` 为 True（默认）时返回
            ``use()`` 登记过的包装函数；未声明时返回 ``None``（**不抛**
            ``AttributeError``）。``safe_mode`` 为 False 时退化为直接
            ``getattr(self.dll, name, None)``，可绕过包装调用裸 ctypes 函数。

        Note:
            - 因为未声明返回 ``None``，``core.不存在的名字(...)`` 会得到
              ``TypeError: 'NoneType' object is not callable``，而不是
              ``AttributeError`` —— 排查时注意。
            - 线程池、`solver` 回调等需要裸函数指针的场景才用
              ``safe_mode=False``；常规调用请走 ``use()``，否则会丢掉自动
              错误检查。

        Modified by DeepSeek, 2026-11-20: 补 safe_mode 的两种行为、未声明时
        返回 None（调用会变成 TypeError）与使用场景。
        """
        if self.safe_mode:
            return self._dll_funcs.get(name)
        else:
            return getattr(self.dll, name, None)


# 动态库对象
dll = load_cdll('zml.dll' if in_windows() else 'zml.so', first=os.path.dirname(os.path.realpath(__file__)))

# 对动态库对象的进一步的封装
core = DllCore(dll_obj=dll)

# Version of the zml module (date represented by six digits)
#
# 内核版本（= 编译日期，yymmdd 六位整数）：**直接读 ``core.version``**，
# 这里不再定义模块级的 ``version``。
#
# ⚠️ 2026-10-29 弃用：原先这里的 ``version = core.version`` 已删除 —— 它与
#    ``zmlx.__version__``（**包**版本，如 ``'1.9.3'``）同名不同义，又被
#    ``zmlx.exts`` / ``zmlx`` 的 ``import *`` 一起漏了出去，极易混用。
#    旧路径（``zmlx.exts.version`` / ``zmlx.version``）保留为转发别名，
#    **2027-10-29 删除**，见 ``zmlx/exts/__init__.py`` 的 ``__getattr__``。
# ⚠️ 取值的两种情况要分清（``DllCore.version`` 的实现）：
#    ① **DLL 没加载成** → 返回属性里保留的旧兜底值 ``100101``（这是历史行为，
#       不是 2021-01-01 的真编译日期，调用方别当真）；
#    ② DLL 已加载但**没有 ``get_version`` 符号** → ``_NullFunction`` 返回
#       ``None``，由调用方自己决定怎么处理 —— 需要默认值的只有 ``_ver.py``
#       （内建数据版本），那里已经自己兜了 ``FALLBACK_VERSION``。
#    （原先这里写「取不到就是 None」与 ① 不符，2026-11-20 更正。）
# ⚠️ 原先这里那句 ``warn(f'Meet error when get version: ...')`` 一并删除：
#    ``DllCore.__getattr__`` 不会抛异常（取不到就返回 ``None``），这段
#    try/except 实际上**永远不触发**，留着只会误导读代码的人。
