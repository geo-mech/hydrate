# -*- coding: utf-8 -*-
"""
zmlx.exts — C++ 内核（``zml.dll`` / ``zml.so``）的 Python 绑定层.

**定位**：本包是 ``zmlx`` 的**第 1 层（最底层）**，也是整个软件里**唯一**直接
调用 C++ 内核的地方。上层（``zmlx/tfc``、``fluids``、``krs``、``meshes``、
``fem``、``scen``、``ui`` …）全部经它间接使用内核。封装原则是"一个 DLL 导出
对应一个 Python 函数 / 方法"：Python 侧只做参数转换、句柄管理与错误转译，
**不重写物理**。

**源码边界**：C++ 源码在**仓库根**的 ``<repo>/zml/``，与本 Python 工程
``<repo>/projects/zml/`` 分处两棵目录树，且**不随 pip 包发布**；发布包里只有
本目录编译好的 DLL（主库 ``zml.dll`` / ``zml.so``，以及 ``dsmc.dll`` /
``frac.dll`` /
``fractal.dll`` / ``heavy_oil.dll`` 等可选库）和 Python 文件。所以想搞清某个
参数的 C++ 语义，只能看 Python docstring 或回仓库读 ``zml/``。

**ABI 约定**：导出符号都是 C ABI（``zml/dll/defines.h`` 的
``ZML_DLL_EXPORT`` = ``extern "C" __declspec(dllexport)`` / ``extern "C"``），
没有 name mangling；C++ 的类 / 结构体一律以 ``void*`` 句柄跨边界
（``zml/dll/handle.h``：``handle_ty = void*``）。

加载链与失败行为
================
1. ``import zmlx.exts`` → ``_dll`` 在模块末尾调用
   ``load_cdll('zml.dll' if in_windows() else 'zml.so', first=<本目录>)``；
2. ``app_data.find`` 按「本目录 → 当前工作目录 → 当前目录下 ``.zml`` 工程
   目录 → 应用缓存根目录 → 临时目录 → 自定义路径 → ``sys.path``」找文件；
   找不到再按裸文件名让系统搜索一次；
3. 两次都失败**不抛异常**：只发一条警告、``dll = None``、``core`` 仍然构造
   （``DllCore(None)`` 再发一条 ``RuntimeWarning``）。之后 ``core.use(...)``
   全部静默跳过，``core.<函数>`` 得到 ``None``，``core.has_dll()`` 为 False，
   ``core.version`` 退回 ``100101``。**所以"没装 DLL"表现为计算结果全空，
   而不是 import 失败** —— 排查时先看 ``core.has_dll()``。
4. 函数用 ``core.use(restype, '导出名', *argtypes)`` 声明：设置 ctypes 的
   ``restype`` / ``argtypes``、缓存包装函数；``restype=None`` 表示 void。
   每次调用都套一层 ``core.run``：先清残留错误，调用后 ``check_error()``
   把内核错误抛成 Python ``RuntimeError``，最后把警告打印到 stderr。
5. **符号不存在**（老 DLL 缺新导出）时，``use`` 仍然登记占位符
   ``_NullFunction``：声明时警告一次，**每次调用**再警告一次并返回 ``None``。
   要区分"真的返回 None"与"符号不存在"，用 ``core.is_null_func(name)``。

模块地图（子模块 ↔ C++ 源码）
=============================
C++ 路径相对仓库根的 ``zml/``；"导出"指 ``zml/dll/exports/`` 下真正
``ZML_DLL_EXPORT`` 的 C 包装头（C++ 模板无法直接导出，都要先包一层）。

========================  ==============================================  ==================================================
子模块                     主要内容                                        C++ 对应
========================  ==============================================  ==================================================
``_seepage``               ``Seepage`` / ``Cell`` / ``Face`` /             ``zml/seepage/``（``model.h`` / ``node.h`` /
                           ``FluDef`` / ``FluData`` / ``Reaction`` /       ``bond.h`` / ``fluids.h`` / ``injector.h`` /
                           ``Injector`` / ``FlowSol`` / ``ThermalSol`` /   ``reaction.h`` …）
                           ``Thermal``
``_mesh``                  ``Mesh3`` / ``SeepageMesh`` / ``Groups`` /      ``zml/mesh/``（``mesh3.h`` / ``trimesh2.h`` /
                           ``ElementMap``                                  ``topology.h`` …）
``_interp``                ``Interp1`` / ``Interp2`` / ``Interp3``         ``zml/linterp.h``（导出 ``interp1~3.h``）
``_tensor``                ``Tensor2`` / ``Tensor3``                       ``zml/tensor.h``（``tensor_ty<2>/<3>``）
``_coord``                 ``Coord2`` / ``Coord3``                         ``zml/coord.h``
``_mat``                   ``Matrix2`` / ``Matrix3`` /                     ``zml/matrix.h``（``matrix_ty``）
                           ``Tensor3Matrix3``
``_vec``                   ``Vector`` / ``IntVector`` / ``UintVector`` /   ``std::vector<...>``（导出 ``vf.h`` /
                           ``StrVector`` / ``PtrVector``                  ``vi.h`` / ``vui.h`` / ``vs.h`` / ``vp.h``）
``_ary``                   ``Array2`` / ``Array3``                         ``zml/array.h``（导出 ``array2.h`` /
                                                                           ``array3.h``）
``_str``                   ``String``                                      ``std::string``（导出 ``str.h``）
``_map``                   ``Map``                                         ``std::map<std::string,double>``（导出
                                                                           ``string_double_map.h``）
``_lexpr``                 ``LinearExpr``                                  ``zml/linear_expr.h``
``_sol``                   6 种线性求解器（Eigen 后端，C callback）         ``zml/linear_eqs/``
``_leq``                   ``make_solver`` / 默认求解器代码                 无（纯 Python）
``_hk``                    ``HasKeys``（动态属性**键**注册表）              ``zml/has_keys.h``
``_fmap``                  ``FileMap``                                     ``zml/filemap.h``
``_frac``                  ``Dfn2`` / ``Lattice3`` / ``FractureNetwork`` /  ``zml/frac/``
                           ``DDMSolution2`` / ``FracAlg`` / ``InfMatrix``
``_ip``                    ``InvasionPercolation``                         ``zml/ip/``
``_dyn``                   ``DynSys`` / ``SpringSys``                      ``zml/dyn_sys/`` + ``zml/spring_sys.h``
``_lic``                   ``License`` / ``WebLicense`` / ``lic`` /        ``zml/lic/``
                           ``web_license``
``_dll``                   ``DllCore`` / ``core`` / ``load_cdll``          ``zml/dll/``（``defines.h`` /
                                                                           ``exports/core.h`` / ``exports/message.h``）
``_pool``                  ``ThreadPool``                                  ``zml/thread_pool.h``
``_timer``                 ``Timer`` / ``timer`` / ``clock``               ``zml/timer.h`` + ``zml/timer_ty.h`` +
                                                                           ``zml/cputime_log.h``
``_ver``                   ``data_version``（数据格式版本）                ``zml/check_version.h`` /
                                                                           ``zml/add_version.h``（仅语义对应）
``_utils``                 ``Object`` / ``HasHandle`` / ``HasCells`` /      无（纯 Python；句柄约定对应
                           指针与几何工具                                  ``zml/dll/handle.h``）
========================  ==============================================  ==================================================

**不随 ``import zmlx.exts`` 自动加载的模块**（各自加载**独立 DLL** 或依赖可选
第三方库，需要时显式 import）：

- ``dsmc.py`` ↔ ``zml/dsmc/``，加载 ``dsmc.dll``；
- ``fractal.py`` ↔ ``zml/fractal/``，加载 ``fractal.dll``；
- ``frac.py``（裂缝公共 API）加载 ``frac.dll``；``heavy_oil.py`` 加载
  ``heavy_oil.dll``；
- ``pardiso.py``（Intel MKL PARDISO）、``scipy_sol.py``、``cuda_sol.py``：
  可选的线性求解器后端（后两个是 **Python 回调**，与 ``_sol`` 的原生
  ``fn`` 不同）。

通用约定
========
**单位**：一律 SI —— 长度 m、时间 s、压力 Pa、温度 K、体积 m³、渗透率 m²、
粘度 Pa·s、体积热容 J/(m³·K)、导热系数 W/(m·K)。个别量有专门约定（例如
``Face.cond`` 的量纲是 m³，求解时再乘 ``kr/vis``），以各方法 docstring 为准。

**索引**：一律 **0 起**（对应 C++ ``std::size_t``）。越界行为按方法而定：
``get_index`` 与各 ``get_cell`` / ``get_face`` 越界时返回 ``None``，另一些
方法直接 ``assert``；负索引只在方法文档明确写了才支持，不要默认 Python
列表语义。

**句柄与生命周期**：所有 C++ 对象都通过 ``void*`` 句柄访问，``HasHandle``
（``_utils``）负责"谁创建、谁释放"：

- 自建（构造时不给 ``handle``）→ Python 对象拥有它，``__del__`` 时调
  ``del_xxx`` 释放；
- 用 ``handle=...`` 构造 → **借用**，不释放；必须在拥有者存活期间使用；
- ``Cell`` / ``Face`` / ``FluData`` 等是**视图对象**：只保存 ``model`` 引用 +
  ``index``，自己不给 C++ 内存；
- 拥有者被回收后句柄失效，再用就是访问已释放内存（Python 无法检测）；
- ``_keep``（``_utils._keep``）是"再导出名字"的保留清单，**不是**生命周期
  机制；真正保证对象活着的是普通 Python 引用（例如视图对象里的 ``model``）。

**属性键与 ``1e200`` 哨兵**：模型 / Cell / Face / FluData 的用户属性存在 C++
的 ``std::vector<double> _Myattrs`` 里，用整数 ID 索引：

- 键名带实体前缀：``m_`` 模型、``n_`` Cell、``b_`` Face、``f_`` 流体
  （另有 ``fr_`` 裂缝、``ve_`` 顶点）；``reg_key`` 把 ``ty + key`` **直接
  拼接**、幂等、按前缀各自从 0 编号；``get_key`` 只查不注册，未注册返回
  ``None``；
- 未设置 / 已删除是哨兵 ``ZML_ATTR_INF = 1.0e200``；``has_attr`` 判据是
  ``v * 2 < 1e200``；每个对象最多 ``ZML_ATTR_NMAX = 1000`` 个槽，越界
  ``set_attr`` **静默忽略**；
- Python 侧 ``get_attr`` 默认 ``default_val=None``，所以缺失属性读出来是
  ``None``（不是 ``1e200``）；``set_attr(..., None)`` 等于写哨兵 = 删除。

**tag**：模型上的字符串开关，C++ 是 ``std::set<std::string>``
（``zml/has_tags.h``）—— 无值、自动去重、按字典序排列、随模型存档
（版本 ≥ 8）。**内核不解释 tag**；``tfc`` 约定了一批（``has_solid`` /
``disable_flow`` / ``check_dt`` …，见 ``zmlx/tfc/_main.py``）。

**缓冲区 / 指针**：``f64_ptr`` / ``const_f64_ptr``（``_utils``）返回
**借来的** ``double*``：不带长度、不负责内存管理；numpy 用 ``f64_ptr`` 时
必须 C 连续 + ``float64``（不复制），``const_f64_ptr`` 会按需转换 / 复制。
C 调用期间必须保证宿主对象活着；``Vector`` 扩容 / 重新赋值后旧指针失效。
内核返回的 ``char*`` 指向其内部静态缓冲区，**立即 ``decode()``**，不要保存
指针。

**线程与 GIL**：ctypes 调用 DLL 期间会**释放 GIL**，所以内核计算能与其它
Python 线程并行 —— 但同一模型 / 同一句柄**不要**多线程并发写。反过来，
**不要在 C++ 线程里回调 Python**：``ThreadPool`` 的任务在 C++ 工作线程上跑，
往池里投 Python 求解器回调（``scipy_sol`` / ``cuda_sol``）要自担 GIL 争用
与线程安全风险。``pool=`` 的 API（如 ``Seepage.iterate``）只投递任务并
立即返回 ``None``，之后要自己 ``pool.sync()``。``set_error_handle`` 的回调
在"压入消息的那个线程"上同步执行。

**版本（三个不同的东西）**：

- ``zmlx.__version__``：**包**版本（如 ``'1.9.51'``），比较用
  ``zmlx.version_at_least('1.10')``；
- ``core.version``：内核**编译日期**（六位 ``yymmdd``，如 ``261117``）；
- ``data_version``（``_ver``）：**数据格式**版本，决定按哪一版数据定义构造
  流体等；默认取 ``core.version``，可按 key 覆盖；
- 旧路径 ``zmlx.exts.version`` / ``zmlx.version`` 已弃用（= 内核编译日期，
  **2027-10-29 删除**），不要与包版本混用。

本文件定义的入口
================
- ``core`` / ``dll`` / ``DllCore`` / ``load_cdll`` / ``make_c_char_p``
  （来自 ``_dll``，见其模块文档）；
- ``set_srand(seed)`` / ``get_rand()``：内核全局随机数
  （``zml/crand.h``；``get_rand`` 返回 ``[0, 1]``，含 1 —— 实现是
  ``rand()/RAND_MAX``）；
- ``get_time_compile()`` / ``about()``：编译信息与版本横幅；
- ``run(fn)``：在"清错误 → 执行 → 检查错误"上下文里跑 ``fn``（= ``core.run``）；
- ``confuse_file(...)``：逐字节模加混淆（**不是** XOR，也不是密码学加密，
  C++ 注释已说明）；
- ``feedback(text)``：走 ``web_license.feedback`` 提交反馈；
- ``get_norm`` / ``get_average_perm`` / ``contain_chinese`` 等小工具；
- 再导出：``timer`` / ``clock`` / ``data_version`` / ``ThreadPool`` / ``Seepage``
  等全部子模块的公开名字（``zmlx`` 顶层又 ``from zmlx.exts import *``）；
- 已弃用、但仍保留以免断外部调用：``version``（属性转发）、``reg``、
  ``fetch_m``、``is_chinese``、``Alg.get_velocity_after_slowdown_by_viscosity``
  —— 各自 docstring 里有移除日期。

导入期副作用（排查"为什么行为变了"时有用）
==========================================
- 加载 DLL（见上）并在 ``core`` 上声明一批基础导出；
- 执行 ``warnings.simplefilter("default")``：把警告过滤器重置为 default，
  会**覆盖**启动参数里的 ``-W error`` / ``PYTHONWARNINGS``；
- 若 ``app_data.getenv('disable_timer') == "Yes"``（系统环境变量优先，其次
  缓存里的持久化设置）：``timer.enabled(False)``（清表 = 停用计时）；否则
  计时器保持内核默认状态；
- 写一条日志 ``import zml <zml: v..., Python: ...>``（经 ``zmlx.system.log``，
  同一 tag 当天只记一次）；
- 旧的"导入时自动提交反馈"已移到 ``zmlx/__init__.py`` 底部，本包不再联网。

快速上手
========
最低层用法（手搭 ``Seepage``，只解流动）::

    from zmlx.exts import Seepage, get_distance

    model = Seepage()                       # C++ new_seepage
    c0, c1 = model.add_cell(), model.add_cell()
    for c, x, p in ((c0, 0.0, 2.0e6), (c1, 1.0, 1.0e6)):
        c.pos = [x, 0.0, 0.0]               # m
        c.set_pore(p=1.0e6, v=1.0, dp=1.0e6, dv=0.1)   # 参考压力/体积 + 压缩性
        c.fluid_number = 1
        c.get_fluid(0).vol = c.p2v(p)       # 按孔隙压缩性折算流体体积
        c.get_fluid(0).vis = 1.0e-3         # Pa·s

    face = model.add_face(c0, c1)
    face.cond = 1.0 * 1.0e-15 / get_distance(c0.pos, c1.pos)   # area*perm/dist [m³]

    report = model.iterate(dt=1.0e4)        # 只解流动；返回报告 dict

⚠️ ``Seepage.iterate()`` 只是 ``FlowSol.iterate``（**只解流动**），不会推进
``time`` / ``step``，也不做传热、换热、反应。真正建模请用 ``tfc.create`` +
``tfc.iterate`` / ``tfc.solve``，规则与最短模板见
``zmlx/tfc/ReadMe.md``（三条硬规则：用 ``tfc.iterate``、``p`` 必给、参数名
写错不会报错）。更多可运行的底层例子见 ``zmlx/demos/flow_1ph/darcy_1d.py``、
``two_cells.py``。

读 C++ 的顺序（源码不随包发布，仅仓库内有）
===========================================
1. 先看本包对应子模块的 docstring（单位 / 默认值 / 返回 / 注意事项都在那里）；
2. 需要确认语义时，用导出名在仓库根 ``zml/`` 里反查：
   ``grep -r "导出名" zml/dll/exports/`` 找到 C 包装，再顺着 ``#include``
   进到实现头；
3. 基础设施看 ``zml/dll/``（``defines.h`` / ``exports/core.h`` /
   ``exports/message.h``）、``zml/error.h``、``zml/dll/handle.h``；
4. 建模规则看 ``zmlx/tfc/ReadMe.md``，属性 / tag 的完整表看
   ``zmlx/tfc/_main.py`` 的模块文档；
5. 本目录的 ``ReadMe.md`` 是包级总览（部分内容较旧，以各模块 docstring 为准）。

环境: Windows 10/11 或 Linux（x86-64）；Python 3.9+（见 ``pyproject.toml``
      的 ``requires-python``）；64 位系统。macOS 未测试。
依赖: 部分功能依赖 numpy / scipy / matplotlib 等（``exts`` 本身只硬依赖
      ``zmlx.system``）。
网站: https://gitee.com/geomech/hydrate —— 遇到问题优先在此页面"新建 Issue"
      反馈。
作者: 张召彬 <zhangzhaobin@mail.iggcas.ac.cn>，中国科学院地质与地球物理研究所。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 重写包级文档 —— 定位与源码边界、加载链与
失败行为、use()/符号缺失的告警、完整模块地图（含独立 DLL 的可选模块）、
SI/索引/句柄生命周期/属性键与 1e200 哨兵/tag/指针所有权/线程与 GIL/三种版本
的通用约定、本文件定义的入口、导入期副作用，以及 exts 级最小示例与 C++ 阅读
顺序；环境说明按 pyproject.toml 更正为 Python 3.9+。
"""

import datetime
import importlib
import re
import sys

# Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
import warnings
from ctypes import c_uint

from zmlx.system import log, warn

warnings.simplefilter("default")  # Default warning display

import zmlx.exts._ip as ip
import zmlx.exts._utils as has_cells
from zmlx.exts._ary import *
from zmlx.exts._coord import *
from zmlx.exts._dll import *
from zmlx.exts._dyn import *
from zmlx.exts._fmap import FileMap
from zmlx.exts._frac import (
    DDMSolution2,
    Dfn2,
    FracAlg,
    FractureNetwork,
    InfMatrix,
    Lattice3,
)
from zmlx.exts._hk import HasKeys
from zmlx.exts._interp import *
from zmlx.exts._ip import InvasionPercolation
from zmlx.exts._leq import get_default_solver_code, make_solver, set_default_solver_code
from zmlx.exts._lexpr import LinearExpr, create_lexpr
from zmlx.exts._lic import lic, web_license
from zmlx.exts._map import Map
from zmlx.exts._mat import *
from zmlx.exts._mesh import *
from zmlx.exts._pool import ThreadPool
from zmlx.exts._seepage import (
    Cell,
    CellData,
    Face,
    FaceData,
    FlowSol,
    FluData,
    FluDef,
    Fluid,
    Injector,
    Reaction,
    Seepage,
    Thermal,
    ThermalSol,
    calc_recommended_dt,
)
from zmlx.exts._sol import (
    BiCGSTABSolver,
    ConjugateGradientSolver,
    ICCGSolver,
    ILUBiCGSTABSolver,
    SimplicialLDLTSolver,
    SparseLUSolver,
)
from zmlx.exts._str import String
from zmlx.exts._tensor import *
from zmlx.exts._timer import Timer, clock, timer
from zmlx.exts._utils import *
from zmlx.exts._vec import *
from zmlx.exts._ver import data_version

# ⚠️ 2026-10-29 弃用：``version`` **已不是** ``_dll`` 的模块级定义，下面这个别名
#    只为「老路径不要断」而保留，**2027-10-29 删除**。内核版本（编译日期，六位
#    整数）请直接读 :attr:`core.version`。
#
#    ⚠️ 为什么要转发而不是直接让它消失：``version`` 原本是被
#       ``from zmlx.exts._dll import *`` 一起漏出来的，``zmlx/__init__.py`` 又接着
#       ``from zmlx.exts import *``，所以 ``zmlx.version`` / ``zmlx.exts.version``
#       在外部脚本里一直可见（``zmlx.ui.widgets.license_button`` 就曾用过）。
#       突然消失 = 属性不存在（AttributeError），而不是一句能读懂的提示。
#    ⚠️ 用**模块级** ``__getattr__``（PEP 562）而不是 ``version = core.version``：
#       后者在导入期就把值定死了，**每次读取**都发不出警告；而且会让这个别名
#       重新变成真名字，下一个人看不出它已弃用。


def __getattr__(name):
    """模块级惰性属性（PEP 562）：一批已弃用名字的转发。

    ``version`` 在这里**单独先处理**（它不是 import 来的，直接读内核）；其余名字
    统一查 :data:`_DEPRECATED`，由 :func:`_get_deprecated` 取值。

    ⚠️ 2026-10-29 起，其余这些名字原先都是 ``LazyImport`` 对象（各自带一个早就
    过期的弃用日期），现统一改由本函数惰性转发；**弃用日期沿用各自原值，不重新计时**。

    ⚠️ **``zmlx`` 顶层也有一份同名函数**（见 ``zmlx/__init__.py``），它用正常的
    ``getattr(zmlx.exts, name)`` 走**属性查找**转发到这里，**不直接调用本函数** ——
    直接调 ``__getattr__`` 会绕过「本模块确实没有该名字」这个前提（将来这里若真的
    加了一个同名属性，直接调用仍会返回映射表里的旧目标）。为了那种转发仍能把警告
    定位到用户那一行、文案里写出 ``zmlx.xxx``，本函数会**自己**看调用栈：
    若上一帧是 ``zmlx/__init__.py`` 的 ``__getattr__``，就把深度补 1、前缀换成
    ``'zmlx'``。这样两边没有私有参数约定，签名保持标准的 ``__getattr__(name)``。

    Args:
        name (str): 要取的属性名。

    Returns:
        ``version`` 返回内核的编译日期（``core.version``，六位整数，取不到为 ``None``）；
        其余名字返回 :data:`_DEPRECATED` 里登记的新位置的**真实对象**。

    Raises:
        AttributeError: ``name`` 既不是 ``version``，也不在 :data:`_DEPRECATED` 里。
    """
    stacklevel, prefix = _forwarded_from()
    if name == 'version':
        # 内核编译日期：不是 import 来的，`core` 就在本模块里，直接读。
        # ⚠️ 与 ``zmlx.__version__``（包版本）不是一个东西。
        if name not in _WARNED:
            _WARNED.add(name)
            warn(f'{prefix}.version is deprecated (will be removed after 2027-10-29), '
                 'use core.version instead (it is the KERNEL build date, not the '
                 'package version -- see zmlx.__version__ for that)',
                 DeprecationWarning, stacklevel=stacklevel)
        return core.version
    return _get_deprecated(name, stacklevel=stacklevel + 1, prefix=prefix)


def _forwarded_from():
    """判断本次属性读取是不是由 ``zmlx`` 顶层的 ``__getattr__`` 转下来的。

    Returns:
        tuple[int, str]: ``(stacklevel, prefix)``。直接从用户代码读
        ``zmlx.exts.xxx`` 时是 ``(2, 'zmlx.exts')``；经 ``zmlx/__init__.py``
        转发时是 ``(3, 'zmlx')``（多一跳，深度 +1；文案换成用户实际写的路径）。

    Note:
        判据是**上一帧的代码属于 ``zmlx/__init__.py`` 且函数名是 ``__getattr__``**，
        不依赖任何跨模块传入的私有参数。
    """
    import os
    import sys

    frame = sys._getframe(2)        # 调用 __getattr__ 的那一帧
    if frame is None:
        return 2, 'zmlx.exts'
    here = os.path.dirname(os.path.realpath(__file__))          # .../zmlx/exts
    top_init = os.path.join(os.path.dirname(here), '__init__.py')  # .../zmlx/__init__.py
    if (os.path.realpath(frame.f_code.co_filename) == os.path.realpath(top_init)
            and frame.f_code.co_name == '__getattr__'):
        return 3, 'zmlx'
    return 2, 'zmlx.exts'


def _get_deprecated(name, *, stacklevel, prefix):
    """取 :data:`_DEPRECATED` 里登记的已弃用名字，并发一条 ``DeprecationWarning``。

    只处理「转发到别处」的普通条目；``version`` 由 :func:`__getattr__` 先行处理。

    Args:
        name (str): 名字（必须是 :data:`_DEPRECATED` 的键）。
        stacklevel (int): 传给 :func:`zmlx.system.warn` 的栈深度 —— 让警告落在
            **真正调用方**那一行。``warn()`` 内部会再加 1。
        prefix (str): 警告文案里的旧路径前缀（``'zmlx.exts'`` / ``'zmlx'``），
            只为让提示里出现的是**用户实际写的**那个路径。

    Returns:
        目标对象：:data:`_DEPRECATED` 里登记的新位置的**真实对象**。

    Raises:
        AttributeError: ``name`` 没登记。
        ImportError: 目标模块或属性不存在 —— 说明映射表写错了，会立刻暴露在
            读取处，而不是等到调用时才炸。

    Note:
        - ⚠️ 同一个名字全进程只警告一次（见 :data:`_WARNED`）。三组原因：
          ① ``from zmlx import X`` 在 CPython 里会把 ``__getattr__`` 走**两次**
            （``_handle_fromlist`` + 模块本体），不去重就会并列两行一样的警告；
          ② 旧 ``LazyImport`` 是**每次调用**都警告，长循环里能刷屏；
          ③ 需求本来就只是「**是否**还在被用」，不是「用了多少次」。
        - ⚠️ 目标模块**按需**导入：只有真的取这个名字才会拉起它，
          所以 ``import zmlx`` 不会被这张表拖慢（保留了 ``LazyImport`` 的本意）。
    """
    spec = _DEPRECATED.get(name)
    if spec is None:
        raise AttributeError(f"module {prefix!r} has no attribute {name!r}")
    module, attr, date = spec
    if name not in _WARNED:
        _WARNED.add(name)
        warn(
            f"{prefix}.{name} is deprecated (will be removed after {date}), "
            f"please use <{module}.{attr}> instead.",
            DeprecationWarning,
            stacklevel=stacklevel,
        )
    return getattr(importlib.import_module(module), attr)


create_dict = dict


def feedback(text: str = "feedback", subject: Optional[str] = None) -> bool:
    """向软件作者发送诊断信息用于产品改进。

    走服务端接口 ``web_license.feedback``：机器码由 C++ 侧自己算。

    ⚠️ **不再有直连 SMTP 的兜底路径**：机器没授权时也能提交反馈，但接口本身
    **不可用**（没有 DLL，或这一版没有该导出）时直接返回 False —— 那种情况下
    改用服务端代发（``web_license.mail``）同样发不出去：它依赖同一个 DLL，门槛
    还更高（要求已注册且授权有效）。详见 ``zmlx.system.sendmail``。

    ⚠️ **不在本地预判「接口可不可用」**：``web_license`` 的公开方法本来就承诺
    **不抛异常、一切失败都以一句文本返回**，那些描述**不以任何成功记号开头**，
    走到下面同样得到 False —— 判据只留一处，两边不会漂。

    Args:
        text (str, optional): 反馈内容，默认为'feedback'
        subject (str, optional): [已忽略] 服务端接口没有「主题」字段，
            保留参数只为兼容旧签名。

    Returns:
        bool: 确实发出去了（或服务端答「刚发过」）返回True；失败、
            接口不可用、以及**反馈被禁用**时返回 False

    Note:
        - 可通过设置环境变量disable_feedback='Yes'永久禁用。⚠️ 禁用时返回
          **False**（不是 True）：语义是「这次没有发送」，调用方据此不会把
          日志标记成「已反馈」
    """
    try:
        if (
            app_data.getenv("disable_feedback", default="No", ignore_empty=True)
            == "Yes"
        ):
            return False

        # ⚠️ **不在这里预判「接口可不可用」**：``web_license`` 的**公开方法**
        #    本来就承诺「不抛异常、失败以一句文本返回」，那些描述都不以成功
        #    记号开头，照样走 return False。
        #    外部调用 ``web_license`` 请**只用它的公开方法**，别再摸 ``core``。
        reply = str(web_license.feedback(text) or "")
        # ⚠️ 成功记号是 'Succeed'（不是 'Yes'）。判定只看开头 7 个字符：
        #    超长时服务端会在成功记号后追加截断说明段，不能整串比较。
        #    本判定**本地实现**（_lic 只留 License / lic / WebLicense /
        #    web_license，不再提供判定函数）。
        if str(reply).strip()[:7].lower() == "succeed":
            return True
        # 限流不算失败：这段内容确实已经发出去过了。
        # ⚠️ 返回 True 是有意的：调用方（`zmlx` 导入时的自动反馈）把它当作「这文件不用再发」
        #    的标记，返回 False 会让它反复撞限流。
        if reply.strip().lower().startswith("the feedback was already sent recently"):
            return True
        print(f"feedback rejected: {reply}")
        return False
    except Exception:
        return False


def get_file() -> str:
    """获取当前执行文件的绝对路径。

    Returns:
        str: 当前Python文件的完整路径

    Note:
        - 等价于 os.path.realpath(__file__)
        - 支持符号链接解析
        - 结果包含文件名和扩展名
    """
    return os.path.realpath(__file__)


def get_dir() -> str:
    """获取当前执行文件所在目录的绝对路径。

    Returns:
        str: 当前文件所在目录的完整路径

    Note:
        - 等价于 os.path.dirname(os.path.realpath(__file__))
        - 常用于动态加载库时的路径定位
        - 结果不包含末尾路径分隔符
    """
    return os.path.dirname(os.path.realpath(__file__))


core.use(None, "set_srand", c_uint)


def set_srand(seed: int):
    """设置随机数生成器的种子。

    该函数用于设置随机数生成器的种子值，以确保随机数生成的可重复性。

    Args:
        seed (int): 随机数生成器的种子值，必须为无符号整数。

    Returns:
        None
    """
    core.set_srand(seed)


core.use(c_double, "get_rand")


def get_rand() -> float:
    """生成一个 0 到 1 之间的随机数。

    该函数返回一个均匀分布在 [0, 1] 区间内的随机浮点数。

    Returns:
        float: 一个 0 到 1 之间的随机浮点数。

    Note:
        内核实现是 ``rand() / RAND_MAX``（``zml/crand.h`` 的
        ``crand::get01``），所以**含 1**（``rand() == RAND_MAX`` 时）；
        种子用 :func:`set_srand` 固定后可复现。C 的 ``std::rand`` 不是
        密码学随机源，也不保证跨平台序列一致。

    Modified by DeepSeek, 2026-11-20: 改正区间为 [0, 1]（含 1）、补实现
        ``rand()/RAND_MAX`` 与可复现性说明。
    """
    return core.get_rand()


def get_time_compile() -> str:
    """获取编译时间。

    Returns:
        str: 用字符串表示的编译的时间
    """
    return core.time_compile


def run(fn: Callable) -> Any:
    """在「清旧错误 → 执行 → 检查错误」的上下文里运行一个 Python 可调用对象。

    等价于 :meth:`DllCore.run`。典型用途：把**多次**内核调用包成一次检查
    （中途的警告仍会打印到 stderr，错误则合并后抛一个 ``RuntimeError``）。

    Args:
        fn (Callable): 无参可调用对象。

    Returns:
        Any: ``fn()`` 的返回值。

    Raises:
        RuntimeError: ``fn()`` 执行期间内核压入了错误（文本含 C++ 的
            ``文件:行号``）。

    Note:
        这里的"错误"指内核错误队列（``ZML_ERROR``），不是 Python 异常 ——
        ``fn`` 自己抛的 Python 异常原样向外传播，且不会走内核的错误检查。

    Modified by DeepSeek, 2026-11-20: 补它是 ``core.run`` 的别名、执行顺序、
        RuntimeError 条件，以及"不等同于 Python 异常捕获"。
    """
    return core.run(fn)


core.use(None, "fetch_m", c_char_p)


def fetch_m(folder: Optional[str] = None):
    """获取预定义的 m 文件。

    这些 m 文件通常用于调试、绘图等场景。

    Args:
        folder (str): 存储 m 文件的文件夹路径。如果未提供，则使用默认路径。

    Warns:
        DeprecationWarning: 该函数将在 2025-8-11 之后被移除。
    """
    warn(
        "This function will be removed after 2025-8-11",
        DeprecationWarning,
        stacklevel=4,
    )
    if folder is None:
        core.fetch_m(make_c_char_p(""))
    else:
        assert isinstance(folder, str)
        core.fetch_m(make_c_char_p(folder))


def reg(code: Optional[str] = None) -> Optional[str]:
    """注册或获取本机序列号（**已弃用**：离线授权已退役）。

    ⚠️ **2026-11-16 起弃用，2027-11-16 删除**：USB / 序列号那条离线授权不再使用，
    登录统一走在线授权（``zmlx.exts.web_license``；界面里「帮助 → 登录」用邮箱
    验证码注册）。

    本函数**不再做任何事**，恒返回 ``None`` —— 保留签名只为不断外部调用
    （直接删掉会让它们从「一条弃用警告」变成 ``AttributeError``）。

    Args:
        code (str, optional): 无意义，保留参数以兼容旧调用。

    Returns:
        None

    Modified by DeepSeek, 2026-11-16: 离线授权退役 —— 原实现（读序列号 / 载入
    登录码 / 生成授权码）全部删除，只留一条 ``DeprecationWarning``；不再经过
    ``License`` / ``lic``。
    """
    warn(
        "zmlx.exts.reg() is deprecated (will be removed after 2027-11-16): "
        "offline licensing is retired, please register with your email "
        "(GUI: Help -> Login).",
        DeprecationWarning,
        stacklevel=2,
    )
    return None


core.use(c_double, "test_loop", c_size_t, c_bool)


def test_loop(count: int, parallel: bool = True) -> float:
    """测试内核中指定长度的循环并返回耗时。

    Args:
        count (int): 循环次数。
        parallel (bool, optional): 是否并行执行。默认为 True。

    Returns:
        float: 测试耗时。
    """
    return core.test_loop(count, parallel)


def about(check_lic: bool = True) -> str:
    """返回模块信息（版本横幅）。

    Args:
        check_lic (bool, optional): **已作废**（2026-11-16）。保留参数只为兼容旧
            调用；本函数**不再检查授权** —— 离线授权判据已随 ``License`` 退役，
            在线授权状态请看状态栏／「关于」页。

    Returns:
        str: 形如 ``Welcome to zml (<编译时间>; <编译器>)``。

    Modified by DeepSeek, 2026-11-16: 删掉「未授权」提示那一段（它读的是旧的
    本机授权判据，对邮箱注册的用户会误报）—— 现在只返回版本横幅，不再经过
    ``License`` / ``lic``。
    """
    return f"Welcome to zml ({core.time_compile}; {core.compiler})"


def get_norm(p):
    """计算点到原点的距离。

    Args:
        p (list or tuple): 点的坐标。

    Returns:
        float: 点到原点的距离。
    """
    dist = 0.0
    for dim in range(len(p)):
        dist += p[dim] ** 2
    return dist**0.5


core.use(c_bool, "confuse_file", c_char_p, c_char_p, c_char_p, c_bool)


def confuse_file(
    ipath: str, opath: str, password: str, is_encrypt: bool = True
) -> bool:
    """对文件内容做混淆（``zml::confuse_file``，**不是**密码学加密）。

    逐字节按「密钥 + 固定偏移串」做**模加**混淆（``zml/confuse.h``：
    ``_Val += Keyval``，解密是反方向减），所以加密/解密是同一函数的两个
    方向，密钥必须一致。C++ 注释自己写明：保护很弱，安全场合请用专业工具。

    Args:
        ipath (str): 输入文件路径。
        opath (str): 输出文件路径。
        password (str): 混淆/还原用的密钥（按 UTF-8 传给内核）。
        is_encrypt (bool, optional): True（默认）为加密方向；False 为解密方向。

    Returns:
        bool: 成功返回 True；C++ 侧打不开输入或输出文件时返回 False
        （不抛异常；覆盖写输出文件）。

    Note:
        - 一次性把整个文件读进内存再写出，不适合超大文件；
        - ``is_encrypt`` 对应 C++ 的 ``_Add`` 参数：True = 加、False = 减。

    Modified by DeepSeek, 2026-11-20: 补 C++ 实现（模加而非 XOR）、返回值的
    真实含义（打不开文件才 False）、覆盖写与整文件读入内存。
    """
    return core.confuse_file(
        make_c_char_p(ipath), make_c_char_p(opath), make_c_char_p(password), is_encrypt
    )


def get_average_perm(p0, p1, get_perm, sample_dist=None, depth=0):
    """计算两点之间的平均渗透率或平均导热率。

    注意：该函数仅用于计算平均渗透率，考虑了串联效应。

    Args:
        p0 (list or tuple): 第一个点的坐标。
        p1 (list or tuple): 第二个点的坐标。
        get_perm: 获取渗透率或导热率的函数。
        sample_dist (float, optional): 采样距离。默认为 None。
        depth (int, optional): 递归深度。默认为 0。

    Returns:
        float: 两点之间的平均渗透率或导热率。
    """
    pos = [(p0[i] + p1[i]) / 2 for i in range(len(p0))]
    dist = get_distance(p0, p1)
    if sample_dist is None or depth >= 4 or sample_dist >= dist:
        k = get_perm(*pos)
        if isinstance(k, Tensor3):
            assert len(p0) == 3 and len(p1) == 3
            k = k.get_along([p1[i] - p0[i] for i in range(3)])
            return max(k, 0.0)
        else:
            return max(k, 0.0)
    k1 = get_average_perm(p0, pos, get_perm, sample_dist, depth + 1)
    k2 = get_average_perm(p1, pos, get_perm, sample_dist, depth + 1)
    return k1 * k2 * 2.0 / (k1 + k2)


# ⚠️ 原先这里有一段 `__feedback()`：导入 exts 时自动收集并提交历史日志。
#    2026-10-17 已**整段移到 `zmlx/__init__.py` 底部**（用户要求：导入 zmlx 时执行）。
#    理由不只是「触发时机」—— exts 是 DLL 绑定层（第 1 层），不该在导入期做
#    「读文件 + 联网提交」这类应用级副作用；包入口的底部才是「整个 zmlx 已就绪」那一刻。
#    行为一字未改：只提交**非当天**且未反馈过的日志，开关仍是 `disable_auto_feedback`。

try:
    disable_timer = app_data.getenv(
        key="disable_timer", encoding="utf-8", default="No", ignore_empty=True
    )
    if disable_timer == "Yes":
        timer.enabled(False)
        log("timer disabled", tag="timer disabled")
except Exception:  # noqa: BLE001
    pass

try:
    _msg = f"import zml <zml: v{core.version}, Python: {sys.version}>"
    log(_msg, tag=_msg)
except Exception:  # noqa: BLE001
    pass


def contain_chinese(string: str) -> bool:
    """检查字符串是否包含中文字符。

    Args:
        string (str): 待检查的字符串。

    Returns:
        bool: 如果字符串包含中文字符，则返回 True；否则返回 False。
    """
    return bool(re.search("[\u4e00-\u9fff]", string))


def is_chinese(string: str) -> bool:
    """
    已弃用（2027-4-14 后移除）：判断字符串是否含中文，请改用
    :func:`contain_chinese`。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    warn(
        "is_chinese is deprecated (will be removed after 2027-4-14), use contain_chinese instead",
        DeprecationWarning,
        stacklevel=2,
    )
    return contain_chinese(string)


class Alg:
    """通用算法集合（C++ 静态方法绑定）。

    包含 link_point2、速度衰减计算、zml 头文件准备等工具方法。
    """

    core.use(None, "link_point2", c_void_p, c_void_p, c_double)

    @staticmethod
    def link_point2(points, lmax):
        """
        在二维点集之间建立连接关系。

        Args:
            points (Vector): 包含二维坐标点的向量，格式为[x0, y0, x1, y1,...]
            lmax (float): 允许建立连接的最大距离阈值

        Returns:
            UintVector: 包含连接索引的列表，格式为[起点0, 终点0, 起点1, 终点1,...]

        Raises:
            AssertionError: 当points参数不是Vector类型时抛出
        """
        assert isinstance(points, Vector)
        lnks = UintVector()
        core.link_point2(lnks.handle, points.handle, lmax)
        return lnks

    core.use(
        c_double,
        "get_velocity_after_slowdown_by_viscosity",
        c_double,
        c_double,
        c_double,
    )

    @staticmethod
    def get_velocity_after_slowdown_by_viscosity(v0, a0, time):
        """
        计算粘性流体中物体速度随时间的变化。

        Args:
            v0 (float): 初始速度（m/s）
            a0 (float): 初始时刻由粘性阻力产生的加速度（m/s²），方向与速度相反
            time (float): 经过的时间（秒）

        Returns:
            float: 指定时间后的物体速度（m/s）

        Note:
            基于粘性阻力与速度成正比的假设，使用指数衰减模型计算
        """
        warn(
            "deprecated and will be removed after 2026-4-24. "
            "Use zmlx.algs.alpha.get_velocity_after_slowdown_by_viscosity instead.",
            DeprecationWarning,
            stacklevel=4,
        )
        return core.get_velocity_after_slowdown_by_viscosity(v0, a0, time)

    core.use(None, "prepare_zml", c_char_p, c_char_p, c_char_p)

    @staticmethod
    def prepare_zml(code_path, target_folder, znetwork_folder):
        """
        准备ZML库的头文件到指定目录。

        Args:
            code_path (str): 需要监测的C++源代码目录路径
            target_folder (str): 目标输出目录，用于存放生成的zml头文件
            znetwork_folder (str): ZNetwork库的源代码目录路径

        Returns:
            None

        Note:
            该操作会覆盖目标目录中已存在的同名文件
        """
        core.prepare_zml(
            make_c_char_p(code_path),
            make_c_char_p(target_folder),
            make_c_char_p(znetwork_folder),
        )


# ============================================================================
# 已弃用名字的映射表
# ============================================================================
#
# 格式：``旧名 -> (目标模块, 目标属性, 弃用日期)``。
# ``(None, None, 日期)`` 表示「不是 import 来的」，由 :func:`_get_deprecated`
# 单独处理（目前只有 ``version``）。
#
# ⚠️ **日期一栏照抄旧 ``LazyImport`` 的第三参数，不要改**：这批名字各自的弃用
#    日期是早就定下的（多数是 ``2025-1-21``），本次只是把实现从 ``LazyImport``
#    换成模块级 ``__getattr__``，**不重新计时**。新增条目才该写新日期。
# ⚠️ **本表位于文件末尾是必须的**：``__getattr__`` 只在「模块里找不到该名字」时才被
#    调用 —— 若这些名字仍在上方被赋值为真对象，``__getattr__`` 永远不会执行。
# ⚠️ 下列目标都是**核实过**的真实位置（2026-10-29 实测 ``hasattr`` 为 True）；
#    改这张表时务必同样核实，别照抄旧的 ``LazyImport`` 参数 —— 其中有 5 个原目标
#    模块已不存在，照抄会让调用方直接 ``ModuleNotFoundError``。
_DEPRECATED = {
    # —— ``version``：内核编译日期（六位 yymmdd），唯一入口是 ``core.version`` ——
    #    （它是本次新弃用的，所以日期与其余条目不同）
    # ⚠️ ``version`` **不在这张表里** —— 它在 __getattr__ 里单独处理。
    # —— 界面转发：目标全都还在，只是不该再从 ``exts`` 走（那会绕一圈） ——
    "information": ("zmlx.ui.gui_buffer", "information", "2025-1-21"),
    "question": ("zmlx.ui.gui_buffer", "question", "2025-1-21"),
    "plot": ("zmlx.ui.gui_buffer", "plot", "2025-1-21"),
    "gui": ("zmlx.ui.gui_buffer", "gui", "2025-1-21"),
    "break_point": ("zmlx.ui.gui_buffer", "break_point", "2025-1-21"),
    "breakpoint": (
        "zmlx.ui.gui_buffer",
        "break_point",
        "2025-1-21",
    ),  # 别名：同一个函数
    "gui_exec": ("zmlx.ui.gui_buffer", "gui_exec", "2025-1-21"),
    # —— 原 ``zmlx.filesys.*``（整个包 2026-4-15 已弃用），现统一在 ``zmlx.algs.fsys`` ——
    "time_string": ("zmlx.algs.fsys", "time_string", "2025-1-21"),
    "is_time_string": ("zmlx.algs.fsys", "is_time_string", "2025-1-21"),
    "has_tag": ("zmlx.algs.fsys", "has_tag", "2025-1-21"),
    "print_tag": ("zmlx.algs.fsys", "print_tag", "2025-1-21"),
    "first_only": ("zmlx.algs.fsys", "first_only", "2025-1-21"),
    "prepare_dir": ("zmlx.algs.fsys", "prepare_dir", "2025-1-21"),
    "make_fpath": ("zmlx.algs.fsys", "make_fpath", "2025-1-21"),
    "get_last_file": ("zmlx.algs.fsys", "get_last_file", "2025-1-21"),
    # —— 原目标模块**已不存在**（B 组），这里指向真实位置 ——
    "AttrKeys": (
        "zmlx.utils.attr_keys",
        "AttrKeys",
        "2025-1-21",
    ),  # 原 zmlx.utils.AttrKeys（模块没了；注意小写）
    "add_keys": (
        "zmlx.utils.attr_keys",
        "add_keys",
        "2025-1-21",
    ),  # 原 zmlx.utils.AttrKeys
    "install": (
        "zmlx.algs.sys",
        "pip_install",
        "2025-1-21",
    ),  # 原 zmlx.algs.install（该模块从未存在过）；顶层 `install` 也是 pip_install
    "time2str": (
        "zmlx.algs.base",
        "time2str",
        "2025-1-21",
    ),  # 原 zmlx.algs.time2str（模块没了）
    "mass2str": (
        "zmlx.algs.base",
        "mass2str",
        "2025-1-21",
    ),  # 原 zmlx.algs.mass2str（模块没了）
    "Field": (
        "zmlx.utils.fields",
        "Field",
        "2025-1-21",
    ),  # 原 zmlx.utils.Field（模块没了；注意复数）
    # —— 其余 ——
    "write_py": ("zmlx.io.python", "write_py", "2025-1-21"),
    "read_py": ("zmlx.io.python", "read_py", "2025-1-21"),
    "TherFlowConfig": ("zmlx.tfc.config", "TherFlowConfig", "2025-1-21"),
    "SeepageTher": (
        "zmlx.tfc.config",
        "SeepageTher",
        "2025-1-21",
    ),  # SeepageTher 与 TherFlowConfig 本就是**同一个类**（实测 is 为 True），
    # 这里显式写 SeepageTher 只是让意图更清楚，解析结果与 TherFlowConfig 完全相同
}


#: 已经警告过的**名字**，见 :func:`_warn_once`。
#:
#: ⚠️ 去重是**必需的**，不是优化，三组原因：
#:    ① ``from zmlx import X`` 在 CPython 里会把 ``__getattr__`` 走**两次**
#:       （``_handle_fromlist`` + 模块本体），不去重就会并列打出两行一样的警告；
#:    ② 旧 ``LazyImport`` 是**每次调用**都警告，仿真循环里能刷屏；
#:    ③ 需求本来就只是「**是否**还在被用」，不是「用了多少次」。
#: ⚠️ 键只用**名字**、不含文件与行号：``from`` 导入的「调用方行号」不稳定
#:    （见上，两条路径各报各的），拿它做键既不可靠也难解释。
#: ⚠️ 进程内有效、不落盘：跨进程 / 跨天的统计交给 :func:`zmlx.system.warn`
#:    的日志标签（``app_data.add_tag_today``，同一标签当天只记一次）。
_WARNED = set()
