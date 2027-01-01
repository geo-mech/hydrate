"""渗流模型（Seepage）绑定 — 核心模块.

本模块是内核的绑定层：Python 侧的每个类对应内核里的一个类型，方法基本只做
「整理参数 → 调 ``zmlx.exts._dll.core`` 里的一个导出函数」。发布包里不含内核源码，
所以内核的语义尽量写进了本文件的 docstring。

绑定的类型：``Seepage``（模型）、``Cell`` / ``Face``（节点 / 连接）、
``FluData`` / ``FluDef``（流体状态 / 定义）、``Reaction``（反应）、
``Injector``（井）、``FlowSol`` / ``ThermalSol``（流动 / 热求解器）、
``Thermal``（纯热传导模型）。字段、单位与索引规则都在各节的类 / 方法文档里。

## 2. 通用约定

**单位**：全 SI。长度 m、体积 m³、质量 kg、时间 s、压力 Pa、温度 K、能量 J、
功率 W、密度 kg/m³、粘度 Pa·s、比热 J/(kg·K)；导流系数 ``cond`` 的单位是 m³
（``dv = dp*cond*dt/vis``），导热 ``g`` 是 W/K（``dE = g*dT*dt``）。

**序号一律 0 基**：Cell、Face、Injector、FluDef、Reaction、Cell 内的流体、流体内的
组分、自定义属性、kr / gr / pc / curve 都从 0 开始。多级流体路径最多 3 级，每级必须
``< ZML_COMPONENT_N_MAX``（= 100）；``None`` 或"不指定这一级"用
``IDX_INF`` = 2147483647 表示（它 >= 100，所以被 ``make_fid`` 过滤掉）。凡是走
``get_index`` 的接口（``get_cell`` / ``get_face`` / ``get_fluid`` / ``get_pc`` /
``get_curve`` …）都支持**负索引从末尾数**，越界返回 ``None`` 而不抛异常。

**handle 与生命周期**（``zmlx/exts/_utils.py::HasHandle``）：
- 由 ``new_xxx`` 创建的对象归 Python 所有，``__del__`` 调 ``del_xxx`` 释放；
- 传了 ``handle=`` 的对象只是**借用**（``release=None``，不释放）——``model.get_cell(i)``、
  ``cell.get_fluid(0)``、``get_fludef(...)``、``get_reaction(...)`` 返回的都是这种视图；
- 借用视图的 ``handle`` 就是模型内部 ``std::vector<node_ty>`` / ``std::vector<bond_ty>``
  的元素地址，因此：① 视图必须让所属 ``Seepage`` 保持存活
  （``Cell.model`` / ``Face.model`` / ``Fluid.cell`` 就是为此保存的引用）；
  ② ``add_cell`` / ``add_face`` / ``pop_cells`` / ``remove_cell`` / ``remove_face`` /
  ``append`` / ``load`` / ``clear`` 之后，之前拿到的 ``Cell`` / ``Face`` / ``FluData``
  视图可能失效（vector 扩容或搬移），不要跨这类结构修改持有；
  ③ 内核不做引用计数，也没有任何加锁。

**自定义属性**：每个 Cell / Face / 流体 / 模型各带一条
``std::vector<double>``，按 0 基下标访问。
- ``ZML_ATTR_NMAX = 1000``：下标 ``>= 1000`` 的 ``set_attr`` 被**静默丢弃**（不报错）；
- ``ZML_ATTR_INF = 1e200`` 是"未设置"哨兵：``get_attr`` 越界返回它，``has_attr`` 的判据是
  ``value*2 < 1e200``；Python 侧 ``set_attr(..., None)`` 也写这个值；
- 键→下标的表存在模型里：``reg_*_key`` **注册并新建**（幂等，返回该
  前缀下最小未占用下标），``get_*_key`` **只查**（未注册返回 ``None``）；
- 键是 ``前缀 + 名字`` **直接拼接**：``m_``（模型）/ ``n_``（Cell）/ ``b_``（Face）/
  ``f_``（流体），前缀自带下划线。

**tag**：``std::set<std::string>``，精确匹配、区分大小写、随模型存档
（model 版本 >= 8）。内核**不解释** tag，只有 Python 层读它们（tfc 的约定见
``zmlx.tfc._main``）。

**数组/缓冲区**：``Vector`` / ``Array`` / ``UintVector`` 是内核 ``std::vector`` 的视图，
``f64_ptr`` / ``const_f64_ptr`` 把 numpy 数组的裸指针交给内核（调用期间别释放数组）。

**线程与 pool**：带 ``pool=`` 的接口基本都是「把工作 ``post`` 到内核线程池
（``zml::thread_pool_ty``，boost::asio），函数立即返回」，任务跑在内核工作线程上，
必须 ``pool.sync()``（或 ``wait()``）之后才能读结果。这期间不要同时改同一个模型 /
缓冲区（内核没锁）。也**不要**在线程池任务里依赖 Python 回调（``solver.fn`` 之类）：
任务异步执行，Python 侧异常没有可靠的传回路径（ctypes 回调确实会自己取 GIL，但异常
只会丢在后台）。同一个 ``Seepage`` **不要并发 iterate** —— ``FlowSol`` / ``ThermalSol``
缓存的求解器与中间数组都不是线程安全的。

**错误**：内核的 ``ZML_VERIFY`` / ``ZML_ASSERT`` 失败不会崩进程，而是把消息压进内核
错误队列；``core.xxx(...)`` 的包装（``zmlx.exts._dll.DllCore.run``）在调用后
``check_error()`` 把它抛成 ``RuntimeError``（消息里通常带内核的文件/行号）。内核的
warning 只打印到 stderr。

## 3. 存档格式（``save`` / ``load`` / ``to_fmap`` / ``from_fmap``）

- 格式由**扩展名**决定（``archive.h::get_format``）：扩展名含 ``txt`` / ``text`` →
  boost 文本归档；含 ``xml`` → boost XML 归档；其它（``.seepage``、无扩展名等）→
  boost 二进制归档。二进制最快最小，但换平台（字节序/构建工具）不保证可读；文本与 XML
  跨平台。
- 版本：文件里由 boost 记录**每个类**的版本号（``ZML_CLASS_VERSION`` 就是
  ``BOOST_CLASS_VERSION``）。当前 ``seepage_ty``（``model_ty``）为 14（2026-7-2）、
  ``node_ty`` 为 3、``bond_ty`` 为 3、``injector_ty`` 为 6、``fluid_ty`` 为 2、
  ``fludef_ty`` 为 2、``reaction_ty`` 为 3。读取时按各 ``serialize`` 的 version 分支
  补默认值，所以**新版代码能读旧存档**；反过来（旧程序读新存档）不在兼容范围内。
- ``to_fmap`` / ``from_fmap`` 走同一套序列化，只是落在 ``FileMap`` 而不是文件；
  ``fmt`` 取 ``'text'`` / ``'xml'`` / 其它（按二进制）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块级文档 —— 绑定的内核类型与头文件索引、
SI 单位 / 0 基序号与负索引 / handle 所有权与视图失效 / 自定义属性与 1e200 哨兵 /
tag / 数组缓冲区 / 线程池与 GIL / 错误传递，以及 save·load 的扩展名分派与版本兼容。
Modified by DeepSeek, 2026-11-26: 文档措辞中性化 —— 不点名底层实现的技术形式，统一说「内核」；只改 docstring，未改动任何代码。
Modified by Codex, 2026-12-25: 新增按外部 Face 总体积流量输运流体的接口。
"""
import ctypes
import math
from ctypes import POINTER, c_bool, c_char_p, c_double, c_int64, c_size_t, c_void_p
from numbers import Real
from typing import Any, Iterable, List, Optional, Tuple, Union

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._fmap import FileMap
import zmlx.exts._flow_steps as _flow_steps
import zmlx.exts._seepage_topology as _seepage_topology
from zmlx.exts._interp import Interp1, Interp2
from zmlx.exts._lexpr import LinearExpr

# ⚠️ 2026-10-29：原先写 ``from zmlx.exts import web_license``，即**经由包属性**
#    取这个名字。包 ``__init__`` 现在有了模块级 ``__getattr__``（弃用名字转发），
#    在 ``zmlx.exts`` 自身还没导入完时，这个写法会走到 ``__getattr__`` 里去，
#    与 ``_seepage`` 的导入过程撞成循环导入（实测 ``partially initialized module``）。
#    改为直接从**定义处** ``_lic`` 导入，不再依赖包的属性查找顺序。
from zmlx.exts._lic import web_license
from zmlx.exts._map import Map
from zmlx.exts._mesh import Groups
from zmlx.exts._pool import ThreadPool
from zmlx.exts._sol import FuncSol
from zmlx.exts._str import String
from zmlx.exts._utils import (
    IDX_INF,
    HasCells,
    HasHandle,
    Iterator,
    Object,
    attr_in_range,
    check_ipath,
    const_f64_ptr,
    f64_ptr,
    get_distance,
    get_index,
    is_array,
    log,
    make_parent,
    np,
    parse_fid,
    parse_fid3,
)
from zmlx.exts._vec import UintVector, Vector
from zmlx.system import warn


class Reaction(HasHandle):
    """
    定义一个化学反应。

    这里，所谓“化学反应”，是一种或者几种流体（或者流体的组分）转化为另外一种或者几种
        流体或者组分，并吸收或者释放能量的过程。
    这个Reaction类，定义参与反应的各种物质的比例、反应的速度以及反应过程中的能量变化。
    基于Seepage类模拟水合物的分解或者生成、冰的形成和融化、重油的裂解等，均基于此Reaction类进行定义。

    反应速率q定义：
        在单位时间内（1秒内），“反应所消耗的物质的质量（左侧物质质量的减少量）”
            与 “在Cell中所有与此反应相关的组分的质量之和”的比值.
        注意：
            此定义与一般反应速率的定义不同，需要进行转换.

    当Reaction作用到一个Cell上的时候，反应速率的计算步骤如下：
        1. 根据Cell内流体的压力，使用p2t曲线，计算出基准温度T0。如果p2t没有定义，则
            基准温度为0;
        2. 遍历各个Inhibitor，如果定义了c2t曲线，则计算此Inhibitor的浓度，并使用
            c2t曲线，计算出此Inhibitor对基准温度的影响。
            注意：此浓度的计算是基于sol和liq的比值计算的。
        3. 尝试读取Cell的idt属性和wdt属性，在此Cell内，T0=T0+idt属性值*wdt属性值.
            至此，获得了经过矫正的基准温度T0;
        4. 读取反应相关的各个组分、按 m*c **加权**的平均温度T（内核里是
            Σ(m·c·T)/Σ(m·c)，c 取组分的 fa_c 属性；不是算术平均），并减去基准温度
            T0，即得到dT=T-T0。下面，将使用这个dT来计算反应速率.
        5. 使用dT，以及t2q曲线，计算出正向反应速率q；同理，基于t2qr曲线，根据dT，计算出
            逆向的反应速率qr.
        6. 遍历各个Inhibitor，如果其定义了exp，则令q=q*c^exp；如果其定义了exp_r则令
            qr=qr*c^exp_r。 这个步骤，即使用相关组分的浓度来对正向和逆向的反应速率进行
            必要的矫正。
        7. 令反应速率Q=q-qr。
        8. 遍历各个Inhibitor，如果其定义了c2q曲线，则使用c2q曲线，对反应速率Q进行矫正。
            即Q=Q+c2q(c)。
        9. 查看Cell是否定义了irate属性，如果定义了，则读取irate属性为此Cell内速率的倍率，
            令Q=Q*irate属性值
        10. 至此，得到了最终的反应速率Q。

        内核里是 ``zml::seepage::reaction_ty``，字段：
        ``components``（组分）、``inhibitors``（抑制剂）、``dheat``（反应热 J/kg，
        默认 0.0）、``t0``（参考温度，默认 **280.0** K）、``p2t`` / ``t2q`` / ``t2qr``
        （三条曲线，空曲线按"不参与"处理）、``na_dtemp`` + ``dtemp_weight``
        （= Python 的 ``idt`` / ``wdt``）、``na_rate_times``（= Python 的 ``irate``）、
        ``name``（字符串，不参与计算）。

        上面步骤从 ``reaction_ty::get_rate`` 逐条核对过的细节：

        - 第 3 步的 idt/wdt：内核读 Cell 的 ``na_dtemp`` 属性（未定义按 0）、乘
          ``dtemp_weight`` 得到 ``d_teq``，再从温度里**减掉**（等价于"提高基准温度"）。
          ``na_dtemp`` 默认是 ``size_t`` 的最大值，等价于"该 Cell 不调整"。
        - 第 4 步的平均温度是 **``m*c`` 加权平均**，不是简单算术平均（见 ``fa_c``）。
        - 第 3 / 6 / 8 步里的浓度 ``c`` = ``sol`` 的（质量或体积，看 ``use_vol``）
          除以 ``liq`` 的；``liq`` 为空列表时分母取"全部流体"，结果夹在 ``[0, 1]``。
        - 第 6 步只在 ``|exp|`` 或 ``|exp_r|`` ``>= 1e-10`` 时才做幂次修正。
        - 第 9 步的倍率被夹在 ``[-1, 1000]``（``get_modified``），且
          ``rate_times <= 1e-30`` 时该 Cell 完全不反应（与"倍率 <= 0 不反应"一致）。
        - 反应只作用于**单相**流体：某个组分若是"混合物"（自己还有下一级组分），
          ``react`` 的 ``ZML_VERIFY`` 会失败（"Composite fluids cannot participate in
          chemical reactions"）；每个 ``|weight|`` 必须 ``<= 1 + 1e-8``。
        - ``react`` 用二分法（最多 64 次）求这一步的实际反应量，并把温度按 ``dheat``
          重新写回各组分的 ``fa_t`` 属性（能量守恒）。

        Modified by DeepSeek, 2026-11-20: 补内核类型与字段、与 idt/wdt/irate 的对应、
        "平均温度是 m·c 加权"等实现细节，以及单相流体与 weight 的约束。
    """

    class Component:
        """
        反应方程式中的一项（组分）。

        描述某个流体组分在反应中的角色：``index`` 是它在 FluidData 中的组分序号，
        ``weight`` 是质量权重，``fa_t`` / ``fa_c`` 是从流体上读取温度 / 比热的
        属性 ID。通常通过 :meth:`Reaction.add_component` 添加，通过
        :meth:`Reaction.get_component` 或 :attr:`Reaction.components` 取得，
        不建议直接实例化。

        归一化约定：一个反应左侧组分的 weight 之和为 -1、右侧之和为 +1，
        由 :meth:`Reaction.adjust_weights` 保证（质量守恒）。

        内核里是 ``zml::seepage::_reaction::component_ty``，
        只有 4 个公开字段：``index``（``std::vector<std::size_t>``，取组分的路径）、
        ``fa_t``（默认 0）、``fa_c``（默认 1）、``weight``（默认 0）。没有隐藏状态，
        所以 setter 都只是直接改字段；``fa_t`` / ``fa_c`` 是否真的定义过，是在
        ``get_rate`` 里由 ``ZML_VERIFY(f.has_attr(...))`` 检查的。

        Modified by DeepSeek, 2026-11-20: 补类的用途、字段关系、获取方式与权重归一化约定。

        Modified by DeepSeek, 2026-11-20: 补内核类型、4 个字段及其默认值。
        """

        def __init__(self, handle: c_void_p):
            """
            用底层内核句柄构造组分对象（由 Reaction 内部使用，不建议直接调用）。

            Args:
                handle (c_void_p): 已存在的内核组分句柄；对象只保存该引用，
                    不负责创建/释放。

            Modified by DeepSeek, 2026-11-20: 补 Args 与"不负责生命周期"的说明。
            """
            self.handle = handle

        core.use(c_void_p, 'rea_comp_get_index', c_void_p)

        @property
        def index(self) -> List[int]:
            """
            流体组分的序号. 长度为1到3之间的list
            """
            idx = UintVector(handle=core.rea_comp_get_index(self.handle))
            return idx.to_list()

        @index.setter
        def index(self, value: List[int]):
            """
            流体组分的序号. 长度为1到3之间的list
            """
            idx = UintVector(handle=core.rea_comp_get_index(self.handle))
            idx.set(value)

        core.use(c_size_t, 'rea_comp_get_fa_t', c_void_p)

        @property
        def fa_t(self) -> int:
            """
            读取该组分使用的**流体温度属性 ID**（FluidData 的自定义属性下标）。

            反应计算速率时用这个 ID 从流体上取温度；该属性**必须定义**（没有默认值）。
            单位由属性本身决定（tfc 的流体 ``temperature`` 为 K）。

            Returns:
                int: 温度属性的 ID。

            Modified by DeepSeek, 2026-11-20: 补语义、"必须定义"与单位来源。
            """
            return core.rea_comp_get_fa_t(self.handle)

        core.use(None, 'rea_comp_set_fa_t',
                 c_void_p, c_size_t)

        @fa_t.setter
        def fa_t(self, value: int):
            """
            设置该组分使用的流体温度属性 ID（通常为
            ``model.reg_flu_key('temperature')``）。

            Args:
                value (int): 温度属性 ID，必须有效（无默认值）。

            Modified by DeepSeek, 2026-11-20: 补 Args 与常用来源。
            """
            core.rea_comp_set_fa_t(self.handle, value)

        core.use(c_size_t, 'rea_comp_get_fa_c', c_void_p)

        @property
        def fa_c(self) -> int:
            """
            读取该组分使用的**流体比热属性 ID**（FluidData 的自定义属性下标）。

            反应计算能量变化时用这个 ID 读取组分的比热；该属性**必须定义**
            （没有默认值）。tfc 的 ``specific_heat`` 属性单位为 J/(kg·K)。

            Returns:
                int: 比热属性的 ID。

            Modified by DeepSeek, 2026-11-20: 补语义、"必须定义"与单位来源。
            """
            return core.rea_comp_get_fa_c(self.handle)

        core.use(None, 'rea_comp_set_fa_c',
                 c_void_p, c_size_t)

        @fa_c.setter
        def fa_c(self, value: int):
            """
            设置该组分使用的流体比热属性 ID（通常为
            ``model.reg_flu_key('specific_heat')``）。

            Args:
                value (int): 比热属性 ID，必须有效（无默认值）。

            Modified by DeepSeek, 2026-11-20: 补 Args 与常用来源。
            """
            core.rea_comp_set_fa_c(self.handle, value)

        core.use(c_double, 'rea_comp_get_weight', c_void_p)

        @property
        def weight(self) -> float:
            """
            组分权重。 左侧物质的权重为负值，右侧为正值. 所有左侧物质权重的加和等于-1
            右侧物质权重的加和等于+1
            """
            return core.rea_comp_get_weight(self.handle)

        core.use(None, 'rea_comp_set_weight',
                 c_void_p, c_double)

        @weight.setter
        def weight(self, value: float):
            """
            设置该组分的质量权重（无量纲）。

            定义为发生 1 kg 反应时该物质的质量变化：左侧为负、右侧为正。
            一个反应的左侧权重之和应为 -1、右侧之和应为 +1
            （:meth:`Reaction.adjust_weights` 会按比例归一化）。
            单次添加时 :meth:`Reaction.add_component` 会断言
            ``abs(weight) <= 1.00001``；本 setter 自身不做范围检查。

            Args:
                value (float): 质量权重，无量纲。

            Modified by DeepSeek, 2026-11-20: 补符号约定、归一化与取值检查位置。
            """
            core.rea_comp_set_weight(self.handle, value)

    class Inhibitor:
        """
        定义抑制剂，或者催化剂。这种物质不参与反应，但是可能会影响到反应的速率。
        所有可以影响到反应速率的物质，在这里统一都定义为抑制剂

        内核里是 ``zml::seepage::_reaction::inhibitor_ty``，
        字段与默认值：``sol`` / ``liq``（``std::vector<std::size_t>``；``liq`` 为空列表时
        分母取"全部流体"）、``c2t`` / ``c2q``（``linterp1d``，空曲线表示不做该项修正）、
        ``use_vol``（默认 **False**，即用质量分数）、``exp`` / ``exp_r``（默认 **0.0**，
        即不修正）。``exp`` / ``exp_r`` 的生效阈值是 ``|exp| >= 1e-10``。

        Modified by DeepSeek, 2026-11-20: 补内核类型、字段默认值，以及"空列表 / 空曲线"
        的语义。
        """

        def __init__(self, handle: c_void_p):
            """
            用底层内核句柄构造抑制剂对象（由 Reaction 内部使用，不建议直接调用）。

            Args:
                handle (c_void_p): 已存在的内核抑制剂句柄；对象只保存该引用，
                    不负责创建/释放。

            Modified by DeepSeek, 2026-11-20: 补 Args 与"不负责生命周期"的说明。
            """
            self.handle = handle

        core.use(c_void_p, 'rea_inh_get_sol', c_void_p)

        @property
        def sol(self) -> List[int]:
            """
            溶质对应的ID.
            说明：
                在实际计算的时候，将根据sol的质量（或者体积）除以liq的质量（或者体积）来
                获得溶质的浓度，并根据此浓度来矫正反应速率。
                具体是使用质量浓度还是体积浓度，取决于use_vol的取值。
                默认使用质量浓度。
                计算得到的溶质的浓度将会是0到1之间的数值。
            """
            return UintVector(
                handle=core.rea_inh_get_sol(self.handle)).to_list()

        @sol.setter
        def sol(self, value: List[int]):
            """
            设置抑制剂（溶质）对应的流体组分 ID 列表。

            Args:
                value (List[int]): 组分 ID 列表，长度 1~3（多层组分时逐级指定，
                    例如 ``[fid]`` 或 ``[fid, sub_fid]``）。必须传 list，
                    传单个 int 会在 ``len()`` 处抛 TypeError。

            Notes:
                计算浓度时用 sol 的质量（或体积，见 ``use_vol``）除以 liq 的
                质量（或体积），结果为 0~1 之间的数；本 setter 不做范围校验。

            Modified by DeepSeek, 2026-11-20: 补参数形式、长度约定与浓度语义。
            """
            UintVector(
                handle=core.rea_inh_get_sol(self.handle)).set(value)

        core.use(c_void_p, 'rea_inh_get_liq', c_void_p)

        @property
        def liq(self) -> List[int]:
            """
            溶液对应的ID.
            说明：
                在实际计算的时候，将根据sol的质量（或者体积）除以liq的质量（或者体积）来
                获得溶质的浓度，并根据此浓度来矫正反应速率。
                具体是使用质量浓度还是体积浓度，取决于use_vol的取值。
                默认使用质量浓度。
                计算得到的溶质的浓度将会是0到1之间的数值。
            """
            return UintVector(
                handle=core.rea_inh_get_liq(self.handle)).to_list()

        @liq.setter
        def liq(self, value: List[int]):
            """
            设置溶液（浓度分母）对应的流体组分 ID 列表。

            Args:
                value (List[int]): 组分 ID 列表，长度 1~3（与 ``sol`` 的层级对应）。
                    必须传 list，传单个 int 会在 ``len()`` 处抛 TypeError。

            Notes:
                浓度 = sol 的质量（或体积，见 ``use_vol``）/ liq 的质量（或体积），
                结果为 0~1 之间的数；本 setter 不做范围校验。

            Modified by DeepSeek, 2026-11-20: 补参数形式、与 sol 的层级对应关系。
            """
            UintVector(
                handle=core.rea_inh_get_liq(self.handle)).set(value)

        core.use(c_void_p, 'rea_inh_get_c2t', c_void_p)

        @property
        def c2t(self) -> Interp1:
            """
            溶质浓度（根据sol和liq的比值计算）对基准温度的矫正。
            定义一条曲线，其中
                x为溶质的浓度 （0到1之间）
                y为此抑制剂对基准温度的改变。y>0则相当于提升基准温度（等价于流体温度降低）。单位为K
            """
            handle = core.rea_inh_get_c2t(self.handle)
            return Interp1(handle=handle)

        core.use(c_bool, 'rea_inh_get_use_vol', c_void_p)
        core.use(None, 'rea_inh_set_use_vol',
                 c_void_p, c_bool)

        @property
        def use_vol(self) -> bool:
            """
            是否使用体积分数 (如果为False，则使用质量分数)。
                如果为True，则定义浓度c为c=sol的体积/liq的体积。
                否则，定义浓度c为c=sol的质量/liq的质量。
            """
            return core.rea_inh_get_use_vol(self.handle)

        @use_vol.setter
        def use_vol(self, value: bool):
            """
            是否使用体积分数 (如果为False，则使用质量分数)
            """
            core.rea_inh_set_use_vol(self.handle, value)

        core.use(c_void_p, 'rea_inh_get_c2q', c_void_p)

        @property
        def c2q(self) -> Interp1:
            """
            溶质浓度（根据sol和liq的比值计算）对反应速率矫正。
            定义一条曲线，其中
                x为溶质的浓度 （0到1之间）
                y为此抑制剂对反应速率的影响。基于此计算的反应速率，将直接叠加在反应的速率上。
            特别注意反应速率的定义：
                在单位时间内（1秒内），“反应所消耗的物质的质量（左侧物质质量的减少量）”
                与 “在Cell中所有与此反应相关的组分的质量之和”的比值.
            """
            handle = core.rea_inh_get_c2q(self.handle)
            return Interp1(handle=handle)

        core.use(c_double, 'rea_inh_get_exp', c_void_p)

        @property
        def exp(self) -> float:
            """
            反应速率的指数（正向反应）.
                在使用反应的t2q计算出正向反应速率之后，将乘以c^exp，其中c为溶质的浓度。
                特别注意：
                    这里浓度的定义和常规的不同，在化学反应中，一般采用mol/L这样的单位
                    但是，这里的浓度为质量分数(或者体积分数，取决于use_vol属性是否为True)，
                    是无量纲的量。因此，必须进行必要的转换。
                    如果此抑制剂的浓度不会对反应的速率造成影响，则将此指数设置为0
            注意：
                只有在计算正向反应速率的时候，此属性才会起作用
            """
            return core.rea_inh_get_exp(self.handle)

        core.use(None, 'rea_inh_set_exp',
                 c_void_p, c_double)

        @exp.setter
        def exp(self, value: float):
            """
            设置**正向**反应速率的浓度指数（无量纲）。

            用 t2q 算出正向速率 q 后，会乘以 c^exp，其中 c 为该抑制剂的浓度
            （sol/liq 的质量分数或体积分数，0~1，见 ``use_vol``）。
            exp=0 表示该抑制剂不影响正向速率。只在正向反应中起作用。

            Args:
                value (float): 正向速率指数，无量纲。

            Modified by DeepSeek, 2026-11-20: 补参数、作用式与"仅正向"的说明。
            """
            core.rea_inh_set_exp(self.handle, value)

        core.use(c_double, 'rea_inh_get_exp_r', c_void_p)

        @property
        def exp_r(self) -> float:
            """
            反应速率的指数(逆向)
                在使用反应的t2qr计算出逆向反应速率之后，将乘以c^exp_r，其中c为溶质的浓度。
                特别注意：
                    这里浓度的定义和常规的不同，在化学反应中，一般采用mol/L这样的单位
                    但是，这里的浓度为质量分数(或者体积分数，取决于use_vol属性是否为True)，
                    是无量纲的量。因此，必须进行必要的转换。
                    如果此抑制剂的浓度不会对反应的速率造成影响，则将此指数设置为0
            注意：
                只有在计算逆向反应速率的时候，此属性才会起作用
            """
            return core.rea_inh_get_exp_r(self.handle)

        core.use(None, 'rea_inh_set_exp_r',
                 c_void_p, c_double)

        @exp_r.setter
        def exp_r(self, value: float):
            """
            设置**逆向**反应速率的浓度指数（无量纲）。

            用 t2qr 算出逆向速率 qr 后，会乘以 c^exp_r，其中 c 为该抑制剂的浓度
            （sol/liq 的质量分数或体积分数，0~1，见 ``use_vol``）。
            exp_r=0 表示该抑制剂不影响逆向速率。只在逆向反应中起作用。

            Args:
                value (float): 逆向速率指数，无量纲。

            Modified by DeepSeek, 2026-11-20: 补参数、作用式与"仅逆向"的说明。
            """
            core.rea_inh_set_exp_r(self.handle, value)

    core.use(c_void_p, 'new_reaction')
    core.use(None, 'del_reaction', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """
        初始化一个反应。

        Args:
            path (str, optional): 当给定path的时候，
                则载入之前创建好并序列化存储的反应。默认为None。
            handle (c_void_p, optional): 反应的句柄。如果为None，
                则根据path加载反应；否则忽略path。默认为None。
        """
        super().__init__(handle, core.new_reaction, core.del_reaction)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        else:
            assert path is None, "If handle is given, path must be None"

    core.use(None, 'reaction_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。

        Args:
            path (str): 保存文件的路径。

        Notes:
            可选扩展格式：
            1：.txt
                .TXT 格式（跨平台，基本不可读）
            2：.xml
                .XML 格式（特定可读性，文件体积最大，读写速度最慢，跨平台）
            3：.其他
                二进制格式
                    （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）
        """
        if isinstance(path, str):
            make_parent(path)
            core.reaction_save(self.handle, make_c_char_p(path))

    core.use(None, 'reaction_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。

        Args:
            path (str): 读取文件的路径。

        Notes:
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.reaction_load(self.handle, make_c_char_p(path))

    core.use(None, 'reaction_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'reaction_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary'):
        """
        将数据序列化到一个Filemap中。

        Args:
            fmt (str, optional): 序列化格式，取值可以为 'text', 'xml'
                和 'binary'。默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的FileMap对象。
        """
        fmap = FileMap()
        core.reaction_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据。

        Args:
            fmap (FileMap): 包含序列化数据的FileMap对象。
            fmt (str, optional): 序列化格式，取值可以为 'text', 'xml'
                和 'binary'。默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.reaction_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        返回一个二进制的FileMap对象。

        Returns:
            FileMap: 包含二进制序列化数据的FileMap对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        从二进制的FileMap对象中读取序列化的数据。

        Args:
            value (FileMap): 包含二进制序列化数据的FileMap对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(None, 'reaction_set_dheat', c_void_p, c_double)
    core.use(c_double, 'reaction_get_dheat', c_void_p)

    @property
    def heat(self) -> float:
        """
        反应热.
            发生1kg物质的化学反应(1kg的左侧物质，转化为1kg的右侧物质)释放的热量，单位焦耳。
            注意:
                1. 如果反应是吸热反应，则此heat为负值。
                2. 特别要注意单位。此heat的单位，实际为焦耳/kg，与一般的焦耳/mol不同。

        Returns:
            float: 单位质量化学反应释放的热量，单位焦耳。
        """
        return core.reaction_get_dheat(self.handle)

    @heat.setter
    def heat(self, value: float):
        """
        反应热.
        Args:
            value (float): 单位质量化学反应释放的热量，单位焦耳。
        """
        core.reaction_set_dheat(self.handle, value)

    # 兼容之前的接口 (将在2024-02-01之后移除)
    dheat = heat

    core.use(None, 'reaction_set_t0', c_void_p, c_double)
    core.use(c_double, 'reaction_get_t0', c_void_p)

    @property
    def temp(self) -> float:
        """
        和heat对应的参考温度（单位为K），只有当反应前后的温度都等于此temp的时候，
        释放的热量才可以使用heat来定义。
        注意：
            默认值为280.0K

        Returns:
            float: 参考温度。单位K
        """
        return core.reaction_get_t0(self.handle)

    @temp.setter
    def temp(self, value: float):
        """
        设置参考温度。
        Args:
            value (float): 参考温度。
        """
        core.reaction_set_t0(self.handle, value)

    def set_p2t(self, p: List[float], t: List[float]):
        """
        设置压力→基准温度曲线（会覆盖原曲线）。

        等价于 ``self.p2t.set_xy(p, t)``；``self.p2t`` 返回的是模型内部曲线本体，
        因此这里直接替换已有数据，而不是新建一条。

        Args:
            p (List[float]): 压力序列，单位 Pa。
            t (List[float]): 对应的基准温度序列，单位 K；长度必须与 ``p`` 相同
                （至少要有插值所需的点）。

        Returns:
            None

        Notes:
            反应速率按“实际温度 − 基准温度”查 t2q，因此这条曲线决定不同压力下
            反应的平衡点；详见 :attr:`p2t`。

        Modified by DeepSeek, 2026-11-20: 补单位、覆盖语义、返回与作用。
        """
        self.p2t.set_xy(p, t)

    def set_t2q(self, t: List[float], q: List[float]):
        """
        设置温度偏移→正向反应速率曲线（会覆盖原曲线）。

        等价于 ``self.t2q.set_xy(t, q)``；``self.t2q`` 是模型内部曲线本体。

        Args:
            t (List[float]): 温度偏移序列（实际温度 − 基准温度），单位 K。
            q (List[float]): 对应的正向反应速率，单位 1/s（定义为 1 kg 总反应物
                每秒左侧质量的减少量，可正可负）；长度必须与 ``t`` 相同。

        Returns:
            None

        Notes:
            只设置正向速率；逆向速率用 :attr:`t2qr`。详见 :attr:`t2q`。

        Modified by DeepSeek, 2026-11-20: 补单位、覆盖语义、返回与作用。
        """
        self.t2q.set_xy(t, q)

    core.use(c_void_p, 'reaction_get_p2t', c_void_p)

    @property
    def p2t(self) -> Interp1:
        """
        不同的压力下，反应的基准温度. 单位K
        说明：
            在此反应定义中，反应的速率是根据温度来计算的。但是，温度总是一个相对的数值，
            因此，才有一个基准温度的概念。而且，这个基准温度是和压力相关的。
            比如说，1MPa下的基准温度是0度，2MPa下的基准温度是10度，那么后续计算反应
            速率的时候，压力1MPa，温度1度的反应速率，将和压力2MPa，温度11度的反应速率相等。
        此属性定义了一条曲线，其中：
            自变量x: 压力（一个向量），单位是Pa
            因变量y: 给定压力下对应的基准温度（一个向量，长度和x相等），单位是K
        """
        handle = core.reaction_get_p2t(self.handle)
        return Interp1(handle=handle)

    core.use(c_void_p, 'reaction_get_t2q', c_void_p)

    @property
    def t2q(self) -> Interp1:
        """
        当温度偏离平衡温度的时候反应的速率（正向反应速率，此属性必须正确设置）。
        如果定义了t2qr（逆向速率），则实际的反应速率，将是正向的速率减去逆向的速率。

        定一个一条曲线，其中：
            自变量x: 温度偏移量。单位K
            因变量y: 反应速率。单位: 1/s。
                (反应的速率定义为：对于1kg的总的反应物质，在1s内，左侧物质质量的较少量)
                小于0的q表示反应是逆向的（右侧物质质量减少）
                注意这个速率后续需要根据exp以及组分的浓度来矫正
        注意:
            一般地，对于吸热反应，随着温度的增加，反应的速率应当增加；
            反之，对于放热反应，随着温度的降低，反应的速率降低；
        """
        handle = core.reaction_get_t2q(self.handle)
        return Interp1(handle=handle)

    core.use(c_void_p, 'reaction_get_t2qr', c_void_p)

    @property
    def t2qr(self) -> Interp1:
        """
        一条曲线，表示不同的温度(实际温度减去基准温度)下的逆向反应速率。参考t2q的说明。
        """
        handle = core.reaction_get_t2qr(self.handle)
        return Interp1(handle=handle)

    def add_component(self, index: List[int], weight: float, fa_t: int, fa_c: int):
        """
        添加一种反应物质。

        Args:
            index: Seepage.Cell中定义的流体组分的序号。
            weight: 发生1kg的反应的时候此物质变化的质量，
                其中左侧物质的weight为负值，右侧为正值。
            fa_t (int): 定义流体温度的属性ID。
            fa_c (int): 定义流体比热的属性ID。

        Raises:
            AssertionError: 如果fa_t或fa_c为None，或者weight的绝对值大于1.00001。
        """
        idx = self.component_n
        self.component_n = idx + 1
        comp = self.get_component(idx)

        comp.index = parse_fid(index)

        assert fa_t is not None, "fa_t must be not None"
        comp.fa_t = fa_t

        assert fa_c is not None, "fa_c must be not None"
        comp.fa_c = fa_c

        assert abs(weight) <= 1.00001, "weight must be smaller than 1"
        comp.weight = weight

    def clear_components(self) -> None:
        """
        清除所有反应组分（等价于 ``self.component_n = 0``）。

        只清空组分列表，不修改反应曲线（p2t / t2q / t2qr）、抑制剂、热量等其它数据。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补等价写法、不影响范围和返回说明。
        """
        self.component_n = 0

    core.use(c_size_t, 'reaction_get_component_n', c_void_p)

    @property
    def component_n(self) -> int:
        """
        读取反应组分的数量（参与反应的物质项数，每项一个
        :class:`Reaction.Component`）。

        Returns:
            int: 组分数；0 表示尚未定义任何组分，此时反应不会作用于任何物质。

        Modified by DeepSeek, 2026-11-20: 补返回值语义与 0 的含义。
        """
        return core.reaction_get_component_n(self.handle)

    core.use(None, 'reaction_set_component_n', c_void_p, c_size_t)

    @component_n.setter
    def component_n(self, value: int):
        """
        设置反应组分的数量（调整内核端组分数组的长度）。

        增大时新位置是待配置的组分，可用 :meth:`get_component` 取得后设置
        （:meth:`add_component` 正是“先 +1 再取末尾”）；缩小时末尾的组分被丢弃。

        Args:
            value (int): 新的组分数量，非负。

        Notes:
            一般不要直接调用：添加一个组分请用 :meth:`add_component`，
            清空用 :meth:`clear_components`。

        Modified by DeepSeek, 2026-11-20: 补增长/截断语义、Args 与推荐用法。
        """
        core.reaction_set_component_n(self.handle, value)

    core.use(c_void_p, 'reaction_get_component', c_void_p, c_size_t)

    def get_component(self, index: int) -> Optional['Reaction.Component']:
        """
        按索引获取反应组分（返回共享底层数据的视图对象，修改会写回反应）。

        Args:
            index (int): 组分索引，``0 <= index < component_n``；支持负数
                （-1 表示最后一个）。

        Returns:
            Reaction.Component or None: 有效索引返回组分对象；越界或 ``None``
            返回 None。

        Modified by DeepSeek, 2026-11-20: 补参数范围（支持负索引）、共享视图与返回类型。
        """
        idx_ = get_index(index, count=self.component_n)
        if idx_ is None:
            return None
        else:
            return Reaction.Component(
                handle=core.reaction_get_component(self.handle, idx_))

    @property
    def components(self) -> Iterable['Reaction.Component']:
        """
        按索引顺序迭代所有反应组分。

        Returns:
            Iterable[Reaction.Component]: 长度等于 ``component_n`` 的迭代器，
            每个元素等价于 ``get_component(i)``（共享底层数据）。

        Modified by DeepSeek, 2026-11-20: 补返回类型与元素来源。
        """
        return Iterator(self, self.component_n,
                        lambda m, ind: m.get_component(ind))

    def add_inhibitor(self, *args, **kwargs):
        """
        添加一种抑制剂 / 催化剂（**已弃用**，转发到
        ``zmlx.reactions.alg.add_inhibitor``）。

        新增项的编号 = 调用前的 ``inhibitor_n``，之后可用
        :meth:`get_inhibitor` / :attr:`inhibitors` 访问；参数原样转发。

        Args:
            sol (int or List[int]): 抑制剂（溶质）对应的流体组分 ID。
            liq (int or List[int]): 溶液对应的流体组分 ID；浓度 = sol/liq。
            c (list, optional): 浓度序列（**已弃用**，请改用 ``c2t``）。
            t (list, optional): 对应的基准温度调整序列（**已弃用**，改用 ``c2t``）。
            use_vol (bool, optional): True 时浓度用体积分数，否则用质量分数。
                默认 False。
            c2t (tuple, optional): ``(浓度序列, 温度调整序列[K])``，写入
                :attr:`Inhibitor.c2t`。
            c2q (tuple, optional): ``(浓度序列, 速率修正序列)``，写入
                :attr:`Inhibitor.c2q`。
            exp (float, optional): 正向反应速率指数，写入 :attr:`Inhibitor.exp`。
            exp_r (float, optional): 逆向反应速率指数，写入 :attr:`Inhibitor.exp_r`。

        Returns:
            None

        Warns:
            DeprecationWarning: 本方法发一次；被转发的
                ``zmlx.reactions.alg.add_inhibitor`` 还会再发一次。

        Notes:
            弃用日期为 2026-05-31；新代码请直接调用
            ``zmlx.reactions.alg.add_inhibitor(reaction, ...)``。

        Modified by DeepSeek, 2026-11-20: 补完整 Args（转发签名）、返回、弃用提醒与编号规则。
        """
        warn(
            'Reaction.add_inhibitor will be removed after 2026-5-31, '
            'use zmlx.reactions.alg.add_inhibitor instead',
            DeprecationWarning, stacklevel=2)
        from zmlx.reactions import alg
        return alg.add_inhibitor(self, *args, **kwargs)

    def clear_inhibitors(self):
        """
        清除所有抑制剂定义（等价于 ``self.inhibitor_n = 0``）。

        不修改反应组分、反应曲线与热量等其它数据。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补等价写法、不影响范围与返回说明。
        """
        self.inhibitor_n = 0

    core.use(c_size_t, 'reaction_get_inh_n', c_void_p)

    @property
    def inhibitor_n(self) -> int:
        """
        读取抑制剂（催化剂）的数量。

        Returns:
            int: 抑制剂个数；0 表示反应不受任何抑制剂影响。

        Modified by DeepSeek, 2026-11-20: 补返回值语义。
        """
        return core.reaction_get_inh_n(self.handle)

    core.use(None, 'reaction_set_inh_n', c_void_p, c_size_t)

    @inhibitor_n.setter
    def inhibitor_n(self, value: int):
        """
        设置抑制剂的数量（调整内核端抑制剂数组的长度）。

        增大时新位置是待配置的抑制剂，可用 :meth:`get_inhibitor` 取得后设置；
        缩小时末尾的抑制剂被丢弃。

        Args:
            value (int): 新的抑制剂数量，非负。

        Notes:
            一般不要直接调用：添加一个抑制剂请用 :meth:`add_inhibitor`
            （已弃用，或直接调用 ``zmlx.reactions.alg.add_inhibitor``），
            清空用 :meth:`clear_inhibitors`。

        Modified by DeepSeek, 2026-11-20: 补增长/截断语义、Args 与推荐用法。
        """
        core.reaction_set_inh_n(self.handle, value)

    core.use(c_void_p, 'reaction_get_inh', c_void_p, c_size_t)

    def get_inhibitor(self, index: int) -> Optional['Reaction.Inhibitor']:
        """
        按索引获取抑制剂（返回共享底层数据的视图对象，修改会写回反应）。

        Args:
            index (int): 抑制剂索引，``0 <= index < inhibitor_n``；支持负数
                （-1 表示最后一个）。

        Returns:
            Reaction.Inhibitor or None: 有效索引返回抑制剂对象；越界或 ``None``
            返回 None。

        Modified by DeepSeek, 2026-11-20: 补参数范围（支持负索引）、共享视图与返回类型。
        """
        idx_ = get_index(index, count=self.inhibitor_n)
        if idx_ is None:
            return None
        else:
            return Reaction.Inhibitor(
                handle=core.reaction_get_inh(self.handle, idx_))

    @property
    def inhibitors(self) -> Iterable['Reaction.Inhibitor']:
        """
        按索引顺序迭代所有抑制剂。

        Returns:
            Iterable[Reaction.Inhibitor]: 长度等于 ``inhibitor_n`` 的迭代器，
            每个元素等价于 ``get_inhibitor(i)``（共享底层数据）。

        Modified by DeepSeek, 2026-11-20: 补返回类型与元素来源。
        """
        return Iterator(self, self.inhibitor_n,
                        lambda m, ind: m.get_inhibitor(ind))

    core.use(None, 'reaction_react', c_void_p, c_void_p, c_double, c_void_p, c_void_p)

    def react(self, model: 'Seepage', dt: float, buf=None, pool: Optional[ThreadPool] = None):
        """
        将该反应作用到Seepage的所有的Cell上dt时间。

        Args:
            model (Seepage): Seepage模型对象。
            dt (float): 时间步长。
            buf (Any, optional): 一个缓冲区(double*)，
                记录各个Cell上发生的反应的质量。务必确保此缓冲区的大小足够，
                否则会出现致命的错误。默认为None。
            pool: 线程池
        """
        self.adjust_weights()  # 确保权重正确，保证质量守恒
        handle = pool.handle if isinstance(pool, ThreadPool) else 0
        core.reaction_react(
            self.handle, model.handle, dt,
            0 if buf is None else ctypes.cast(buf, c_void_p),
            handle
        )

    core.use(None, 'reaction_adjust_weights', c_void_p)

    def adjust_weights(self):
        """
        等比例地调整权重。确保方程左侧系数加和之后等于-1，右侧的系数加和之后等于1.
        """
        core.reaction_adjust_weights(self.handle)

    def adjust_widghts(self):
        """
        同adjust_weights （曾经单纯的拼写错误）

        Warnings:
            此方法已弃用，将在2024-1-1之后移除，请使用 <adjust_weights>。
        """
        warn(
            'Use <adjust_weights>. <adjust_widghts> will be '
            'removed after 2024-1-1',
            DeprecationWarning, stacklevel=2)
        self.adjust_weights()

    core.use(c_double, 'reaction_get_rate', c_void_p, c_void_p)

    def get_rate(self, cell: 'CellData') -> float:
        """
        获得给定Cell在当前状态(温度、压力、抑制剂等条件)下的<瞬时的>反应速率。
        此函数主要用来测试

        Args:
            cell (CellData): Seepage的CellData对象。

        Returns:
            float: 反应速率。
        """
        assert isinstance(cell, CellData), 'cell must be a CellData object'
        return core.reaction_get_rate(self.handle, cell.handle)

    core.use(None, 'reaction_set_idt', c_void_p, c_size_t)
    core.use(c_size_t, 'reaction_get_idt', c_void_p)

    @property
    def idt(self) -> int:
        """
        Cell的属性ID。Cell的此属性用以定义反应作用到该Cell上的时候，基准温度的调整量。
        这允许在不同的Cell上，有不同的基准温度（而不仅仅是压力的函数）。
        在使用p2t计算了基准温度之后，将额外附加上idt的属性值.
        默认情况下，此属性不定义，则反应在各个Cell上的基准温度是一样的。

        Notes:
            此属性为一个测试功能，当后续有更好的实现方案的时候，可能会被移除。

        Returns:
            int: Cell的属性ID。
        """
        return core.reaction_get_idt(self.handle)

    @idt.setter
    def idt(self, value: int):
        """
        设置Cell的属性ID。

        Args:
            value (int): Cell的属性ID。
        """
        core.reaction_set_idt(self.handle, value)

    core.use(None, 'reaction_set_wdt', c_void_p, c_double)
    core.use(c_double, 'reaction_get_wdt', c_void_p)

    @property
    def wdt(self) -> float:
        """
        和idt配合使用。在Cell定义温度调整量的时候， 可以利用这个权重再对这个调整量进行（缩放）调整。
        比如，当Cell给的温度的调整量的单位不是K的时候， 可以利用wdt属性来添加一个倍率。
        默认为1，即不进行缩放处理。

        Notes:
            此属性为一个测试功能，当后续有更好的实现方案的时候，可能会被移除。

        Returns:
            float: 权重。
        """
        return core.reaction_get_wdt(self.handle)

    @wdt.setter
    def wdt(self, value: float):
        """
        设置idt的权重（缩放系数）

        Args:
            value (float): 权重。
        """
        core.reaction_set_wdt(self.handle, value)

    core.use(None, 'reaction_set_irate', c_void_p, c_size_t)
    core.use(c_size_t, 'reaction_get_irate', c_void_p)

    @property
    def irate(self) -> int:
        """
        Cell的属性ID。Cell的此属性用以定义反应作用到该Cell上的时候，
        反应速率应该乘以的倍数。
        若定义这个属性，且Cell的这个属性值小于等于0，那么反应在这个Cell上将不会发生。

        Notes:
            如果希望某个反应只在部分Cell上发生，则可以利用这个属性来实现。

        Returns:
            int: Cell的属性ID。
        """
        return core.reaction_get_irate(self.handle)

    @irate.setter
    def irate(self, value: int):
        """
        设置Cell的属性ID。

        Args:
            value (int): Cell的属性ID。
        """
        core.reaction_set_irate(self.handle, value)

    core.use(None, 'reaction_clone', c_void_p, c_void_p)

    def clone(self, other: Optional['Reaction'] = None) -> 'Reaction':
        """
        拷贝所有的数据。

        Args:
            other (Reaction): 要拷贝的Reaction对象。

        Returns:
            Reaction: 拷贝后的Reaction对象。
        """
        if other is not None:
            assert isinstance(other, Reaction), 'other must be a Reaction object in clone'
            core.reaction_clone(self.handle, other.handle)
        return self

    def get_copy(self) -> 'Reaction':
        """
        返回一个拷贝(而非一个引用)。

        Returns:
            Reaction: 拷贝后的Reaction对象。
        """
        result = Reaction()
        result.clone(self)
        return result

    core.use(c_char_p, 'reaction_get_name', c_void_p)
    core.use(None, 'reaction_set_name', c_void_p, c_char_p)

    @property
    def name(self) -> str:
        """
        反应的名字（字符串），主要用于区分不同的反应，不参与任何计算
        """
        return core.reaction_get_name(self.handle).decode()

    @name.setter
    def name(self, value: str):
        """
        反应的名字（字符串），主要用于区分不同的反应，不参与任何计算
        """
        core.reaction_set_name(self.handle, make_c_char_p(value))


class FluDef(HasHandle):
    """
    流体定义。在本程序中，我们假设流体的密度和粘性系数都是压力和温度的函数，
        并且利用二维插值来存储。
        比热容被视为常数(这可能不严谨，但是大多数情况下够用).
    流体定义被存储在Seepage中，被所有的Cell所共用。

    ⚠️ 这是**定义侧**（模型级、所有 Cell 共用）：``den`` / ``vis`` 是 p,T 的插值
    函数，``specific_heat`` 是常数。每个 Cell 里的流体实例是 :class:`FluData`：
    初始化时 ``set_fluid_property`` 会把 ``specific_heat`` 复制成实例的
    ``f_specific_heat`` 属性、并按 p,T 算出当前 ``den`` / ``vis``。之后改这里
    **不会**自动更新已经存在的实例。

    内核里是 ``zml::fludef_ty``，字段：``name``、``den`` / ``vis``
    （``linterp2d``，空曲线表示"没有这条数据"）、``specific_heat``（常数，写入时
    下限 1.0）、``components``（可递归的 ``std::vector<fludef_ty>``）。构造默认
    ``den = 1000.0`` kg/m³、``vis = 0.001`` Pa·s、``specific_heat = 4200`` J/(kg·K)；
    把 ``component_number`` 设为 0 会把这三项重置回默认值（``fludef_ty::set_length``）。

    Modified by DeepSeek, 2026-11-19: 补说明 —— 定义侧与实例侧（FluData）的区别，
    specific_heat 只在这里是常数定义、会被复制到实例属性。

    Modified by DeepSeek, 2026-11-20: 补内核类型、字段、构造默认值与
    ``component_number=0`` 的重置行为。
    """
    core.use(c_void_p, 'new_fludef')
    core.use(None, 'del_fludef', c_void_p)

    def __init__(self, den: Union[float, Interp2] = 1000.0,
                 vis: Union[float, Interp2] = 1.0e-3,
                 specific_heat: float = 4200.0,
                 name: Optional[str] = None, path: Optional[str] = None, handle: Optional[c_void_p] = None
                 ):
        """
        构造函数。

        Args:
            den (float or Interp2, optional): 流体密度，
                当为None时清除内核层面的默认数据。默认为1000.0。
            vis (float or Interp2, optional): 流体粘性，
                当为None时清除内核层面的默认数据。默认为1.0e-3。
            specific_heat (float, optional): 流体比热容。
                默认为4200。
            name (str, optional): 流体名称。默认为None。
            path (str, optional): 加载流体定义的文件路径。
                默认为None。
            handle (c_void_p, optional): 指向底层C对象的句柄。
                如果为None，则根据其他参数初始化；否则创建当前数据的引用。
                默认为None。
        """
        super().__init__(handle, core.new_fludef, core.del_fludef)
        if handle is None:
            # 现在，这是一个新建数据，将进行必要的初始化
            if isinstance(path, str):
                self.load(path)
            else:
                self.den = den  # 即便给定的数据为None，也将使用(清除当前数据)
                self.vis = vis  # 即便给定的数据为None，也将使用(清除当前数据)
                if specific_heat is not None:
                    self.specific_heat = specific_heat
            # 只要给定name，无论是load，还是create，都修改name
            if name is not None:
                self.name = name
        else:
            assert path is None

    def __repr__(self) -> str:
        """
        返回调试用的字符串表示：``FluDef(handle=<句柄>, name='<名称>')``。

        Returns:
            str: 包含底层句柄与流体名称的字符串。

        Modified by DeepSeek, 2026-11-20: 补字符串格式与返回说明。
        """
        return f"""{type(self).__name__}(handle={int(self.handle)}, name='{self.name}')"""

    def __str__(self) -> str:
        """
        返回便于阅读的名称表示。

        无组分时直接返回名称（名称为空串时显示 ``unnamed``）；有组分时返回
        ``名称(组分1, 组分2, ...)``（每个组分再按同样规则递归显示）。

        Returns:
            str: 名称或“名称(组分列表)”形式的字符串。

        Modified by DeepSeek, 2026-11-20: 补无组分/有组分两种格式与返回说明。
        """
        name = self.name
        if len(name) == 0:
            name = "unnamed"
        if self.component_number == 0:
            return name
        else:
            text = ", ".join([str(c) for c in self.components])
            return f"{name}({text})"

    core.use(None, 'fludef_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。

        Args:
            path (str): 保存文件的路径。

        Notes:
            可选扩展格式：
            1：.txt
                .TXT 格式（跨平台，基本不可读）
            2：.xml
                .XML 格式（特定可读性，文件体积最大，读写速度最慢，跨平台）
            3：.其他
                二进制格式（最快且最小，但在 Windows 和 Linux
                下生成的文件无法互相读取）
        """
        if isinstance(path, str):
            make_parent(path)
            core.fludef_save(self.handle, make_c_char_p(path))

    core.use(None, 'fludef_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。

        Args:
            path (str): 读取文件的路径。

        Notes:
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.fludef_load(self.handle, make_c_char_p(path))

    core.use(None, 'fludef_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'fludef_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将数据序列化到一个Filemap中。

        Args:
            fmt (str, optional): 序列化格式，取值可以为 'text', 'xml'
                和 'binary'。默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的FileMap对象。
        """
        fmap = FileMap()
        core.fludef_write_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据。

        Args:
            fmap (FileMap): 包含序列化数据的FileMap对象。
            fmt (str, optional): 序列化格式，取值可以为 'text', 'xml'
                和 'binary'。默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.fludef_read_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        返回一个二进制的FileMap对象。

        Returns:
            FileMap: 包含二进制序列化数据的FileMap对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        从二进制的FileMap对象中读取序列化的数据。

        Args:
            value (FileMap): 包含二进制序列化数据的FileMap对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_void_p, 'fludef_get_den', c_void_p)

    @property
    def den(self) -> Interp2:
        """
        流体密度的插值。

        Returns:
            Interp2: 流体密度的插值对象。

        Raises:
            AssertionError: 如果组分的数量不为0。
        """
        assert self.component_number == 0
        return Interp2(handle=core.fludef_get_den(self.handle))

    @den.setter
    def den(self, value: Optional[Union[float, Interp2]] = None):
        """
        设置密度数据。

        Args:
            value (float or Interp2, optional): 密度数据，
                当为None时清除现有数据。

        Raises:
            AssertionError: 如果组分的数量不为0，或者给定的非插值数据不在有效范围内。
        """
        assert self.component_number == 0
        if value is None:
            self.den.clear()
        else:
            if isinstance(value, Interp2):
                self.den.clone(value)
            else:  # 转化为二维插值
                assert 1.0e-3 < value <= 1.0e7
                itp = Interp2.create_const(value)
                self.den.clone(itp)

    core.use(c_void_p, 'fludef_get_vis', c_void_p)

    @property
    def vis(self) -> Interp2:
        """
        流体粘性的插值。

        Returns:
            Interp2: 流体粘性的插值对象。

        Raises:
            AssertionError: 如果组分的数量不为0。
        """
        assert self.component_number == 0
        return Interp2(handle=core.fludef_get_vis(self.handle))

    @vis.setter
    def vis(self, value: Optional[Union[float, Interp2]] = None):
        """
        设置粘性数据。

        Args:
            value (float or Interp2, optional): 粘性数据，
                当为None时清除现有数据。

        Raises:
            AssertionError: 如果组分的数量不为0，或者给定的非插值数据不在有效范围内。
        """
        assert self.component_number == 0
        if value is None:
            self.vis.clear()
        else:
            if isinstance(value, Interp2):
                self.vis.clone(value)
            else:  # 转化为二维插值
                assert 1.0e-7 < value < 1.0e40
                itp = Interp2.create_const(value)
                self.vis.clone(itp)

    def get_den(self, pressure: float, temp: float) -> float:
        """
        返回给定压力和温度下的密度。

        Args:
            pressure (float): 压力值。
            temp (float): 温度值。

        Returns:
            float: 给定压力和温度下的密度。
        """
        return self.den(pressure, temp)

    def get_vis(self, pressure: float, temp: float) -> float:
        """
        返回给定压力和温度下的粘性。

        Args:
            pressure (float): 压力值。
            temp (float): 温度值。

        Returns:
            float: 给定压力和温度下的粘性。
        """
        return self.vis(pressure, temp)

    core.use(c_double, 'fludef_get_specific_heat', c_void_p)

    @property
    def specific_heat(self) -> float:
        """
        流体的比热(常数)，单位 J/(kg·K)。内核里默认 4200、内部下限 1.0；
        Python setter 断言 ``0.1 <= value <= 1e8``（0.1~1 之间会被内核抬到 1）。

        ⚠️ 它只属于**定义**；实例上的同名量是 ``f_specific_heat`` **属性**，由
        ``set_fluid_property`` 在初始化时复制。之后改这里**不会**同步到已有实例。

        Returns:
            float: 流体的比热。

        Raises:
            AssertionError: 如果组分的数量不为0。

        Modified by DeepSeek, 2026-11-19: 补单位、默认值，以及"定义 vs 实例属性"的
        区别（改这里不会更新已有实例）。
        """
        assert self.component_number == 0
        return core.fludef_get_specific_heat(self.handle)

    core.use(None, 'fludef_set_specific_heat', c_void_p, c_double)

    @specific_heat.setter
    def specific_heat(self, value: float):
        """
        设置流体的比热（常数，J/(kg·K)）。断言 ``0.1 <= value <= 1e8``，且只对
        无组分（``component_number == 0``）的 FluDef 有效。

        ⚠️ 改它**不会**更新已经初始化到 Cell 里的流体实例（见 getter）。

        Args:
            value (float): 流体的比热。

        Raises:
            AssertionError: 如果组分的数量不为0，或者给定的值不在有效范围内。

        Modified by DeepSeek, 2026-11-19: 补单位、断言范围，以及"不会更新已有实例"
        的提醒。
        """
        assert self.component_number == 0
        assert 0.1 <= value <= 1.0e8
        core.fludef_set_specific_heat(self.handle, value)

    core.use(c_size_t, 'fludef_get_component_number', c_void_p)

    @property
    def component_number(self) -> int:
        """
        流体组分的数量。

        Returns:
            int: 流体组分的数量。
        """
        return core.fludef_get_component_number(self.handle)

    core.use(None, 'fludef_set_component_number', c_void_p, c_size_t)

    @component_number.setter
    def component_number(self, value: int):
        """
        设置流体组分的数量。

        Args:
            value (int): 流体组分的数量。
        """
        core.fludef_set_component_number(self.handle, value)

    core.use(c_void_p, 'fludef_get_component', c_void_p, c_size_t)

    def get_component(self, index: int) -> Optional['FluDef']:
        """
        返回流体的组分。

        Args:
            index (int): 组分的索引。

        Returns:
            FluDef: 流体的组分对象，如果索引有效；否则返回None。
        """
        idx_ = get_index(index, self.component_number)
        if idx_ is not None:
            return FluDef(
                handle=core.fludef_get_component(self.handle, idx_))
        else:
            return None

    def clear_components(self):
        """
        清除所有组分定义（等价于 ``self.component_number = 0``）。

        清除后该 FluDef 重新按“单流体”使用，可以再设置 ``den`` / ``vis`` /
        ``specific_heat``（有组分时这些属性会断言失败）。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补等价写法、清除后的可用性变化与返回说明。
        """
        self.component_number = 0

    def add_component(self, flu: 'FluDef', name: Optional[str] = None):
        """
        添加流体组分，并返回组分的ID。

        Args:
            flu (FluDef): 要添加的流体组分对象。
            name (str, optional): 流体组分的名称。默认为None。

        Returns:
            int: 新添加组分的ID。
        """
        assert isinstance(flu, FluDef)
        idx = self.component_number
        self.component_number = idx + 1
        temp = self.get_component(idx)
        assert isinstance(temp, FluDef), f'get_component failed at index {idx}'
        temp.clone(flu)
        if name is not None:
            temp.name = name
        return idx

    @property
    def components(self) -> Iterable['FluDef']:
        """
        按编号顺序迭代该流体定义的所有组分。

        每个元素是 ``get_component(i)`` 返回的 FluDef，与父对象共享模型内部数据
        （修改会写回），但父对象在 ``component_number > 0`` 时不能访问
        ``den`` / ``vis`` / ``specific_heat``（这些属性会断言 ``component_number == 0``）。

        Returns:
            Iterable[FluDef]: 长度等于 ``component_number`` 的迭代器；
            组分数为 0 时为空迭代器。

        Modified by DeepSeek, 2026-11-20: 补元素来源、共享语义、父对象属性限制与返回。
        """
        return Iterator(self, self.component_number, lambda m, i: m.get_component(i))

    @staticmethod
    def create(defs: Union['FluDef', List['FluDef']], name: str = None) -> 'FluDef':
        """
        将存储在list中的多个流体的定义，组合成为一个具有多个组分的单个流体定义。

        Args:
            defs (list or FluDef): 流体定义列表或单个流体定义对象。
            name (str, optional): 返回的流体定义的名称。默认为None。

        Returns:
            FluDef: 组合后的流体定义对象。

        Notes:
            当给定name的时候，则返回的数据使用此name。
            此函数将返回给定数据的拷贝，因此，原始的数据并不会被引用和修改。
        """
        if isinstance(defs, FluDef):
            return defs.get_copy(name=name)
        else:
            result = FluDef(name=name)
            for x in defs:
                result.add_component(FluDef.create(x))
            return result

    core.use(c_char_p, 'fludef_get_name', c_void_p)

    @property
    def name(self) -> str:
        """
        流体组分的名称。

        Returns:
            str: 流体组分的名称。
        """
        return core.fludef_get_name(self.handle).decode()

    core.use(None, 'fludef_set_name', c_void_p, c_char_p)

    @name.setter
    def name(self, value: str):
        """
        设置流体组分的名称。

        Args:
            value (str): 流体组分的名称。
        """
        core.fludef_set_name(self.handle, make_c_char_p(value))

    core.use(None, 'fludef_clone', c_void_p, c_void_p)

    def clone(self, other: Optional['FluDef'] = None) -> 'FluDef':
        """
        克隆数据。

        Args:
            other (FluDef, optional): 要克隆的FluDef对象。默认为None。

        Returns:
            FluDef: 克隆后的FluDef对象。
        """
        if other is not None:
            assert isinstance(other, FluDef)
            core.fludef_clone(self.handle, other.handle)
        return self

    def get_copy(self, name: Optional[str] = None) -> 'FluDef':
        """
        返回当前数据的一个拷贝。

        Args:
            name (str, optional): 拷贝后的数据的名称。默认为None。

        Returns:
            FluDef: 拷贝后的FluDef对象。
        """
        result = FluDef()
        result.clone(self)
        if name is not None:
            result.name = name
        return result


class FluData(HasHandle):
    """
    流体数据(存储在Cell中)。一个流体数据由以下属性组成：
    1、流体的质量、密度、粘性系数。
    2、流体的自定义属性。
        在FluData内存储一个浮点型的数组，存储一系列自定义的属性，
        用于辅助存储和计算。自定义属性从0开始编号。
    3、流体的组分。
        流体的组分亦采用FluData类进行定义（即FluData为一个嵌套的类），
        因此，流体的组分也具有和流体同样的数据。流体的组分存储在
        一个数组内，且从0开始编号。当流体的组分数量不为0的时候，
        则存储在流体自身的数据自动失效，并利用组分的属性来自动计算
        这些组分作为一个整体的属性。如：流体的质量等于各个组分的质量之和，
        体积等于各个组分的体积之和，自定义属性则等于不同组分
        根据质量的加权平均。

        tfc 的标准流体自定义属性（键名由模型注册，前缀 ``f_``；读写用
        ``flu.get_attr(model.get_flu_key('键名'))`` / ``flu.set_attr(...)``）：

        - ``temperature``：温度 [K]（``f_temperature``）；
        - ``specific_heat``：比热 [J/(kg·K)]（``f_specific_heat``，初始化时从
          ``FluDef`` 复制，之后不随 p/T 变）。

        ⚠️ ``mass`` / ``den`` / ``vis`` 是**原生成员**（不是属性键），``vol`` 是
        ``mass/den`` 算出来的；``FluData`` 没有 ``temperature`` / ``specific_heat``
        的同名 Python 属性，只能走 ``get_attr``。

        Modified by DeepSeek, 2026-11-19: 补 tfc 标准流体属性清单（temperature /
        specific_heat）、``f_`` 前缀，以及原生量与属性的区别。

        内核里是 ``zml::fluid_ty``（底层数据在 ``zml::fludata_ty``）：
        无组分时只有 ``mass`` / ``den`` / ``vis`` 三个原生量 + 属性数组；有组分时这三个
        由组分**算出来**（质量=求和，体积=求和，密度=质量/体积，属性=按质量加权平均）。
        每个原生量在写入和读取时都会夹紧（``get_modified``）：

        - ``mass``：``[1e-100, 1e+100]`` kg（``ZML_MASS_MIN`` / ``ZML_MASS_MAX``）；
        - ``den``：``[1e-5, 1e+10]`` kg/m³（``ZML_DEN_MIN`` / ``ZML_DEN_MAX``）；
        - ``vis``：``[1e-7, 1e+30]`` Pa·s（``ZML_VIS_MIN`` / ``ZML_VIS_MAX``）；
        - ``vol = mass/den``（只读派生量；``set_vol`` 是"保持 den 不变、改 mass"）。

        Modified by DeepSeek, 2026-11-20: 补内核类型、原生量的夹紧范围与 vol 的派生关系。
    """
    core.use(c_void_p, 'new_fluid')
    core.use(None, 'del_fluid', c_void_p)

    def __init__(self, mass: Optional[float] = None, den: Optional[float] = None, vis: Optional[float] = None,
                 vol: Optional[float] = None, handle: Optional[c_void_p] = None):
        """
        创建给定handle的引用，或者创建流体数据。

        Args:
            mass (float, optional): 流体的质量，单位为kg。默认为None。
            den (float, optional): 流体的密度，单位为kg/m^3。默认为None。
            vis (float, optional): 流体的粘性系数，单位为Pa.s。默认为None。
            vol (float, optional): 流体的体积，单位为m^3。默认为None。
            handle (c_void_p, optional): 流体数据的句柄。默认为None。
        """
        super().__init__(handle, core.new_fluid,
                         core.del_fluid)
        if handle is None:
            if mass is not None:
                self.mass = mass
            if den is not None:
                self.den = den
            if vis is not None:
                self.vis = vis
            if vol is not None:
                assert mass is None
                self.vol = vol
        else:
            assert (mass is None and den is None
                    and vis is None and vol is None)

    core.use(None, 'fluid_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。可选扩展格式：
            1：.txt
            .TXT 格式
            （跨平台，基本不可读）

            2：.xml
            .XML 格式
            （特定可读性，文件体积最大，读写速度最慢，跨平台）

            3：.其他
            二进制格式
            （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.fluid_save(self.handle, make_c_char_p(path))

    core.use(None, 'fluid_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 读取文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.fluid_load(self.handle, make_c_char_p(path))

    core.use(None, 'fluid_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'fluid_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将数据序列化到一个Filemap中。其中fmt的取值可以为: text, xml和binary。

        Args:
            fmt (str, optional): 序列化的格式，可选值为'text', 'xml'
                和'binary'。默认为'binary'。

        Returns:
            FileMap: 序列化后的FileMap对象。
        """
        fmap = FileMap()
        core.fluid_write_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据。其中fmt的取值可以为: text, xml和binary。

        Args:
            fmap (FileMap): 包含序列化数据的FileMap对象。
            fmt (str, optional): 反序列化的格式，可选值为'text', 'xml'
                和'binary'。默认为'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.fluid_read_fmap(
            self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        获取二进制格式的序列化数据。

        Returns:
            FileMap: 二进制格式的序列化数据。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        设置二进制格式的序列化数据。

        Args:
            value (FileMap): 二进制格式的序列化数据。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_double, 'fluid_get_mass', c_void_p)
    core.use(None, 'fluid_set_mass', c_void_p, c_double)

    @property
    def mass(self) -> float:
        """
        流体的质量，单位为kg。

        Returns:
            float: 流体的质量。
        """
        return core.fluid_get_mass(self.handle)

    @mass.setter
    def mass(self, value: float):
        """
        设置流体的质量，单位为kg。

        Args:
            value (float): 流体的质量，必须大于等于0。
        """
        assert value >= 0
        core.fluid_set_mass(self.handle, value)

    core.use(c_double, 'fluid_get_vol', c_void_p)
    core.use(None, 'fluid_set_vol', c_void_p, c_double)

    @property
    def vol(self) -> float:
        """
        流体的体积，单位为m^3。
        注意:
            内核中并不存储流体体积，而是根据质量和密度计算得到的。

        Returns:
            float: 流体的体积。
        """
        return core.fluid_get_vol(self.handle)

    @vol.setter
    def vol(self, value: float):
        """
        修改流体的体积，单位为m^3。
        注意:
            内核中并不存储流体体积，而是根据质量和密度计算得到的。
            将修改mass，并保持density不变。

        Args:
            value (float): 流体的体积，必须大于等于0。
        """
        assert value >= 0
        core.fluid_set_vol(self.handle, value)

    core.use(c_double, 'fluid_get_den', c_void_p)
    core.use(None, 'fluid_set_den', c_void_p, c_double)

    @property
    def den(self) -> float:
        """
        流体密度，单位为kg/m^3（**原生量**，不是属性键）。
            注意: 流体不可压缩，除非外部修改，否则密度永远维持不变。
        假设：
            在计算的过程中，流体的密度不会发生剧烈的变化，
            因此，在一次迭代的过程中，流体的密度可以
            视为不变的。在一次迭代之后，可以根据最新的温度和压力来更新流体的密度。
        注意：
            在 tfc 每步的 ``_fluid.iterate`` 里，如果模型中存储了 FluDef，会调用
            ``update_den`` 按 p,T 更新密度（relax 0.3），所以它通常会跟上当前状态。

        Returns:
            float: 流体的密度。

        Modified by DeepSeek, 2026-11-19: 标明它是原生量（不是属性键），并把
        "TherFlowConfig 自动更新"改为 tfc 的 `_fluid.iterate` / `update_den`。
        """
        return core.fluid_get_den(self.handle)

    @den.setter
    def den(self, value: float):
        """
        设置流体的密度，单位为kg/m^3。

        Args:
            value (float): 流体的密度，必须大于0。
        """
        assert value > 0
        core.fluid_set_den(self.handle, value)

    core.use(c_double, 'fluid_get_vis', c_void_p)
    core.use(None, 'fluid_set_vis', c_void_p, c_double)

    @property
    def vis(self) -> float:
        """
        流体粘性系数，单位为Pa.s。
            注意: 除非外部修改，否则vis维持不变。
        流体粘性的更新规则和密度相似。

        Returns:
            float: 流体的粘性系数。
        """
        return core.fluid_get_vis(self.handle)

    @vis.setter
    def vis(self, value: float):
        """
        设置流体的粘性系数，单位为Pa.s。

        Args:
            value (float): 流体的粘性系数，必须大于0。
        """
        assert value > 0
        core.fluid_set_vis(self.handle, value)

    @property
    def is_solid(self) -> bool:
        """
        该流体单元在计算内核中是否可以被视为固体。
        注意：
            该属性将被弃用。

        Returns:
            bool: 如果流体的粘性系数大于等于0.5e30，则返回True；
            否则返回False。
        """
        warn('FluData.is_solid will be deleted '
                      'after 2024-5-5',
                      DeprecationWarning, stacklevel=2)
        return self.vis >= 0.5e30

    core.use(c_double, 'fluid_get_attr', c_void_p, c_size_t)
    core.use(None, 'fluid_set_attr', c_void_p, c_size_t, c_double)

    def get_attr(self, index: Union[int, str], default_val: Optional[float] = None, **valid_range):
        """
        获取第index个流体自定义属性。当两个流体数据相加时，
        自定义属性将根据质量进行加权平均。

        ⚠️ 字符串键只对 ``Fluid``（从 Cell 直接取的流体）有效；``FluData``（如
        组分 ``get_fluid(0, 1)`` 返回的对象）请传整数 ID（``model.get_flu_key``）。

        Args:
            index (int or str): 自定义属性的索引或键。
            default_val (float, optional): 当属性不存在
                或不在有效范围内时返回的默认值。默认为None。
            **valid_range: 自定义属性的有效范围。

        Returns:
            float: 自定义属性的值，如果不存在或不在有效范围内，则返回默认值。

        Modified by DeepSeek, 2026-11-19: 补说明 —— 字符串键只对 Fluid 有效，
        FluData（组分）要传整数 ID。
        """
        if isinstance(index, str):
            assert isinstance(self, Fluid)
            assert isinstance(self.cell, Cell)
            index = self.cell.model.get_flu_key(key=index)
        if index is None:
            return default_val
        # 当index个属性不存在时，默认为无穷大的一个值(1.0e100以上的浮点数)
        value = core.fluid_get_attr(self.handle, index)
        if attr_in_range(value, **valid_range):
            return value
        else:
            return default_val

    def set_attr(self, index: Union[int, str], value: Optional[float] = None) -> 'FluData':
        """
        设置第index个流体自定义属性。参考get_attr函数。

        Args:
            index (int or str): 自定义属性的索引或键。
            value (float): 自定义属性的值。

        Returns:
            FluData: 返回当前对象。
        """
        if isinstance(index, str):
            assert isinstance(self, Fluid)
            assert isinstance(self.cell, Cell)
            index = self.cell.model.reg_flu_key(key=index)
        if index is None:
            return self
        if value is None:
            value = 1.0e200
        core.fluid_set_attr(self.handle, index, value)
        return self

    core.use(None, 'fluid_clone',
             c_void_p, c_void_p)

    def clone(self, other: Optional['FluData'] = None) -> 'FluData':
        """
        拷贝所有的数据。

        Args:
            other (FluData): 要拷贝的FluData对象。

        Returns:
            FluData: 返回当前对象。
        """
        if other is not None:
            assert isinstance(other, FluData)
            core.fluid_clone(self.handle, other.handle)
        return self

    def get_copy(self, mass: Optional[float] = None) -> 'FluData':
        """
        获取当前对象的拷贝。

        Returns:
            FluData: 当前对象的拷贝。
        """
        result = FluData()
        result.clone(self)
        if mass is not None:
            result.mass = mass
        return result

    core.use(None, 'fluid_add', c_void_p, c_void_p)

    def add(self, other: 'FluData'):
        """
        将other所定义的流体数据添加到self。注意，并不是添加组分。
        类似于: self = self + other。
        比如:
            若self的质量为1kg，other的质量也为1kg，
            则当执行了此函数之后，self的质量会成为2kg，而other保持不变。

        Args:
            other (FluData): 要添加的FluData对象。
        """
        assert isinstance(other, FluData)
        core.fluid_add(self.handle, other.handle)

    core.use(c_size_t, 'fluid_get_component_number', c_void_p)

    @property
    def component_number(self) -> int:
        """
        流体组分的数量。当流体不可再分的时候，组分数量为0；
        否则，流体被视为混合物，且组分的数量大于0。

        Returns:
            int: 流体组分的数量。
        """
        return core.fluid_get_component_number(self.handle)

    core.use(None, 'fluid_set_component_number', c_void_p, c_size_t)

    @component_number.setter
    def component_number(self, value: int):
        """
        设置流体组分的数量。

        Args:
            value (int): 流体组分的数量。
        """
        core.fluid_set_component_number(self.handle, value)

    core.use(c_void_p, 'fluid_get_component', c_void_p, c_size_t)

    def get_component(self, index: int) -> Optional['FluData']:
        """
        返回给定的组分。

        Args:
            index (int): 组分的索引。

        Returns:
            FluData: 给定索引的组分对象，如果索引无效则返回None。
        """
        idx_ = get_index(index, self.component_number)
        if idx_ is not None:
            return FluData(
                handle=core.fluid_get_component(self.handle, idx_))
        else:
            return None

    core.use(None, 'fluid_clear_components',
             c_void_p)

    def clear_components(self):
        """
        清除该流体实例的所有组分（调用内核 ``fluid_clear_components``）。

        与 :meth:`FluDef.clear_components` 的区别：这里清的是 Cell 内这个
        FluidData 的组分，不是模型级的流体定义。清除后该实例不再按混合物处理，
        可以重新用 :meth:`add_component` / :meth:`set_components` 构建组分。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补与 FluDef 同名方法的区别、清除后的状态与返回。
        """
        core.fluid_clear_components(self.handle)

    core.use(c_size_t, 'fluid_add_component', c_void_p, c_void_p)

    def add_component(self, flu: 'FluData') -> int:
        """
        添加流体组分，并返回组分的ID。

        Args:
            flu (FluData): 要添加的流体组分对象。

        Returns:
            int: 新添加组分的ID。
        """
        assert isinstance(flu, FluData)
        return core.fluid_add_component(self.handle, flu.handle)

    core.use(None, 'fluid_set_property',
             c_void_p, c_double, c_size_t,
             c_size_t, c_void_p)

    def set_property(self, p: float, fa_t: int, fa_c: int, fdef: 'FluDef'):
        """
        在给定压力和由 <fa_T> 定义的流体温度下，设置流体的密度、粘度和比热。

        Args:
            p (float): 压力。
            fa_t (int): 流体温度的索引。
            fa_c (int): 流体组分的索引。
            fdef (FluDef): 流体定义对象。
        """
        assert isinstance(fdef, FluDef)
        core.fluid_set_property(self.handle, p, fa_t, fa_c, fdef.handle)

    core.use(None, 'fluid_set_components', c_void_p, c_void_p)

    def set_components(self, fdef: 'FluDef'):
        """
        按照fdef的定义来设置流体的组分的数量，从而使得这个流体数据和给定的
        流体定义具有相同的结构。

        Args:
            fdef (FluDef): 流体定义对象。
        """
        assert isinstance(fdef, FluDef)
        core.fluid_set_components(self.handle, fdef.handle)


class Fluid(FluData):
    """
    Cell 内的一个流体实例（``FluData`` 的子类，绑定到具体 Cell / 编号）。

    与 ``FluData`` 的区别只是多了 ``cell`` / ``fid`` 与 ``vol_fraction``；
    它的 ``get_attr`` / ``set_attr`` 可以直接传**字符串键**（通过所属模型解析成
    ``f_`` 前缀的键），所以 ``cell.get_fluid(0).get_attr('temperature')`` 可用。

    Modified by DeepSeek, 2026-11-19: 新增类文档 —— Fluid 与 FluData 的关系，以及
    字符串键的便捷写法。

    ⚠️ 它是**借用视图**：``handle`` 来自 ``seepage_cell_get_fluid``，指向该 Cell 的
    ``std::vector<fluid_ty>`` 元素。给 ``cell.fluid_number`` 赋值（内核里是 ``resize``）
    或增删 Cell，都会让这个视图失效；``cell`` / ``fid`` 只是记录，不能阻止失效。

    Modified by DeepSeek, 2026-11-20: 补"借用视图 / 何时失效"的说明。
    """
    core.use(c_void_p, 'seepage_cell_get_fluid', c_void_p, c_size_t)

    def __init__(self, cell: "CellData", fid: int):
        """
        初始化Fluid对象。

        Args:
            cell (CellData): 流体所在的Cell对象。
            fid (int): 流体在Cell中的编号，必须小于Cell内流体的数量。
        """
        assert isinstance(cell, CellData)
        assert isinstance(fid, int)
        assert fid < cell.fluid_number
        self.cell = cell
        self.fid = fid
        super().__init__(handle=core.seepage_cell_get_fluid(self.cell.handle, self.fid))

    @property
    def vol_fraction(self) -> float:
        """
        流体的体积占Cell内所有流体总体积的比例。

        Returns:
            float: 流体的体积占比。
        """
        res = self.cell.get_fluid_vol_fraction(self.fid)
        assert res is not None
        return res


class CellData(HasHandle):
    """
    CellData类用于管理和操作控制体（Cell）的数据。

    该类提供了一系列方法用于序列化保存和加载数据，
    设置和获取Cell的位置、孔隙参数、流体属性等。

    内核里是 ``zml::seepage::node_ty``，只有 4 组字段：
    ``_Mypos``（``array3_ty``，位置）、``_Mypore``（``elastic_pore_ty``，默认
    ``elastic_pore_ty(0.0, 1.0)`` 即 ``v0=0`` / ``k=1``）、``_Myfluids``
    （``std::vector<fluid_ty>``）、以及继承来的属性数组。孔隙是**线性弹性**的
    ：``v = v0 + p*k``、``p = (v - v0)/k``，``k`` 下限 ``1e-40``。
    因此 :attr:`CellData.pre` 只是 "(流体总体积 - v0) / k" 的简写，不是独立存储的量。

    同一个 Cell 的流体数量在所有 Cell 之间必须一致（``flow_sol_ty::prepare`` 会把
    每个 Cell ``resize`` 到最大数量），这也是 ``fluid_number`` 要统一设置的原因。

    Modified by DeepSeek, 2026-11-20: 补内核类型、4 组字段、线性孔隙模型与
    "各 Cell 流体数必须一致"的约束。
    """
    core.use(c_void_p, 'new_seepage_cell')
    core.use(None, 'del_seepage_cell', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """
        初始化CellData对象。

        Args:
            path (str, optional): 用于加载数据的文件路径。默认为None。
            handle (c_void_p, optional): 指向底层数据的句柄。默认为None。
        """
        super().__init__(
            handle,
            core.new_seepage_cell,
            core.del_seepage_cell)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'seepage_cell_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。可选扩展格式：
            1：.txt
            .TXT 格式
            （跨平台，基本不可读）

            2：.xml
            .XML 格式
            （特定可读性，文件体积最大，读写速度最慢，跨平台）

            3：.其他
            二进制格式
            （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）

        Args:
            path (str): 保存文件的路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.seepage_cell_save(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_cell_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 读取文件的路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.seepage_cell_load(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_cell_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'seepage_cell_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将数据序列化到一个Filemap中. 其中fmt的取值可以为: text, xml和binary

        Args:
            fmt (str, optional): 序列化格式，
                可选值为 'text', 'xml', 'binary'。默认为 'binary'。

        Returns:
            FileMap: 序列化后的FileMap对象。
        """
        fmap = FileMap()
        core.seepage_cell_write_fmap(self.handle, fmap.handle,
                                     make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据. 其中fmt的取值可以为: text, xml和binary

        Args:
            fmap (FileMap): 包含序列化数据的FileMap对象。
            fmt (str, optional): 反序列化格式，
                可选值为 'text', 'xml', 'binary'。默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.seepage_cell_read_fmap(self.handle, fmap.handle,
                                    make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        获取当前Cell对象的二进制格式FileMap对象。

        Returns:
            FileMap: 二进制格式的FileMap对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        通过FileMap对象设置当前Cell对象的数据。

        Args:
            value (FileMap): 包含序列化数据的FileMap对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_double, 'seepage_cell_get_pos',
             c_void_p, c_size_t)
    core.use(None, 'seepage_cell_set_pos',
             c_void_p, c_size_t, c_double)

    @property
    def x(self) -> float:
        """
        在三维空间中的x坐标

        Returns:
            float: x坐标的值。
        """
        return core.seepage_cell_get_pos(self.handle, 0)

    @x.setter
    def x(self, value: float):
        """
        设置在三维空间中的x坐标。

        Args:
            value (float): 新的x坐标的值。
        """
        core.seepage_cell_set_pos(self.handle, 0, value)

    @property
    def y(self) -> float:
        """
        在三维空间中的y坐标

        Returns:
            float: y坐标的值。
        """
        return core.seepage_cell_get_pos(self.handle, 1)

    @y.setter
    def y(self, value: float):
        """
        设置在三维空间中的y坐标。

        Args:
            value (float): 新的y坐标的值。
        """
        core.seepage_cell_set_pos(self.handle, 1, value)

    @property
    def z(self) -> float:
        """
        在三维空间中的z坐标

        Returns:
            float: z坐标的值。
        """
        return core.seepage_cell_get_pos(self.handle, 2)

    @z.setter
    def z(self, value: float):
        """
        设置在三维空间中的z坐标。

        Args:
            value (float): 新的z坐标的值。
        """
        core.seepage_cell_set_pos(self.handle, 2, value)

    @property
    def pos(self) -> List[float]:
        """
        该Cell在三维空间的坐标

        Returns:
            list: 包含x、y、z坐标的列表。
        """
        return [core.seepage_cell_get_pos(self.handle, i)
                for i in range(3)]

    @pos.setter
    def pos(self, value: Union[List[float], Tuple[float]]):
        """
        设置该Cell在三维空间的坐标。

        Args:
            value (list or tuple of float): 包含x、y、z坐标的列表或元组，长度必须为3。
        """
        assert len(value) == 3
        for dim in range(3):
            core.seepage_cell_set_pos(self.handle, dim, value[dim])

    def distance(self, other):
        """
        返回距离另外一个Cell或者另外一个位置的距离

        Args:
            other (CellData or list): 另一个Cell对象或者包含坐标的列表。

        Returns:
            float: 两个对象之间的距离。
        """
        if hasattr(other, 'pos'):
            return get_distance(self.pos, other.pos)
        else:
            return get_distance(self.pos, other)

    core.use(c_double, 'seepage_cell_get_v0', c_void_p)
    core.use(None, 'seepage_cell_set_v0', c_void_p, c_double)

    @property
    def v0(self) -> float:
        """
        当流体压力等于0时，该Cell内流体的存储空间 m^3.
        注意:
            务必设置合适的刚度和孔隙度，使得v0的数值大于0

        Returns:
            float: 流体存储空间的值。
        """
        return core.seepage_cell_get_v0(self.handle)

    @v0.setter
    def v0(self, value: float):
        """
        设置当流体压力等于0时，该Cell内流体的存储空间 m^3。

        Args:
            value (float): 新的流体存储空间的值，必须大于等于1.0e-10。
        """
        assert value >= 1.0e-10, f'value = {value}'
        core.seepage_cell_set_v0(self.handle, value)

    core.use(c_double, 'seepage_cell_get_k', c_void_p)
    core.use(None, 'seepage_cell_set_k', c_void_p, c_double)

    @property
    def k(self) -> float:
        """
        流体压力增加1Pa的时候，孔隙体积的增加量(m^3). k的数值越小，则刚度越大.

        Returns:
            float: 孔隙体积增加量的值。
        """
        return core.seepage_cell_get_k(self.handle)

    @k.setter
    def k(self, value: float):
        """
        设置流体压力增加1Pa的时候，孔隙体积的增加量(m^3)。

        Args:
            value (float): 新的孔隙体积增加量的值。
        """
        core.seepage_cell_set_k(self.handle, value)

    def set_pore(self, p: float, v: float, dp: float, dv: float) -> 'CellData':
        """
        创建一个孔隙，使得当内部压力等于p时，体积为v；
        如果压力变化dp，体积变化为dv

        Args:
            p (float): 内部压力。
            v (float): 体积。
            dp (float): 压力变化量。
            dv (float): 体积变化量。

        Returns:
            CellData: 返回当前CellData对象。

        Notes:
            这是 **Python 侧**实现的（内核里对应 ``elastic_pore_ty::create``，绑定层没有
            直接导出它）::

                k  = max(1e-30, |dv|) / max(1e-30, |dp|)
                v0 = v - p * k

            然后依次写 ``self.k = k``、``self.v0 = v0``。两点要注意：

            - ``k`` 到内核里还会被再夹一次下限 ``1e-40``（``elastic_pore_ty::set_k``）；
            - ``v0`` 的 setter 断言 ``v0 >= 1e-10``：算出 ``v0 <= 0`` 时本函数会先发一条
              warning（带位置和 p/v/dp/dv），然后仍然在赋值处抛 ``AssertionError``。
              另外 ``dv = 0`` 时 ``k`` 退化成 ``1e-30 / max(1e-30, |dp|)``（极小但非 0，
              等价于近似刚性孔隙）。

        Modified by DeepSeek, 2026-11-20: 补"Python 侧实现"、公式、k 的二次夹紧，以及
            v0<=0 时"先 warn、后仍断言失败"的顺序。
        """
        k = max(1.0e-30, abs(dv)) / max(1.0e-30, abs(dp))
        self.k = k
        v0 = v - p * k
        if v0 <= 0:
            warn(
                f'v0 (= {v0}) <= 0 at {self.pos}. '
                f'p={p}, v={v}, dp={dp}, dv={dv}')
        self.v0 = v0
        return self

    def v2p(self, v: float) -> float:
        """
        给定内部流体的体积，根据孔隙刚度计算孔隙内流体的压力。

        公式（**Python 侧**计算，与内核 ``elastic_pore_ty::get_p`` 一致）：
        ``p = (v - v0) / k``；``k`` 在内核里下限 ``1e-40``，所以不会除零。

        Args:
            v (float): 内部流体的体积。

        Returns:
            float: 孔隙内流体的压力。

        Modified by DeepSeek, 2026-11-20: 补公式、内核实现与 k 的下限。
        """
        return (v - self.v0) / self.k

    def p2v(self, p: float) -> float:
        """
        给定内部流体的压力，根据孔隙刚度计算内部流体的体积。

        公式（**Python 侧**计算，与内核 ``elastic_pore_ty::get_v`` 一致）：
        ``v = v0 + p*k``。

        Args:
            p (float): 内部流体的压力。

        Returns:
            float: 内部流体的体积。

        Modified by DeepSeek, 2026-11-20: 补公式与内核实现。
        """
        return self.v0 + p * self.k

    core.use(None, 'seepage_cell_fill', c_void_p, c_double, c_void_p, c_size_t, c_bool)

    def fill(self, p: float, s: Union[Vector, list, tuple], use_mass: bool = False) -> 'CellData':
        """
        根据此时流体的密度，孔隙的v0和k，给定的目标压力和流体饱和度，设置各个组分的质量。
            这里p为目标压力，s为目标饱和度；
            当各个相的饱和度的和不等于1的时候，将首先对饱和度的值进行等比例调整；
        注意：
            s作为一个数组，它的长度应该等于流体的数量或者组分的数量(均可以)；
            当s的长度等于流体的数量的时候，需要事先设置流体中各个组分的比例；
        注意
            当s的总和等于0的时候，虽然给定目标压力，但是仍然不会填充流体。此时填充后
            所有的组分都等于0。

        Args:
            p (float): 目标压力。
            s (Vector | list | tuple): 目标饱和度。
            use_mass (bool, optional): 是否使用质量填充，默认为False。

        Returns:
            CellData: 返回当前CellData对象。

        Notes:
            内核里是 ``seepage_cell_fill`` → ``内核::fill(node, fp, vals,
            n_vals, use_mass)``：

            - 每个给出的值先被夹到 ``>= 1e-100``，**长度不足时按 1e-100 补齐**；
            - ``use_mass=False``（默认）：``v_total = pore.get_v(p)``（目标压力下的孔隙
              体积），按 ``v_i = v_total * s_i / Σs`` 分配体积（``Σs`` 下限 1e-20）；
            - ``use_mass=True``：先把 ``s`` 当**质量**写入，再按
              ``pore.get_v(p) / 当前总流体体积`` 等比缩放所有流体；
            - 值的个数等于该 Cell 的 ``fluid_number`` 时按**相**设置
              （``set_phase_vol`` / ``set_phase_mass``），不等时按**组分**递归设置
              （``set_component_vol`` / ``set_component_mass``）；
            - 因此"全部给 0"在体积模式下每个相只得到 ~1e-100 的残余，等效于没填充，
              但不会抛异常（体积模式没有"和为 0 就报错"的检查）。

        Modified by DeepSeek, 2026-11-20: 补实现出处、值的夹紧与补齐、两种模式的算法、
            相/组分两条设置路径，以及全 0 时的实际结果。
        """
        pointer = const_f64_ptr(s)
        count = len(s)
        core.seepage_cell_fill(self.handle, p, pointer, count, use_mass)
        return self

    core.use(c_double, 'seepage_cell_get_pre', c_void_p)

    @property
    def pre(self) -> float:
        """
        单元格内流体的压力
            (根据流体的总体积和孔隙弹性计算得出)

        ⚠️ 这是**按孔隙弹性算出的压力**，不是 Cell 的 ``pre`` 自定义属性（后者是
        流动迭代写回的结果，见 ``FlowSol.iterate`` 的 ``ca_p``）。读那个属性要用
        ``cell.get_attr(model.get_cell_key('pre'))``；``as_numpy(cells).pre``
        （负索引 -12）同样取的是本属性，不是自定义属性。

        Returns:
            float: 单元格内流体的压力。

        Modified by DeepSeek, 2026-11-19: 补说明 —— 本属性与 ``pre`` 自定义属性
        不是一回事，并给出读属性的方式。
        """
        return core.seepage_cell_get_pre(self.handle)

    core.use(c_size_t, 'seepage_cell_get_fluid_n', c_void_p)
    core.use(None, 'seepage_cell_set_fluid_n', c_void_p, c_size_t)

    @property
    def fluid_number(self) -> int:
        """
        单元格内流体的数量
            (至少设置为1，并且需要为模型中的所有单元格设置相同的值)

        Returns:
            int: 单元格内流体的数量。
        """
        return core.seepage_cell_get_fluid_n(self.handle)

    @fluid_number.setter
    def fluid_number(self, value: int):
        """
        设置单元格内流体的数量。

        Args:
            value (int): 新的流体数量，必须在0到10之间。
        """
        assert 0 <= value < 10
        core.seepage_cell_set_fluid_n(self.handle, value)

    def get_fluid(self, *args) -> Optional[Union['Fluid', 'FluData']]:
        """
        返回给定序号的流体。(当参数数量为1的时候，返回Seepage.Fluid对象；
        当参数数量大于1的时候，返回Seepage.FluData对象)

        Args:
            *args: 流体或组分的序号。

        Returns:
            Fluid or FluData: 返回相应的流体或组分对象，
            如果不存在则返回None。
        """
        if len(args) > 0:
            idx = get_index(args[0], self.fluid_number)
            if idx is not None:
                flu = Fluid(self, idx)
                if len(args) > 1:
                    for i in range(1, len(args)):
                        flu = flu.get_component(args[i])
                        if flu is None:
                            return None
                return flu
            else:
                return None
        else:
            return None

    @property
    def fluids(self) -> Iterable[Union['Fluid', 'FluData']]:
        """
        单元格内的所有流体

        Returns:
            Iterator: 包含所有流体的迭代器。
        """
        return Iterator(self, self.fluid_number,
                        lambda m, ind: m.get_fluid(ind))

    def get_component(self, indexes: Union[int, list]) -> Optional[Union['FluData']]:
        """
        返回给定序号的组分。

        Args:
            indexes (int or list): 组分的序号或序号列表。

        Returns:
            FluData: 返回相应的组分对象，如果不存在则返回None。
        """
        if is_array(indexes):
            return self.get_fluid(*indexes)
        else:
            return self.get_fluid(indexes)

    core.use(c_double, 'seepage_cell_get_fluid_vol', c_void_p)

    @property
    def fluid_vol(self) -> float:
        """
        所有流体的体积。
        注意：这个体积包含所有fluids的体积的和，包括那些粘性非常大，
        在计算内核中被视为固体的流体

        Returns:
            float: 所有流体的体积。
        """
        return core.seepage_cell_get_fluid_vol(self.handle)

    core.use(c_double, 'seepage_cell_get_fluid_mass', c_void_p)

    @property
    def fluid_mass(self) -> float:
        """
        所有流体的质量
        注意：这个体积包含所有fluids的体积的和，包括那些粘性非常大，
        在计算内核中被视为固体的流体

        Returns:
            float: 所有流体的质量。
        """
        return core.seepage_cell_get_fluid_mass(self.handle)

    core.use(c_double, 'seepage_cell_get_fluid_vol_fraction', c_void_p, c_size_t)

    def get_fluid_vol_fraction(self, index: int) -> Optional[float]:
        """
        返回index给定流体的体积饱和度

        Args:
            index (int): 流体的序号。

        Returns:
            float: 该流体的体积饱和度，如果序号无效则返回None。
        """
        index_ = get_index(index, self.fluid_number)
        if index_ is not None:
            return core.seepage_cell_get_fluid_vol_fraction(
                self.handle, index_)
        else:
            return None

    core.use(c_double, 'seepage_cell_get_attr',
             c_void_p, c_size_t)
    core.use(None, 'seepage_cell_set_attr',
             c_void_p, c_size_t, c_double)
    core.use(c_size_t, 'seepage_cell_get_attr_n',
             c_void_p)

    @property
    def attr_n(self) -> int:
        """
        当前存储attr的数组的长度

        Returns:
            int: 存储attr的数组的长度。
        """
        return core.seepage_cell_get_attr_n(self.handle)

    def get_attr(self, index: Union[int, str], default_val: float = None,
                 **valid_range) -> Optional[float]:
        """
        该Cell的第 attr_id个自定义属性值。
        当不存在时，默认为一个无穷大的值(大于1.0e100)

        Args:
            index (int or str): 自定义属性的序号或名称。
            default_val (float, optional): 当属性不存在时返回的默认值。
                默认为None。
            **valid_range: 可选的有效范围参数。

        Returns:
            float: 自定义属性的值，如果不存在则返回默认值。

        Notes:
            内核里是 ``seepage_cell_get_attr`` → ``has_attrs_ty::get_attr``
            ：没存过的下标返回哨兵 ``1e200``，写入下标
            ``>= ZML_ATTR_NMAX = 1000`` 会被静默丢弃。

            负数下标是**Python 侧**的约定，和 :meth:`Seepage.cells_write` /
            ``as_numpy(cells)`` 的负索引一致：``-1/-2/-3`` → ``x/y/z``，
            ``-4`` → ``v0``，``-5`` → ``k``，其它负数返回 ``default_val``。

        Modified by DeepSeek, 2026-11-20: 补实现出处、哨兵/NMAX 行为，以及负数下标的
            映射（与 cells_write 一致）。
        """
        if isinstance(index, str):
            assert isinstance(self, Cell)
            index = self.model.get_cell_key(key=index)
        if index is None:
            return default_val
        if index < 0:
            if index == -1:
                return self.x
            if index == -2:
                return self.y
            if index == -3:
                return self.z
            if index == -4:
                return self.v0
            if index == -5:
                return self.k
            return default_val
        value = core.seepage_cell_get_attr(self.handle, index)
        if attr_in_range(value, **valid_range):
            return value
        else:
            return default_val

    def set_attr(self, index: Union[int, str], value: float) -> 'CellData':
        """
        该Cell的第 attr_id个自定义属性值。当不存在时，
        默认为一个无穷大的值(大于1.0e100)

        Args:
            index (int or str): 自定义属性的序号或名称。
            value (float): 自定义属性的新值（``None`` ⇒ 写哨兵 ``1e200``，等于"置无效"）。

        Returns:
            CellData: 返回当前CellData对象。

        Notes:
            内核里是 ``seepage_cell_set_attr`` → ``has_attrs_ty::set_attr``：
            下标 ``>= ZML_ATTR_NMAX = 1000`` 时**静默丢弃**；下标超过当前长度会把数组补到
            该长度（中间填 ``1e200``）。
            负数下标是 **Python 侧**约定，映射同 :meth:`get_attr`（``-1..-3`` → ``x/y/z``、
            ``-4`` → ``v0``、``-5`` → ``k``），其它负数会直接 ``assert False``。

        Modified by DeepSeek, 2026-11-20: 补 value=None 的哨兵、实现出处、NMAX 静默丢弃、
            数组补齐与负索引的实际行为。
        """
        if isinstance(index, str):
            assert isinstance(self, Cell)
            index = self.model.reg_cell_key(key=index)
        if index is None:
            return self
        if value is None:
            value = 1.0e200
        if index < 0:
            if index == -1:
                self.x = value
                return self
            if index == -2:
                self.y = value
                return self
            if index == -3:
                self.z = value
                return self
            if index == -4:
                self.v0 = value
                return self
            if index == -5:
                self.k = value
                return self
            assert False
        core.seepage_cell_set_attr(self.handle, index, value)
        return self

    core.use(None, 'seepage_cell_multiply',
             c_void_p, c_void_p, c_double)

    def multiply(self, scale: float, result: Optional['CellData'] = None) -> 'CellData':
        """
        将孔隙大小和流体都乘以相同的倍率，其余所有的属性保持不变。

        Args:
            scale (float): 缩放倍率。
            result (CellData, optional): 用于存储结果的CellData对象。
                默认为None。

        Returns:
            CellData: 缩放后的CellData对象。
        """
        if not isinstance(result, CellData):
            result = CellData()
        assert isinstance(result, CellData), 'result must be a CellData'
        core.seepage_cell_multiply(result.handle, self.handle, scale)
        return result

    def __mul__(self, scale: float) -> 'CellData':
        """
        将孔隙大小和流体都乘以相同的倍率，其余所有的属性保持不变。

        Args:
            scale (float): 缩放倍率。

        Returns:
            CellData: 缩放后的CellData对象。
        """
        return self.multiply(scale)

    core.use(None, 'seepage_cell_clone',
             c_void_p, c_void_p)

    def clone(self, other: Optional['CellData'] = None, *, scale: Optional[float] = None):
        """
        从other克隆数据（所有的数据）

        Args:
            other (CellData): 要克隆数据的源CellData对象。
            scale (float, optional): 可选的缩放倍率。默认为None。

        Returns:
            CellData: 克隆后的CellData对象。
        """
        if other is None:
            return self
        assert isinstance(other, CellData)
        if scale is not None:
            other.multiply(scale, result=self)
            return self
        else:
            core.seepage_cell_clone(self.handle, other.handle)
            return self

    core.use(None, 'seepage_cell_clone_all', POINTER(c_void_p), POINTER(c_void_p), c_size_t)

    @staticmethod
    def clone_all(targets, sources, count):
        """
        拷贝所有给定的Cell数据
        Args:
            targets: 即将被覆盖的目标Cell
            sources: 数据来源
            count: 需要拷贝的数量

        Returns:
            None
        """
        core.seepage_cell_clone_all(targets, sources, count)

    core.use(None, 'seepage_cell_set_fluid_components',
             c_void_p, c_void_p)

    def set_fluid_components(self, model: "Seepage"):
        """
        利用model中定义的流体来设置Cell中的流体的组分的数量。
        注意:
            此函数会递归地调用model中的组分定义，
            从而保证Cell中流体组分结构和model中完全一样。

        Args:
            model (Seepage): 用于定义流体组分的模型。

        Notes:
            内核里是 ``seepage_cell_set_fluid_components`` → ``内核::
            set_fluid_components``：``fluids.resize(fludefs.size())``，然后逐个
            ``set_fluid_components(fluids[i], fludefs[i])`` 递归重建组分结构。
            所以它会**按模型的定义改掉该 Cell 的流体数量**（多了截断、少了补空流体），
            并丢弃原有组分，是 :meth:`set_fluid_property` 的前置步骤。

        Modified by DeepSeek, 2026-11-20: 补实现出处、"会改流体数量 / 丢弃原组分"，以及
            它作为 set_fluid_property 前置步骤的原因。
        """
        assert isinstance(model, Seepage)
        core.seepage_cell_set_fluid_components(self.handle, model.handle)

    core.use(None, 'seepage_cell_set_fluid_property', c_void_p, c_double, c_size_t, c_size_t, c_void_p)

    def set_fluid_property(self, p: float, fa_t: int, fa_c: int, model: "Seepage"):
        """
        利用model中定义的流体的属性来更新流体的比热、密度和粘性系数。

        具体（内核）：

        - 读流体属性 ``fa_t``（``f_temperature``，K）；
        - ``den`` ← ``FluDef.den(p, T)``（原生量，kg/m³）；
        - ``vis`` ← ``FluDef.vis(p, T)``（原生量，Pa·s）；
        - ``fa_c`` **属性** ← ``FluDef.specific_heat``（常数，J/(kg·K)）。

        混合物会递归到各组分；顶层流体的属性按质量加权平均。

        注意：
            函数会使用在各个流体中由fa_t指定的温度，并根据给定的压力p来查找流体属性；
            因此，在调用这个函数之前，务必要设置各个流体的温度 (fa_t)。
        注意：
            在调用之前，务必保证此Cell内的流体的结构和model内fludef的结构一致。
            即，应该首先调用set_fluid_components函数

        Args:
            p (float): 压力 [Pa]。
            fa_t (int): 流体 ``temperature`` 属性的ID（K）。
            fa_c (int): 流体 ``specific_heat`` 属性的ID（J/(kg·K)，会被写）。
            model (Seepage): 用于定义流体属性的模型。

        Modified by DeepSeek, 2026-11-19: 补具体写哪些量（den / vis 原生量、
        specific_heat 属性）、单位，以及读流体温度的前提。

        Raises:
            RuntimeError: 当 Cell 的流体数量与模型的 ``fludef_number`` 不一致，或某个
                流体的组分结构与对应 FluDef 不一致时（内核 ``ZML_VERIFY``，经内核库错误
                队列抛成 ``RuntimeError``）。

        Notes:
            内核侧对应导出的
            ``seepage_cell_set_fluid_property``：先 ``ZML_VERIFY(fluids.size() ==
            fludefs.size())``，再对每个流体递归比较 ``def.get_length() ==
            f.get_length()``。所以**必须先** :meth:`set_fluid_components` 把组分结构
            对齐（它按 FluDef 递归重建）。另外 ``FluDef.den`` / ``FluDef.vis`` 是空曲线
            时**跳过**对应量的写入（保留原值），而 ``fa_c`` 属性总会被写成
            ``FluDef.specific_heat``。

        Modified by DeepSeek, 2026-11-20: 补内核导出的两条 ZML_VERIFY、必须先用
            set_fluid_components 对齐结构，以及空曲线时跳过 den / vis 的行为。
        """
        assert isinstance(model, Seepage)
        core.seepage_cell_set_fluid_property(self.handle, p, fa_t, fa_c, model.handle)

    core.use(None, 'seepage_cell_set_fluids_by_lexpr', c_void_p, c_void_p, c_void_p)

    def set_fluids_by_lexpr(self, lexpr: LinearExpr, model: "Seepage"):
        """ 设置此Cell中的流体

        此函数将使用model中各个cell的流体，然后使用线性表达式lexpr来计算

        Args:
            lexpr (LinearExpr): 计算流体的线性表达式
            model (Seepage): 用来拷贝流体的另外一个模型

        Returns:
            None
        """
        core.seepage_cell_set_fluids_by_lexpr(
            self.handle, lexpr.handle, model.handle)

    core.use(None, 'seepage_cell_set_pore_by_lexpr',
             c_void_p, c_void_p, c_void_p)

    def set_pore_by_lexpr(self, lexpr: LinearExpr, model: "Seepage"):
        """ 设置此Cell中的孔隙

        此函数将使用model中各个cell的孔隙，然后使用线性表达式lexpr来计算

        Args:
            lexpr (LinearExpr): 计算pore的线性表达式
            model (Seepage): 用来拷贝pore的另外一个模型

        Returns:
            None
        """
        core.seepage_cell_set_pore_by_lexpr(self.handle, lexpr.handle,
                                            model.handle)

    core.use(None, 'seepage_cell_set_mass_attr_by_lexpr',
             c_void_p, c_size_t, c_void_p, c_void_p)

    def set_mass_attr_by_lexpr(self, index: int, lexpr: LinearExpr, model: "Seepage"):
        """ 设置此Cell中的自定义属性
        此函数将使用model中各个cell的自定义属性，然后使用线性表达式lexpr来计算
        Args:
            index (int): 自定义属性的序号
            lexpr (LinearExpr): 计算自定义属性的线性表达式
            model (Seepage): 用来拷贝自定义属性的另外一个模型
        Returns:
            None
        """
        core.seepage_cell_set_mass_attr_by_lexpr(
            self.handle, index, lexpr.handle, model.handle)

    core.use(None, 'seepage_cell_set_density_attr_by_lexpr',
             c_void_p, c_size_t, c_void_p, c_void_p)

    def set_density_attr_by_lexpr(self, index: int, lexpr: LinearExpr, model: "Seepage"):
        """ 设置此Cell中的自定义属性
        此函数将使用model中各个cell的自定义属性，然后使用线性表达式lexpr来计算
        Args:
            index (int): 自定义属性的序号
            lexpr (LinearExpr): 计算自定义属性的线性表达式
            model (Seepage): 用来拷贝自定义属性的另外一个模型
        Returns:
            None
        """
        core.seepage_cell_set_density_attr_by_lexpr(
            self.handle, index, lexpr.handle, model.handle)


class Cell(CellData):
    """
    Cell为控制体。一个Cell由如下几个部分组成：

    1、该控制体内流体存储空间的大小以及刚度(即设置Cell的pore).
        计算内核根据Cell内流体的总的体积，结合pore的弹性性质来定义Cell内流体
        的压力，所以在创建一个Cell之后，必须首先对Cell的pore进行配置。
        具体地，调用Cell.set_pore函数来设置Cell的pore;

    2、Cell内存储的流体。一个Cell内可以存储多种流体，这些流体存储在一个数组内，
        且从0开始编号。每一种流体可以由多个组分组成，流体的组分
        也从0开始编号；

    3、Cell的自定义属性。在Cell内存储一个浮点型的数组，存储一系列自定义的属性，
        用于辅助存储和计算。自定义属性从0开始编号。

        tfc 的标准 Cell 自定义属性（键名由模型注册，前缀 ``n_``；读写用
        ``cell.set_attr(model.reg_cell_key('键名'), 值)`` / ``cell.get_attr(...)``）：

        - ``temperature``：温度 [K]（``ThermalSol`` / ``exchange_heat`` / 注热）；
        - ``mc``：热容 [J/K]（= ``vol*denc``，同上三处使用）；
        - ``pre``：**迭代压力** [Pa]（流动求解写、``update_vis`` 读；
          ⚠️ 与 :attr:`CellData.pre` 这个按孔隙弹性算出的压力不是一回事）；
        - ``vol``：网格体积 [m³]（几何，不是孔隙体积）；
        - ``fv0``：初始**总**流体体积 [m³]（含固体；全饱和时即初始压力下的
          孔隙体积），是 ``update_cond`` 的分母；
        - ``g_heat``：流体-固体换热系数 [W/K]（``exchange_heat``）；
        - ``temp_variable``：历史遗留临时槽，tfc 不使用。

        逐键的写入方 / 消费方见 ``zmlx.tfc._main`` 的模块文档。

        Modified by DeepSeek, 2026-11-19: 第 3 条补 tfc 标准 Cell 自定义属性清单、
        与 CellData.pre 的区别，以及逐键文档的指引。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— fv0 是初始总流体体积（含固体，
        初始压力下的孔隙体积），不是“弹出固体后”的体积。

        内核侧：

        - ``Cell`` 自己不存 id，只存 ``index``；句柄是 ``seepage_get_cell(model, index)``
          返回的**模型内部元素地址**（生命周期见模块文档）；
        - 邻接关系**不存在 Cell 里**，而在模型的拓扑：
          ``face_number`` / ``cell_number`` 都是
          ``topology.get_node(index).get_link_number()``；``get_cell(i)`` 与
          ``get_face(i)`` 取的是同一个 link 的另一端，所以两者的 ``i`` 一一对应
          （这就是 ``get_face`` 那句"另一侧即 get_cell"的由来）；
        - ``set_attr`` 下标 ``>= 1000`` 会被静默丢弃；读未设置的属性得到 ``1e200``
          哨兵，Python 的 ``get_attr`` 默认把它当"不存在"。

        Modified by DeepSeek, 2026-11-20: 补内核侧结构 —— 句柄是模型内部地址、
        邻接关系在拓扑里、以及属性下标/哨兵的行为。
    """

    core.use(c_void_p, 'seepage_get_cell', c_void_p, c_size_t)

    def __init__(self, model: "Seepage", index: int):
        """
        初始化Cell对象。

        Args:
            model (Seepage): 所属的Seepage模型。
            index (int): Cell的索引，必须小于模型中的Cell数量。

        Raises:
            AssertionError: 如果model不是Seepage类型，
            或者index不是整数，或者index大于等于模型中的Cell数量。
        """
        assert isinstance(model, Seepage)
        assert isinstance(index, int)
        assert index < model.cell_number
        self.model = model
        self.index = index
        super().__init__(handle=core.seepage_get_cell(model.handle, index))

    def __str__(self) -> str:
        """
        返回Cell对象的字符串表示。

        Returns:
            str: 包含Cell句柄、索引和位置的字符串。
        """
        return (f'zml.Cell(handle = {self.model.handle}, '
                f'index = {self.index}, pos = {self.pos})')

    core.use(c_size_t, 'seepage_get_cell_face_n',
             c_void_p, c_size_t)

    @property
    def face_number(self) -> int:
        """
        获取与该Cell连接的Face的数量。

        Returns:
            int: 与该Cell连接的Face的数量。
        """
        return core.seepage_get_cell_face_n(self.model.handle, self.index)

    @property
    def cell_number(self) -> int:
        """
        获取与该Cell相邻的Cell的数量。

        Returns:
            int: 与该Cell相邻的Cell的数量，等于face_number。
        """
        return self.face_number

    core.use(c_size_t, 'seepage_get_cell_face_id',
             c_void_p, c_size_t, c_size_t)

    core.use(c_size_t, 'seepage_get_cell_cell_id',
             c_void_p, c_size_t, c_size_t)

    def get_cell(self, index: int) -> Optional["Cell"]:
        """
        获取与该Cell相邻的第index个Cell。

        Args:
            index (int): 相邻Cell的索引。

        Returns:
            Cell or None: 与该Cell相邻的第index个Cell，
            如果不存在则返回None。
        """
        index_ = get_index(index, self.cell_number)
        if index_ is not None:
            cell_id = core.seepage_get_cell_cell_id(self.model.handle,
                                                    self.index, index_)
            return self.model.get_cell(cell_id)
        else:
            return None

    def get_face(self, index: int) -> Optional["Face"]:
        """
        获取与该Cell连接的第index个Face。

        Args:
            index (int): 连接Face的索引。

        Returns:
            Face or None: 与该Cell连接的第index个Face，
            如果不存在则返回None。
        注：该Face的另一侧，即为get_cell返回的Cell。
        """
        index_ = get_index(index, self.face_number)
        if index_ is not None:
            face_id = core.seepage_get_cell_face_id(self.model.handle, self.index, index_)
            return self.model.get_face(face_id)
        else:
            return None

    @property
    def cells(self) -> Iterable['Cell']:
        """
        获取此Cell周围的所有Cell。

        Returns:
            Iterator: 包含此Cell周围所有Cell的迭代器。
        """
        return Iterator(self, self.cell_number, lambda m, ind: m.get_cell(ind))

    @property
    def faces(self) -> Iterable['Face']:
        """
        获取此Cell周围的所有Face。

        Returns:
            Iterator: 包含此Cell周围所有Face的迭代器。
        """
        return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

    def set_ini(self, *args, **kwargs):
        """
        配置 Cell 的初始状态（**已弃用**，转发到 ``zmlx.tfc.set_cell_ini``）。

        Args:
            ca_mc (int): Cell 的自定义属性 ID，写入热容 ``mc = vol*denc`` [J/K]。
            ca_t (int): Cell 的温度属性 ID，写入 ``temperature`` [K]。
            fa_t (int): 流体 ``temperature`` 属性的 ID（K，会被写）。
            fa_c (int): 流体 ``specific_heat`` 属性的 ID（J/(kg·K)，会被写）。
            pos (list, optional): Cell 位置 (x, y, z)。默认 None（不改）。
            vol (float, optional): 网格体积 [m^3]。默认 1.0。
            porosity (float, optional): 孔隙度。默认 0.1。
            pore_modulus (float, optional): 孔隙模量 [Pa]。默认 1000e6。
            denc (float, optional): 体积热容 [J/(m^3·K)]。默认 1.0e6。
            temperature (float, optional): 初始温度 [K]。默认 280.0。
            p (float, optional): 初始压力 [Pa]。默认 1.0。
            s (list, optional): 各流体（按组分树展开）的饱和度数组。默认 None。
            use_mass (bool, optional): True 时按质量填充流体。默认 False。
            pore_modulus_range (tuple, optional): 允许的孔隙模量范围
                ``(min, max)``。默认 None（用内置范围）。

        Returns:
            None

        Warns:
            DeprecationWarning: 本方法已弃用（2027-06-03 后移除），请直接调用
            ``zmlx.tfc.set_cell_ini(cell, ...)``。

        Notes:
            实际写 Cell 的 ``temperature`` / ``mc`` 与原生 pore 的 v0 / k（p 用于
            反推 v0，本身不是存储字段），并写流体 ``temperature``、按 p,T 更新
            流体 den / vis / specific_heat；**不写** ``vol`` / ``fv0`` / ``g_heat``
            （由外层 ``tfc.set_cell`` 负责）。详见 ``zmlx.tfc.set_cell_ini``。

        Modified by DeepSeek, 2026-11-20: 补完整 Args（含单位与默认值）、返回、弃用信息与写入范围。
        """
        warn("set_ini is deprecated (removed after 2027-6-3). Please use zmlx.tfc.set_cell_ini instead.",
                      stacklevel=2, category=DeprecationWarning)
        from zmlx.tfc import set_cell_ini
        set_cell_ini(self, *args, **kwargs)


class FaceData(HasHandle):
    """
    FaceData类用于表示和操作Cell之间界面（Face）的数据。

    该类提供了一系列方法来处理Face的序列化保存、加载，
    以及获取和设置Face的各种属性，如自定义属性、导流能力、相对渗透率曲线等。

    ⚠️ ``g0``（基准导流系数）**不在本类的成员里** —— 它是Face的自定义属性，
    用 ``face.get_attr(model.get_face_key('g0'))`` 读写；它和 :attr:`cond`
    （当前导流）的区别见 :class:`Seepage` 的类文档。

    Modified by DeepSeek, 2026-11-19: 说明 g0 是自定义属性而非 Face 成员。

    内核里是 ``zml::seepage::bond_ty``，只有 4 个成员
    （详细语义见 :class:`Face` 的 ``cond`` / ``dr`` / ``get_ikr`` / ``get_dv``）：

    - ``_Mycond``：当前导流系数，单位 m³（``dv = dp*cond*dt/vis``）；写入时断言
      ``[-1e-10, 1e10]`` 并把负值截为 0，读取时再 ``max(0, ...)``；
    - ``_Mydr``：额外的恒定驱动压差（Pa），默认 0；
    - ``_Myikr``：每种流体用哪条相渗曲线（``std::vector<std::size_t>``）；
      ``get_ikr(fid)`` 在 ``fid`` 越界时**返回 fid 本身**，不报错；
    - ``_Mydv``：上一步各流体流过这条 Face 的体积（m³，带符号），``clear_dv()``
      清空，无参 ``get_dv()`` 返回它们的和；
    - Face 两端的 Cell **不在 Face 里**，而在模型拓扑（``topology.get_link(face_id)``
      是个 ``pair<first, second>``）。

    Modified by DeepSeek, 2026-11-20: 补内核类型与 4 个成员的字段级说明（不重复
    ``Face`` 里已展开的物理语义），以及"两端 Cell 在拓扑里"这一点。
    """
    core.use(c_void_p, 'new_seepage_face')
    core.use(None, 'del_seepage_face', c_void_p)

    def __init__(self, path: str = None, handle: Optional[c_void_p] = None):
        """
        初始化FaceData对象。

        Args:
            path (str, optional): 用于加载序列化数据的文件路径。默认为None。
            handle (c_void_p, optional): 已有的FaceData句柄。默认为None。

        若handle为None且path为字符串，则会尝试从指定路径加载数据。
        """
        super().__init__(handle, core.new_seepage_face, core.del_seepage_face)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'seepage_face_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。可选扩展格式：
            1：.txt
            .TXT 格式
            （跨平台，基本不可读）

            2：.xml
            .XML 格式
            （特定可读性，文件体积最大，读写速度最慢，跨平台）

            3：.其他
            二进制格式
            （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）

        Args:
            path (str): 保存序列化数据的文件路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.seepage_face_save(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_face_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 读取序列化数据的文件路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.seepage_face_load(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_face_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'seepage_face_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将数据序列化到一个Filemap中. 其中fmt的取值可以为: text, xml和binary

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml'
                和 'binary'。默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的FileMap对象。
        """
        fmap = FileMap()
        core.seepage_face_write_fmap(self.handle, fmap.handle,
                                     make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据. 其中fmt的取值可以为: text, xml和binary

        Args:
            fmap (FileMap): 包含序列化数据的FileMap对象。
            fmt (str, optional): 反序列化格式，可选值为 'text', 'xml'
                和 'binary'。默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.seepage_face_read_fmap(self.handle, fmap.handle,
                                    make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        获取当前FaceData对象的二进制序列化FileMap对象。

        Returns:
            FileMap: 包含二进制序列化数据的FileMap对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        从给定的FileMap对象中加载二进制序列化数据。

        Args:
            value (FileMap): 包含二进制序列化数据的FileMap对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_double, 'seepage_face_get_attr',
             c_void_p, c_size_t)
    core.use(None, 'seepage_face_set_attr',
             c_void_p, c_size_t, c_double)

    def get_attr(self, index: Union[int, str], default_val: float = None,
                 **valid_range):
        """
        该Face的第 attr_id个自定义属性值。
        当不存在时，默认为一个无穷大的值(大于1.0e100)

        Args:
            index (int or str): 自定义属性的索引或键名。
            default_val (float, optional): 当属性不存在或不在有效范围内时
                返回的默认值。默认为None。
            **valid_range: 可选的有效范围参数。

        Returns:
            float: 自定义属性的值，如果不存在或不在有效范围内则返回默认值。
        """
        if isinstance(index, str):
            assert isinstance(self, Face)
            index = self.model.get_face_key(key=index)
        if index is None:
            return default_val
        value = core.seepage_face_get_attr(self.handle, index)
        if attr_in_range(value, **valid_range):
            return value
        else:
            return default_val

    def set_attr(self, index: Union[int, str], value: float):
        """
        该Face的第 attr_id个自定义属性值。
        当不存在时，默认为一个无穷大的值(大于1.0e100)

        Args:
            index (int or str): 自定义属性的索引或键名。
            value (float): 要设置的自定义属性的值。

        Returns:
            FaceData: 返回当前FaceData对象。
        """
        if isinstance(index, str):
            assert isinstance(self, Face)
            index = self.model.reg_face_key(key=index)
        if index is None:
            return self
        if value is None:
            value = 1.0e200
        core.seepage_face_set_attr(self.handle, index, value)
        return self

    core.use(None, 'seepage_face_clone',
             c_void_p, c_void_p)

    def clone(self, other: 'FaceData') -> 'FaceData':
        """
        从另一个FaceData对象克隆数据。

        Args:
            other (FaceData): 要克隆数据的源FaceData对象。

        Returns:
            FaceData: 返回当前FaceData对象。
        """
        if other is not None:
            assert isinstance(other, FaceData)
            core.seepage_face_clone(self.handle, other.handle)
        return self

    def get_copy(self) -> 'FaceData':
        """
        获取当前FaceData对象的副本。
        Returns:
            FaceData: 当前FaceData对象的副本。
        """
        data = FaceData()
        data.clone(self)
        return data

    core.use(c_double, 'seepage_face_get_cond',
             c_void_p)
    core.use(None, 'seepage_face_set_cond',
             c_void_p, c_double)

    @property
    def cond(self) -> float:
        """
        此Face的导流能力（内核中为 ``zml::seepage::bond_ty`` 的 ``_Mycond``）。
        dv=cond*dp*dt/vis，其中dp为两端的压力差，dp中包含dr（额外的驱动力），
        dt为时间步长，vis为内部流体按体积加权的平均粘性系数:

            cond = area * perm / dist.

        要点（对应内核实现）：
            1. **粘性不在cond里**：cond是"粘性为1时"的导流能力，粘性在求解时才
               除进去。所以cond的量纲是 **m³**（`cond = area·perm/dist`），不是
               m³/(Pa·s)；乘除粘性之后才是 m³/(Pa·s)。默认值为0（=封闭），
               新建的Face不导流，必须显式赋值；非负，写入负值会被截为0（内核断言
               还要求 >= -1e-10，Debug 下更小的负值会报错）。
            2. **求解时逐流体乘相渗、再除粘性**（用户不用管，但要知道两者会再乘上去）：
               内核 `flow_sol::update_bonds_g` 对每条 Face 的每种流体 fid 分别算
               `s = v_fid / v_sum`（夹到 [1e-20, 1]）、`kr = get_kr(bond.get_ikr(fid), s)`、
               `g_fid = cond * kr / vis`；`vis` 是上游端的体积加权粘性（无净流动时
               取两端平均），夹在 [1e-7, 1e30]。有净流动时 `s` 取上游端，
               |dv|<1e-50 时取两端平均。
               所以 `cond` 本身**不含**相渗和粘性；它是各流体共用、再分别缩放的
               基础导流。
               （旧文档里的"先算固体体积分数 a，再 cond*kr(a)"在当前内核里没有
               这一步：tfc 已由 `_solid.backup` 弹出固体；若没弹出，`v_sum` 里会
               算上固体，等效于用含固体的体积分数去查 kr，但并没有单独的 `cond1`。）
            3. **cond会被隐式写进压力方程**：dv = +-cond*kr/vis*dt*(p0-p1+dr)，
               所以它同时也是线性方程组的系数，调大cond等价于让这条Face更"通畅"。
            4. **cond可能随流体体积变化（这是最容易误解的地方）**：当模型里配置了
               gr（以及 Face 的 g0、igr、Cell 的 fv0 属性）时，tfc 每一步都会调用
               Seepage.update_cond，以 g0 为基准按"v/fv0"（流体体积/初始压力下的孔隙体积）
               改写 cond。此时读到的 cond 是"上一步更新之后"的值，而不是最初
               set_face 时写入的值。⚠️ `fv0` 应包含作为最后一种流体的固体（全饱和
               时即初始压力下的孔隙体积），这样弹出固体后 `v/fv0` 才是 `create_krf`
               的流体体积分数。

        Modified by DeepSeek, 2026-11-19: 更正 —— gr 的自变量是"v/fv0"，不是饱和度
        （原第 4 条写成"随饱和度变化"），并更正 cond 的量纲（m³，不是 m³/(Pa·s)）
        与逐流体乘相渗的求解过程。
        """
        return core.seepage_face_get_cond(self.handle)

    @cond.setter
    def cond(self, value: float):
        """
        此Face的导流能力. dv=cond*dp*dt/vis，其中dp为两端的压力差，
        dt为时间步长，vis为内部流体的粘性系数。
        若要在后续按导流折减曲线（gr，**不是**相渗 kr）自动修正它，通常写
        cond = area*perm/length 的同时，把同一个数值也存到Face的g0属性
        （参见 tfc.set_face 的 bk_g 参数）；启用 gr 后还需 Face 的 igr 与 Cell 的 fv0。

        Args:
            value (float): 要设置的导流能力值（会被截为非负）。

        Modified by DeepSeek, 2026-11-19: 更正术语 —— gr 是导流折减曲线，
        不是相对渗透率；并补 igr / fv0 两个前提。
        """
        core.seepage_face_set_cond(self.handle, value)

    core.use(c_double, 'seepage_face_get_dr',
             c_void_p)
    core.use(None, 'seepage_face_set_dr',
             c_void_p, c_double)

    @property
    def dr(self) -> float:
        """
        此Face的额外驱动力（内核中为 ``zml::seepage::bond_ty::_Mydr``，默认0）。

        物理含义：一条面上**加在两端压力差上的恒定等效压差**（单位Pa，可以取负）。
        求解时它与cond一起构成该面的流量：

            dv = cond * kr / vis * dt * (p0 - p1 + dr)

        其中p0、p1是两端Cell的压力，dr>0表示流体倾向于从get_cell(0)流向get_cell(1)。

        要点（对应内核实现）：
            1. **dr前面乘的是导流能力**：进入线性方程时以g*dr*dt的形式成为常数项，
               其中g=cond*kr/vis。所以dr大10倍，附加流量就大10倍；cond=0时
               dr无论多大都不产生流动。量纲按Pa理解（不是"距离相关的系数"）。
            2. **dr只叠加，不替代重力**：每步求解前，内核会按重力算出每条面的驱动压
               dr_grav = inner_prod(pos1-pos0, gravity)*密度，并对各流体按导流加权成
               bonds_dr；这个值**不会写回本属性**。两者相加（dr_grav + dr）才是
               该面实际的驱动压差。所以重力/浮力**不需要**在这里手工设置，dr只用于
               "额外的、不随时间步重算的恒定驱动"（外加压差、人工边界偏置等）。
            3. **dr对所有流体取同一个值**，而重力项是每种流体各有一份（vdr[fid]）。
            4. **dr也参与多相交换**：多组分按驱动压交换（exchage_by_dr）时，
               (vdr[fid] - dr) 被当作驱动力，并按cond::series串联导流计算交换量。
               因此dr既影响整体流动方向，也影响相间交换。
            5. **dr只服务流动**：导热（thermal_sol）里驱动压差被写死为0，
               纯传热计算不受dr影响；它也不会被update_cond以g0/gr覆盖。
            6. 取值范围：内核的set_dr里写的是ZML_ASSERT(|dr| < 1.0e10)，但内核库在Release
               构建下该断言被消掉，实测1e11、-3e9都能原样存入 —— 所以这是"约定"
               而非"运行时会拦住你"的限制，请在Python侧自行保证数值合理。
        """
        return core.seepage_face_get_dr(self.handle)

    @dr.setter
    def dr(self, value: float):
        """
        设置此Face的dr属性值(流体的额外驱动力)，单位为Pa，可以是负值。

        它是"加在两端压差上的恒定等效压差"，与每步自动算出的重力驱动相加：

            dv = cond * kr / vis * dt * (p0 - p1 + dr)

        重力/浮力请不要写在这里（那是model.gravity和内核内部bonds_dr的事）；
        只用于外加的、不随时间步重算的恒定驱动。完整说明见getter。

        Args:
            value (float): 要设置的额外驱动压差，单位Pa。内核侧约定 |value| < 1.0e10，
                但Release构建下该断言不生效，数值合理性需自行保证。
        """
        core.seepage_face_set_dr(self.handle, value)

    core.use(c_double, 'seepage_face_get_dv',
             c_void_p, c_size_t)

    def get_dv(self, fluid_id: int) -> float:
        """
        返回上一步迭代通过这个face的流体的体积

        Args:
            fluid_id (int): 流体的ID。

        Returns:
            float: 上一步迭代通过这个face的指定流体的体积。
        """
        assert isinstance(fluid_id, int)
        return core.seepage_face_get_dv(self.handle, fluid_id)

    core.use(c_size_t, 'seepage_face_get_ikr',
             c_void_p, c_size_t)
    core.use(None, 'seepage_face_set_ikr',
             c_void_p, c_size_t, c_size_t)

    def get_ikr(self, index: int) -> int:
        """
        本Face上第index种流体所用的相对渗透率曲线的编号（内核中为
        ``zml::seepage::bond_ty::_Myikr``）。

        看名字容易误解：**index是"流体的序号"**（0、1、2...对应Cell内
        get_fluid(index)的那个流体），返回的才是"相渗曲线在Seepage中的编号"。
        即：这个函数回答的是"流体index在这条Face上按哪条kr曲线走"。

        要点（对应内核实现，`内核`、`model.h::get_kr`、
        `flow_sol.h::update_bonds_g`）：
            1. **默认值 = 流体序号本身**：没有调用过set_ikr时，第i种流体
               自动使用第i条相渗曲线（get_ikr(i) == i），这就是"默认用第i条"。
            2. **编号可以直接越界**：返回的编号若 >= model.kr_number，或对应位置
               的曲线是空的，内核的model.get_kr(id)会**回退到默认相渗曲线**
               （model.get_kr(None)/default_kr）。所以"编号写大"不会报错，
               只会安静地用默认曲线，排查"为什么改了kr却没效果"时先看这里。
            3. **编号的语义由model掌握，不在Face里**：曲线本体存在Seepage上
               （model.set_kr / add_kr / get_kr / kr_number），Face只存一个整数。
               所以模型换曲线后，同一个ikr会指向新曲线。
            4. **真正的用途是"同一条Face、每种流体各用不同曲线"，以及"不同Face
               用不同曲线"**：先add_kr出来、拿到编号，再face.set_ikr分配，
               即可在空间上分区配置相渗（参考Seepage.set_kr的说明）。
            5. 编号存在std::vector<size_t>里，按需扩展；负值不会报错，而是被当成
               极大的无符号数（实测-1存成18446744073709551615），读取时显示为
               一个荒谬的大数，请只使用非负整数。它不参与序列化以外的任何计算，
               也不受update_cond影响。

        Args:
            index (int): 流体的序号（不是曲线编号）。

        Returns:
            int: 该流体在本Face上使用的相渗曲线编号；未设置时为index本身。
        """
        return core.seepage_face_get_ikr(self.handle, index)

    def set_ikr(self, index: int, value: int):
        """
        设置在这个Face中，第index种流体使用编号为value的相对渗透率曲线。

        ⚠️ 参数顺序是（流体序号，曲线编号），两个都是"序号"，**不是**相反。
        例如 face.set_ikr(0, 5) 的含义是"这条Face上的第0种流体改用第5条kr曲线"。

        语义（对应内核 `bond_ty::set_ikr` / `model_ty::get_kr`）：
            1. 未设置时默认"第i种流体用第i条曲线"；本函数只覆盖所指定的那种
               流体，其它流体保持默认或各自已设置的值。
            2. value**不需要**事先存在：内核只在真正取曲线时（model.get_kr）才检查，
               越界或该位置为空就回退到默认相渗曲线。所以这里不做校验、也不报错，
               错号会表现为"按默认曲线计算"。
            3. 只影响当前Face：这是"在空间上分区配置相渗"的手段，与
               model.set_kr（定义曲线本体）配合使用；同一模型里不同Face可以指向
               不同曲线。修改后从下一次流动迭代起生效。
            4. value必须是非负整数（内部为std::vector<std::size_t>；传-1会存成
               极大的无符号数，不会报错，但也不会回退成"默认"）。

        Args:
            index (int): 流体的序号（0、1、2...）。
            value (int): 要使用的相渗曲线的编号（由model.add_kr/set_kr产生，
                通常显式编号>=流体种类数，以便不与"第i种流体默认用第i条"冲突）。
        """
        core.seepage_face_set_ikr(self.handle, index, value)


class Face(FaceData):
    """
    Face为Cell之间的界面。Cell由如下属性组成：

    1、Face的导流系数cond:  dv=dp*cond*dt/vis
        其中dv为流经face的流体的体积，cond为导流系数，dt为时长，vis为流体的粘性系数

    2、Face中不同流体所采用的相对渗透率曲线的序号。
        在Seepage中可以定义多个（最多10000个）相对渗透率曲线，且不同的Face可以选用
        不同的相对渗透率曲线。<相对渗透率曲线的序号>可以不定义，
        此时会采用默认值(即第i种流体，自动选用第i个相渗曲线)
        注意：需要为每一种流体配置相对渗透率曲线;
        用 get_ikr(流体序号) / set_ikr(流体序号, 曲线编号) 读写，两者都是"序号"。
        两级别回退要分清（内核 ``bond_ty::get_ikr`` + ``model_ty::get_kr``）：
        Face 的 ``_Myikr`` 里**没有该位置**时，``get_ikr`` 返回**流体序号本身**；
        而 ``Seepage.get_kr(编号)`` 在"编号 >= kr_number"或"那条曲线是空曲线"时
        回退到模型的默认相渗曲线（``set_default_kr``）。两级都不报错。

    3、Face的自定义属性。在Face内存储一个浮点型的数组，存储一系列自定义的属性，
        用于辅助存储和计算。自定义属性从0开始编号。

        tfc 的标准 Face 自定义属性（键名由模型注册，读写用
        ``face.set_attr(model.reg_face_key('键名'), 值)`` / ``face.get_attr(...)``）：

        - ``area`` / ``length`` / ``perm``：几何与渗透率（``tfc.set_face`` /
          ``tfc.add_mesh`` 写；几何也用于算 ``cond`` / ``g_heat``）；
        - ``g0`` / ``igr``：gr 折减的基准与曲线编号（``update_cond`` 消费）；
        - ``g_heat``：导热通量（``ThermalSol`` 消费；与 Cell 的同名键含义不同）；
        - ``rate`` / ``inertia``：惯性用的流量与系数（**tfc 不写**，要自己注册、赋值）。

        逐键的写入方 / 消费方见 ``zmlx.tfc._main`` 的模块文档。

        Modified by DeepSeek, 2026-11-19: 第 3 条补 tfc 标准 Face 自定义属性清单
        及逐键文档的指引。

        内核里是 ``zml::seepage::bond_ty``。``index`` 就是
        ``face_id``；句柄是 ``seepage_get_face(model, index)`` 返回的模型内部元素
        地址（生命周期见模块文档）。``pos`` / ``distance`` / ``get_another`` 是
        **Python 侧**由两端 Cell 的位置算出来的，内核不存 Face 的位置。

        Modified by DeepSeek, 2026-11-20: 修正 ikr 的两级回退（``get_ikr`` 越界返回
        流体序号，再由 ``get_kr`` 回退到默认曲线），并补内核类型与"pos 是 Python
        侧派生量"。
    """
    core.use(c_void_p, 'seepage_get_face', c_void_p, c_size_t)

    def __init__(self, model: 'Seepage', index: int):
        """
        初始化Face对象。

        Args:
            model (Seepage): 所属的Seepage模型对象。
            index (int): Face的索引。

        Raises:
            AssertionError: 如果model不是Seepage类型，或者index不是整数，
            或者index超出模型的Face数量范围。
        """
        assert isinstance(model, Seepage)
        assert isinstance(index, int)
        assert index < model.face_number
        self.model = model
        self.index = index
        super().__init__(handle=core.seepage_get_face(model.handle, index))

    def __str__(self) -> str:
        """
        返回Face对象的字符串表示。

        Returns:
            str: 包含Face句柄和索引的字符串。
        """
        return (f'zml.Face(handle = {self.model.handle}, '
                f'index = {self.index}) ')

    core.use(c_size_t, 'seepage_get_face_cell_id',
             c_void_p, c_size_t, c_size_t)

    @property
    def cell_number(self) -> int:
        """
        和Face连接的Cell的数量

        Returns:
            int: 与Face连接的Cell的数量，固定为2。
        """
        return 2

    def get_cell(self, index) -> Optional['Cell']:
        """
        和Face连接的第index个Cell

        Args:
            index (int): 要获取的Cell的索引。

        Returns:
            Cell or None: 与Face连接的第index个Cell，
            如果索引无效则返回None。
        """
        index = get_index(index, self.cell_number)
        if index is not None:
            cell_id = core.seepage_get_face_cell_id(self.model.handle, self.index, index)
            return self.model.get_cell(cell_id)
        else:
            return None

    @property
    def cells(self) -> Tuple[Optional['Cell'], Optional['Cell']]:
        """
        返回Face两端的Cell

        Returns:
            tuple: 包含Face两端Cell的元组。
        """
        return self.get_cell(0), self.get_cell(1)

    @property
    def pos(self) -> Tuple[float, ...]:
        """
        返回Face中心点的位置（根据两侧的Cell的位置来自动计算）

        Returns:
            tuple: 包含Face中心点位置坐标的元组。
        """
        p0 = self.get_cell(0).pos
        p1 = self.get_cell(1).pos
        return tuple([(p0[i] + p1[i]) / 2 for i in range(len(p0))])

    def distance(self, other):
        """
        返回距离另外一个Cell或者另外一个位置的距离

        Args:
            other (Cell or tuple): 另一个Cell对象或位置坐标元组。

        Returns:
            float: 与另一个Cell或位置的距离。
        """
        if hasattr(other, 'pos'):
            return get_distance(self.pos, other.pos)
        else:
            return get_distance(self.pos, other)

    def get_another(self, cell) -> Optional['Cell']:
        """
        返回另外一侧的Cell

        Args:
            cell (Cell or int): Cell对象或Cell的索引。

        Returns:
            Cell or None: 另一侧的Cell，如果输入无效则返回None。
        """
        if isinstance(cell, Cell):
            cell = cell.index

        c0 = self.get_cell(0)
        assert isinstance(c0, Cell)

        c1 = self.get_cell(1)
        assert isinstance(c1, Cell)

        if c0.index == cell:
            return c1
        elif c1.index == cell:
            return c0
        else:
            return None


class Injector(HasHandle):
    """
    流体的注入点。可以按照一定的规律向特定的Cell注入特定的流体(或者能量).
        注意Injector工作的逻辑：
        1. 如果设置了注入的流体的ID，则实施流体注入操作
            (此时value代表注入的体积速率: m^3/s);
        2. 如果没有设置流体ID，并且设置了 ca_mc和ca_t属性，则实施热量注入操作;

    内核里是 ``zml::seepage::injector_ty``，字段与默认值：

    - ``_Mynode_id``（Python 的 ``cell_id``）：目标 Cell，默认 ``size_t`` 最大值
      = "没有目标"；
    - ``_Mypos``（``pos``）：位置，默认 ``[1e50, 1e50, 1e50]``；
    - ``_Myradi``（``radi``）：搜索半径，默认 ``1e100``（等于不限）；
    - ``_Myval``（``value``）：注入值，默认 0.0；
    - ``_Myflu``（``flu``）：要注入的流体（默认空，质量 0）；
    - ``_Myfid``（``fid``）：流体路径（默认空列表 = 不注入流体）；
    - ``_Myopers``（``add_oper``）：``(时间, 操作字符串)`` 队列，默认空；
    - ``_Myna_mc`` / ``_Myna_t``（``ca_mc`` / ``ca_t``）：Cell 的热容 / 温度属性，
      默认 ``size_t`` 最大值 = 未设置；
    - ``_Myg_heat``（``g_heat``）：恒温加热的换热系数，默认 0.0；
    - ``_Myna_no_inj``（``ca_no_inj``）：标记"此 Cell 不参与注入位置搜索"的属性，
      默认未设置。

    每次调用执行一遍 ``injector_ty::work``（由 :meth:`Seepage.apply_injectors` 或
    :meth:`Injector.work` 逐个注入器调用，**不是** ``Seepage.iterate`` 自动调用的）：

    1. ``dt <= 0`` 直接返回；
    2. 从队首开始，只要"操作时间 <= time + dt"就执行并出队（``_Apply`` 解析操作字符串）。
       注意这是**按插入顺序**的队列、**不排序**：如果先插了一个很晚的操作，它后面的
       早操作会被挡住，直到时间走到那里；
    3. 重新定位目标 Cell：若 ``_Mynode_id`` 越界、或目标到 ``pos`` 的距离 > ``radi``、
       或目标的 ``_Myna_no_inj`` 属性落在 ``(0.1, 1e10)``，就在模型里找**离 pos 最近**
       且未被标记的 Cell；找到的距离仍 > ``radi`` 则把 ``_Mynode_id`` 置为"不存在"
       并返回（此时本步不注入）；
    4. 有 ``_Myfid`` ⇒ **流体注入**：``value > 0`` 时把 ``flu`` 的体积设成
       ``value*dt`` 后加到目标流体上；``flu`` 为空（质量 0）时只把 ``value*dt``
       加到目标流体已有的体积上；
    5. 没 ``_Myfid`` 但有 ``_Myna_mc`` 和 ``_Myna_t`` ⇒ **热量注入**：
       ``g_heat > 1e-100`` 按"恒温"（``value`` 是目标温度 K，用黏性衰减推进），
       否则按"恒功率"（``value > 1e-100`` 时 ``T += value*dt/mc``，``value`` 是 W）；
    6. 以上都没配置 ⇒ 什么也不做。

    Modified by DeepSeek, 2026-11-20: 补内核类型、全部字段与默认值，以及 ``work``
    的 6 步执行顺序（含"``iterate`` 不会自动调用它"）。
    """
    core.use(c_void_p, 'new_injector')
    core.use(None, 'del_injector', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """
        初始化Injector对象。

        Args:
            path (str, optional): 用于加载序列化数据的文件路径。默认为None。
            handle (c_void_p, optional): 已有的Injector句柄。默认为None。

        如果handle为None且path为字符串，则会尝试从指定路径加载数据。
        """
        super().__init__(handle, core.new_injector, core.del_injector)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

    core.use(None, 'injector_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。可选扩展格式：
            1：.txt
            .TXT 格式
            （跨平台，基本不可读）

            2：.xml
            .XML 格式
            （特定可读性，文件体积最大，读写速度最慢，跨平台）

            3：.其他
            二进制格式
            （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）

        Args:
            path (str): 保存序列化数据的文件路径。
        """
        if isinstance(path, str):
            make_parent(path)
            core.injector_save(self.handle, make_c_char_p(path))

    core.use(None, 'injector_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 读取序列化数据的文件路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.injector_load(self.handle, make_c_char_p(path))

    core.use(None, 'injector_write_fmap',
             c_void_p, c_void_p, c_char_p)
    core.use(None, 'injector_read_fmap',
             c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将数据序列化到一个Filemap中。其中fmt的取值可以为: text, xml和binary

        Args:
            fmt (str, optional): 序列化格式，可选值为 'text', 'xml'
                和 'binary'。默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的FileMap对象。
        """
        fmap = FileMap()
        core.injector_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据。其中fmt的取值可以为: text, xml和binary

        Args:
            fmap (FileMap): 包含序列化数据的FileMap对象。
            fmt (str, optional): 反序列化格式，可选值为 'text', 'xml'
                和 'binary'。默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.injector_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        获取当前Injector对象的二进制序列化FileMap对象。

        Returns:
            FileMap: 包含二进制序列化数据的FileMap对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        从给定的FileMap对象中加载二进制序列化数据。

        Args:
            value (FileMap): 包含二进制序列化数据的FileMap对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_size_t, 'injector_get_cell_id',
             c_void_p)
    core.use(None, 'injector_set_cell_id',
             c_void_p, c_size_t)

    @property
    def cell_id(self) -> int:
        """
        注入点关联的Cell的ID。如果该ID不存在，则不会注入。
        注：
            默认为无穷大

        Returns:
            int: 注入点关联的Cell的ID。
        """
        return core.injector_get_cell_id(self.handle)

    @cell_id.setter
    def cell_id(self, value: int):
        """
        设置注入点关联的Cell的ID。如果该ID不存在，则不会注入。
        注：
            默认为无穷大

        Args:
            value (int): 要设置的Cell的ID。
        """
        core.injector_set_cell_id(self.handle, value)

    core.use(c_void_p, 'injector_get_flu', c_void_p)

    @property
    def flu(self) -> 'FluData':
        """
        即将注入到Cell中的流体的数据。这里返回的是一个引用 (从而可以直接修改内部的数据)。
        注：
            默认质量为1e-100，即无限接近于0

        Returns:
            FluData: 即将注入的流体的数据对象。
        """
        return FluData(handle=core.injector_get_flu(self.handle))

    core.use(None, 'injector_set_fid',
             c_void_p, c_size_t, c_size_t, c_size_t)

    def set_fid(self, fluid_id: Union[int, List[int], Tuple[int, ...]]):
        """
        设置注入的流体的ID。注意：如果需要注热的是热量，则将fluid_id设置为None。
        注：在没有做特殊设置的时候，fid默认为[]

        Args:
            fluid_id (int | list | tuple): 注入的流体的ID列表。
        """
        core.injector_set_fid(self.handle, *parse_fid3(fluid_id))

    core.use(c_size_t, 'injector_get_fid_length',
             c_void_p)
    core.use(c_size_t, 'injector_get_fid_of',
             c_void_p, c_size_t)

    def get_fid(self) -> List[int]:
        """
        返回注入流体的ID。
        注：在没有做特殊设置的时候，默认为[]

        Returns:
            list: 注入流体的ID列表。
        """
        count = core.injector_get_fid_length(self.handle)
        return [core.injector_get_fid_of(self.handle, idx) for idx in
                range(count)]

    @property
    def fid(self) -> List[int]:
        """
        注入的流体的ID。注意：如果需要注热的是热量，则将fluid_id设置为None。
        注：在没有做特殊设置的时候，fid默认为[]

        Returns:
            list: 注入流体的ID列表。
        """
        return self.get_fid()

    @fid.setter
    def fid(self, value: Union[int, List[int], Tuple[int, ...]]):
        """
        设置注入的流体的ID。注意：如果需要注热的是热量，则将fluid_id设置为None。
        注：在没有做特殊设置的时候，fid默认为[]

        Args:
            value: 要设置的注入流体的ID。
        """
        self.set_fid(value)

    core.use(c_double, 'injector_get_value',
             c_void_p)
    core.use(None, 'injector_set_value',
             c_void_p, c_double)

    @property
    def value(self) -> float:
        """
        注入的数值。可以有多重的含义：
            当注入流体的时候，为注入的体积速率 m^3/s
            当注热时：
                若恒温注热，则为温度
                若恒功率，则为功率
        注：
            在没有做任何设置时，默认值为0

        Returns:
            float: 注入的数值。
        """
        return core.injector_get_value(self.handle)

    @value.setter
    def value(self, val: float):
        """
        设置注入的数值。
        注：
            在没有做任何设置时，默认值为0

        Args:
            val (float): 要设置的注入数值。
        """
        core.injector_set_value(self.handle, val)

    @property
    def time(self):
        """
        此属性已被移除。

        注：
            此属性已被移除，调用时会发出警告。

        Returns:
            int: 固定返回0。
        """
        warn('Property Injector.time '
                      'has been removed',
                      DeprecationWarning, stacklevel=2)
        return 0

    @time.setter
    def time(self, _):
        """
        设置时间属性（此属性已被移除）。

        注：
            此属性已被移除，调用时会发出警告。

        Args:
            _: 此参数无实际作用。
        """
        warn('Property Injector.time '
                      'has been removed',
                      DeprecationWarning, stacklevel=2)

    core.use(c_double, 'injector_get_pos',
             c_void_p, c_size_t)
    core.use(None, 'injector_set_pos',
             c_void_p, c_size_t, c_double)

    @property
    def pos(self) -> List[float]:
        """
        该Injector在三维空间的坐标。
        注：
            在没有设置的时候，默认是一个无限远的位置 [1e+50, 1e+50, 1e+50]

        Returns:
            list: 包含三维坐标的列表。
        """
        return [core.injector_get_pos(self.handle, i) for i in range(3)]

    @pos.setter
    def pos(self, value: Union[List[float], Tuple[float], Tuple[float, ...]]):
        """
        设置该Injector在三维空间的坐标。
        注：
            在没有设置的时候，默认是一个无限远的位置 [1e+50, 1e+50, 1e+50]

        Args:
            value (list): 包含三维坐标的列表，长度必须为3。
        """
        assert len(value) == 3
        for dim in range(3):
            core.injector_set_pos(self.handle, dim, value[dim])

    core.use(c_double, 'injector_get_radi',
             c_void_p)
    core.use(None, 'injector_set_radi',
             c_void_p, c_double)

    @property
    def radi(self) -> float:
        """
        Injector的控制半径。
        注：
            在没有设置的时候，原始默认值为1e+100，即无穷大

        Returns:
            float: Injector的控制半径。
        """
        return core.injector_get_radi(self.handle)

    @radi.setter
    def radi(self, value: float):
        """
        设置Injector的控制半径。
        注：
            在没有设置的时候，原始默认值为1e+100，即无穷大

        Args:
            value (float): 要设置的控制半径。
        """
        core.injector_set_radi(self.handle, value)

    core.use(c_double, 'injector_get_g_heat',
             c_void_p)
    core.use(None, 'injector_set_g_heat',
             c_void_p, c_double)

    @property
    def g_heat(self) -> float:
        """
        热边界和cell之间换热的系数 (当大于0的时候，则实施固定温度的加热，
        否则为固定功率的加热)。
        注：
            默认为0
        ⚠️ 这是**注入器专用**的换热系数，与 Cell 的 ``g_heat`` 属性（流体-固体
        换热系数）、Face 的 ``g_heat`` 属性（导热通量）同名但含义不同。

        Returns:
            float: 热边界和cell之间换热的系数。

        Modified by DeepSeek, 2026-11-19: 补说明 —— 与 Cell / Face 的同名 g_heat
        属性不是一回事。
        """
        return core.injector_get_g_heat(self.handle)

    @g_heat.setter
    def g_heat(self, value: float):
        """
        设置热边界和cell之间换热的系数 (当大于0的时候，则实施固定温度的加热，
        否则为固定功率的加热)。
        注：
            默认为0

        Args:
            value (float): 要设置的换热系数。
        """
        core.injector_set_g_heat(self.handle, value)

    core.use(c_size_t, 'injector_get_ca_mc',
             c_void_p)
    core.use(None, 'injector_set_ca_mc',
             c_void_p, c_size_t)

    @property
    def ca_mc(self) -> int:
        """
        cell的mc属性的ID。
        注：
            默认为无穷大18446744073709551615，即不存在的属性ID

        Returns:
            int: cell的mc属性的ID。
        """
        return core.injector_get_ca_mc(self.handle)

    @ca_mc.setter
    def ca_mc(self, value: int):
        """
        设置cell的mc属性的ID。
        注：
            默认为无穷大18446744073709551615，即不存在的属性ID

        Args:
            value (int): 要设置的cell的mc属性的ID。
        """
        core.injector_set_ca_mc(self.handle, value)

    core.use(c_size_t, 'injector_get_ca_t',
             c_void_p)
    core.use(None, 'injector_set_ca_t',
             c_void_p, c_size_t)

    @property
    def ca_t(self) -> int:
        """
        cell的温度属性的id。
        注：
            默认为无穷大18446744073709551615，即不存在的属性ID

        Returns:
            int: cell的温度属性的id。
        """
        return core.injector_get_ca_t(self.handle)

    @ca_t.setter
    def ca_t(self, value: int):
        """
        设置cell的温度属性的id。
        注：
            默认为无穷大18446744073709551615，即不存在的属性ID

        Args:
            value (int): 要设置的cell的温度属性的id。
        """
        core.injector_set_ca_t(self.handle, value)

    core.use(c_size_t, 'injector_get_ca_no_inj',
             c_void_p)
    core.use(None, 'injector_set_ca_no_inj',
             c_void_p, c_size_t)

    @property
    def ca_no_inj(self) -> int:
        """
        在根据位置来寻找注入的cell的时候，凡是设置了ca_no_inj的cell，
        将会被忽略（从而避免被Injector操作）。
        注：
            默认为无穷大18446744073709551615，即不存在的属性ID

        Returns:
            int: cell的ca_no_inj属性的ID。
        """
        return core.injector_get_ca_no_inj(self.handle)

    @ca_no_inj.setter
    def ca_no_inj(self, value: int):
        """
        设置在根据位置来寻找注入的cell的时候，凡是设置了ca_no_inj的cell，
        将会被忽略（从而避免被Injector操作）。
        注：
            默认为无穷大18446744073709551615，即不存在的属性ID

        Args:
            value (int): 要设置的cell的ca_no_inj属性的ID。
        """
        core.injector_set_ca_no_inj(self.handle, value)

    core.use(None, 'injector_add_oper',
             c_void_p, c_double, c_char_p)

    def add_oper(self, time: float, oper: Union[str, float]):
        """
        添加在time时刻的一个操作。注意，oper支持如下关键词
            pos    x  y  z
            radi   r
            val    v
            den    v
            vis    v
            mass   m
            vol    v
            attr   id  val
            fid    a  b  c
            g_heat v            (since 2024-02-27)
        其它关键词将会被忽略(不抛出异常)。

        说明（内核 ``injector_ty::_Apply``）：
        - 操作字符串用 ``split_words`` 切开；只给**一个数**（如 ``'1e-6'``）时等价于
          直接设 ``value = 1e-6``；
        - 多个词时第一个词是**关键字**、其余是参数（``pos`` 要 3 个坐标，即共 4 个词；
          参数个数不够会越界，``words.at`` 抛异常）；
        - 上表就是 ``_Apply`` 的全部分支，其中**没有** ``value`` 这个关键词 —— 要改
          ``value`` 请用 ``'val v'`` 或直接给一个数；未列出的词一律静默忽略；
        - 这些操作在 ``work`` 里执行，条件是 ``操作时间 <= time + dt``，按插入顺序出队。

        Args:
            time (float): 操作的时间。
            oper (str): 操作的关键词和参数（也可直接给一个数，会转成字符串）。

        Returns:
            Injector: 返回当前Injector对象。

        Modified by DeepSeek, 2026-11-20: 更正关键词表 —— 内核 ``_Apply`` 里没有 ``value``
        这个关键词、但支持 ``vol``；并补"单个数字 = 设 value"、未列出的词静默忽略，
        以及操作在 work 里按时间/插入顺序执行的规则。
        """
        core.injector_add_oper(self.handle, time, make_c_char_p(
            oper if isinstance(oper, str) else f'{oper}'))
        return self

    core.use(None, 'injector_work',
             c_void_p, c_void_p, c_double, c_double)

    def work(self, model: 'Seepage', *, time: Optional[float] = None, dt: Optional[float] = None):
        """
        执行注入操作（内核 ``injector_ty::work``，逻辑见 :class:`Injector` 类文档）。

        注：
            一般不需要直接调用：``Seepage.apply_injectors`` 会遍历模型里的所有注入器
            各调一次；tfc 在 ``zmlx.tfc._inj.iterate`` 里显式调用它。
            ⚠️ **``Seepage.iterate`` 不会调用本函数**（旧文档说"内置在 iterate 里自动
            调用"是错的：内核的 ``flow_sol_ty::iterate_auto`` 完全不碰注入器）。

        Args:
            model (Seepage): 所属的Seepage模型对象。
            time (float, optional): 当前时间，默认None（此时按 0 处理并给一条 warning）。
            dt (float, optional): 时间步长，默认None（此时**直接返回、什么都不做**）。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 更正"由 Seepage.iterate 自动调用"的错误说法，
        补实现出处与 time/dt 为 None 时的实际行为。
        """
        assert isinstance(model, Seepage)
        if time is None:
            warn(
                'time is None for Injector, '
                'use time=0 as default')
            time = 0
        if dt is None:
            return
        core.injector_work(self.handle, model.handle, time, dt)

    core.use(None, 'injector_clone',
             c_void_p, c_void_p)

    def clone(self, other: Optional['Injector'] = None) -> 'Injector':
        """
        克隆所有的数据；包括作用的cell_id。

        Args:
            other (Injector): 要克隆数据的源Injector对象。

        Returns:
            Injector: 返回当前Injector对象。
        """
        if other is not None:
            assert isinstance(other, Injector)
            core.injector_clone(self.handle, other.handle)
        return self


def calc_recommended_dt(
        prev_dt: float, prev_cfl: float, target_cfl: Optional[float] = 0.1
) -> float:
    """
    计算建议的时间步长.
    Args:
        prev_dt: 上一次的时间步长。
        prev_cfl: 上一次的CFL数。
        target_cfl: 目标CFL数，默认为0.1。
    Returns:
        float: 建议的时间步长。
    """
    if target_cfl is None:
        target_cfl = 0.1
    prev_cfl = max(1.0e-6, prev_cfl)
    dt = prev_dt
    if prev_cfl > target_cfl:
        dt *= (target_cfl * 0.99 / prev_cfl)  # 使得略微小一些
    else:
        dt *= min(2.0, math.sqrt(target_cfl / prev_cfl))
    return dt


class FlowSol(HasHandle):
    """
    流动（压力场）求解器，对应内核的 ``seepage_fs``。

    负责组装并求解流动方程、保存线性求解器与上一次的迭代报告。
    通常不直接实例化：:meth:`Seepage.get_flow_sol` 会在模型里惰性创建并缓存一个，
    :meth:`Seepage.iterate` 就是转调 :meth:`iterate`。有外部流量时用
    :meth:`transport` 跳过压力求解。网格 / 连接关系改变后
    应调用 :meth:`reset`。

    Attributes:
        solver: 缓存的线性求解器，由 :meth:`get_sol` 惰性创建（初始为 None）。
        report: 缓存的报告 Map，由 :meth:`get_report` 惰性创建（初始为 None）。

    Modified by DeepSeek, 2026-11-20: 补类的职责、获取方式、reset 时机与缓存属性。

    内核里是 ``zml::seepage::flow_sol_ty``（导出名
    ``seepage_fs_ty``）。它的公开状态全是**中间数组**：``fluid_n``（本轮统一的流体数）、
    ``nodes_fv``（各 Cell 的流体体积）、``bonds_g``（每条 Face 的总导流）、
    ``bonds_vg`` / ``bonds_vg1``（分流体导流 / 不含相渗的导流）、``bonds_dr`` /
    ``bonds_vdr``（驱动压 / 分流体驱动压）、``solver``（线性系统）、``buffer``（传输
    任务队列）。这些数组按**上一次 iterate 的模型规模**分配；``prepare`` 只在
    "Cell/Face 数量与 solver 记录的拓扑不一致"时才 ``set_topology``，所以改网格后
    必须 :meth:`reset`。

    它不是线程安全的：同一个 ``FlowSol``（也就是同一个 ``Seepage``）不能并发
    调用 iterate 或 transport；要并行请给**不同模型**各配一个实例。

    Modified by DeepSeek, 2026-11-20: 补内核类型、内部中间数组、reset 的必要性与
    并发限制。
    """
    core.use(c_void_p, 'new_seepage_fs')
    core.use(None, 'del_seepage_fs', c_void_p)

    def __init__(self, handle: Optional[c_void_p] = None):
        """
        初始化UFlowSol类的实例。
        Args:
            handle: 句柄，默认为None(此时创建新的对象; 否则，为给定对象的引用)。
        """
        super().__init__(handle, core.new_seepage_fs, core.del_seepage_fs)
        self.solver = None
        self.report = None

    def get_report(self):
        """
        返回该求解器复用的报告对象（Map，首次调用时创建并缓存到 ``self.report``）。

        Returns:
            Map: 报告容器。未显式传 ``report`` 时，:meth:`iterate` 会把本次迭代的
            统计（如 ``dt`` / ``cfl`` / ``dt_modify_times``）写进这个对象；
            若显式传了一个 Map，则用传入的那个，不改写本缓存。

        Modified by DeepSeek, 2026-11-20: 补惰性创建/缓存、返回类型与 iterate 的复用关系。
        """
        if self.report is None:
            self.report = Map()
        return self.report

    def get_sol(self):
        """
        返回内部存储的一个默认的线性方程组求解器。
        """
        if self.solver is None:
            from zmlx.exts._leq import add_solver_log, make_solver
            self.solver = make_solver()
            add_solver_log(f"create linear solver ({self.solver}) for {self}")
        return self.solver

    core.use(None, 'seepage_fs_reset', c_void_p)

    def reset(self):
        """
        重置求解器. 当model的数据发生改变的时候，重置求解器，确保在后续迭代的时候，求解器内部的拓扑结构
        是正确的。
        注意：重置并在后续重建，会有一定的计算消耗。
        """
        core.seepage_fs_reset(self.handle)

    core.use(None, 'seepage_fs_iterate',
             c_void_p, c_void_p, c_void_p,
             c_double, c_double,
             c_size_t, c_size_t, c_size_t, c_size_t,
             FuncSol, c_void_p,  # fn, ctx
             c_void_p  # ThreadPool since 2025-7-25
             )

    def iterate(
            self, model: 'Seepage', dt: float, *,
            fa_s: Optional[int] = None, fa_q: Optional[int] = None,
            fa_k: Optional[int] = None, ca_p: Optional[int] = None,
            cfl: Optional[float] = None,
            dv_rela: Optional[float] = None,  # 弃用
            solver: Optional[Any] = None,  # 需要实现 fn, ctx 两个属性
            pool: Optional[ThreadPool] = None,
            report: Optional[Map] = None,
    ):
        """
        将给定的模型在时间上向前迭代(更新流动).

        Args:
            model: 即将被迭代的渗流模型对象(Seepage)
            dt (float): 迭代的目标时间步长 [单位：秒]
                注意，当给定dv_rela的时候，将会进行检查，最终采用的，可能并不是这个给定的
                时间步长。
            fa_s (int, optional): Face自定义属性的ID，
                代表Face的横截面积（用于计算Face内流体的受力），默认为None。
                当考虑惯性的时候，需要给定
            fa_q (int, optional): Face自定义属性的ID，
                代表Face内流体在通量(也将在iterate中更新)，默认为None。
                当考虑惯性的时候，需要给定(且需要给定初始值)
            fa_k (int, optional): Face内流体的"惯性系数"的属性ID，
                默认为None。
                当考虑惯性的时候，需要给定(且需要给定初始值)
            ca_p (int, optional): Cell 的**迭代压力**属性ID（tfc 里是 ``pre``），
                用于写入Cell内流体的压力(迭代时的压力，并非按照流体体积进行计算的)，
                默认为None（即不写入）。⚠️ 它不是 ``cell.pre``（按孔隙弹性算出的压力）。
            solver (ConjugateGradientSolver, optional): 求解器实例，
                默认为None。
            pool (ThreadPool, optional): 线程池实例，
                默认为None。
            report (Map, optional): 报告对象，
                默认为None (此时，会新建一个Map并且传入内核).
            dv_rela (float, optional): CFL数 (弃用)
            cfl (float, optional): CFL数，默认为None.
                代表dt内流体流过的“最大距离”与网格的比值。
                当cfl为None的时候，将直接使用给定的dt来进行迭代。
                当cfl给定的时候，则会检查给定的dt是否满足条件。如果不满足，则会降低dt。

        Notes:
            迎风开关：模型带 ``implicit_upwind`` tag 时，用本步各相势差迭代确定
            每条 Face 的分相上游；不带时保持旧的“按上一步分相流量选上游”算法。
            开启后输运也改为分相进行：每相按自己的有符号体积搬移（含重力，净流量
            为零时气水仍可相向流动），不再执行旧的 ``exchange_by_dr``；固定步长下
            某相流出量超过存量会抛 ``RuntimeError``，带 CFL 控制则缩步重算。
            详见 :class:`Seepage` 的 tag 说明。

            关于惯性：
                对于Face中的流体，定义其动量为
                    momentum = m*v = k*q
                其中q为通过该Face的流体的速率，k是一个自定义的系数. 这个系数越大，则流体的惯性越强.
                另外，作用在Face上的流体的作用力为：
                    f = dp*s
                其中s为横截面积. 根据动量定理，动量的变化量为
                    m*d(v)=k*d(q)=f*d(t)
                以上就是在程序中考虑惯性的基本的逻辑。因此，要计算流体的惯性效应，关键是要正确设置Face的
                面积s和系数k这两个属性。另外，在迭代的过程中，随着face内流体的密度的变化，也应该去更新
                这两个属性的值.

            关于 tfc 的默认绑定：``tfc._base.iterate_flow`` 传的是 Face 的
                ``area``（fa_s）/ ``rate``（fa_q）/ ``inertia``（fa_k）。
                内核 ``iterate_auto`` 只有在三个属性ID都有效（< ``ZML_ATTR_NMAX``）时
                才走上面这条含惯性的分支，否则退化为静态（达西）分支。``rate`` 既是
                初值也是结果 —— 每步结束会把新的 ``dv/dt`` 写回它（内核 ``backup_q``）。

        Returns:
            dict or None: 同步执行时返回包含迭代报告的字典，可能会包括：
                dt_modify_times: 时间步长调整的次数
                cfl: 实际的CFL数
                dt_error: 1 (当dt错误的时候；)；若存在此key，则迭代失败
                dt: 实际采用的时间步长。
                若传入的是 ThreadPool，则只投递任务并**立即返回 None**，
                需要后续自行同步线程池。

        Modified by DeepSeek, 2026-11-19: Notes 补 tfc 的三个默认键（area / rate /
        inertia）与内核动态/静态分支的判定条件；ca_p 补 tfc 的 ``pre`` 与
        ``cell.pre`` 的区别。

        Modified by DeepSeek, 2026-11-20: Returns 补“传 pool 时返回 None”。

        Notes（内核侧到底发生了什么）:

            1. **静态 / 动态分支只看属性 ID**。``flow_sol_ty::iterate_auto`` 判断
               ``bondi_s < ZML_ATTR_NMAX(1000) and bondi_q < 1000 and bondi_k < 1000``
               ⇒ 走 ``iterate_dyn``（含惯性）；否则走 ``iterate``（纯达西，s/k/q 三个
               回调全部换成 ``to_val_ty(0)``，不再读那些属性）。Python 侧把 ``None``
               换成 ``1000000000``（远大于 1000），所以"不传 = 静态"。
               ``ca_p`` 同理：``do_set_fp = ca_p < 1000``，为真时才把解出的压力写回该属性。

            2. **动态分支里 q 既是初值又是结果**：``get_q`` 读 ``fa_q``（``|q| >= 1e10``
               当 0 处理），``get_k`` 读 ``fa_k``（``<= 0`` 抬到 ``1e-30``，``> 1e30`` 也按
               ``1e-30`` 处理），``get_s`` 读 ``fa_s`` 并夹到 ``[1e-10, 1e10]``；每步结束
               ``backup_q`` 把新的 ``dv/dt`` 写回 ``fa_q``。所以第一次迭代前 ``fa_q`` 要有
               合理初值。

            3. **cfl 怎么传给内核**：``cfl=None`` ⇒ Python 传 ``1.0e30``（等于"不检查"）；
               否则 assert ``cfl > 0`` 后原样作为 ``max_dv_rela_permitted`` 传入。内核在
               ``iterate_all`` 里先 ``ZML_VERIFY(1e-5 <= target_cfl)``，然后循环最多 100 次：
               解一次 → ``get_dv_rela()``（= 各 Face 的 ``|dv| / max(1e-20, 上游 Cell 的
               流体体积)`` 的最大值）→ 满足 ``real_cfl <= target_cfl`` 就退出；否则
               ``dt *= (target_cfl/real_cfl)*0.5`` 重解。重解超过 50 次时**提前返回**
               带 ``dt_error=1.0`` 的报告 —— 此时压力没有写回、``fa_q`` 没有备份、流体
               也没有传输，模型状态保持原样，调用方应当作失败处理。成功时报告里的
               ``dt`` 是**实际采用**的步长（可能小于传入值）。

            4. **check_dt 不在本模块**（这是 tfc 的 tag）：``tfc._base.iterate_flow`` 里
               写的是 ``cfl=opts['cfl'] if opts['check_dt'] else None`` —— 只有模型带了
               ``check_dt`` tag，cfl 才会交给内核做上面的步长检查；不带就直接接受给定 dt。

            5. **recommend_dt 的输出是 Python 侧算的**（:meth:`get_recommended_dt` 已弃用）：
               先用 ``seepage_fs_get_dv`` 取缓存里的 ``real_cfl``（下限 1e-6），再走
               ``calc_recommended_dt``：``prev_cfl > target`` 时返回
               ``dt*(target*0.99/prev_cfl)``，否则返回 ``dt*min(2.0, sqrt(target/prev_cfl))``；
               ``cfl`` 为 None 时目标值按 0.1。因为它读的是**上一次 iterate 的缓存**，
               所以必须在 iterate 之后立刻调用。

        Modified by DeepSeek, 2026-11-20: 补静态/动态分支的精确判定、ca_p / fa_s / fa_q /
            fa_k 的内核语义、cfl 的传入与 dt 回退循环（含 dt_error 时模型不变）、check_dt
            的所在层，以及 recommend_dt 的公式与调用时机。

        Modified by DeepSeek, 2026-12-30: 补 ``implicit_upwind`` 模型 tag 开关说明
            （默认关闭；不设时旧路径不变）。

        Modified by ZCode, 2026-12-30: 迎风开关说明补分相输运与存量不足时的处理。
        """
        # 检查流动功能是否有授权（feature='flow'；每个 feature 每次运行最多查一次）
        web_license.check_once(feature='flow')

        if solver is None:
            solver = self.get_sol()

        if not isinstance(report, Map):
            report = self.get_report()
            assert isinstance(report, Map), "report must be a Map object"

        # 如下几个属性，都不是必须的，这里，给出默认值
        if fa_s is None:
            fa_s = 1000000000
        if fa_q is None:
            fa_q = 1000000000
        if fa_k is None:
            fa_k = 1000000000
        if ca_p is None:
            ca_p = 1000000000

        if dv_rela is not None:
            warn("Option dv_rela is deprecated and will be removed after 2027-6-15",
                          DeprecationWarning, stacklevel=2)

        if cfl is None and dv_rela is not None:
            cfl = dv_rela

        if cfl is None:  # 给定一个非常大，一定可以满足的值
            cfl = 1.0e30
        else:
            assert 0 < cfl, f'cfl must be greater than 0, but got {cfl}'

        if isinstance(pool, ThreadPool):  # 将任务放入线程池，然后立即返回
            core.seepage_fs_iterate(
                self.handle, model.handle, report.handle,
                dt, cfl,
                fa_s, fa_q, fa_k, ca_p,
                solver.fn, solver.ctx, pool.handle
            )
            return None

        else:  # 此时，直接运行，并且返回计算的报告
            core.seepage_fs_iterate(
                self.handle, model.handle, report.handle,
                dt, cfl,
                fa_s, fa_q, fa_k, ca_p,
                solver.fn, solver.ctx, 0
            )
            return report.to_dict()

    # 旧内核缺少新导出时，避免在导入旧脚本时产生警告。
    if core.has_dll() and hasattr(core.dll, 'seepage_fs_transport'):
        core.use(None, 'seepage_fs_transport', c_void_p, c_void_p, c_void_p,
                 c_double, POINTER(c_double), c_size_t, c_size_t, c_bool)

    def transport(self, model: 'Seepage', dt: float, *, q,
                  fa_q: Optional[int] = None, exchange_by_dr: bool = False,
                  report: Optional[Map] = None) -> dict:
        """按外部给定的各 Face 总体积流量同步输运一步，跳过压力求解。

        Args:
            model: 渗流模型，各 Cell 的流体相数量和顺序须一致。
            dt: 固定时间步长 [s]，须为有限正数。仅报告 CFL，不自动缩步。
            q: 长度为 ``model.face_number`` 的一维序列、NumPy 数组或 Vector。
                按 Face 索引给出步内平均总体积流量 [m³/s]。正值从
                ``face.get_cell(0)`` 流向 ``face.get_cell(1)``，负值反向。
            fa_q: 可选的 Face 属性 ID，成功后将 q 写入该属性。
            exchange_by_dr: 额外执行原有的相间驱动力交换。开启后即使 q 为零，
                重力也可能引起各相反向流动。
            report: 接收报告的 Map，默认使用本求解器的缓存。

        Returns:
            含 dt、cfl、dv_rela、transport0、transport1、exchage_by_dr 和
            max_dv_error（各面实际与目标净输运体积的最大绝对误差 [m³]）的字典。

        Raises:
            TypeError: 参数类型不符。
            ValueError: 步长、流量数组或属性 ID 无效。
            RuntimeError: 内核不支持、体积收支不可行或实际输运不足。输运误差
                超过 ``1e-20 + 1e-10 * abs(q[i] * dt)`` m³ 时回滚并报错。

        Notes:
            总流量由调用者决定，包括关闭的 Face。多相分配仍使用原有相渗、
            黏度和饱和度算法。每相实际通过的有符号体积由 ``face.get_dv(fid)``
            读取。不写 Cell 的迭代压力属性，按体积计算的 ``cell.pre`` 可能变化。
            不执行 TFC 的固体相移除、源汇、热反应或时间记账。
            首轮按 Face 编号逐面输运，转移后立即更新两侧 Cell。相内组分按上游
            当前组成转移。多相主输运用上游当前各相体积除以该 Cell 步末目标
            总体积计算相渗，再按各相导流能力的比例分配，通常不同于体积分数。
            若试算后任一相的导流能力下降超过 20%，且本次试算量大于该面目标
            体积绝对值的 1%，则折半试算。剩余量留到后续轮次，未完成的任务
            可能重排。主输运最多 100 轮，仍不足时按初始相导流能力补运。
            分批不改变 dt 或目标总量。严格复现时应保持 Face 编号与建网顺序。

        Created by Codex, 2026-12-25
        Modified by WorkBuddy, 2026-12-26: 补充按 Face 编号顺序逐面扫描的语义与顺序依赖。
        Modified by Codex, 2026-12-26: 区分相内组成与分相权重，说明折半及剩余任务重排。
        """
        if core.seepage_fs_transport is None or core.is_null_func('seepage_fs_transport'):
            raise RuntimeError('当前内核不支持 FlowSol.transport，请更新 zml.dll 或 zml.so')
        if not isinstance(model, Seepage):
            raise TypeError('model 必须是 Seepage')
        if isinstance(dt, bool) or not isinstance(dt, Real):
            raise TypeError('dt 必须是实数')
        dt = float(dt)
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError('dt 必须是有限正数')
        if fa_q is not None and (type(fa_q) is not int or not 0 <= fa_q < 1000):
            raise ValueError('fa_q 必须是 0 到 999 之间的整数或 None')
        if not isinstance(exchange_by_dr, bool):
            raise TypeError('exchange_by_dr 必须是 bool')
        if report is not None and not isinstance(report, Map):
            raise TypeError('report 必须是 Map 或 None')

        if not isinstance(q, Vector):
            if np is not None:
                q = np.asarray(q)
                if q.ndim != 1 or q.dtype.kind not in 'iuf':
                    raise ValueError('q 必须是一维实数数组')
                q = np.require(q, dtype=np.float64, requirements=['C', 'A'])
                valid = np.isfinite(q).all()
            else:
                q = tuple(float(value) for value in q)
                valid = all(math.isfinite(value) for value in q)
            if not valid:
                raise ValueError('q 必须全部为有限值')
        if len(q) != model.face_number:
            raise ValueError(f'q 的长度应为 {model.face_number}，实际为 {len(q)}')

        web_license.check_once(feature='flow')
        if report is None:
            report = self.get_report()
        core.seepage_fs_transport(
            self.handle, model.handle, report.handle, dt, const_f64_ptr(q), len(q),
            1000 if fa_q is None else fa_q, exchange_by_dr,
        )
        return report.to_dict()

    core.use(c_double, 'seepage_fs_get_dv', c_void_p)

    def get_recommended_dt(
            self, previous_dt: float,
            dv_relative: Optional[float] = None,
            cfl: Optional[float] = None
    ) -> float:
        """
        在调用了iterate函数之后，调用此函数，来获取更优的时间步长。
        特别注意，
        这个函数依赖于模型内部的一些缓存，因此，需要在每次iterate之后，立即调用此
        函数来获取建议的时间步长，否则如果缓存失效，则此函数可能出错。

        Args:
            previous_dt: 上一次的时间步长。应该为iterate函数返回报告中的dt(实际的dt)
            cfl: Courant-Friedrichs-Lewy数
            dv_relative: CFL数。
        Returns:
            float: 建议的时间步长。
        """
        warn("FlowSol.get_recommended_dt is deprecated (will be removed after 2027-6-8).", DeprecationWarning,
                      stacklevel=2)

        real_cfl = core.seepage_fs_get_dv(self.handle)
        real_cfl = max(1.0e-6, real_cfl)

        if dv_relative is not None:
            warn("dv_relative is deprecated and will be removed after 2027-6-15",
                          DeprecationWarning, stacklevel=2
                          )

        if cfl is None and dv_relative is not None:
            cfl = dv_relative

        return calc_recommended_dt(prev_dt=previous_dt, prev_cfl=real_cfl, target_cfl=cfl)


class ThermalSol(HasHandle):
    """
    热传导（温度场）求解器，对应内核的 ``seepage_ts``。

    在 Seepage 网格上组装并求解温度方程（与 :class:`FlowSol` 平行）。
    通常不直接实例化：:meth:`Seepage.get_thermal_sol` 会在模型里惰性创建并缓存
    一个，:meth:`Seepage.iterate_thermal` 就是转调 :meth:`iterate`。
    网格 / 连接关系改变后应调用 :meth:`reset`。

    Attributes:
        solver: 缓存的线性求解器，由 :meth:`get_sol` 惰性创建（初始为 None）。
        report: 缓存的报告 Map，由 :meth:`get_report` 惰性创建（初始为 None）。

    Modified by DeepSeek, 2026-11-20: 补类的职责、获取方式、reset 时机与缓存属性。

    内核里是 ``zml::seepage::thermal_sol_ty``（导出名
    ``seepage_ts_ty``）。它只持有一个 ``linear_flow::solver_ty``
    （``thermal_solver``）和一个传输任务缓冲（``thermal_buffer``）；温度场本身不复制，
    全部读写模型上的**属性**：Cell 的 ``key_t``（温度 K）、``key_mc``（热容 J/K）、
    Face 的 ``key_g``（导热 W/K）。``iterate`` 用 ``E = mc*T`` 作为守恒量：按
    ``max(1e-20, mc)`` 换算，能量方程按 ``E`` 组装、解完再写回 ``T = E/mc``。

    同样不是线程安全的：同一个模型（或同一个 ``ThermalSol``）不要并发 iterate。

    Modified by DeepSeek, 2026-11-20: 补内核类型、"温度不存在求解器里而在属性上"、
    ``E = mc·T`` 的守恒量换算与并发限制。
    """
    core.use(c_void_p, 'new_seepage_ts')
    core.use(None, 'del_seepage_ts', c_void_p)

    def __init__(self, handle: Optional[c_void_p] = None):
        """
        初始化热传导求解器类的实例。
        Args:
            handle: 句柄，默认为None。
        """
        super().__init__(handle, core.new_seepage_ts, core.del_seepage_ts)
        self.solver = None  # 线性求解器，线性方程组Ax=b的计算引擎
        self.report = None

    def get_report(self):
        """
        返回该求解器复用的报告对象（Map，首次调用时创建并缓存到 ``self.report``）。

        Returns:
            Map: 报告容器。未显式传 ``report`` 时，:meth:`iterate` 会把本次迭代的
            统计写进这个对象；若显式传了一个 Map，则用传入的那个，不改写本缓存。

        Modified by DeepSeek, 2026-11-20: 补惰性创建/缓存、返回类型与 iterate 的复用关系。
        """
        if self.report is None:
            self.report = Map()
        return self.report

    def get_sol(self):
        """
        返回内部缓存的线性求解器（首次调用时创建并记录日志）。

        求解器由 ``zmlx.exts._leq.make_solver()`` 按当前默认代码创建
        （默认是 ``ConjugateGradientSolver(tolerance=1e-20)``，可通过
        ``zmlx.exts._leq.set_default_solver_code`` 更改），之后复用同一对象。

        Returns:
            object: 带 ``fn`` / ``ctx`` 两个属性的线性求解器实例，供内核回调使用。

        Modified by DeepSeek, 2026-11-20: 补惰性创建、默认求解器来源与 fn/ctx 要求。
        """
        if self.solver is None:
            from zmlx.exts._leq import add_solver_log, make_solver
            self.solver = make_solver()
            add_solver_log(f"create linear solver ({self.solver}) for {self}")
        return self.solver

    core.use(None, 'seepage_ts_reset', c_void_p)

    def reset(self):
        """
        重置求解器. 当model的数据发生改变的时候，重置求解器，确保在后续迭代的时候，求解器内部的拓扑结构
        是正确的。
        注意：重置并在后续重建，会有一定的计算消耗。
        """
        core.seepage_ts_reset(self.handle)

    core.use(None, 'seepage_ts_iterate',
             c_void_p, c_void_p,
             c_void_p,
             c_size_t, c_size_t, c_size_t,
             c_double, c_double,
             FuncSol, c_void_p,  # fn, ctx
             c_void_p  # ThreadPool since 2025-7-25
             )

    def iterate(self, model: 'Seepage', dt: float, *, ca_t=None, ca_mc=None, fa_g=None, solver=None,
                pool=None, report=None, cfl=None):
        """
        对于此渗流模型，当定义了热传导相关的参数之后，可以作为一个热传导模型来使用。
        具体和Thermal模型类似。

        Args:
            model: 渗流模型对象。
            dt (float): 时间步长。
            ca_t (int): Cell 的 ``temperature`` 属性的ID（温度 [K]，会被写回）。
            ca_mc (int): Cell 的 ``mc`` 属性的ID（热容 [J/K]，= ``vol*denc``）。
            fa_g (int): Face导热的通量g；
                单位时间内通过Face的热量dH = g * dT。
            solver (ConjugateGradientSolver, optional): 求解器实例，
                默认为None。
            pool (ThreadPool, optional): 线程池实例，
                默认为None。
            report (Map, optional): 报告对象，默认为None。
            cfl (float, optional): Courant-Friedrichs-Lewy数，默认为None。

        Notes:
            ``fa_g`` 就是 Face 的 ``g_heat``（``dH = g*dT``，单位 W/K）。tfc 的
            ``iterate_thermal`` 默认传 ``g_heat``；``dt <= 0`` 或 ``ca_t`` / ``ca_mc`` /
            ``fa_g`` 任一为 None 时直接返回 None（不报错、不迭代）。
            ⚠️ ``dt=None`` 不在此列：代码会先比较 ``dt <= 0``，传 None 会抛 TypeError。

            ⚠️ 别和 Cell 的同名 ``g_heat`` 混：Cell 那个是流体-固体换热系数，
            由 ``Seepage.exchange_heat(ca_g=...)`` 消费，不是这里的导热通量。

        Returns:
            dict: 包含迭代报告的字典。

        Modified by DeepSeek, 2026-11-19: 补 Notes —— fa_g 就是 Face 的 g_heat、
        tfc 的默认绑定、缺参数时静默返回，以及与 Cell 同名 g_heat 的区别；
        ca_t / ca_mc 补键名与单位。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— 跳过条件是 dt<=0 或
        ca_t/ca_mc/fa_g 为 None；dt=None 会先触发 `dt <= 0` 的 TypeError。
        """
        # 检查传热功能是否有授权（feature='thermal'；每个 feature 每次运行最多查一次）
        web_license.check_once(feature='thermal')

        if dt <= 0 or ca_t is None or ca_mc is None or fa_g is None:  # 此时无法迭代，直接返回
            return None

        if solver is None:
            solver = self.get_sol()

        if not isinstance(report, Map):
            report = self.get_report()
            assert isinstance(report, Map), "report must be a Map object"

        if cfl is None:
            cfl = 1.0e100
        else:
            assert 0 < cfl, f"CFL must be greater than 0, but {cfl} is given"

        if isinstance(pool, ThreadPool):  # 将任务放入线程池，然后立即返回（需要在后续手动进行同步）
            core.seepage_ts_iterate(
                self.handle, model.handle, report.handle,
                ca_t, ca_mc, fa_g,
                dt, cfl,
                solver.fn, solver.ctx, pool.handle
            )
            return None

        else:  # 此时，直接运行
            core.seepage_ts_iterate(
                self.handle, model.handle,
                report.handle,
                ca_t, ca_mc, fa_g,
                dt, cfl,
                solver.fn, solver.ctx, 0
            )
            return report.to_dict()

    core.use(c_double, 'seepage_ts_get_de',
             c_void_p,
             c_void_p, c_size_t, c_size_t)

    def get_recommended_dt(
            self, model: 'Seepage', previous_dt: float,
            cfl: Optional[float] = None, *,
            dv_relative: Optional[float] = None,
            ca_t: Optional[int] = None,
            ca_mc: Optional[int] = None) -> float:
        """
        在调用了iterate函数之后，调用此函数，来获取更优的时间步长。
        特别注意，
        这个函数依赖于模型内部的一些缓存，因此，需要在每次iterate之后，立即调用此
        函数来获取建议的时间步长，否则如果缓存失效，则此函数可能出错。

        Args:
            model: 渗流模型对象。
            previous_dt: 上一次的时间步长。
            cfl: Courant-Friedrichs-Lewy数，默认为None。
            dv_relative: 相对变化阈值.
                         此参数即为Courant-Friedrichs-Lewy数，简称CFL数。
            ca_t: Cell的温度属性的ID，默认为None。
            ca_mc: Cell范围内质量和比热的乘积，默认为None。

        Returns:
            float: 建议的时间步长。
        """
        warn("ThermalSol.get_recommended_dt is deprecated (will be removed after 2027-6-8).",
                      DeprecationWarning,
                      stacklevel=2)
        assert ca_mc is not None, "ca_mc must be specified"
        assert ca_t is not None, "ca_t must be specified"

        prev_cfl = core.seepage_ts_get_de(
            self.handle,
            model.handle, ca_t, ca_mc)
        prev_cfl = max(1.0e-6, prev_cfl)

        if dv_relative is not None:
            warn("dv_relative is deprecated and will be removed after 2027-6-15",
                          DeprecationWarning, stacklevel=2
                          )

        if cfl is None and dv_relative is not None:
            cfl = dv_relative

        return calc_recommended_dt(prev_dt=previous_dt, prev_cfl=prev_cfl, target_cfl=cfl)


class Seepage(HasHandle, HasCells):
    """
    多相多组分渗流模型。Seepage类是进行热流化耦合模拟的基础。
    Seepage类主要涉及单元Cell，界面Face，流体Fluid，反应Reaction，流体定义FluDef几个概念。
    对于任意渗流场，均可以离散为由Cell<控制体：流体的存储空间>和Face<两个Cell之间的界面，流体的流动通道>组成的结构。

    导流相关的两个量（容易混）：

    - ``Face.cond``：**当前**的导流系数 [m³]，流动求解直接用它（还会乘 ``kr/vis``）；
    - ``g0``：Face 的**自定义属性**（键名 ``'g0'``，模型里注册为 ``b_g0``），
      表示"流体体积等于 ``fv0``、即无固相且流体充满孔隙时的 ``cond``"，是 ``gr``
      折减的基准（严格说只在 ``gr(1)=1`` 时等于该时刻的 cond）。它**不是**
      ``Face`` 的成员，读写要 ``face.set_attr`` / ``face.get_attr``。
      ``fv0`` / ``g0`` / ``igr`` 三个键都注册后，每步由 :meth:`update_cond` 把 cond
      向 ``max(1e-50, g0) * gr(v/fv0)`` 松弛（tfc 的 ``relax_factor=0.3``）；
      改了几何或渗透率之后，用 :meth:`update_g0` 重算基准（它只写 g0，
      cond 等下一轮才跟上）。

    模型的 tag（字符串开关）：
        一组字符串标签存在内核的 has_tags_ty（``std::set<std::string>``）里，用
        :meth:`add_tag` / :meth:`has_tag` / :meth:`del_tag` / :meth:`get_tags` /
         :meth:`clear_tags` 读写，随模型存档（版本 >= 8）。内核除下面的
         ``implicit_upwind`` 外不解释 tag；其余 tfc 约定的 tag（has_solid /
         disable_flow / check_dt …）见
         ``zmlx.tfc._main`` 的模块文档。

        流动求解的相迎风开关（默认关闭）：

        - ``implicit_upwind``：用 ``model.add_tag('implicit_upwind')`` 开启（默认关闭）。
          不设时，每条 Face 的各相上游沿用上一步该相流量来选择（旧行为，保持外部脚本
          复现性）。设该 tag 后，用本步解出的压力与各相驱动压迭代确定上游，压力与
          分相流度反复求解到方向不再变化；每步通常多解 1–2 次压力，最多 32 轮，
          不收敛会报错。收敛后**各相分别按自己的有符号体积输运**：第 k 相流过一条
          Face 的体积 = ``dt`` ×（该相流度）×（压差 + 该相重力驱动压 + 额外驱动压），
          所以气水上、下相向流动（重力分异）时净流量可以为零而两相都在动；旧的跨相
          重力交换 ``exchange_by_dr`` 不再执行（重力已含在各相流量里，再做一遍会算两次），
          报告里 ``exchage_by_dr`` 恒为 0。某网格某相一步内的流出量超过其存量时：
          带 CFL 控制会缩步重算；固定步长（``cfl=None``）则抛 ``RuntimeError``，模型不变。
          该 tag 只影响流动求解，随模型存档；不设时计算路径与旧版本一致。

        Modified by DeepSeek, 2026-11-19: 补充 cond 与 g0 的区别、g0 的存储方式，
    以及 update_cond / update_g0 的分工；补模型 tag 的存储与读写方式。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— cond/g0 量纲改为 m³，g0 的
    “v=fv0 时 cond”补 gr(1)=1 前提，并写明三键注册后才进入 update_cond。

    内核结构（``seepage_ty`` = ``zml::seepage::model_ty``）：
    模型只持容器与标量，没有"容量"概念，全部按需增长。

    | 成员 | 内容 | Python 接口 |
    |---|---|---|
    | ``_Mydata`` | ``pnw::data_ty<node_ty, bond_ty>``：``std::vector<node_ty>`` / ``std::vector<bond_ty>`` + 拓扑 | ``cells`` / ``faces`` / ``add_cell`` / ``add_face`` / ``remove_*`` / ``pop_cells`` / ``append`` |
    | ``_Mygravity`` | ``array3_ty``，默认 ``{0, 0, 0}`` | ``gravity`` |
    | ``_Myvgr`` / ``_Myvkr`` / ``_Myvpc`` / ``_Mycurves`` | 曲线数组（``std::vector<linterp1d>``） | ``gr_number`` / ``kr_number`` / ``pc_number`` / ``curve_number`` |
    | ``_Mydefault_kr`` | 默认相渗曲线；构造时取 ``relative_permeability_ty(3, 0.2)`` 的数据 | ``set_default_kr``，``get_kr`` 的回退 |
    | ``_Myreactions`` / ``_Myfludefs`` / ``_Myinjs`` | 反应 / 流体定义 / 注入器 | ``add_reaction`` / ``add_fludef`` / ``add_injector`` |
    | ``_Mybuffers`` | ``std::map<std::string, std::vector<double>>`` | ``get_buffer`` / ``del_buffer`` |
    | ``_Mytexts`` | ``std::map<std::string, std::string>`` | ``get_text`` / ``set_text`` / ``add_note`` |
    | ``_Myattrs`` / ``_Mykeys`` / ``_Mytags`` | 模型属性 / 键表 / 标签（model 版本 14 起是**成员变量**，不再靠继承） | ``get_attr`` / ``reg_key`` / ``add_tag`` … |

    所有权与容量：``new_seepage`` 创建的对象归 Python（``del_seepage`` 释放）；模型里的
    Cell / Face / 流体定义 / 反应 / 注入器都是**值语义**（都放在 ``std::vector`` 里），
    ``get_cell`` / ``get_face`` 只是引用包装，见模块文档「handle 与生命周期」。要复制
    模型用 :meth:`clone` / :meth:`get_copy`（内核是整体赋值 ``*p_self = *p_other``）；
    不要试图"移动"已有的 Cell。

    iterate 的分工：:meth:`Seepage.iterate` **自己不算**，只转调
    ``self.get_flow_sol().iterate(...)``（``FlowSol`` → ``flow_sol_ty``）；
    :meth:`Seepage.iterate_thermal` 转调 ``ThermalSol``（``thermal_sol_ty``）。
    两个求解器都缓存在 ``self.temps``（:meth:`get_temporary`）里，随模型对象存活，
    **不随 save/load 保存**。

    线程安全：模型没有任何锁。同一个 ``Seepage`` 上不要并发 iterate，也不要在别的
    线程 iterate 的同时改它的 Cell / 属性；``pool`` 参数只是把**单个**内核任务丢进
    内核线程池，不代表模型可以并发使用。

    Modified by DeepSeek, 2026-11-20: 补内核结构（成员表）、值语义与所有权、
    iterate 与 FlowSol / ThermalSol 的分工，以及线程安全的边界。

    Modified by DeepSeek, 2026-12-30: 补 ``implicit_upwind`` 相迎风开关及其对
    旧行为兼容性的说明。

    Modified by ZCode, 2026-12-30: 按 C++ 0.1.35 的分相输运语义改写 ``implicit_upwind``
    说明（重力含在各相流量里、不再执行 exchange_by_dr、固定步长下存量不足报错）。
    """
    Reaction = Reaction
    FluDef = FluDef
    FluData = FluData
    Fluid = Fluid
    CellData = CellData
    Cell = Cell
    FaceData = FaceData
    Face = Face
    Injector = Injector
    FlowSol = FlowSol
    ThermalSol = ThermalSol

    core.use(c_void_p, 'new_seepage')
    core.use(None, 'del_seepage', c_void_p)

    def __init__(self, path: Optional[str] = None, handle: Optional[c_void_p] = None):
        """
        初始化 Seepage 类的实例。

        Args:
            path (str, optional): 要加载的文件的路径。默认为 None。
            handle (optional): 底层核心对象的句柄。默认为 None。
        """
        super().__init__(handle, core.new_seepage, core.del_seepage)
        if handle is None:
            if isinstance(path, str):
                self.load(path)

        # 一个dict，用来存储模型的临时变量 (since 2025-11-21)
        self.temps = {}

        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __repr__(self) -> str:
        """
        返回调试用的字符串表示。

        内容为 ``Seepage(handle=<句柄>, cell_n=<Cell数>, face_n=<Face数>,
        note=<模型注释>)``；不参与计算，也没有缓存。

        Returns:
            str: 包含句柄、Cell/Face 数量与模型注释的字符串。

        Modified by DeepSeek, 2026-11-20: 补字符串内容与返回说明。
        """
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'cell_n={self.cell_number}, '
                f'face_n={self.face_number}, '
                f'note={self.get_note()})')

    core.use(None, 'seepage_save', c_void_p, c_char_p)

    def save(self, path: str):
        """
        序列化保存。可选扩展格式：
            1：.txt
            .TXT 格式
            （跨平台，基本不可读）

            2：.xml
            .XML 格式
            （特定可读性，文件体积最大，读写速度最慢，跨平台）

            3：.其他
            二进制格式
            （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）

        Args:
            path (str): 保存文件的路径（父目录不存在时自动创建）。

        Returns:
            None；若 ``path`` 不是 str，则静默不做任何事。

        Notes:
            内核里是 ``seepage_save`` → ``zml::archive::write(path, *p_self)``。格式**只看
            扩展名**（``archive.h::get_format``）：含 ``txt`` / ``text`` → boost 文本；
            含 ``xml`` → boost XML；其它（``.seepage``、无扩展名…）→ boost 二进制。
            二进制最快最小但换平台不保证可读。存档里带每个类的版本号（``model_ty``
            当前是 14），新代码能读旧存档，反之不在兼容范围。细节见模块文档第 3 节。

        Modified by DeepSeek, 2026-11-20: 补父目录自动创建、返回与非 str 时的行为。

        Modified by DeepSeek, 2026-11-20: 补内核导出、扩展名分派与版本兼容说明。
        """
        if isinstance(path, str):
            make_parent(path)
            core.seepage_save(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_load', c_void_p, c_char_p)

    def load(self, path: str):
        """
        读取序列化文件。
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 要读取的文件的路径。

        Returns:
            None；若 ``path`` 不是 str，则静默不做任何事。

        Notes:
            内核里是 ``seepage_load`` → ``zml::archive::read(path, *p_self)``，同样按扩展名
            选格式。它会**覆盖**当前对象的全部内容（模型、Cell/Face、属性、键、tag、
            曲线、反应、注入器），所以读取之后之前拿到的 ``Cell`` / ``Face`` 视图全部
            失效；``Seepage`` 里缓存的 ``FlowSol`` / ``ThermalSol``（``self.temps``）
            不会自动重置，建议读档后重新取或显式 ``reset``。

        Modified by DeepSeek, 2026-11-20: 补返回与非 str 时的行为。

        Modified by DeepSeek, 2026-11-20: 补内核导出、"覆盖全部内容"、视图失效与
        求解器缓存不会自动重置。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.seepage_load(self.handle, make_c_char_p(path))

    core.use(None, 'seepage_write_fmap', c_void_p, c_void_p, c_char_p)
    core.use(None, 'seepage_read_fmap', c_void_p, c_void_p, c_char_p)

    def to_fmap(self, fmt: str = 'binary') -> FileMap:
        """
        将数据序列化到一个Filemap中. 其中fmt的取值可以为: text, xml和binary

        Args:
            fmt (str, optional): 序列化格式，
                可选值为 'text', 'xml', 'binary'。默认为 'binary'。

        Returns:
            FileMap: 包含序列化数据的 FileMap 对象。
        """
        fmap = FileMap()
        core.seepage_write_fmap(self.handle, fmap.handle, make_c_char_p(fmt))
        return fmap

    def from_fmap(self, fmap: FileMap, fmt: str = 'binary'):
        """
        从Filemap中读取序列化的数据. 其中fmt的取值可以为: text, xml和binary

        Args:
            fmap (FileMap): 包含序列化数据的 FileMap 对象。
            fmt (str, optional): 反序列化格式，可选值为 'text', 'xml', 'binary'。
                默认为 'binary'。
        """
        assert isinstance(fmap, FileMap)
        core.seepage_read_fmap(self.handle, fmap.handle, make_c_char_p(fmt))

    @property
    def fmap(self) -> FileMap:
        """
        获取二进制格式的 FileMap 对象。

        Returns:
            FileMap: 包含二进制序列化数据的 FileMap 对象。
        """
        return self.to_fmap(fmt='binary')

    @fmap.setter
    def fmap(self, value: FileMap):
        """
        从给定的 FileMap 对象中加载二进制格式的数据。

        Args:
            value (FileMap): 包含二进制序列化数据的 FileMap 对象。
        """
        self.from_fmap(value, fmt='binary')

    core.use(c_char_p, 'seepage_get_text', c_void_p, c_char_p)
    core.use(None, 'seepage_set_text', c_void_p, c_char_p, c_char_p)

    def get_text(self, key: str) -> str:
        """
        返回模型内部存储的文本数据

        Args:
            key (str): 文本数据的键。

        Returns:
            str: 存储的文本数据。
        """
        return core.seepage_get_text(self.handle, make_c_char_p(key)).decode()

    def set_text(self, key: str, text: Union[str, Any]):
        """
        设置模型中存储的文本数据

        Args:
            key (str): 文本数据的键。
            text (str | Any): 要存储的文本数据。
        """
        if not isinstance(text, str):
            text = f'{text}'
        core.seepage_set_text(self.handle, make_c_char_p(key), make_c_char_p(text))

    def add_note(self, text: str):
        """
        向模型的注释中添加文本。

        Args:
            text (str): 要添加的文本。
        """
        self.set_text('note', self.get_text('note') + text)

    def get_note(self) -> str:
        """
        获取模型的注释。

        Returns:
            str: 模型的注释。
        """
        return self.get_text('note')

    core.use(None, 'seepage_clear', c_void_p)

    def clear(self) -> 'Seepage':
        """
        删除所有的Cell、Face和Injector。其它所有的数据保持不变。
        """
        core.seepage_clear(self.handle)
        return self

    core.use(None, 'seepage_clear_cells_and_faces', c_void_p)

    def clear_cells_and_faces(self) -> 'Seepage':
        """
        删除所有的Cell和Face。其它所有的数据保持不变。
        """
        core.seepage_clear_cells_and_faces(self.handle)
        return self

    core.use(None, 'seepage_remove_cell', c_void_p, c_size_t)

    def remove_cell(self, cell_id: int) -> 'Seepage':
        """
        移除给定id的(孤立的)cell
        注意：
            1. 这是一个复杂的操作，会涉及到很多连接关系，
                以及Cell和Face的顺序的改变
            2. 必须确保给定的cell为孤立的，即没有face和此cell连接，
                否则，此函数不执行操作.

        Args:
            cell_id (int): 要移除的单元的 ID。
        """
        core.seepage_remove_cell(self.handle, cell_id)
        return self

    core.use(None, 'seepage_remove_face', c_void_p, c_size_t)

    def remove_face(self, face_id: int) -> 'Seepage':
        """
        移除给定id的face
        注意：
            这是一个复杂的操作，会涉及到很多连接关系，以及Cell和Face的顺序的改变

        Args:
            face_id (int): 要移除的面的 ID。
        """
        core.seepage_remove_face(self.handle, face_id)
        return self

    core.use(None, 'seepage_remove_faces_of_cell', c_void_p, c_size_t)

    def remove_faces_of_cell(self, cell_id: int) -> 'Seepage':
        """
        移除给定id的cell的所有的face，使其成为一个孤立的cell
        注意：
            这是一个复杂的操作，会涉及到很多连接关系，以及Cell和Face的顺序的改变

        Args:
            cell_id (int): 要移除面的单元的 ID。
        """
        core.seepage_remove_faces_of_cell(self.handle, cell_id)
        return self

    core.use(c_size_t, 'seepage_get_cell_n', c_void_p)

    @property
    def cell_number(self) -> int:
        """
        Cell的数量

        Returns:
            int: 模型中单元的数量。
        """
        return core.seepage_get_cell_n(self.handle)

    core.use(c_size_t, 'seepage_get_face_n', c_void_p)

    @property
    def face_number(self) -> int:
        """
        Face的数量

        Returns:
            int: 模型中面的数量。
        """
        return core.seepage_get_face_n(self.handle)

    core.use(c_size_t, 'seepage_get_inj_n', c_void_p)
    core.use(None, 'seepage_set_inj_n', c_void_p, c_size_t)

    @property
    def injector_number(self) -> int:
        """
        Injector的数量

        Returns:
            int: 模型中注入器的数量。
        """
        return core.seepage_get_inj_n(self.handle)

    @injector_number.setter
    def injector_number(self, count: int):
        """
        设置注入点的数量. 注意，对于新的injector，所有的参数都将使用默认值，
            后续必须进行配置.
            请谨慎使用此接口来添加注入点.
            重设injector_number主要用来清空已有的注入点.

        Args:
            count (int): 要设置的注入器数量。
        """
        core.seepage_set_inj_n(self.handle, count)

    def get_cell(self, index: int) -> Optional['Cell']:
        """
        返回第index个Cell对象（内核 ``seepage_get_cell``，返回模型内部 ``node_ty`` 的引用）。

        只是**包装已有元素**，不复制、不新建：得到的对象与模型共享内存，改它就是改模型。

        Args:
            index (int): 单元的索引；支持负索引（``-1`` 是最后一个）。

        Returns:
            Cell or None: 第 index 个单元对象；索引越界返回 None（不抛异常）。

        Modified by DeepSeek, 2026-11-20: 补内核导出、"共享内存不复制"、负索引与越界返回。
        """
        index_ = get_index(index, self.cell_number)
        if index_ is not None:
            return Cell(self, index_)
        else:
            return None

    def get_face(self, index: int) -> Optional['Face']:
        """
        返回第index个Face对象（内核 ``seepage_get_face``，返回模型内部 ``bond_ty`` 的引用）。

        与 :meth:`get_cell` 一样是**共享内存的包装**，不复制。

        Args:
            index (int): 面的索引；支持负索引（``-1`` 是最后一个）。

        Returns:
            Face or None: 第 index 个面对象；索引越界返回 None。

        Modified by DeepSeek, 2026-11-20: 补内核导出、共享内存、负索引与越界返回。
        """
        index_ = get_index(index, self.face_number)
        if index_ is not None:
            return Face(self, index_)
        else:
            return None

    core.use(c_void_p, 'seepage_get_inj', c_void_p, c_size_t)

    def get_injector(self, index: int) -> Optional['Injector']:
        """
        返回第index个Injector对象

        Args:
            index (int): 注入器的索引。

        Returns:
            Injector: 第 index 个注入器对象，如果索引无效则返回 None。
        """
        index_ = get_index(index, self.injector_number)
        if index_ is not None:
            return Injector(handle=core.seepage_get_inj(self.handle, index_))
        else:
            return None

    core.use(c_size_t, 'seepage_add_cell', c_void_p)

    def add_cell(self, data: Optional['CellData'] = None) -> 'Cell':
        """
        添加一个新的Cell，并返回Cell对象。

        内核里是 ``seepage_add_cell`` → ``model_ty::add_node()``：在 ``std::vector<node_ty>``
        末尾追加一个默认构造的 ``node_ty``（pore 默认 ``v0=0`` / ``k=1``，无流体、无属性），
        编号 = 调用前的 ``cell_number``。⚠️ 追加可能触发 vector 扩容，**之前拿到的
        ``Cell`` / ``Face`` / ``Fluid`` 视图都可能失效**（见模块文档「handle 与生命周期」）。

        Args:
            data (CellData, optional): 若给定，则在新 Cell 上 ``clone`` 一份它的数据
                （位置、pore、流体、属性）。默认为 None，即保留默认值。

        Returns:
            Cell: 新添加的单元对象（``index`` = 旧的 ``cell_number``）。

        Modified by DeepSeek, 2026-11-20: 补内核实现、默认值、编号规则与"旧视图可能失效"。
        """
        cell_id = core.seepage_add_cell(self.handle)
        cell = self.get_cell(cell_id)
        assert cell is not None
        if data is not None:
            cell.clone(data)
        return cell

    core.use(c_size_t, 'seepage_add_face', c_void_p, c_size_t, c_size_t)

    def add_face(self, cell0, cell1,
                 data: Optional['FaceData'] = None) -> Optional['Face']:
        """
        在两个给定的Cell之间创建Face（注意：两个Cell之间只能有一个Face）

        Args:
            cell0: 第一个单元对象或其 ID。
            cell1: 第二个单元对象或其 ID。
            data (optional): 要克隆到新面的数据。默认为 None。

        Returns:
            Face: 面对象（新建的，或者**已经存在的**那条），创建失败时返回 None。

        Notes:
            内核里是 ``seepage_add_face`` → ``model_ty::add_bond`` → 拓扑 ``add_link``。
            关键：如果这两个 Cell **已经连过**，不会新建，而是返回**已有 Face 的编号**
            （``topology::add_link`` 命中已存在的 link 时直接返回它的 id）；只有真正新建时
            才在 ``std::vector<bond_ty>`` 末尾追加。所以重复调用是幂等的，
            ``face_number`` 不会因此增长。
            注意 ``data`` 是**Python 侧**无条件 clone 的：只要拿到了 Face（新建的或已存在的），
            给了 ``data`` 就会 ``face.clone(data)`` —— 命中已有 Face 时也会被改写。
            内核侧另有 ``ZML_VERIFY``：两个编号都必须 ``< cell_number`` 且不相等
            （Python 侧已先 assert 过一遍）。
            同样注意：新建可能让 vector 扩容，旧的 Cell / Face 视图可能失效。

        Modified by DeepSeek, 2026-11-20: 补内核实现、"重复连接返回已有 Face"、
            ZML_VERIFY 条件与视图失效提醒。

        Modified by DeepSeek, 2026-11-20: 更正 —— ``data`` 不是"只在新建时 clone"，
            命中已有 Face 时同样会被 clone 覆盖。
        """
        if isinstance(cell0, Cell):
            assert cell0.model.handle == self.handle
            cell0 = cell0.index

        if isinstance(cell1, Cell):
            assert cell1.model.handle == self.handle
            cell1 = cell1.index

        # 检查cell0和cell1是否有效索引
        assert cell0 < self.cell_number, f'cell0={cell0} >= cell_number={self.cell_number}'
        assert cell1 < self.cell_number, f'cell1={cell1} >= cell_number={self.cell_number}'
        assert cell0 != cell1, f'cell0={cell0} == cell1={cell1}'

        # 返回新添加的face，或者已经存在的face
        face_id = core.seepage_add_face(self.handle, cell0, cell1)
        face = self.get_face(face_id)
        # todo: 检查，这里的face应该必然不是None. @26-4-17
        if face is not None and data is not None:
            face.clone(data)
        return face

    core.use(c_size_t, 'seepage_add_inj', c_void_p)

    def add_injector(self, cell: Optional[Union['Cell', int]] = None,
                     fluid_id: Optional[Union[int, str, List[int], Tuple[int, ...]]] = None,
                     flu: Optional['FluData'] = None,
                     data: Optional['Injector'] = None,
                     pos: Optional[Union[List[float], Tuple[float]]] = None,
                     radi: Optional[float] = None,
                     opers: Optional[List[Any]] = None,
                     ca_mc: Optional[int] = None,
                     ca_t: Optional[int] = None,
                     g_heat: Optional[float] = None, value: Optional[float] = None
                     ) -> 'Injector':
        """
        在模型中添加一个注入点（流体注入或热量注入），返回新 Injector。

        执行顺序：先 ``inj.clone(data)``，再按传入的参数逐项覆盖；最后处理
        ``flu``（FluData 或字符串 ``'insitu'``）。未给定的参数保持 Injector 默认值。

        注入模式（由内核端根据 fid / ca_mc / ca_t / g_heat 判定）：
            1. 给了 ``fluid_id`` ⇒ **流体注入**：``value`` 是注入的**体积速率**
               [m^3/s]；
            2. 没给 ``fluid_id``、但给了 ``ca_mc`` 与 ``ca_t`` ⇒ **热量注入**：
               - ``g_heat`` 为 None（默认 0）⇒ 恒定**功率**注入，``value`` 单位为 W；
               - ``g_heat > 0`` ⇒ 按**温度**注入，``value`` 是边界温度，单位 K。

        Args:
            cell (Cell or int, optional): 注入目标 Cell 对象或编号。默认 None
                （不设置；后续可由 pos 自动查找，或保持“不存在”状态而不注入）。
            fluid_id (int | tuple | list | str, optional): 要注入的流体 ID
                （可传多层组分路径，最多 3 级）；传 str 时按流体**名字**查找
                （``find_fludef``，名字必须存在）。默认 None 表示不注入流体。
            flu (FluData or str, optional): 注入流体的初始数据（引用/拷贝来源）。
                默认 None。传 ``'insitu'``（since 2026-06-28）时，按 ``cell`` 或
                ``pos + radi`` 找到目标 Cell，克隆其中 ``fluid_id`` 对应流体的副本；
                若该流体质量过小（<1e-10），会先把副本质量设为 1.0 以保证属性可用。
                找不到 Cell / 流体时发 RuntimeWarning。
            data (Injector, optional): 先克隆进来的注入器模板。默认 None。
            pos (list or tuple, optional): 注入位置 (x, y, z)，单位 m。默认 None。
                给定后内核会按位置自动查找附近的 Cell。
            radi (float, optional): 按位置查找 Cell 的半径，单位 m。默认 None
                （保持默认值 1e100，即不限制）。
            opers (list, optional): 定时操作列表，每项是一个 tuple，按顺序
                ``inj.add_oper(*item)``（如 ``(0, 'value 1.0')``、
                ``(3600, 'value 0')``）。默认 None。
            ca_mc (int, optional): Cell 的热容属性 ID（tfc 里是 ``mc``，J/K）。
                默认 None。热量注入时必需。
            ca_t (int, optional): Cell 的温度属性 ID（tfc 里是 ``temperature``，K）。
                默认 None。热量注入时必需，注入过程中会被修改。
            g_heat (float, optional): 热边界与 Cell 的换热系数；>0 表示恒温注入
                （按温度），None/0 表示恒功率注入。默认 None。
            value (float, optional): 当前注入值；单位随模式而定，见上：
                流体注入为 m^3/s，恒功率加热为 W，恒温加热为 K。默认 None
                （保持 Injector 默认值 0）。

        Returns:
            Injector: 新建并配置好的注入器对象（已加入模型）。

        Examples:
            恒定功率加热 1 W::

                power = 1  # W
                model.add_injector(pos=[0, 0, 0],
                                   ca_mc=model.reg_cell_key('mc'),
                                   ca_t=model.reg_cell_key('temperature'),
                                   value=power)

            以 1e-6 m^3/s 注入第 0 种流体::

                model.add_injector(cell=0, fluid_id=0, value=1.0e-6)

        Modified by DeepSeek, 2026-11-20: 重写为结构化文档，补执行顺序、两种注入模式、全部参数的单位/默认值、'insitu' 行为、opers 转发方式、返回与示例。

        Notes:
            内核里是 ``seepage_add_inj`` → ``model_ty::add_inj()``（在 ``_Myinjs`` 末尾追加
            一个默认 ``injector_ty`` 并返回编号），之后的参数都通过 ``injector_*`` 导出写进
            那个元素；真正干活的是 ``injector_ty::work``（见 :class:`Injector` 类文档）。

            ⚠️ ``cell`` 不是"钉死的目标"：内核每步会检查
            ``|pos - cell.pos| > radi``（默认 radi=1e100，所以基本不触发）以及该 Cell 的
            ``ca_no_inj`` 属性，必要时**改判**到离 ``pos`` 最近的 Cell。同时给了 ``cell``
            和 ``pos``、又给了有限 ``radi`` 时，目标可能被改掉。

        Modified by DeepSeek, 2026-11-20: 补实现出处（add_inj + work），以及
            "cell 可能被按 pos/radi 改判"的提醒。
        """
        inj = self.get_injector(core.seepage_add_inj(self.handle))
        assert inj is not None

        if data is not None:
            assert isinstance(data, Injector)
            inj.clone(data)

        if cell is not None:  # 可以是cell对象，也可以是cell的id
            if isinstance(cell, Cell):
                assert cell.model.handle == self.handle  # 必须是同一个模型
                cell = cell.index
            inj.cell_id = cell

        if fluid_id is not None:
            if isinstance(fluid_id, str):  # 给定组分名字，则从model中查找   since 2023-10-24
                fluid_id = self.find_fludef(name=fluid_id)
                assert fluid_id is not None
            assert isinstance(fluid_id,
                              (int, tuple, list)), f'fluid_id must be int, tuple, or list, but got {type(fluid_id)}'
            inj.set_fid(fluid_id)

        if pos is not None:  # 给定注入的位置，后续，则自动去查找附近的cell
            inj.pos = pos

        if radi is not None:  # 查找的半径
            inj.radi = radi

        if ca_mc is not None:  # Cell的属性
            inj.ca_mc = ca_mc

        if ca_t is not None:  # Cell的属性(温度属性，在注入热量的时候会被修改)
            inj.ca_t = ca_t

        if g_heat is not None:  # 恒定温度加热的时候需要给定
            inj.g_heat = g_heat

        if opers is not None:  # 对属性的操作定时器
            for item in opers:
                inj.add_oper(*item)

        if value is not None:  # 当前的值
            inj.value = value

        if isinstance(flu, FluData):  # 只有在等于FluData的时候才使用.
            inj.flu.clone(flu)
        elif isinstance(flu, str):  # since 2026-6-28
            if flu == 'insitu' and self.cell_number > 0 and len(inj.fid) > 0:
                cell_id = inj.cell_id
                # 此时，会使用到inj.pos属性，因此，必须先设置inj.pos属性.
                if cell_id >= self.cell_number and get_distance(inj.pos, [0, 0, 0]) < 1e10:
                    cell = self.get_nearest_cell(pos=inj.pos)
                    if cell is not None:
                        if get_distance(cell.pos, inj.pos) < inj.radi:
                            cell_id = cell.index
                if cell_id < self.cell_number:
                    # 特别注意的是，这里找到的这个cell，和injector内部工作的时候的cell，可能并不完全相同.
                    cell = self.get_cell(cell_id)
                    assert cell is not None
                    temp = cell.get_fluid(*inj.fid)
                    if temp is not None:
                        temp = temp.get_copy()
                        if temp.mass < 1.0e-10:
                            temp.mass = 1.0  # 将质量设置为宏观的量，确保属性可以被使用(since 2025-12-9)
                        inj.flu.clone(temp)
                    else:
                        warn(
                            f"do not have fluid {inj.fid} in cell {cell_id}", RuntimeWarning, stacklevel=2)
                else:
                    warn(
                        "do not have cell when try to use insitu FluData", RuntimeWarning, stacklevel=2)

        return inj

    @property
    def cells(self) -> Iterable['Cell']:
        """
        模型中所有的Cell

        Returns:
            Iterator: 包含所有单元对象的迭代器。
        """
        return Iterator(self, self.cell_number, lambda m, ind: m.get_cell(ind))

    @property
    def faces(self) -> Iterable['Face']:
        """
        模型中所有的Face

        Returns:
            Iterator: 包含所有面对象的迭代器。
        """
        return Iterator(self, self.face_number, lambda m, ind: m.get_face(ind))

    @property
    def injectors(self) -> Iterable['Injector']:
        """
        模型中所有的Injector

        Returns:
            Iterator: 包含所有注入器对象的迭代器。
        """
        return Iterator(self, self.injector_number, lambda m, ind: m.get_injector(ind))

    core.use(None, 'seepage_apply_injs', c_void_p, c_double, c_double, c_void_p)

    def apply_injectors(self, *, time: Optional[float] = None, dt: Optional[float] = None,
                        pool: Optional[ThreadPool] = None):
        """
        所有的注入点执行注入操作.

        让模型里的**所有** Injector 各执行一次（内核 ``model_ty::apply_injs`` 逐个调
        ``injector_ty::work(model, time, dt)``，逻辑见 :class:`Injector` 的类文档）。

        ⚠️ :meth:`Seepage.iterate` **不会**自动调用它：tfc 在
        ``zmlx.tfc._inj.iterate`` 里显式调用（从模型的 ``time`` / ``dt`` 属性取值）。

        Args:
            time (float, optional): 当前时间 [s]，默认 None（按 0 处理并给一条 warning）。
                注入器 ``opers`` 里"时间 <= time + dt"的操作会在本步执行。
            dt (float, optional): 时间步长 [s]，默认 None（此时**直接返回、不做任何注入**）。
            pool (ThreadPool, optional): 给定时把整批注入投递到内核线程池并立即返回，
                需要自行 ``pool.sync()``。

        Returns:
            None

        Notes:
            内核的 ``injector_ty::work`` 第一步判断 ``dt <= 0`` 就返回，所以 ``dt=0`` 或负数
            等价于不注入。每个注入器各自定位目标 Cell（``cell_id`` 或 ``pos`` + ``radi``），
            互不影响。

        Modified by DeepSeek, 2026-11-20: 补实现出处、"iterate 不自动调用"、
            time / dt 为 None 的实际行为，以及 pool 的异步语义。
        """
        if time is None:
            warn(
                'time is None for Injector, use time=0 as default')
            time = 0
        if dt is None:
            return
        core.seepage_apply_injs(
            self.handle, time, dt,
            pool.handle if isinstance(pool, ThreadPool) else 0
        )

    core.use(None, 'seepage_append', c_void_p, c_void_p, c_bool, c_size_t)

    def append(self, other: "Seepage", cell_i0: Optional[int] = None, with_faces: bool = True) -> 'Seepage':
        """
        将other中所有的Cell和Face追加到这个模型中，并且从这个模型的cell_i0开始，
        和从other新添加的cell之间
        建立一一对应的Face. 默认情况下，仅仅追加，但是不建立和现有的Cell的连接。
            2023-4-19

        注意：
            仅仅追加Cell和Face，other中的其它数据，比如反应、注入点、相渗曲线等，
            均不会被追加到这个
            模型中。

        当with_faces为False的时候，则仅仅追加other中的Cell (other中的 Face 不被追加)

        注意函数实际的执行顺序：
            第一步：添加other的所有的Cell
            第二步：添加other的所有的Face (with_faces属性为True的时候)
            第三步：创建一些额外Face连接 (从这个模型的cell_i0开始，和other的cell之间)

        Args:
            other (Seepage): 要追加的另一个 Seepage 对象。
            cell_i0 (int, optional): 开始建立连接的单元索引。默认为 None。
            with_faces (bool, optional): 是否追加面。默认为 True。

        Returns:
            Seepage: 当前 Seepage 对象。
        """
        assert isinstance(other, Seepage)
        if cell_i0 is None:
            cell_i0 = self.cell_number
        core.seepage_append(self.handle, other.handle, with_faces, cell_i0)
        return self

    core.use(None, 'seepage_pop_cells', c_void_p, c_size_t)

    def pop_cells(self, count: int = 1):
        """
        删除最后count个Cell的所有的Face，然后移除最后count个Cell

        Args:
            count (int, optional): 要删除的单元数量。默认为 1。

        Returns:
            Seepage: 当前 Seepage 对象。
        """
        core.seepage_pop_cells(self.handle, count)
        return self

    core.use(c_double, 'seepage_get_gravity', c_void_p, c_size_t)
    core.use(None, 'seepage_set_gravity', c_void_p, c_size_t, c_double)

    @property
    def gravity(self) -> Tuple[float, float, float]:
        """
        重力加速度，默认为(0.0, 0.0, 0.0)

        Returns:
            tuple: 重力加速度的三维向量。
        """
        return (core.seepage_get_gravity(self.handle, 0),
                core.seepage_get_gravity(self.handle, 1),
                core.seepage_get_gravity(self.handle, 2))

    @gravity.setter
    def gravity(self, value: Union[Tuple[float], List[float]]):
        """
        重力加速度，默认为(0.0, 0.0, 0.0)

        Args:
            value (tuple): 要设置的重力加速度的三维向量。
        """
        assert len(value) == 3
        for dim in range(3):
            core.seepage_set_gravity(self.handle, dim, value[dim])

    core.use(c_size_t, 'seepage_get_gr_n', c_void_p)

    @property
    def gr_number(self) -> int:
        """
        模型中gr（导流折减曲线）的数量（内核中为 ``_Myvgr`` 的 size）。

        gr是什么：
            一条"流体体积分数 → 导流能力倍数"的曲线，通常由
            ``zmlx.krs.create_krf(...)`` 生成，再经 ``add_gr`` 存进模型。
            它**不直接参与流动求解**，而是被 ``update_cond`` 用来改写 Face 的
            ``cond``：``cond ← relax(g0 * gr(流体体积/基准体积))``，
            即"孔隙被固体/水合物占掉之后，还能通多少流体"（参考
            内核与 ``Face.cond`` 的说明）。

        ⚠️ 它同时也是"是否启用cond自动更新"的总开关：
            - ``tfc.create(gr=...)`` 会在建模型时 ``add_gr`` 并把返回的编号写进
              每个Face的 ``igr`` 属性；``bk_g`` / ``bk_fv`` 未显式给定时，也会因为
              ``gr_number > 0`` 而自动开启（备份 g0 与 fv0）；
            - ``tfc`` 的每次迭代开头都判断 ``gr_number > 0``，为 0 时**整段跳过**
              cond更新 —— 也就是说此时改Face的cond会一直保持，不被覆盖；
            - 反过来，只要 ``gr_number > 0``，就需要 Face 的 ``g0`` / ``igr`` 与
              Cell 的 ``fv0`` 三样都齐备，否则 ``update_cond`` 会静默跳过对应的
              Face（见 ``Seepage.update_cond``）。
            清空请用 ``clear_grs()``（等价于 ``gr_number = 0``）。

        Returns:
            int: 模型中 gr 的数量；0 表示没有配置gr（cond不会被自动改写）。
        """
        return core.seepage_get_gr_n(self.handle)

    core.use(None, 'seepage_set_gr_n', c_void_p, c_size_t)

    @gr_number.setter
    def gr_number(self, value: int):
        """
        设置模型中gr的数量（内部即内核的 ``get_vgr().resize(n)``）。

        注意：
            1. **只能改长度，不能指定内容**：扩容出来的位置是**空曲线**，必须再用
               ``get_gr(i)`` 拿到句柄去 ``set_xy`` / ``clone``，或者直接用
               ``add_gr``（它会把曲线追加到末尾并返回编号）。
            2. **缩短就是删除**：``gr_number = 0`` 会清空所有gr（与 ``clear_grs()``
               等价），但**不会**清理各Face ``igr`` 属性里存的旧编号 —— 那些编号
               之后越界，``update_cond`` 会静默跳过，cond 停在上一次的值。
            3. 只改长度不改曲线时不需要重新配置Face的 ``igr``：编号不变就还指向
               同一条曲线。
            4. 修改会随模型一起序列化（内核的 ``vgr`` 字段，存档版本 >= 10 才有）。

        Args:
            value (int): 新的gr数量（非负）。增加时新位置为空曲线，减少时截断末尾。
        """
        core.seepage_set_gr_n(self.handle, value)

    core.use(c_void_p, 'seepage_get_gr',
             c_void_p, c_size_t)

    def get_gr(self, index: int) -> Optional[Interp1]:
        """
        返回编号为index的gr（Interp1对象），越界返回None。

        用法提要：
            1. 返回的是**模型内部这条曲线本身**（不是副本）—— 对它调用
               ``set_xy`` / ``clone`` / ``set`` 会**直接改写模型里的这条gr**，
               所有 ``igr`` 指向该编号的Face一起受影响。只想读请用 ``get_copy()``。
            2. 只是扩容（``gr_number = n``）出来的位置是**空曲线**：``gr.empty``
               为True、``xrange()`` 无意义；``update_cond`` 遇到空曲线会**跳过**
               该Face（cond 不更新）。用 ``add_gr`` 添加时不会出现这种情况。
            3. 索引不做"取整/截断"之外的检查：越界即 ``None``；
               而Face的 ``igr`` 只是**存一个编号**，指向不存在或空的gr时不会报错，
               只会让该Face的 cond 不再被自动更新。

        Args:
            index (int): gr 的编号（由 ``add_gr`` 返回，或手动指定）。

        Returns:
            Interp1: 该编号的gr曲线对象（与模型共享）；编号无效时为 None。
        """
        idx_ = get_index(index, self.gr_number)
        if idx_ is not None:
            return Interp1(handle=core.seepage_get_gr(self.handle, idx_))
        else:
            return None

    @property
    def grs(self) -> Iterable[Interp1]:
        """
        迭代模型中所有的gr，等价于 ``[self.get_gr(i) for i in range(self.gr_number)]``。

        每个元素与 ``get_gr(i)`` 是**同一个对象**（共享模型内的曲线），迭代时修改
        它们就是修改模型。常用于检查/配置：一次性给多条曲线设值、
        或者把它们导出到外部文件。

        Returns:
            Iterator[Interp1]: 按编号顺序产出所有gr；数量为0时为空迭代器。
        """
        return Iterator(model=self, count=self.gr_number,
                        get=lambda m, ind: m.get_gr(ind))

    def add_gr(self, gr, need_id: bool = False) -> Union[Interp1, int]:
        """
        在模型末尾追加一条gr，返回它的编号（或对象）。

        典型用法是配合 ``tfc.create(gr=...)`` 或手工配置：先 ``add_gr`` 拿到编号，
        再把它写进目标Face的 ``igr`` 属性，即"这些Face用这条gr"。

        Args:
            gr: 可以是 ``Interp1``（会 ``clone`` 一份**拷贝**进模型，之后外部对象与
                模型里的曲线互不影响）；
                也可以是 ``(x, y)`` 形式的二元数据（x、y 长度相等且至少 2 个点，
                内部 ``set_xy``）。x 通常是"流体体积/fv0"（v/fv0，流体体积分数），
                y 是导流倍数。
            need_id (bool, optional): True 时只返回编号（int），否则返回曲线对象
                （Interp1）。默认为 False。

        ⚠️ 只 ``add_gr`` 还不会让任何 cond 变化：``tfc._cond.iterate`` 还要
        ``fv0`` / ``g0`` / ``igr`` 三个**键**都已注册，且每条 Face 有 ``igr`` /
        ``g0``、每个被取到的 Cell 有 ``fv0`` 属性；三者齐备后，每步才会调
        ``Seepage.update_cond`` 改写 cond。若任一键没注册，整个模型都不会更新；
        键都在但个别实体缺属性时，才轮到对应的 Face 被静默跳过。

        Returns:
            Interp1 or int: 新增曲线在模型中的对象（可直接再 set_xy 修改），
            或它在模型中的编号（通常为添加前的 ``gr_number``）。

        Modified by DeepSeek, 2026-11-19: 补充 g0 / igr / fv0 三件套与 update_cond
        的关系，避免"加了曲线却没生效"；并区分“三键未注册（整个模型不更新）”与
        “单条 Face/Cell 缺属性（逐条跳过）”。
        """
        idx = self.gr_number
        self.gr_number = idx + 1
        if isinstance(gr, Interp1):
            temp = self.get_gr(idx)  # 确保gr存在
            assert temp is not None
            temp.clone(gr)
        else:
            assert len(gr) == 2
            assert len(gr[0]) == len(gr[1])
            assert len(gr[0]) >= 2
            temp = self.get_gr(idx)  # 确保gr存在
            assert temp is not None
            temp.set_xy(gr[0], gr[1])
        if need_id:
            return idx  # 返回gr的序号
        else:
            res = self.get_gr(idx)
            assert res is not None
            return res  # 返回gr对象

    def clear_grs(self):
        """
        删除模型中所有的gr（等价于 ``self.gr_number = 0``）。

        ⚠️ 它只清空模型里的曲线列表，**不会**改动各Face的 ``igr`` 属性 ——
        清空后那些编号全部越界。影响：
            1. 所有Face的 cond 立即**停止自动更新**（``tfc`` 的每一步看到
               ``gr_number == 0`` 就整段跳过），cond 保持当前值；
            2. 若之后又 ``add_gr`` 了新曲线，旧Face的 igr 可能意外指向新编号，
               造成"用错曲线"的隐蔽问题。因此清空后如仍要启用gr更新，
               请重新给相关Face设置 ``igr``。
        """
        self.gr_number = 0

    core.use(c_size_t, 'seepage_get_kr_n', c_void_p)
    core.use(None, 'seepage_set_kr_n', c_void_p, c_size_t)

    @property
    def kr_number(self) -> int:
        """
        模型中"按编号存放"的相对渗透率曲线数量（内核中为 ``_Myvkr.size()``），
        上限 ``ZML_SEEPAGE_KR_NMAX = 10000``。

        ⚠️ **这只是"编号曲线"的个数，不含那条"默认曲线"**：
            内核的相渗数据是两份 —— ``std::vector<linterp1d> _Myvkr``（按编号）
            与单条的 ``linterp1d _Mydefault_kr``（默认，初始为
            ``relative_permeability_ty(3, 0.2)`` 即 ``(s³−0.2³)/(1−0.2³)``）。
            ``kr_number`` 只统计前者。

        另注意三条"反直觉"的性质：
            1. **它是"数组长度"，不是"已填了几条"**：``set_kr(index=5, ...)`` 在
               ``kr_number == 0`` 时会把长度直接撑到 6，中间 0..4 是**空槽**
               （``get_kr(i)`` 对空槽返回的是**默认曲线**，不是 None）。
            2. **``add_kr`` 依赖它**：新曲线的编号 = 调用前的 ``kr_number``，
               所以中间有空槽时新曲线会被追加在末尾（编号变大），不会填补空槽。
            3. **``set_kr(index=None)`` 不改变它**：那是写默认曲线，不进这个数组。

        与 ``Face.ikr`` 的关系：Face 上存的编号默认是"流体序号"本身（第 i 种流体
        用第 i 条曲线），因此**新增曲线时编号最好 >= 流体种类数**，否则会覆盖掉
        "第 i 种流体的默认绑定"。取曲线时若编号 >= 本属性、或该位置为空槽，
        内核的 ``model.get_kr(id)`` 会**安静回退到默认曲线**。

        Returns:
            int: 按编号存放的相渗曲线条数（0 表示一条都没有，此时所有取用都落到默认曲线）。
        """
        return core.seepage_get_kr_n(self.handle)

    @kr_number.setter
    def kr_number(self, value: int):
        """
        设置"按编号存放"的相渗曲线数组的长度（内核的 ``get_vkr().resize(n)``）。

        ⚠️ 与 ``gr_number`` 一样，它**只能改长度、不能指定内容**：
            1. 增加时新位置是**空曲线**（``empty == True``），必须再用
               ``get_kr(i)`` 拿到句柄去 ``set_xy`` / ``clone``，或直接用
               ``set_kr(index=i, ...)`` / ``add_kr``；
            2. 减少时**截断末尾**（曲线被丢弃）；置 0 会清空全部编号曲线，
               但**不影响默认曲线**；
            3. 只改长度时 Face 上已有的 ``ikr`` 编号不变，仍指向同一条曲线。
        ⚠️ 空槽在取用时会退回默认曲线，所以"缩短后再扩容"出来的空槽是**有行为**
            的（不等于删除该流体原来的相渗设置）。

        Args:
            value (int): 新的数组长度（非负，实际可用上限 10000）。
        """
        core.seepage_set_kr_n(self.handle, value)

    core.use(None, 'seepage_set_kr',
             c_void_p, c_size_t, c_void_p)

    def set_kr(self, index=None, saturation=None, kr=None):
        """
        设置第index个相对渗透率曲线。注意模型内部最多可以存储<10000个相对渗透率曲线>
            以及一个<默认相渗>。
            如果给定的Index大于10000，则此函数将修改默认相对渗透率曲线，
            否则会修改给定index的数据。
            当index为None的时候，则修改默认相渗曲线。
        在不同的Face中，可以选用不同的相渗曲线(参考Face.set_ikr)，
            但是默认条件下，如果不加设置，则第i种流体，将默认使用第i个相渗曲线.
            如果计算中需要使用到第i个相渗，但第i个相渗不存在，则会用<默认曲线>来代替。
        --
        通过这里Seepage.set_kr和Face.set_ikr配合，可以在模型的不同区域来配置不同的相渗.

        实现细节（内核 ``model_ty::set_kr``）：
            ``idx >= ZML_SEEPAGE_KR_NMAX(10000)`` ⇒ 写**默认曲线**
            （所以 ``index=None`` 就是传 ``IDX_INF = 2147483647`` 走这条路，
            与 ``set_default_kr`` 等价）；
            否则把 ``_Myvkr`` **resize 到 idx+1** 再赋值 —— 也就是说
            ``set_kr(index=5, ...)`` 会把 ``kr_number`` 从 0 直接变成 6，
            中间 0..4 是空槽（取用时回退默认曲线）。这是新建曲线时编号"跳号"
            的原因，也是"必须先有流体再有曲线"时编号通常从 0 开始连续的原因。

        Args:
            index (int or str, optional): 相渗曲线的编号。
                - ``None``：改**默认曲线**（不影响 ``kr_number``）；
                - ``int``：该编号（>= 10000 等同于 None）；
                - ``str``：按流体**名字**查它的编号（``find_fludef``），要求唯一；
                  这是"给某种流体配相渗"的便捷写法。
                  ⚠️ 要求该 ``FluDef`` 真的设置了 ``name`` —— ``zmlx.fluids.create_*()``
                  造出来的流体名字是空串，此时查不到、且报错很不直观
                  （``find_fludef`` 返回 None，随后 ``len(None)`` 抛 ``TypeError``）。
                默认为 None。
            saturation (Vector or list, optional): 饱和度数据（x 轴，0..1）。
                当 ``kr`` 给的是 ``Interp1`` 时必须为 None。默认为 None。
            kr (Vector or Interp1): 相对渗透率数据（y 轴）或现成的曲线对象。
                给 ``Interp1`` 时是**引用它的内容**（内核端按值拷贝进模型）。
                默认为 None（但本函数要求它非 None）。
        """
        assert kr is not None

        # 获得相对渗透率曲线数据，并且存储在tmp中
        if isinstance(kr, Interp1):
            assert saturation is None
            tmp = kr
        else:
            if not isinstance(saturation, Vector):
                saturation = Vector(saturation)
            if not isinstance(kr, Vector):
                kr = Vector(kr)
            assert len(saturation) > 0 and len(kr) > 0
            tmp = Interp1(x=saturation, y=kr)

        # 检查流体的id
        if index is None:
            index = IDX_INF  # Now, modify the default kr
        else:
            if isinstance(index, str):  # 此时，通过查表来获得流体的id. since 2024-5-8
                idx = self.find_fludef(name=index)
                assert len(
                    idx) == 1, (f'You can not set the kr of {index} '
                                f'while its id is: {idx}')
                index = idx[0]

        # 最终，设置相渗数据
        core.seepage_set_kr(self.handle, index, tmp.handle)

    core.use(c_void_p, 'seepage_get_kr', c_void_p, c_size_t)

    def get_kr(self, index=None, saturation=None):
        """
        返回第index个相对渗透率曲线(或者在给定saturation的时候，返回相对渗透率数值)。
        如果给定Index的kr不存在，则使用默认的kr

        ⚠️ **返回的是模型内部的曲线本体，不是副本**（内核 ``seepage_get_kr``
        返回 ``&model.get_kr(idx)`` 的地址）：对它 ``set_xy`` / ``clone`` /
        ``set`` 会**直接改写模型里那条曲线**，所有引用该编号的 Face 一起变。
        只想读出来看看请用 ``get_kr(i).get_copy()``。

        回退规则（内核 ``model_ty::get_kr``）：
            1. ``index < kr_number`` 且该位置**非空** ⇒ 返回那条曲线；
            2. 否则（越界、或该位置是空槽）⇒ **返回默认曲线本身**
               —— 注意此时拿到的是 ``_Mydefault_kr`` 的地址，与
               ``get_kr(None)`` 是**同一个对象**（实测句柄相同）。
            ⚠️ 因此"取到一个看起来非空的曲线"并不代表该编号真的存在：
               想判断某个编号是否真的配置过，请看 ``kr_number`` 与该曲线的
               ``empty`` 属性，不要拿返回值是否为空来判断。

        数值语义（``saturation`` 非 None 时）：
            这里返回的是**原始插值值** ``Interp1.get(s)``（超出 x 范围时取端点值）。
            而流动求解里用的内核 ``data::get_kr`` 还额外做两件事：
            ``s`` 先夹到 ``[0, 1]``、结果夹到 ``[0, 1]``，并且当 ``s < 1e-3`` 时
            改为从 ``(0, 0)`` 到 ``(1e-3, kr(1e-3))`` 的线性过渡（避免低饱和段
            插值出负值）。所以曲线本身"超出 [0,1] 的那段"在求解时是无效的。

        Args:
            index (int, optional): 相渗曲线的编号；``None`` 表示取默认曲线
                （内部传 ``IDX_INF``，内核会落到默认曲线）。默认为 None。
            saturation (float, optional): 饱和度值。给了就返回数值而不是曲线对象。
                默认为 None。

        Returns:
            Interp1 or float: ``saturation`` 为 None 时返回曲线对象（共享句柄）；
            否则返回该饱和度下的相对渗透率数值。
        """
        if index is None:
            index = IDX_INF
        handle = core.seepage_get_kr(self.handle, index)
        assert handle > 0
        curve = Interp1(handle=handle)
        if saturation is None:
            return curve
        else:
            return curve.get(saturation)

    def set_default_kr(self, value):
        """
        设置默认相对渗透率曲线（模型里唯一的"兜底曲线"）。

        它**不在** ``kr_number`` 的编号数组里，而是独立的一条。两种访问方式等价：
        ``set_default_kr(v)`` 与 ``set_kr(kr=v)``（后者用 ``index=None`` 走
        ``IDX_INF`` 分支写默认曲线）。读出来用 ``get_kr(None)``。

        默认曲线什么时候被用到（内核 ``model_ty::get_kr``）：
            1. Face 的 ``ikr`` 编号 >= ``kr_number``；
            2. 该编号位置是空槽（比如用 ``kr_number = n`` 扩容出来的，或
               ``set_kr`` 跳号写入留下的中间位置）。
            ⚠️ 所以"某个流体的相渗没配"时，它用的就是这条曲线 —— 默认值初始化
            为 ``relative_permeability_ty(3, 0.2)``，即 ``(s³−0.2³)/(1−0.2³)``，
            **并不是 0 或 s 本身**，排查"相渗怎么不是我想要的"时先确认这条。

        Args:
            value (Interp1 or tuple): 曲线对象，或 ``(x, y)`` 二元数据
                （长度相等、至少 2 点）。给 ``Interp1`` 是拷贝它的内容进模型。

        Returns:
            None
        """
        if isinstance(value, Interp1):
            self.set_kr(kr=value)
            return
        else:
            x = value[0]
            y = value[1]
            self.set_kr(saturation=x, kr=y)
            return

    def add_kr(self, saturation=None, kr=None, need_id=False):
        """
        在"编号数组"末尾追加一条相渗曲线，返回它的编号（或对象）。

        实现就是 ``index = kr_number`` 再 ``set_kr(index=index, ...)``，
        因此：
            1. **新编号 = 调用前的 ``kr_number``**；数组中间若有空槽（由 ``set_kr``
               跳号写入产生），新曲线是追加在**末尾**的，不会填补空槽；
            2. 追加会让 ``kr_number`` 加 1（内核里 ``set_kr`` 内部会把
               ``_Myvkr`` resize 到 ``idx+1``）；
            3. 它跟 ``Face.ikr`` 是一对：拿到编号后还要让 Face 指向它
               （``face.set_ikr(流体序号, 编号)``），否则 Face 仍按
               "第 i 种流体用第 i 条"或默认曲线取值。
        与 ``add_gr`` 的区别见 ``gr_number`` 的说明：gr 作用在整条 Face 的
        ``cond`` 上，kr 是"每种流体一份"。

        Args:
            saturation (Vector or list, optional): 饱和度数据（x 轴）。默认为 None。
            kr (Vector or Interp1, optional): 相对渗透率数据或曲线对象。默认为 None。
            need_id (bool, optional): 是否返回添加的相渗曲线的 ID。默认为 False。

        Returns:
            Interp1 or int: 如果 need_id 为 False，则返回添加的相渗曲线对象
            （模型内的共享句柄）；否则返回添加的相渗曲线的 ID（即旧 ``kr_number``）。
        """
        index = self.kr_number
        self.set_kr(index=index, saturation=saturation, kr=kr)
        if need_id:
            return index
        else:
            return self.get_kr(index)

    core.use(c_size_t, 'seepage_get_curve_n', c_void_p)

    @property
    def curve_number(self):
        """
        曲线的数量.

        Returns:
            int: 模型中曲线的数量。
        """
        return core.seepage_get_curve_n(self.handle)

    core.use(c_void_p, 'seepage_get_curve', c_void_p, c_size_t)

    def get_curve(self, index):
        """
        返回第index个曲线

        Args:
            index (int): 要获取的曲线的索引。

        Returns:
            Interp1: 第 index 个曲线对象，如果索引无效则返回 None。
        """
        handle = core.seepage_get_curve(self.handle, index)
        if handle:
            return Interp1(handle=handle)
        else:
            return None

    core.use(None, 'seepage_set_curve', c_void_p, c_size_t, c_void_p)

    def set_curve(self, index, curve):
        """
        设置第index个曲线

        Args:
            index (int): 要设置的曲线的索引。
            curve (Interp1): 要设置的曲线对象。
        """
        if isinstance(curve, Interp1):
            core.seepage_set_curve(self.handle, index, curve.handle)

    core.use(c_size_t, 'seepage_get_fludef_n', c_void_p)

    @property
    def fludef_number(self):
        """
        模型内存储的流体定义的数量

        Returns:
            int: 模型中流体定义的数量。
        """
        return core.seepage_get_fludef_n(self.handle)

    core.use(None, 'seepage_set_fludef_n', c_void_p, c_size_t)

    @fludef_number.setter
    def fludef_number(self, val):
        """
        设置模型中流体定义的数量
        Args:
            val (int): 要设置的流体定义数量。
        """
        core.seepage_set_fludef_n(self.handle, val)

    core.use(c_bool, 'seepage_find_fludef', c_void_p, c_char_p, c_void_p)

    def find_fludef(self, name, buffer=None):
        """
        查找给定name的流体定义的ID

        按名字精确匹配（区分大小写），返回**所有**匹配的编号。
        名字通常由 ``FluDef.name`` 设置；``zmlx.fluids.create_*()`` 造出来的
        流体名字默认为空串，所以"按名字找"之前要先自己命名。

        Args:
            name (str): 要查找的流体定义的名称。
            buffer (UintVector, optional): 存储查找结果的缓冲区。默认为 None。

        Returns:
            list or None: 找到时返回编号列表（可能多于1个，调用方通常需自己
            断言唯一）；**未找到时返回 None**（不是空列表 —— 早期文档说"返回空列表"
            与实现不符，此处按实现更正）。
        """
        if not isinstance(buffer, UintVector):
            buffer = UintVector()
        else:
            buffer.size = 0
        found = core.seepage_find_fludef(self.handle, make_c_char_p(name), buffer.handle)
        if found:
            return buffer.to_list()
        return None

    core.use(c_void_p, 'seepage_get_fludef', c_void_p, c_size_t, c_size_t, c_size_t)

    def get_fludef(self, key):
        """
        返回给定序号或者名字的流体定义. key可以是str类型/int类型/list类型.

        Args:
            key (str or int or list): 流体定义的名称、序号或序号列表（多级路径，最多 3 级，
                如 ``[i, j]`` 表示"第 i 个定义的子定义 j"）。

        Returns:
            FluDef or None: 找到时返回模型内的定义**视图**（共享内存，不复制）；
                找不到返回 None（**不会**自动新建）。

        Notes:
            内核里是 ``seepage_get_fludef`` → ``zml::get_ptr(fludefs, fid, false)``，
            ``false`` 即"不创建"，越界得到 ``nullptr`` → Python 返回 None。

            ⚠️ 传 **str** 时先走 :meth:`find_fludef`，它返回的是**编号列表**，随后被
            ``parse_fid3`` 当成**多级路径**使用：名字唯一时等价于"取那个定义"；若多个
            定义同名，列表会变成 ``[i0, i1, ...]`` 并被解释成 i0 的子定义 i1（通常查不到
            → 返回 None）。所以按名字查找前要保证名字唯一。

        Modified by DeepSeek, 2026-11-20: 补实现出处、"视图不复制 / 不自动创建"、
            多级路径，以及"同名时被当成路径"的坑。
        """
        if isinstance(key, str):
            key = self.find_fludef(key)
        if key is None:
            return None
        handle = core.seepage_get_fludef(self.handle, *parse_fid3(key))
        if handle:
            return FluDef(handle=handle)
        else:
            return None

    def add_fludef(self, fdef, need_id=False, name=None):
        """
        添加一个流体定义

        Args:
            fdef (FluDef or list): 要添加的流体定义对象或数据。
            need_id (bool, optional): 是否返回添加的流体定义的 ID。默认为 False。
            name (str, optional): 流体定义的名称。默认为 None。

        Returns:
            FluDef or int: 如果 need_id 为 False，
            则返回添加的流体定义对象；否则返回添加的流体定义的 ID。

        Notes:
            实现是 **Python 侧**的（内核只提供 ``seepage_set_fludef_n``）：``idx =
            fludef_number`` → ``fludef_number = idx + 1``（内核 ``resize``，新元素是默认
            FluDef）→ ``get_fludef(idx).clone(fdef)``。所以新定义的编号 = 调用前的
            ``fludef_number``，且总是**追加在末尾**（不会复用被腾空的槽位，清空只能靠
            ``fludef_number = 0`` 整体缩容）。
            ``fdef`` 若不是 ``FluDef``，会先过 :meth:`FluDef.create`（接受 list，把多个
            定义合成一个"带组分的定义"）；``name`` 是在 clone **之后**设置的，会覆盖
            ``fdef.name``。

        Modified by DeepSeek, 2026-11-20: 补 Python 侧的实现步骤、编号规则、"只追加"、
            FluDef.create 的转换，以及 name 的覆盖顺序。
        """
        if not isinstance(fdef, FluDef):
            # 此时，可能是一个list
            fdef = FluDef.create(fdef)
        idx = self.fludef_number
        self.fludef_number = idx + 1
        result = self.get_fludef(idx)
        result.clone(fdef)
        if name is not None:
            result.name = name
        if need_id:
            return idx
        else:
            return result

    def clear_fludefs(self):
        """
        清除模型中的所有流体定义（等价于 ``self.fludef_number = 0``）。

        Returns:
            None

        Notes:
            只清空模型级的 FluDef 列表，不修改各 Cell 中已有的 FluidData；
            之后再按定义查找的调用（如 ``get_fludef(...)``、``find_fludef(...)``）
            将找不到这些定义。

        Modified by DeepSeek, 2026-11-20: 补等价写法、不影响 Cell 数据与返回说明。
        """
        self.fludef_number = 0

    def set_fludefs(self, *args):
        """
        清除并设置所有的流体定义

        Args:
            *args (FluDef or list): 要设置的流体定义对象或数据。
        """
        self.clear_fludefs()
        for item in args:
            self.add_fludef(item)

    core.use(c_size_t, 'seepage_get_pc_n', c_void_p)

    @property
    def pc_number(self):
        """
        模型中存储的毛管压力曲线的数量

        Returns:
            int: 模型中毛管压力曲线的数量。
        """
        return core.seepage_get_pc_n(self.handle)

    core.use(None, 'seepage_set_pc_n', c_void_p, c_size_t)

    @pc_number.setter
    def pc_number(self, val):
        """
        设置模型中毛管压力曲线的数量
        Args:
            val (int): 要设置的毛管压力曲线数量。
        """
        core.seepage_set_pc_n(self.handle, val)

    core.use(c_void_p, 'seepage_get_pc', c_void_p, c_size_t)

    def get_pc(self, index):
        """
        返回给定序号的毛管压力曲线（模型内部的**曲线本体**，不是副本）。

        曲线约定：x 为饱和度（0~1），y 为毛管压力（与模型其它压力同一单位，
        SI 为 Pa）。对它调用 ``set_xy`` / ``clone`` 会直接改写模型里的曲线。

        Args:
            index (int): 毛管压力曲线的索引（``0 <= index < pc_number``，
                支持负数从末尾数）。

        Returns:
            Interp1 or None: 序号有效的曲线对象；索引无效返回 None。

        Modified by DeepSeek, 2026-11-20: 补曲线约定、共享句柄、参数范围与返回说明。
        """
        index = get_index(index, self.pc_number)
        if index is not None:
            return Interp1(handle=core.seepage_get_pc(self.handle, index))
        else:
            return None

    def add_pc(self, data, need_id=False):
        """
        在模型末尾追加一条毛管压力曲线（会 clone 一份拷贝进模型）。

        新曲线的编号 = 调用前的 ``pc_number``；只把曲线存进模型，不会修改任何
        Cell 的属性。要让某些 Cell 使用它，需自己把编号写进 Cell 的自定义属性
        （tfc 的毛管压力设置就写入 ``ipc_*`` 并用它索引本列表）。

        Args:
            data (Interp1): 毛管压力曲线，x 为饱和度（0~1），y 为毛管压力
                （与模型其它压力同一单位，SI 为 Pa）。要求是 Interp1 实例。
            need_id (bool, optional): True 时返回编号（int），否则返回模型内的
                曲线对象（Interp1）。默认为 False。

        Returns:
            Interp1 or int: ``need_id`` 为 False 时返回新曲线在模型中的对象；
            为 True 时返回它的编号。

        Modified by DeepSeek, 2026-11-20: 补深拷贝、曲线约定、编号规则、参数与返回类型。
        """
        assert isinstance(data, Interp1)
        idx = self.pc_number
        self.pc_number = idx + 1
        temp = self.get_pc(idx)
        temp.clone(data)
        if need_id:
            return idx
        else:
            return temp

    def clear_pcs(self):
        """
        清除模型中的所有毛管压力曲线（等价于 ``self.pc_number = 0``）。

        Returns:
            None

        Notes:
            只清空曲线列表；Cell 上已存的曲线编号属性（例如 tfc 毛管压力设置写入的
            ``ipc_*``）不会被清理，之后再 ``get_pc`` 会因越界返回 None。

        Modified by DeepSeek, 2026-11-20: 补等价写法、不影响 Cell 中的编号属性与返回说明。
        """
        self.pc_number = 0

    core.use(c_size_t, 'seepage_get_reaction_n', c_void_p)

    @property
    def reaction_number(self):
        """
        模型中反应的数量

        Returns:
            int: 模型中反应的数量。
        """
        return core.seepage_get_reaction_n(self.handle)

    core.use(None, 'seepage_set_reaction_n',
             c_void_p, c_size_t)

    @reaction_number.setter
    def reaction_number(self, val):
        """
        设置模型中反应的数量
        Args:
            val (int): 要设置的反应数量。
        """
        core.seepage_set_reaction_n(self.handle, val)

    core.use(c_void_p, 'seepage_get_reaction', c_void_p, c_size_t)

    def get_reaction(self, index):
        """
        返回第idx个反应对象（内核 ``seepage_get_reaction``，模型内 ``_Myreactions`` 元素的引用）。

        与 Cell / Face 一样是**共享内存的包装**：改它就是改模型里的反应。

        Args:
            index (int): 反应的索引；支持负索引（``-1`` 是最后一个）。

        Returns:
            Reaction or None: 第 idx 个反应对象；索引越界返回 None（不抛异常）。

        Modified by DeepSeek, 2026-11-20: 补内核导出、共享内存、负索引与越界返回。
        """
        index = get_index(index, self.reaction_number)
        if index is not None:
            return Reaction(
                handle=core.seepage_get_reaction(self.handle, index))
        else:
            return None

    def add_reaction(self, data, need_id=False):
        """
        添加一个反应

        Args:
            data (Reaction): 要添加的反应对象。
            need_id (bool, optional): 是否返回添加的反应的 ID。默认为 False。

        Returns:
            Reaction or int: 如果 need_id 为 False，
            则返回添加的反应对象；否则返回添加的反应的 ID。

        Notes:
            - ``data`` 是 :class:`Reaction` 时（**Python 侧**实现）：``idx =
              reaction_number`` → ``reaction_number = idx + 1``（内核 ``resize``）→
              ``get_reaction(idx).clone(data)``。编号 = 调用前的 ``reaction_number``，
              总是追加在末尾。
            - ``data`` 是 dict 时改走 ``zmlx.reactions.alg.add_reaction``，并**先发一条
              DeprecationWarning**（这条兼容路径声明 2026-2-7 之后移除）。
            - 内核侧其实有 ``model_ty::add_reaction(reaction_ty)``，但绑定层用的是
              "``get_reactions().resize(n)`` + clone 第 n 个"的做法。

        Modified by DeepSeek, 2026-11-20: 补两条实现路径、编号规则、dict 路径的弃用警告，
            以及内核侧实际用到的接口。
        """
        if not isinstance(data, Reaction):
            assert isinstance(data, dict)
            from zmlx.reactions import alg
            warn(
                'The none Reaction type will '
                'not be supported after 2026-2-7',
                DeprecationWarning, stacklevel=2)
            return alg.add_reaction(self, data, need_id=need_id)
        else:
            idx = self.reaction_number
            self.reaction_number = idx + 1
            self.get_reaction(idx).clone(data)
            if need_id:
                return idx
            else:
                return self.get_reaction(idx)

    def clear_reactions(self) -> 'Seepage':
        """
        清除所有的反应

        Returns:
            None
        """
        self.reaction_number = 0
        return self

    core.use(None, 'seepage_remove_reaction',
             c_void_p, c_size_t)

    def remove_reaction(self, index) -> 'Seepage':
        """
        移除给定序号的一个反应

        Args:
            index (int): 要移除的反应的序号

        Returns:
            None
        """
        index = get_index(index, self.reaction_number)
        if index is not None:
            core.seepage_remove_reaction(self.handle, index)
        return self

    def create_reaction(self, **kwargs):
        """
        根据给定的参数，创建一个反应（可能需要读取model中的流体定义，
        以及会在model中注册属性）

        Args:
            **kwargs: 创建反应所需的参数

        Returns:
            反应对象

        Warnings:
            zml.Reaction.create_reaction 将在2026-2-7之后移除，
            请使用 zmlx.reactions.create_reaction 代替。
        """
        warn(
            'zml.Reaction.create_reaction will be '
            'remove after 2026-2-7',
            DeprecationWarning, stacklevel=2)
        from zmlx.reactions.alg import create_reaction as create
        return create(self, **kwargs)

    @property
    def reactions(self) -> Iterable['Reaction']:
        """
        迭代所有的反应

        Returns:
            Iterator: 包含所有反应对象的迭代器。
        """
        return Iterator(model=self, count=self.reaction_number,
                        get=lambda m, ind: m.get_reaction(ind))

    core.use(c_void_p, 'seepage_get_buffer', c_void_p, c_char_p)

    def get_buffer(self, key):
        """
        返回模型内的一个缓冲区（如果不存在，则自动创建并返回）.

        Args:
            key (str): 缓冲区的键

        Returns:
            Vector: 模型内的缓冲区对象
        """
        return Vector(handle=core.seepage_get_buffer(self.handle, make_c_char_p(key)))

    core.use(None, 'seepage_del_buffer', c_void_p, c_char_p)

    def del_buffer(self, key):
        """
        删除模型内的缓冲区(如果缓冲区不存在，则不执行操作)

        Args:
            key (str): 要删除的缓冲区的键

        Returns:
            self: 返回当前对象
        """
        core.seepage_del_buffer(self.handle, make_c_char_p(key))
        return self

    core.use(c_bool, 'seepage_has_tag',
             c_void_p, c_char_p)

    def has_tag(self, tag):
        """
        返回模型是否包含给定的这个标签（**精确匹配、区分大小写**）。

        标签存在内核的 ``has_tags_ty``（``std::set<std::string>``）里，不是属性、
        也没有前缀；tfc 约定的 tag（has_solid / disable_flow / check_dt …）见
        ``zmlx.tfc._main`` 的模块文档。内核不解释 tag，只有 Python 层读它们。

        Args:
            tag (str): 要检查的标签

        Returns:
            bool: 如果模型包含该标签返回True，否则返回False

        Modified by DeepSeek, 2026-11-19: 补存储位置、精确匹配语义，以及 tfc 约定
        tag 的文档指引。

        Notes:
            内核里是 ``seepage_has_tag`` → ``has_tags_ty::has_tag``，
            本质是 ``std::set<std::string>::find``，所以是**精确、区分大小写**的包含判断，
            没有前缀/通配符/正则语义。

        Modified by DeepSeek, 2026-11-20: 补实现出处与"精确匹配就是 set::find"。
        """
        return core.seepage_has_tag(self.handle, make_c_char_p(tag))

    def not_has_tag(self, tag):
        """
        返回模型是否不包含给定的这个标签

        Args:
            tag (str): 要检查的标签

        Returns:
            bool: 如果模型不包含该标签返回True，否则返回False
        """
        return not self.has_tag(tag)

    core.use(None, 'seepage_add_tag', c_void_p, c_char_p)

    def add_tag(self, tag, *tags):
        """
        在模型中添加给定的标签. 支持添加多个(since 2024-2-23)

        标签是**字符串集合**（内核 ``std::set``），所以重复添加是幂等的（仍返回
        self）；不做任何命名校验，任意字符串都可以（用户自定义 tag 与 tfc 约定 tag
        共用一个集合）。
        tfc 约定的 tag 见 ``zmlx.tfc._main`` 的模块文档。

        Args:
            tag (str): 要添加的第一个标签
            *tags (str): 要添加的其他标签

        Returns:
            self: 返回当前对象

        Modified by DeepSeek, 2026-11-19: 补说明 —— 集合语义（重复幂等）、无命名校验、
        与 tfc 约定 tag 共用集合。

        Notes:
            内核里是 ``seepage_add_tag`` → ``has_tags_ty::add_tag``，
            即 ``std::set::insert``：重复插入无副作用、不会报错，也没有长度/字符校验。
            ``*tags`` 是在 Python 侧循环递归调用的（每个 tag 一次内核调用）。

        Modified by DeepSeek, 2026-11-20: 补实现出处（set::insert）与多 tag 的实际实现方式。
        """
        core.seepage_add_tag(self.handle, make_c_char_p(tag))
        # 再添加多个.
        if len(tags) > 0:
            for tag in tags:
                self.add_tag(tag=tag)
        return self

    core.use(None, 'seepage_del_tag', c_void_p, c_char_p)

    def del_tag(self, tag, *tags):
        """
        删除模型中的给定的标签

        标签不存在时**不报错**（集合 erase 的语义）；支持一次删除多个。

        Args:
            tag (str): 要删除的第一个标签
            *tags (str): 要删除的其他标签

        Returns:
            self: 返回当前对象

        Modified by DeepSeek, 2026-11-19: 补说明 —— 不存在也不报错、支持多个。
        """
        core.seepage_del_tag(self.handle, make_c_char_p(tag))
        if len(tags) > 0:
            for tag in tags:
                self.del_tag(tag=tag)
        return self

    core.use(None, 'seepage_clear_tags', c_void_p)

    def clear_tags(self) -> 'Seepage':
        """
        清除模型中的所有标签

        ⚠️ 会清空**所有** tag，包括用户自定义的与 tfc 约定的（has_solid / disable_flow /
        check_dt …）；清空后 _solid / _fluid / 时间步长等开关都会回到"默认开启"的行为。

        Returns:
            self: 返回当前对象（与其它 tag 方法一致）

        Modified by DeepSeek, 2026-11-19: 补说明 —— 会连 tfc 约定 tag 一起清空，
        相关开关回到默认行为；返回值按实现改为 self。
        """
        core.seepage_clear_tags(self.handle)
        return self

    core.use(c_int64, 'seepage_reg_key', c_void_p, c_char_p, c_char_p)

    def reg_key(self, ty, key):
        """
        注册一个属性键，返回它在**指定前缀下**的整数 ID。

        注册规则（内核 ``has_keys_ty::reg_key``）：
            - 实际存储的键是 ``ty + key`` **直接拼接**（不会自动补下划线），
              所以前缀要自带 ``_``（如 ``'m_'``）；
            - 同一 ``(ty, key)`` 重复注册返回**已有 ID**（幂等），不会重新编号；
            - 新键的 ID 是**该前缀下**尚未占用的最小非负整数（从 0 开始）；
            - 不同前缀各自独立编号。

        说明:
            在之前的版本中，不依赖model中定义的key，反之，对于每一个属性，都有一个确定的键值.
            这样的问题是，每个具体的问题所用的key不同，这样全部采用静态的定义，就会浪费空间.
            因此，考虑将各个属性键的含义存储到model中，从而在计算的时候去动态读取. 这样，在
            定义方法的时候，只需要去记录键的名字，而不需要记录具体的键值.

        关于前缀：
            m_: 模型的属性
            n_: Cell属性
            b_: Face属性
            f_: 流体的属性

        Args:
            ty (str): 键的前缀（如 ``'m_'``，会与 key 直接拼接）
            key (str): 要注册的键名（不含前缀）

        Returns:
            int: 注册的键值，非负；重复注册返回原值，不会返回 None。

        Notes:
            与 :meth:`get_key` 的区别：本方法**会创建**不存在的键；``get_key``
            只查询，未注册时返回 None。

        Modified by DeepSeek, 2026-11-20: 补前缀直接拼接、幂等、按前缀从 0 编号，以及与 get_key 的区别。
        """
        return core.seepage_reg_key(self.handle, make_c_char_p(ty), make_c_char_p(key))

    core.use(c_int64, 'seepage_get_key', c_void_p, c_char_p)

    def get_key(self, key):
        """
        返回键值：主要用于存储指定的属性ID

        Args:
            key (str): 要获取键值的键

        Returns:
            int: 键值，如果键值小于9999则返回，否则不返回

        Notes:
            内核里是 ``seepage_get_key`` → ``has_keys_ty::get_key``：
            未注册时返回 ``std::numeric_limits<long long>::max()``（2^63-1）。Python 侧
            统一把 ``>= 9999`` 当"没有"处理并返回 None，所以**合法的键值必须 < 9999**
            （这也是 ``set_key`` 遇到 ``value >= 9999`` 会删键的原因）。
            本方法**不会**创建键，要创建请用 :meth:`reg_key` / ``reg_*_key``。

        Modified by DeepSeek, 2026-11-20: 补实现出处、未注册的返回值、9999 上限与
            "只查不建"。
        """
        val = core.seepage_get_key(self.handle, make_c_char_p(key))
        if val < 9999:
            return val
        else:
            return None

    core.use(None, 'seepage_set_key', c_void_p, c_char_p, c_int64)

    def set_key(self, key, value):
        """
        设置键值. 会直接覆盖现有的键值

        Args:
            key (str): 要设置键值的键
            value (int): 要设置的键值

        Returns:
            self: 返回当前对象
        """
        if value is None:
            self.del_key(key)
            return self
        if value >= 9999:
            self.del_key(key)
            return self
        else:
            core.seepage_set_key(self.handle, make_c_char_p(key), value)
            return self

    core.use(None, 'seepage_del_key', c_void_p, c_char_p)

    def del_key(self, key, *keys):
        """
        删除键值

        Args:
            key (str): 要删除的第一个键
            *keys (str): 要删除的其他键

        Returns:
            self: 返回当前对象
        """
        core.seepage_del_key(self.handle, make_c_char_p(key))
        if len(keys) > 0:
            for key in keys:
                self.del_key(key=key)
        return self

    core.use(None, 'seepage_clear_keys', c_void_p)

    def clear_keys(self):
        """
        清除模型中的所有键值

        Returns:
            self: 返回当前对象
        """
        core.seepage_clear_keys(self.handle)
        return self

    def reg_model_key(self, key):
        """
        注册并返回用于model的键值

        模型属性存在内核的 ``_Myattrs`` 里（和 Cell / Face / FluData 的自定义属性
        同一套机制），键名带 ``m_`` 前缀：``dt`` → ``m_dt``。tfc 的标准模型属性是
        ``dt`` / ``time`` / ``step`` / ``cfl`` / ``flow_cfl`` / ``thermal_cfl`` /
        ``dv_relative`` / ``dt_min`` / ``dt_max`` / ``vis_min`` / ``vis_max``
        （见 ``zmlx.tfc._main`` 的模块文档）。

        Args:
            key (str): 要注册的键

        Returns:
            int: 注册的键值，非负；重复注册同一个键返回已有编号（幂等）。

        Modified by DeepSeek, 2026-11-19: 补 ``m_`` 前缀、存储位置与标准模型属性清单。

        Modified by DeepSeek, 2026-11-20: 补幂等语义与非负返回值。
        """
        return self.reg_key('m_', key)

    def reg_cell_key(self, key):
        """
        注册并返回用于 **Cell** 的键值（内部为 ``reg_key('n_', key)``）。

        Args:
            key (str): 要注册的键名（不含前缀），如 ``'temperature'`` / ``'mc'``。

        Returns:
            int: 键值，非负；重复注册返回已有值（幂等，不会返回 None）。

        Notes:
            Cell 的自定义属性存放在内核的 ``_Myattrs`` 数组中；``n_`` 前缀下的编号
            从 0 开始，与 Face / 流体的编号互不影响。

        Modified by DeepSeek, 2026-11-20: 补前缀、幂等、编号范围与返回说明。
        """
        return self.reg_key('n_', key)

    def reg_face_key(self, key):
        """
        注册并返回用于 **Face** 的键值（内部为 ``reg_key('b_', key)``）。

        Args:
            key (str): 要注册的键名（不含前缀），如 ``'g0'`` / ``'area'`` /
                ``'length'`` / ``'perm'`` / ``'igr'``。

        Returns:
            int: 键值，非负；重复注册返回已有值（幂等，不会返回 None）。

        Notes:
            Face 的自定义属性存放在内核的 ``_Myattrs`` 数组中；``b_`` 前缀下的编号
            从 0 开始，与 Cell / 流体的编号互不影响。

        Modified by DeepSeek, 2026-11-20: 补前缀、幂等、常用键名与返回说明。
        """
        return self.reg_key('b_', key)

    def reg_flu_key(self, key):
        """
        注册并返回用于**流体**（FluidData）的键值（内部为 ``reg_key('f_', key)``）。

        Args:
            key (str): 要注册的键名（不含前缀），如 ``'temperature'`` /
                ``'specific_heat'``。

        Returns:
            int: 键值，非负；重复注册返回已有值（幂等，不会返回 None）。

        Notes:
            流体属性是 FluidData 的自定义属性；``f_`` 前缀下的编号从 0 开始，
            与 Cell / Face 的编号互不影响。

        Modified by DeepSeek, 2026-11-20: 补前缀、幂等、常用键名与返回说明。
        """
        return self.reg_key('f_', key)

    def get_model_key(self, key):
        """
        返回用于model的键值（不注册；不存在时返回 None）

        键名带 ``m_`` 前缀：``get_model_key('dt')`` 等价于 ``get_key('m_dt')``。

        Args:
            key (str): 要获取键值的键

        Returns:
            int: 键值；未注册时返回 None

        Modified by DeepSeek, 2026-11-19: 补前缀、不注册语义与未注册时返回 None。
        """
        return self.get_key('m_' + key)

    def get_cell_key(self, key):
        """
        查询用于 **Cell** 的键值（``get_key('n_' + key)``，**不注册**）。

        Args:
            key (str): 键名（不含 ``n_`` 前缀）。

        Returns:
            int or None: 已注册时返回键值；未注册（或键值 >= 9999）返回 None。

        Modified by DeepSeek, 2026-11-20: 补前缀、不注册语义与未注册时的返回值。
        """
        return self.get_key('n_' + key)

    def get_face_key(self, key):
        """
        查询用于 **Face** 的键值（``get_key('b_' + key)``，**不注册**）。

        Args:
            key (str): 键名（不含 ``b_`` 前缀）。

        Returns:
            int or None: 已注册时返回键值；未注册（或键值 >= 9999）返回 None。

        Modified by DeepSeek, 2026-11-20: 补前缀、不注册语义与未注册时的返回值。
        """
        return self.get_key('b_' + key)

    def get_flu_key(self, key):
        """
        查询用于**流体**的键值（``get_key('f_' + key)``，**不注册**）。

        Args:
            key (str): 键名（不含 ``f_`` 前缀）。

        Returns:
            int or None: 已注册时返回键值；未注册（或键值 >= 9999）返回 None。

        Modified by DeepSeek, 2026-11-20: 补前缀、不注册语义与未注册时的返回值。
        """
        return self.get_key('f_' + key)

    core.use(None, 'seepage_get_keys', c_void_p, c_void_p)

    def get_keys(self):
        """
        返回所有的keys（作为dict）

        Returns:
            dict: 包含所有键值的字典
        """
        s = String()
        core.seepage_get_keys(self.handle, s.handle)
        return eval(s.to_str())

    def set_keys(self, **kwargs):
        """
        设置keys. 会覆盖现有的键值.

        Args:
            **kwargs: 要设置的键值对

        Returns:
            self: 返回当前对象
        """
        for key, value in kwargs.items():
            self.set_key(key, value)
        return self

    core.use(None, 'seepage_get_tags', c_void_p, c_void_p)

    def get_tags(self):
        """
        返回所有的tags（作为set）

        内核侧 ``tags_to_str`` 序列化成 ``{"a", "b", }`` 形式，再由 Python ``eval``
        解析成 set；因此 tag 里**不要包含双引号 / 反斜杠**，否则解析会坏。

        Returns:
            set: 包含所有标签的集合

        Modified by DeepSeek, 2026-11-19: 补实现方式（内核字符串 + eval）与
        "tag 里别放引号/反斜杠"的限制。
        """
        s = String()
        core.seepage_get_tags(self.handle, s.handle)
        return eval(s.to_str())

    core.use(c_double, 'seepage_get_attr', c_void_p, c_size_t)
    core.use(None, 'seepage_set_attr', c_void_p, c_size_t, c_double)

    def get_attr(self, index, default_val=None, **valid_range):
        """
        模型的第index个自定义属性（键名带 ``m_`` 前缀；属性存在内核的 ``_Myattrs``
        里，见，和 Cell / Face / FluData 的自定义属性是同一套
        机制）。

        若 ``index`` 是字符串，会通过 ``get_model_key`` 解析（**不注册**）；未注册时
        返回 default_val。数值版的有效范围默认是 ``(-1e100, 1e100)``，而缺失属性在
        内核里是哨兵 ``1e200``，落在范围外 ⇒ 返回 default_val（而不是 1e200）。

        Args:
            index (int or str): 自定义属性的索引或键
            default_val (any, optional): 如果属性不存在或不在有效范围内，
                返回的默认值。默认为None。
            **valid_range: 属性的有效范围（left / right）

        Returns:
            any: 自定义属性的值，如果属性不存在或不在有效范围内，返回默认值。

        Modified by DeepSeek, 2026-11-19: 补 ``m_`` 前缀、存储位置、字符串键不注册、
        以及哨兵 1e200 落在默认范围外因此返回 default_val 的语义。

        Notes:
            内核里是 ``seepage_get_attr`` → ``has_attrs_ty::get_attr``：
            下标越界返回哨兵 ``ZML_ATTR_INF = 1e200``；下标 ``>= ZML_ATTR_NMAX = 1000``
            也不会报错（同样返回哨兵，写入时则被静默丢弃）。属性长度 ``attr_n`` 只增不减。

        Modified by DeepSeek, 2026-11-20: 补实现出处，以及越界 / 超 NMAX 时的哨兵行为。
        """
        if isinstance(index, str):
            index = self.get_model_key(key=index)
        if index is None:
            return default_val
        value = core.seepage_get_attr(self.handle, index)
        if attr_in_range(value, **valid_range):
            return value
        else:
            return default_val

    def set_attr(self, index, value):
        """
        设置模型的第index个自定义属性（键名带 ``m_`` 前缀）。

        若 ``index`` 是字符串，会通过 ``reg_model_key`` **注册**该键（不存在就新建）；
        ``value=None`` 时写入哨兵 ``1e200``，等价于"删除 / 置无效"。

        Args:
            index (int or str): 自定义属性的索引或键
            value (float): 要设置的属性值；None ⇒ 写哨兵 1e200

        Returns:
            self: 返回当前对象

        Modified by DeepSeek, 2026-11-19: 补 ``m_`` 前缀、字符串键会注册、以及
        value=None 写哨兵 1e200 的语义。

        Notes:
            内核里是 ``seepage_set_attr`` → ``has_attrs_ty::set_attr``：
            下标 ``>= ZML_ATTR_NMAX = 1000`` 时**静默丢弃**（既不报错也不写入）；
            写入大于当前长度的下标会把数组补到该长度（中间填 1e200 哨兵）。

        Modified by DeepSeek, 2026-11-20: 补实现出处、超 NMAX 静默丢弃与数组自动补齐。
        """
        if isinstance(index, str):
            index = self.reg_model_key(key=index)
        if index is None:
            return self
        if value is None:
            value = 1.0e200
        core.seepage_set_attr(self.handle, index, value)
        return self

    core.use(c_size_t, 'seepage_get_nearest_cell_id', c_void_p, c_double, c_double, c_double, c_size_t, c_size_t)

    def get_nearest_cell(self, pos, i_beg=None, i_end=None) -> Optional['Cell']:
        """
        返回与给定位置距离最近的cell (在[i_beg, i_end)的范围内搜索)

        Args:
            pos (tuple | list): 位置坐标 (x, y, z) 注意，如果希望忽略某一个坐标维度，则将相应的维度设置为None
            i_beg (int, optional): 搜索范围的起始索引。默认为None。
            i_end (int, optional): 搜索范围的结束索引。默认为None。

        Returns:
            Cell: 距离给定位置最近的cell对象，如果未找到则返回None。
        """
        cell_n = self.cell_number
        if cell_n > 0:
            pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]
            index = core.seepage_get_nearest_cell_id(
                self.handle,
                pos[0],
                pos[1],
                pos[2],
                i_beg if i_beg is not None else 0,
                i_end if i_end is not None else cell_n)
            return self.get_cell(index)
        else:
            return None

    core.use(None, 'seepage_clone', c_void_p, c_void_p)

    def clone(self, other: 'Seepage') -> 'Seepage':
        """
        从另外一个模型克隆数据.

        Args:
            other (Seepage): 要克隆数据的源模型

        Returns:
            self: 返回当前对象
        """
        if other is not None:
            assert isinstance(other, Seepage)
            core.seepage_clone(self.handle, other.handle)
        return self

    def get_copy(self) -> 'Seepage':
        """
        返回一个拷贝.

        Returns:
            Seepage: 当前模型的拷贝对象
        """
        res = Seepage()
        res.clone(self)
        return res

    core.use(None, 'seepage_clone_cells', c_void_p, c_void_p, c_size_t, c_size_t, c_size_t)

    def clone_cells(self, ibeg0: int, other: 'Seepage', ibeg1: int, count: int) -> 'Seepage':
        """
        拷贝Cell数据:
            将other的[ibeg1, ibeg1+count)范围内的Cell的数据，
            拷贝到self的[ibeg0, ibeg0+count)范围内的Cell
        此函数会自动跳过不存在的CellID.
            since 2023-4-20

        Args:
            ibeg0 (int): 目标模型中Cell的起始索引
            other (Seepage): 源模型
            ibeg1 (int): 源模型中Cell的起始索引
            count (int): 要拷贝的Cell数量

        Returns:
            None
        """
        if count > 0:
            assert isinstance(other, Seepage), 'other must be a Seepage object'
            core.seepage_clone_cells(self.handle, other.handle, ibeg0, ibeg1, count)
        return self

    core.use(None, 'seepage_clone_inner_faces', c_void_p, c_void_p, c_size_t, c_size_t, c_size_t)

    def clone_inner_faces(self, ibeg0: int, other: 'Seepage', ibeg1: int, count: int):
        """
        拷贝Face数据:
            将other的[ibeg1, ibeg1+count)范围内的Cell对应的Face，
            拷贝到self的[ibeg0, ibeg0+count)范围内的Cell对应的Face
        此函数会自动跳过不存在的CellID.
            since 2023-9-3

        Args:
            ibeg0 (int): 目标模型中Cell对应的Face的起始索引
            other (Seepage): 源模型
            ibeg1 (int): 源模型中Cell对应的Face的起始索引
            count (int): 要拷贝的Cell对应的Face的数量

        Returns:
            None
        """
        if count <= 0:
            return
        assert isinstance(other, Seepage), 'other must be a Seepage object'
        core.seepage_clone_inner_faces(self.handle, other.handle, ibeg0, ibeg1, count)

    core.use(None, 'seepage_update_den',
             c_void_p, c_size_t, c_size_t, c_size_t,
             c_void_p, c_size_t,
             c_double, c_double, c_double, c_void_p)

    def update_den(self, fluid_id=None, kernel=None,
                   relax_factor=1.0,
                   fa_t=None, min=-1, max=-1, pool=None):
        """
        更新流体的密度。其中
            fluid_id为需要更新的流体的ID (当None的时候，则更新所有)
            kernel为Interp2(p,T)
            relax_factor为松弛因子，限定密度的最大变化幅度.

        注意:
            当 relax_factor <= 0的时候，内核不会执行任何更新
            (since 2023-9-27)

        Args:
            fluid_id (int, optional): 需要更新的流体的ID，默认为None，
                表示更新所有流体
            kernel (Interp2, optional): 插值函数，默认为None
            relax_factor (float, optional): 松弛因子，
                限定密度的最大变化幅度，默认为1.0
            fa_t (int): 流体 ``temperature`` 属性的ID（``f_temperature``，K）
            min (float, optional): 密度的最小值，默认为-1
            max (float, optional): 密度的最大值，默认为-1
            pool: 线程池. 如果给定，则此函数会立即退出。请在后续同步线程池内的任务

        Returns:
            None

        Modified by DeepSeek, 2026-11-19: 明确 ``fa_t`` 是流体 ``temperature``
        属性（不是 Cell 温度）。

        Notes:
            内核里是 ``seepage_update_den`` → 内核：

            - ``fluid_id`` 为 None（``parse_fid3(None)`` 得到全 ``IDX_INF``）时走
              ``update_den(model, iattr_T, relax_factor)``：对**每个 FluDef** 用它的
              ``den(p,T)`` 更新对应流体；给了 ``fluid_id`` 时只更新那条路径上的流体。
            - ``kernel``（Interp2）给定时优先用它；它是**空曲线**时整个函数直接返回。
              ``kernel=None`` 时用模型内置的 ``FluDef.den``。
            - ``relax_factor`` 进内核后被夹到 ``[0, 1]``；``<= 0`` 时 Python 与内核
              **都**直接返回（一次也不更新）。
            - ``min`` / ``max`` 是密度的搜索区间；任一为负（默认 -1）时自动改成
              ``[0.5*当前密度, 2.0*当前密度]``，并且必须落在 ``[1e-10, 1e10]`` 内
              （否则 ``ZML_VERIFY`` 抛错）。
            - 求解方式是二分（最多 50 次、相对区间 1e-6）：找一个密度，使"该流体在这个
              压力下的体积 + 其余流体体积"与 ``pore.get_p(v)`` 自洽。
            - 逐流体跳过条件：体积占该 Cell 总流体体积 ``< 0.001``、质量可忽略、或没有
              ``fa_t`` 属性。这里的压力是**由体积和孔隙弹性算出的**（不是 Cell 的
              ``pre`` 属性）。

        Modified by DeepSeek, 2026-11-20: 补实现出处、两条代码路径、relax_factor 的夹紧、
            min/max 的负值回退、二分求解与逐流体跳过条件。
        """
        if relax_factor <= 0:
            return
        assert isinstance(fa_t, int)
        core.seepage_update_den(
            self.handle, *parse_fid3(fluid_id),
            kernel.handle if isinstance(kernel, Interp2) else 0,
            fa_t, relax_factor, min, max,
            pool.handle if isinstance(pool, ThreadPool) else 0
        )

    core.use(None, 'seepage_update_mixture_den', c_void_p,
             c_size_t,
             c_void_p,
             c_size_t, c_double, c_double, c_double, c_void_p
             )

    def update_mixture_den(self, index, ptm2den, fa_t, relax_factor=1.0, lr=-1, rr=-1, pool=None):
        """
        更新混合物的密度.
        Args:
            index (int): 混合物的索引
            ptm2den: 回调函数，用于给定压力、温度，以及给定各个组分的质量来计算密度
            fa_t (int): 流体 ``temperature`` 属性的ID（``f_temperature``，K）
            relax_factor: 松弛因子
            lr: 密度允许的最小值
            rr: 密度允许的最大值
            pool: 线程池对象(如果为None，则直接执行)

        Modified by DeepSeek, 2026-11-19: 明确 ``fa_t`` 是流体 ``temperature``
        属性（不是 Cell 温度）。
        """
        core.seepage_update_mixture_den(
            self.handle, index, ptm2den, fa_t, relax_factor, lr, rr, pool.handle if isinstance(pool, ThreadPool) else 0
        )

    core.use(None, 'seepage_update_vis',
             c_void_p, c_size_t, c_size_t, c_size_t,
             c_void_p, c_size_t, c_size_t, c_double,
             c_double, c_double, c_void_p)

    def update_vis(self, fluid_id=None, kernel=None, ca_p=None, fa_t=None,
                   relax_factor=0.3, min=1.0e-7, max=1.0, pool=None):
        """
        更新流体的粘性系数。
        Note:
            当不给定fluid_id的时候，则尝试更新所有流体的粘性
            （利用model内置的流体定义）；

        Note:
            当kernel为None的时候，使用模型内置的流体定义；

        注意:
            当 relax_factor <= 0的时候，内核不会执行任何更新
            (since 2023-9-27)

        Args:
            fluid_id (int, optional): 需要更新的流体的ID，
                默认为None，表示更新所有流体
            kernel (Interp2, optional): 插值函数，默认为None
            ca_p (int, optional): Cell 的**迭代压力**属性的ID（tfc 里是 ``pre``），
                默认为None。为 None 时，内核改用"由流体体积和孔隙弹性算出的压力"
                （即 ``cell.pre`` 的值）；指定了 ID 时**不回退**：没有该属性的 Cell
                会被跳过（不更新粘性）。
            fa_t (int): 流体 ``temperature`` 属性的ID（``f_temperature``，K）
            relax_factor (float, optional): 松弛因子，
                限定粘性系数的最大变化幅度，默认为0.3
            min (float, optional): 粘性系数的最小值，默认为1.0e-7
            max (float, optional): 粘性系数的最大值，默认为1.0
            pool: 线程池. 如果给定，则此函数会立即退出。请在后续同步线程池内的任务

        Returns:
            None

        Modified by DeepSeek, 2026-11-19: 补 ca_p 的含义 —— 是 Cell 的 ``pre``
        迭代压力属性；None 时内核回退到按孔隙弹性算出的压力。另明确 ``fa_t``
        是流体 ``temperature`` 属性（不是 Cell 温度）。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— 指定 ca_p 时缺该属性的 Cell
        会被跳过（不回退）。

        Notes:
            内核里是 ``seepage_update_vis`` → 内核：

            - 不给 ``fluid_id``（默认）时走"全流体"路径：``p`` 先取 ``ca_p`` 属性，没有
              该属性就**回退**到 ``pore.get_p(总流体体积)``（这就是"None 时按孔隙弹性
              算压力"的出处）；然后遍历模型的 FluDef，用各自的 ``vis(p,T)`` 更新对应
              流体（``FluDef.vis`` 为空的跳过）。
            - 给了 ``fluid_id`` 时走"指定流体"路径：要求**每个** Cell 都有 ``ca_p``
              属性，缺了就跳过该 Cell（**不回退**）；``kernel`` 为空时用该 FluDef 的
              ``vis``，``kernel`` 是空曲线时整个函数直接返回。
            - 目标值先夹到 ``[min, max]``，再按 ``relax_factor``（夹到 ``[0, 1]``）向它
              松弛；``relax_factor <= 0`` 时 Python 与内核都直接返回。
            - 逐流体跳过条件：质量可忽略（``< ZML_MASS_MIN*1e10``）、没有 ``fa_t`` 属性。

            ⚠️ 默认 ``max = 1.0`` 意味着**粘度超过 1 Pa·s 的流体会被压到 1**；水
            （1e-3）没问题，重油 / 沥青之类要自己放宽 ``max``。

        Modified by DeepSeek, 2026-11-20: 补实现出处、两条路径（含"全流体"路径的 p
            回退）、夹紧与松弛顺序、跳过条件，以及默认 ``max=1`` 的坑。
        """
        if relax_factor <= 0:
            return
        if ca_p is None:
            # 此时，利用流体的体积来计算压力 (不可以指定流体ID：此时更新所有的流体)
            ca_p = IDX_INF
            assert fluid_id is None
        else:
            assert isinstance(ca_p, int)
        assert isinstance(fa_t, int)
        if kernel is None:
            kernel_handle = 0
        else:
            assert isinstance(kernel, Interp2)
            kernel_handle = kernel.handle
        core.seepage_update_vis(
            self.handle, *parse_fid3(fluid_id),
            kernel_handle, ca_p, fa_t,
            relax_factor, min, max,
            pool.handle if isinstance(pool, ThreadPool) else 0
        )

    core.use(None, 'seepage_update_pore', c_void_p, c_size_t, c_size_t, c_double)

    def update_pore(self, ca_v0, ca_k, relax_factor=0.01) -> 'Seepage':
        """
        更新pore的属性，使得当前压力下，孔隙空间的体积可以逐渐逼近真实值
        (真实值由ca_v0和ca_k定义的属性给定).
        注意：这个函数仅更新那些定义了ca_v0和ca_k属性的Cell。

        ⚠️ ``ca_v0`` / ``ca_k`` 是 Cell 的**自定义属性**（键名通常注册为 ``'v0'`` /
        ``'k'``），**不是**原生 ``cell.v0`` / ``cell.k``（那是 pore 对象里的值）。
        tfc 主流程不用它（孔隙由 ``set_pore`` 直接设）；它适合"用场/数组描述孔隙
        弹性"的场景。

        Args:
            ca_v0 (int): 孔隙初始体积属性的ID
            ca_k (int): 孔隙压缩系数属性的ID
            relax_factor (float, optional): 松弛因子，默认为0.01

        Returns:
            self: 返回当前对象

        Modified by DeepSeek, 2026-11-19: 补说明 —— ca_v0 / ca_k 是 Cell 自定义
        属性，不是原生 cell.v0 / cell.k；并注明 tfc 主流程不使用它。

        Notes:
            内核里是 ``seepage_update_pore`` → 内核：

            - ``relax_factor <= 1e-10`` 时直接返回；
            - 对每个 Cell 读 ``ca_v0`` / ``ca_k`` 属性（缺失时是 ``1e200`` 哨兵，
              ``> 1e50`` 就当没有 → 跳过该 Cell）；
            - 用当前压力 ``p = pore.get_p(总流体体积)`` 和
              ``elastic_pore_ty(v0, k).get_v(p)`` 算出目标体积 ``v``（下限 1e-20），
              再 ``pore.set_v0(p, v, relax_factor)`` 反解新的 ``v0`` ——
              等价于"保持当前压力、把孔隙体积向属性给出的目标值挪一步"。

        Modified by DeepSeek, 2026-11-20: 补实现出处、relax_factor 阈值、哨兵跳过，以及
            "保持压力、挪体积"的实际做法。
        """
        core.seepage_update_pore(self.handle, ca_v0, ca_k, relax_factor)
        return self

    core.use(None, 'seepage_thermal_exchange',
             c_void_p, c_size_t, c_void_p,
             c_double,
             c_size_t, c_size_t, c_size_t)

    core.use(None, 'seepage_exchange_heat',
             c_void_p, c_double,
             c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t, c_void_p)

    def exchange_heat(self, fid=None, thermal_model=None,
                      dt=None, ca_g=None,
                      ca_t=None, ca_mc=None,
                      fa_t=None, fa_c=None, pool=None
                      ):
        """
        流体和固体交换热量。
        读 Cell 的 ``temperature``（ca_t）、``mc``（ca_mc）、``g_heat``（ca_g），并把
        新的 Cell 温度写回 ``temperature``；流体侧用 ``temperature`` / ``specific_heat``
        两个属性（fa_t / fa_c）。
        注意：
            1. 当thermal_model为None的时候，则在Seepage内部交换热量，
                此时，必须定义ca_t, ca_mc两个属性
            2. 当fid为None的时候，将所有的流体视为整体，与固体交换。
                此时，会计算各个流体的平均温度，并且，此函数运行之后
                各个流体的温度将相等

        Args:
            fid (int, optional): 流体的ID，默认为None
            thermal_model (Thermal, optional): 热模型，默认为None
            dt (float, optional): 时间步长，默认为None
            ca_g (int, optional): Cell 的**流体-固体换热系数**属性的ID（tfc 里是
                ``g_heat``，**不是重力**），默认为None
            ca_t (int, optional): Cell 的温度属性的ID（``temperature``），默认为None
            ca_mc (int, optional): Cell 的热容（质量×比热）属性的ID（``mc``），默认为None
            fa_t (int, optional): **流体**的温度属性的ID（``temperature``），默认为None
            fa_c (int, optional): **流体**的比热属性的ID（``specific_heat``），默认为None
            pool: 线程池

        Returns:
            None

        Modified by DeepSeek, 2026-11-19: 更正参数说明 —— ca_g 是 Cell 的
        流体-固体换热系数（g_heat，不是重力）；fa_t / fa_c 是**流体**属性，
        不是"面"属性；并注明读写 Cell 的 temperature / mc / g_heat。

        Notes:
            内核有两套实现：

            - ``thermal_model=None`` → ``seepage_exchange_heat`` →
              ``exchange_heats(model, dt, na_t, na_mc, fa_t, fa_c, na_g)``：对**每个
              Cell**，若 ``temperature`` / ``mc`` / ``g_heat`` 三个属性都存在，就先把
              Cell 内各流体温度按 ``m*c`` 加权成 ``T1``、热容求和成 ``mc1``，与固体的
              ``T2`` / ``mc2`` 按 ``g`` 交换一次，再把新的 ``T1`` 写回**每个**流体的
              ``temperature``（所以调用后 Cell 内各流体温度相同）。
            - ``thermal_model`` 给定时 → ``seepage_thermal_exchange`` →
              ``exchange_heats(model, fid, ...)``：与外部 ``Thermal`` 模型的同编号 Cell
              交换；``fid`` 越界（Python 用 ``100000000`` 表示 None）时把该 Cell 的
              **全部流体**当整体交换，否则只交换第 ``fid`` 个流体（还要求它有
              ``fa_t`` / ``fa_c`` 属性）。
            - 单次交换在 ``g <= 1e-20`` 或 ``dt <= 1e-20`` 时什么都不做；推进用的是
              ``get_velocity_after_slowdown_by_viscosity``（隐式/黏性衰减），不是简单的
              ``g*dt`` 显式差分，所以大的 ``g*dt`` 也不会炸。
            - Python 侧先判 ``dt``：``None`` 或 ``<= 1e-20`` 直接返回；``thermal_model``
              为 None 时缺 ``ca_g`` / ``ca_t`` / ``ca_mc`` / ``fa_t`` / ``fa_c`` 中任一者
              会先发 warning，然后**整批跳过**（不会只做一半）。

        Modified by DeepSeek, 2026-11-20: 补两套内核实现、属性缺失即跳过、加权温度、
            fid=None 用 100000000 的约定、隐式推进，以及 Python 侧的 dt / 参数检查。
        """
        if dt is None:
            return
        if dt <= 1.0e-20:
            return
        if thermal_model is None:  # 在模型的内部交换热量（流体和固体交换）
            assert fid is None
            all_right = True
            if ca_g is None:
                warn('ca_g is None in Seepage.exchange_heat')
                all_right = False
            if ca_t is None:
                warn('ca_t is None in Seepage.exchange_heat')
                all_right = False
            if ca_mc is None:
                warn('ca_mc is None in Seepage.exchange_heat')
                all_right = False
            if fa_t is None:
                warn('fa_t is None in Seepage.exchange_heat')
                all_right = False
            if fa_c is None:
                warn('fa_c is None in Seepage.exchange_heat')
                all_right = False
            if all_right:
                core.seepage_exchange_heat(
                    self.handle, dt, ca_g, ca_t, ca_mc, fa_t, fa_c,
                    pool.handle if isinstance(pool, ThreadPool) else 0
                )
            return
        else:
            assert isinstance(thermal_model, Thermal)
            if fid is None:
                fid = 100000000  # exchange with all fluid when fid not exists
            core.seepage_thermal_exchange(
                self.handle, fid,
                thermal_model.handle, dt, ca_g, fa_t, fa_c)
            return

    core.use(None, 'seepage_update_cond',
             c_void_p, c_size_t, c_size_t, c_size_t, c_double, c_void_p)

    def update_cond(self, ca_v0, fa_g0, fa_igr, relax_factor=1.0, pool=None) -> 'Seepage':
        """
        给定初始时刻各Cell的总流体体积 fv0、各Face的基准导流 g0、以及 v/fv0 到
        g/g0 的映射 gr，来更新此刻Face的cond。
        ca_v0 是 Cell 的属性ID（tfc 里是 ``fv0``），fa_g0 是 Face 的基准导流
        属性ID（tfc 里是 ``g0``），fa_igr 是 Face 选用的 gr 序号属性ID。

        计算式（内核）：
            cond ← relax_set(cond, max(1e-50, g0) * gr(s), relax_factor)
        其中 s = 被取到的 Cell 的 "v/fv0"（v 为当前流体体积，fv0 为初始总流体
        体积，含作为最后一种流体的固体）：
            - 上一步流过这条Face的流体体积 |dv| >= 1e-30 时取**上游端**
              （dv > 0 取 lnk.first，否则取 lnk.second）；
            - 否则（没有净流动）取两端的平均值。
            s 会被夹在 [0, 100]（> 1 是允许的，因为体积可能被压缩/膨胀放大）。
        gr 的取值会被夹在 [0, 10000]（注释明确"可能大于 1"）。

        基准 ``fa_g0`` 从哪来：通常由 ``tfc.set_face`` / ``tfc.set_model`` /
        ``tfc.create`` 的 ``bk_g`` 备份（``g0 = area*perm/length``），也可手工
        ``face.set_attr(model.reg_face_key('g0'), 值)``。改了几何或渗透率之后
        要重算基准，用 :meth:`update_g0`（它只写 g0，不改 cond）。

        ⚠️ 以下Face会被**静默跳过**（cond保持原值，不报错），
            排查"改了gr没效果"时按这个顺序查：
            1. Face 没有 ``fa_g0`` 属性，或 g0 < 0（约定用负值表示"此Face不更新"），
               或 g0 > 1e30（兜住哨兵与荒谬值）；
            2. Face 没有 ``fa_igr`` 属性，或其值四舍五入后越界
               （<0 或 >= ``gr_number``）；
            3. 该编号的gr是**空曲线**（只 ``gr_number = n`` 扩容而未填充）；
            4. **被取到的那一端** Cell 缺少 ``ca_v0``，或 v0 不在 (1e-20, 1e10) 内
               （有净流动时只看上游端；无净流动时两端都参与平均，任一端无效都可能
               使平均值 < 0 而跳过）。

        ⚠️ 键 vs 属性：``tfc._cond.iterate`` 会先检查 ``fv0`` / ``g0`` / ``igr``
            三个**键**是否已注册；任一没注册，它根本不会调用本函数。三个键都在时，
            上面列的是**单条 Face / Cell** 的属性缺失导致的跳过。

        ⚠️ 隐含前提：模型里必须**已经弹出固体**，让 Cell 的流体体积 v 只统计流体。
            若 ``has_solid`` 而没 ``pop_fluids``，v 会含固体，s 偏大（通常到 1），
            gr 折减失效。反过来，``fv0`` 本身应保留初始总流体体积（含固体，全饱和
            时即初始压力下的孔隙体积），这样弹出固体后 v/fv0 才是 ``create_krf`` 的
            流体体积分数；不要先弹出固体再备份 fv0。

        Args:
            ca_v0 (int): 初始时刻各Cell流体体积属性的ID（``tfc`` 里是 ``fv0``）
            fa_g0 (int): 各Face的初始导流的属性ID（``tfc`` 里是 ``g0``）
            fa_igr (int): 各Face选用的gr的序号属性的ID（``tfc`` 里是 ``igr``）
            relax_factor (float, optional): 松弛因子，1.0为直接赋值；
                ``tfc`` 每步用的是0.3（逐步逼近，避免cond跳变）。默认为1.0
            pool: 线程池（ThreadPool）；给定时会**投递到池里异步执行**，
                调用后不保证已完成，需要 ``pool.sync()``。

        Returns:
            self: 返回当前对象

        Modified by DeepSeek, 2026-11-19: 补充基准 g0 的来源（tfc 的 bk_g /
        reg_face_key）与"改几何后用 update_g0 重算"的说明。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— 补 g0>1e30 的跳过、
        “被取到的那一端”缺 v0 的语义、键注册与属性缺失的区别，以及 fv0 含固体的
        约定。

        Notes:
            内核里是 ``seepage_update_cond`` → 内核（上面列的
            跳过条件逐条对应源码）。补充三点：

            - 模型里**一条 gr 都没有**（``get_vgr().empty()``）时整个函数直接返回，
              连 Face 都不会扫；
            - 更新用的是 ``relax_set(cond, target, relax_factor)``，即
              ``cond += (target - cond) * clamp(relax_factor, 0, 1)``：``1.0`` 是直接
              赋值，``0.3`` 是每步走 30%，``<= 0`` 等于不动；
            - "上一步的流量"取 ``bond.get_dv()``（各流体 dv 的**和**），
              ``|dv| < 1e-30`` 视为无净流动。

        Modified by DeepSeek, 2026-11-20: 补"gr 为空时整体返回"、relax_set 的公式与
            relax_factor 的夹紧，以及 dv 的取法。
        """
        core.seepage_update_cond(
            self.handle, ca_v0, fa_g0, fa_igr, relax_factor,
            pool.handle if isinstance(pool, ThreadPool) else 0
        )
        return self

    core.use(None, 'seepage_update_g0',
             c_void_p, c_size_t, c_size_t, c_size_t, c_size_t)

    def update_g0(self, fa_g0, fa_k, fa_s, fa_l) -> 'Seepage':
        """
        对于所有的face，根据它的渗透率，面积和长度来计算 **g0 属性**
        （即"流体饱和的时候"的基准导流系数）。原文档写的是"计算cond"，
        与实现**不符** —— 见下面的 ⚠️。

        计算式（内核 ``zml::seepage::update_g0``）::

            g0 = (area / length) * perm

        注意内核里是**先除后乘**（``s = attr(area)/attr(length)`` 再 ``s*k``），
        与你手写 ``area*perm/length`` 在浮点末位上可能不同，但量纲一致。

        ⚠️ **它只写 g0，不改 cond**（实测：把 cond 设为 123 再调用，g0 变了、
        cond 仍是 123）。所以调用它之后有两种后续：
            1. 等下一次 ``update_cond``：它按 ``cond = g0 * gr(v/fv0)`` 把 cond 拉过去；
            2. 自己再 ``face.cond = face.get_attr(g0)`` 同步一次。
        另外它**不写 ``igr``**，也不管 Cell 的 ``fv0`` —— 这三样（g0/igr/fv0）
        才是 gr 更新的完整前提（``fv0`` 应包含初始固体，见 :meth:`update_cond`）。

        典型用途：网格/渗透率被改动（例如裂缝网络重建、渗透率场更新）之后，
        重算一遍基准 g0，让后续的 gr 折减基于新的骨架。

        ⚠️ 前置条件：``fa_k`` / ``fa_s`` / ``fa_l`` 指向的属性必须**每条 Face 都有**。
        缺失时内核的 ``get_attr`` 读到哨兵 ``1.0e200``（``ZML_ATTR_INF``），随后必然
        撞上两条 ``ZML_VERIFY`` 之一并抛异常：``0 <= perm < 1e20``（perm 缺失 ⇒ 读到
        1e200，直接失败）、``1e-20 < area/length < 1e20``（area 或 length 缺失 ⇒ 比例
        极大或极小，基本都失败）。另外 ``set_attr`` 在索引 >= ``ZML_ATTR_NMAX = 1000``
        时**静默丢弃**写入。所以先把这三条属性配齐，不要指望"它会静默跳过"。

        此函数非必须，可以基于numpy在Python层面实现同样的功能，后续可能会移除.
        （numpy 版：``faces.cond`` 那套 ``faces_write/read(idx)`` 通道同样能批量读写 g0，
        但注意那条通道也只动属性、不动 cond。）

        ⚠️ 在内核里，``perm`` 和 ``length`` 基本只有这里读（``area`` 还会被含惯性的
        流动分支读取，见 ``FlowSol.iterate`` 的 ``fa_s``）。也就是说，改了 ``perm``
        之后**没有别的东西会替你重算 cond / g0** —— 这正是本函数存在的主要理由。

        ⚠️ 别和内核里的同名导出混淆：那个走
        ``zml::pnw::update_g0``，是对 ``Vector`` 算 ``g0 = s1*k`` 的孔隙网络
        版本，Python侧没有绑定，也和Face的自定义属性无关。

        Args:
            fa_g0 (int): 各Face的基准导流属性的ID（``tfc`` 里是 ``g0``）
            fa_k (int): 各Face的渗透率属性的ID（``tfc`` 里是 ``perm``）
            fa_s (int): 各Face的面积属性的ID（``tfc`` 里是 ``area``）
            fa_l (int): 各Face的长度属性的ID（``tfc`` 里是 ``length``）

        Returns:
            self: 返回当前对象

        Modified by DeepSeek, 2026-11-19: 补充与 pnw 同名导出（Vector 版）的区别；
        并说明内核里 perm / length 基本只在本函数读取，改渗透率后没有别处替你
        重算 cond / g0。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— 缺失属性可能触发 ZML_VERIFY
        或把哨兵写进 g0，不是“不会报错”；并补 set_attr 的 NMAX 静默丢弃。

        Modified by DeepSeek, 2026-11-20: 复核更正 —— 对照内核后确认
        缺失 perm（= 1e200）必然触发 ``ZML_VERIFY(0 <= k && k < 1e20)``，缺失
        area/length 也基本一定触发比例那条 VERIFY，不存在"哨兵被写进 g0"的情形。
        """
        core.seepage_update_g0(self.handle, fa_g0, fa_k, fa_s, fa_l)
        return self

    core.use(None, 'seepage_diffusion',
             c_void_p, c_double,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_void_p, c_size_t, c_void_p, c_size_t, c_void_p, c_size_t,
             c_void_p, c_size_t,
             c_double, c_void_p)

    def diffusion(self, dt, fid0, fid1, *,
                  ps0=None, ls0=None, vs0=None,
                  pk=None, lk=None, vk=None,
                  pg=None, lg=None, vg=None,
                  ppg=None, lpg=None, vpg=None,
                  ds_max=0.05, face_groups=None):
        """
        扩散.
        其中fid0和fid1定义两种流体。在扩散的时候，相邻Cell的这两种流体会进行交换，
            但会保证每个Cell的流体体积不变；
            其中vs0定义两种流体压力相等的时候fid0的饱和度；
            vk当饱和度变化1的时候，压力的变化幅度；
            vg定义face的导流能力(针对fid0和fid1作为一个整体);
            vpg定义流体fid0受到的重力减去fid1的重力在face上的投影;
            ds_max为允许的饱和度最大的改变量

        Args:
            dt (float): 时间步长
            fid0 (int): 第一种流体的ID
            fid1 (int): 第二种流体的ID
            ps0 (ctypes.c_void_p, optional): 饱和度指针，默认为None
            ls0 (int, optional): 饱和度指针的长度，默认为None
            vs0 (Vector, optional): 饱和度向量，默认为None
            pk (ctypes.c_void_p, optional): 压力变化幅度指针，默认为None
            lk (int, optional): 压力变化幅度指针的长度，默认为None
            vk (Vector, optional): 压力变化幅度向量，默认为None
            pg (ctypes.c_void_p, optional): 导流能力指针，默认为None
            lg (int, optional): 导流能力指针的长度，默认为None
            vg (Vector, optional): 导流能力向量，默认为None
            ppg (ctypes.c_void_p, optional): 重力投影指针，默认为None
            lpg (int, optional): 重力投影指针的长度，默认为None
            vpg (Vector, optional): 重力投影向量，默认为None
            ds_max (float, optional): 允许的饱和度最大的改变量，默认为0.05
            face_groups (Groups, optional): 面分组，默认为None

        Returns:
            None
        """
        if ps0 is None:
            if isinstance(vs0, Vector):
                warn(
                    'parameter <vs0> of Seepage.diffusion '
                    'will be removed after 2025-4-6',
                    DeprecationWarning, stacklevel=2)
                if vs0.size > 0:
                    ps0 = vs0.pointer
                    ls0 = vs0.size

        if pk is None:
            if isinstance(vk, Vector):
                warn(
                    'parameter <vk> of Seepage.diffusion '
                    'will be removed after 2025-4-6',
                    DeprecationWarning, stacklevel=2)
                if vk.size > 0:
                    pk = vk.pointer
                    lk = vk.size

        if pg is None:
            if isinstance(vg, Vector):
                warn(
                    'parameter <vg> of Seepage.diffusion '
                    'will be removed after 2025-4-6',
                    DeprecationWarning, stacklevel=2)
                if vg.size > 0:
                    pg = vg.pointer
                    lg = vg.size

        if ppg is None:
            if isinstance(vpg, Vector):
                warn(
                    'parameter <vpg> of Seepage.diffusion '
                    'will be removed after 2025-4-6',
                    DeprecationWarning, stacklevel=2)
                if vpg.size > 0:
                    ppg = vpg.pointer
                    lpg = vpg.size

        if pg is None:
            return  # 没有g，则无法交换

        if pk is None and ppg is None:
            return  # 既没有定义毛管力，也没有定义重力，没有执行的必要了

        # 下面，解析指针和长度
        if ps0 is None:
            ps0 = 0
            ls0 = 0
        else:
            ps0 = ctypes.cast(ps0, c_void_p)
            if ls0 is None:
                ls0 = self.cell_number

        if pk is None:
            pk = 0
            lk = 0
        else:
            pk = ctypes.cast(pk, c_void_p)
            if lk is None:
                lk = self.cell_number

        if pg is None:
            pg = 0
            lg = 0
        else:
            pg = ctypes.cast(pg, c_void_p)
            if lg is None:
                lg = self.face_number

        if ppg is None:
            ppg = 0
            lpg = 0
        else:
            ppg = ctypes.cast(ppg, c_void_p)
            if lpg is None:
                lpg = self.face_number

        if face_groups is not None:
            assert isinstance(face_groups, Groups)  # 分组

        # 执行扩散操作.
        core.seepage_diffusion(
            self.handle, dt, *parse_fid3(fid0),
            *parse_fid3(fid1),
            ps0, ls0,
            pk, lk,
            pg, lg,
            ppg, lpg,
            ds_max,
            0 if face_groups is None else face_groups.handle)

    core.use(None, 'seepage_heating', c_void_p, c_size_t, c_size_t, c_size_t, c_double)

    def heating(self, ca_mc, ca_t, ca_p, dt) -> 'Seepage':
        """
        按照各个Cell给定的功率来对各个Cell进行加热 (此功能非必须，可以借助numpy实现).
        它读写的是 Cell 的**自定义属性**（前缀 ``n_``）：``mc``（ca_mc，J/K）、
        ``temperature``（ca_t，K）、功率（ca_p，W）。
        ⚠️ 与 ``tfc._heating`` 不同：那个加热的是**流体**温度，这里加热的是 Cell 的
        ``temperature``（基质+流体作为整体，用 ``mc`` 计算温升）。

        Args:
            ca_mc (int): Cell 热容 ``mc`` 属性的ID
            ca_t (int): Cell 温度 ``temperature`` 属性的ID（会被写回）
            ca_p (int): Cell 加热功率属性的ID（W）
            dt (float): 时间步长

        Returns:
            None

        Modified by DeepSeek, 2026-11-19: 补明它读写 Cell 的 mc / temperature /
        功率属性，并与 tfc._heating（加热流体）区分。
        """
        core.seepage_heating(self.handle, ca_mc, ca_t, ca_p, dt)
        return self

    core.use(None, 'seepage_update_sand', c_void_p, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t, c_void_p, c_void_p)

    def update_sand(self, *, sol_sand, flu_sand, ca_i0, ca_i1,
                    force, ratio=None):
        """
        更新流动的砂和沉降的砂之间的体积. 其中:
            sol_sand, flu_sand: 表示流动的砂和沉降的砂的Index.
            force: 一个指针，给定各个cell位置的单位面积孔隙表面的剪切力;
            ratio: 一个指针，定义各个Cell位置砂子趋向于目标浓度的达成比率(默认为1).
            ca_i0, ca_i1: Cell的属性ID，定义的是存储的曲线的ID。
                曲线的横坐标是剪切力，纵轴为流动砂的浓度.

        Args:
            sol_sand (list or str): 沉降的砂的Index或名称
            flu_sand (list or str): 流动的砂的Index或名称
            ca_i0 (int or str): Cell的属性ID或名称
            ca_i1 (int or str): Cell的属性ID或名称
            force (ctypes.c_void_p): 各个cell位置的单位面积孔隙表面的剪切力指针
            ratio (ctypes.c_void_p, optional): 各个Cell位置砂子趋向于目标浓度的
                达成比率指针，默认为None

        Returns:
            None
        """
        if isinstance(sol_sand, str):
            sol_sand = self.find_fludef(name=sol_sand)
            assert sol_sand is not None

        if isinstance(flu_sand, str):
            flu_sand = self.find_fludef(name=flu_sand)
            assert flu_sand is not None

        if isinstance(ca_i0, str):
            ca_i0 = self.get_cell_key(ca_i0)
            assert ca_i0 is not None

        if isinstance(ca_i1, str):
            ca_i1 = self.get_cell_key(ca_i1)
            assert ca_i1 is not None

        core.seepage_update_sand(
            self.handle, ca_i0, ca_i1,
            *parse_fid3(sol_sand),
            *parse_fid3(flu_sand),
            ctypes.cast(force, c_void_p),
            ctypes.cast(ratio, c_void_p))

    core.use(None, 'seepage_pop_fluids', c_void_p, c_void_p, c_void_p)
    core.use(None, 'seepage_push_fluids', c_void_p, c_void_p, c_void_p)

    def pop_fluids(self, buffer, *, pool=None):
        """
        将各个Cell中的最后一个流体暂存到buffer中。一般情况下，将固体作为最后一种流体。
        在计算流动的时候，如果这些固体存在，则会影响到相对渗透率。
        因此，当模型中存在固体的时候，需要先将固体组分
        弹出，然后再计算流动。计算流动之后，再将备份的固体组分压入，
        使得模型恢复到最初的状态。
        注意：在弹出最后一种流体的时候，会同步修改Cell中的pore的大小，并保证压力不变;
            since: 2023-04

        Args:
            buffer (CellData): 用于暂存流体的缓冲区
            pool: 线程池

        Returns:
            None

        Notes:
            内核里是 ``seepage_pop_fluids`` →，按 Cell 逐个处理
            （``buffer`` 就是个 ``CellData``，内核直接把它的 ``_Myfluids`` 这条
            ``std::vector<fluid_ty>`` 当数组用，先 resize 成 Cell 数）：

            1. 要求**所有 Cell 的流体数量相同且非 0**（``ZML_VERIFY``，否则抛错）——
               这是"各 Cell 流体数必须一致"的又一个原因；
            2. 把每个 Cell 的**最后一个**流体搬到 buffer，再从 Cell 里 ``pop_back``；
            3. ``pore.v0 -= 该流体的体积``，于是 ``(总流体体积 - v0)/k`` 不变 ⇒
               **弹出前后压力不变**（"同步修改 pore、保证压力不变"就是这么实现的）；
            4. buffer 里的数据在 :meth:`push_fluids` 之前一直保留，可以反复 pop / push。

        Modified by DeepSeek, 2026-11-20: 补实现出处、buffer 的实际用法、"各 Cell 流体数
            必须相同"的 ZML_VERIFY，以及 v0 调整导致压力不变的推导。
        """
        assert isinstance(buffer, CellData)
        core.seepage_pop_fluids(
            self.handle, buffer.handle,
            pool.handle if isinstance(pool, ThreadPool) else 0
        )

    def push_fluids(self, buffer, *, pool=None):
        """
        将buffer中暂存的流体追加到各个Cell中。和pop_fluids函数搭配使用。

        Args:
            buffer (CellData): 暂存流体的缓冲区
            pool: 线程池

        Returns:
            None

        Notes:
            内核里是 ``seepage_push_fluids`` → 内核：
            ``ZML_VERIFY(buffer 里的元素数 == Cell 数)``，然后把每个元素 ``push_back``
            回对应的 Cell，并 ``pore.v0 += 该流体的体积``（与 pop 对称，所以压力仍不变）。
            因此：① 必须与 :meth:`pop_fluids` 一一配对（每个 Cell 只在末尾加回一个）；
            ② pop 之后若改过 Cell 数量，这里会对不上而抛 ``RuntimeError``。

        Modified by DeepSeek, 2026-11-20: 补实现出处、buffer 长度校验、v0 的还原，以及
            "必须与 pop 配对"的约束。
        """
        assert isinstance(buffer, CellData)
        core.seepage_push_fluids(
            self.handle, buffer.handle,
            pool.handle if isinstance(pool, ThreadPool) else 0
        )

    def get_temporary(self, key, the_type):
        """
        返回一个临时变量(这个临时变量在save和load的时候会丢失)。确保返回的类型为the_type
        Args:
            key: 临时变量的名称
            the_type: 临时变量的类型
        Returns:
            临时变量的实例
        """
        res = self.temps.get(key)
        if not isinstance(res, the_type):
            res = the_type()
            self.temps[key] = res
            return res
        else:
            return res

    def get_flow_sol(self) -> 'FlowSol':
        """
        返回模型内部的一个临时变量（用于流体求解）
        """
        res = self.get_temporary('flow_sol', FlowSol)
        assert isinstance(res, FlowSol)
        return res

    def transport(self, dt: float, *, q, fa_q: Optional[int] = None,
                  exchange_by_dr: bool = False, report: Optional[Map] = None) -> dict:
        """按 Face 总体积流量 q [m³/s] 输运 dt [s]，参数与报告见 :meth:`FlowSol.transport`。

        不求解压力，不推进 TFC 时间。正流量从 Face 的第 0 个 Cell 流向第 1 个。
        首轮按 Face 编号逐面输运，分批补运时顺序可能改变，详见 ``FlowSol.transport``。

        Created by Codex, 2026-12-25
        Modified by WorkBuddy, 2026-12-26: 补充顺序扫描与 Face 顺序依赖的说明。
        Modified by Codex, 2026-12-26: 说明编号次序只适用于首轮。
        """
        return self.get_flow_sol().transport(
            self, dt, q=q, fa_q=fa_q, exchange_by_dr=exchange_by_dr, report=report,
        )

    def uniform_fluid_number(self) -> int:
        """补齐各 Cell 的相数并返回相数，见 :func:`zmlx.exts._flow_steps.uniform_fluid_number`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.uniform_fluid_number(self)

    def update_flow_properties(self, *, upwind=None) -> '_flow_steps.FlowCoefficient':
        """计算一步流动的系数（步初体积、各相导流、驱动势），只读模型；
        参数见 :func:`zmlx.exts._flow_steps.update_flow_properties`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.update_flow_properties(self, upwind=upwind)

    def solve_pressure(self, dt: float, *, conductance=None, drive=None, volume=None,
                       area=None, rate=None, inertia=None, p0=None, cv=None,
                       coef=None, solver=None) -> '_flow_steps.PressureSolution':
        """组装并求解一次压力方程，不改模型、不缩步；``conductance`` 必需，给出 ``coef``
        时可由它带入；参数见 :func:`zmlx.exts._flow_steps.solve_pressure`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.solve_pressure(
            self, dt, conductance=conductance, drive=drive, volume=volume,
            area=area, rate=rate, inertia=inertia, p0=p0, cv=cv, coef=coef, solver=solver,
        )

    def transport_fluids(self, dt: float, face_dv, coef, *,
                         cell_volume_target=None, exchange: bool = True) -> dict:
        """默认路径的输运（按带符号的 Face 总体积搬运各相，再做可选的重力分异）；
        参数与报告见 :func:`zmlx.exts._flow_steps.transport_fluids`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.transport_fluids(
            self, dt, face_dv, coef, cell_volume_target=cell_volume_target, exchange=exchange,
        )

    def transport_phases(self, volumes, *, strict: bool = True) -> int:
        """按给定的带符号分相体积搬运流体；参数见
        :func:`zmlx.exts._flow_steps.transport_phases`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.transport_phases(self, volumes, strict=strict)

    def init_upwind(self, coef) -> Any:
        """implicit_upwind 路径的初始方向；参数见
        :func:`zmlx.exts._flow_steps.init_upwind`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.init_upwind(self, coef)

    def update_upwind(self, coef, sol, dt: float, *, has_inertia: bool, upwind):
        """按解出的相势差更新方向；参数见
        :func:`zmlx.exts._flow_steps.update_upwind`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.update_upwind(self, coef, sol, dt, has_inertia=has_inertia,
                                         upwind=upwind)

    def plan_phase_transport(self, coef, sol, dt: float, *, has_inertia: bool):
        """冻结分相通量并给出耗尽比与 CFL；参数见
        :func:`zmlx.exts._flow_steps.plan_phase_transport`。

        Created by ZCode, 2026-12-30
        """
        return _flow_steps.plan_phase_transport(self, coef, sol, dt, has_inertia=has_inertia)

    def get_topology(self) -> '_seepage_topology.SeepageTopology':
        """把模型的 Cell / Face 连接关系拷贝为独立的 :class:`SeepageTopology`；见
        :func:`zmlx.exts._seepage_topology.get_topology`。

        Created by ZCode, 2026-12-31
        """
        return _seepage_topology.get_topology(self)

    def set_topology(self, topo) -> None:
        """用 :class:`SeepageTopology` 替换模型的连接关系，**并把每个 Cell / Face 重置为
        默认值**（流体、孔隙、导流、属性全部清空；node 数 / link 数须等于 Cell 数 /
        Face 数）；见 :func:`zmlx.exts._seepage_topology.set_topology`。

        Created by ZCode, 2026-12-31
        """
        _seepage_topology.set_topology(self, topo)

    def iterate(self, dt, *,
                fa_s: Optional[int] = None, fa_q: Optional[int] = None,
                fa_k: Optional[int] = None, ca_p: Optional[int] = None,
                cfl: Optional[float] = None,
                pool: Optional[ThreadPool] = None,
                report: Optional[Map] = None,
                solver: Optional[Any] = None, **kwargs  # 需要实现 fn, ctx 两个属性
                ):
        """
        迭代模型内的流动过程。

        等价于 ``self.get_flow_sol().iterate(...)``，参数含义见 :meth:`FlowSol.iterate`。
        惯性相关的三个属性：``fa_s`` 是 Face 的 ``area``、``fa_q`` 是 ``rate``、
        ``fa_k`` 是 ``inertia``（``tfc._base.iterate_flow`` 会自动填这三个名字）。

        Args:
            dt (float): 时间步长，单位 s。
            **kwargs: 原样转发给 :meth:`FlowSol.iterate` 的关键字参数
                （``fa_s`` / ``fa_q`` / ``fa_k`` / ``ca_p`` / ``cfl`` / ``pool`` /
                ``report`` / ``solver``）。

        Returns:
            dict or None: 同步执行（未传 pool）时返回迭代报告字典，可能含
            ``dt`` / ``cfl`` / ``dt_modify_times`` / ``dt_error`` 等键；
            传了 ThreadPool 时只投递任务、立即返回 None（需自行同步线程池）。

        Modified by DeepSeek, 2026-11-19: 补与 FlowSol.iterate 的等价关系，以及
        fa_s / fa_q / fa_k 对应的 Face 键（area / rate / inertia）。

        Modified by DeepSeek, 2026-11-20: 补 dt 单位、转发参数与返回（含 pool 时返回 None）。

        Notes:
            真正的实现是 :meth:`FlowSol.iterate`（内核 ``flow_sol_ty::iterate_auto``）：

            - **迎风开关**：模型带 ``implicit_upwind`` tag 时才启用本步相势迭代；
              不设时仍走旧的分相流量滞后迎风，外部脚本的复现性不变。开启后各相按
              自己的有符号体积分别输运（含重力，净流量为零时也能相向流动），不再
              执行旧的 ``exchange_by_dr``；固定步长（``cfl=None``）下某相一步的流出量
              超过存量会抛 ``RuntimeError``，带 CFL 控制则缩步重算。
            - **静态 / 动态分支**由 ``fa_s`` / ``fa_q`` / ``fa_k`` 三个属性 ID 是否**都**
              ``< ZML_ATTR_NMAX(1000)`` 决定；``None`` 会被换成 ``1e9``，所以"不传"就是
              静态（纯达西）。动态分支里 ``rate``（``fa_q``）既是初值也是结果，每步结束
              被写回 ``dv/dt``。
            - **cfl**：None 时 Python 传 ``1e30``（等于不检查），否则 assert ``cfl > 0``
              后交给内核；内核每解一步用 ``|dv| / 上游 Cell 流体体积`` 的最大值作
              ``real_cfl``，超限就 ``dt *= 0.5*target/real_cfl`` 重解，最多 50 次
              （之后提前返回 ``dt_error=1.0``，此时**模型状态不变**）。
            - **check_dt** 是 tfc 的 tag，不在本模块：``tfc._base.iterate_flow`` 里
              ``cfl=opts['cfl'] if opts['check_dt'] else None``，只有带这个 tag 才会做
              上面的步长检查。
            - **建议步长**用 :meth:`get_recommended_dt`（**已弃用**，会发
              ``DeprecationWarning``）：它读的是上一次 iterate 缓存的 ``real_cfl``，
              所以必须紧接着 iterate 调用；``cfl`` 为 None 时目标值按 0.1。

        Modified by DeepSeek, 2026-11-20: 补静态/动态判定、cfl 的检查与回退、check_dt 的
            归属，以及 suggest-dt 的调用时机。

        Modified by DeepSeek, 2026-12-30: 补 ``implicit_upwind`` 开关说明。

        Modified by ZCode, 2026-12-30: 迎风开关补分相输运与存量不足时的处理。
        """
        return self.get_flow_sol().iterate(
            model=self, dt=dt, fa_s=fa_s, fa_q=fa_q, fa_k=fa_k, ca_p=ca_p, cfl=cfl,
            solver=solver, pool=pool, report=report, **kwargs
        )

    def get_thermal_sol(self) -> 'ThermalSol':
        """
        返回模型内部的一个临时变量（用于温度场求解）
        """
        res = self.get_temporary('thermal_sol', ThermalSol)
        assert isinstance(res, ThermalSol)
        return res

    def iterate_thermal(self, dt, **opts):
        """
        迭代更新模型的热状态

        关键字参数原样传给 ``ThermalSol.iterate``：``ca_t``（Cell 温度）、
        ``ca_mc``（Cell 的 mc）、``fa_g``（Face 的导热通量，通常就是 ``g_heat``，
        ``dH = g*dT``）。详见 :meth:`ThermalSol.iterate`。

        Args:
            dt (float): 时间步长。

        Returns:
            热状态迭代结果

        Modified by DeepSeek, 2026-11-19: 补 opts 的转发关系，以及 fa_g 通常就是
        Face 的 g_heat。
        """
        return self.get_thermal_sol().iterate(self, dt=dt, **opts)

    def get_recommended_dt(self, *args, ca_t=None, ca_mc=None, **kwargs):
        """
        获取推荐的时间步长

        Args:
            ca_mc: Cell范围内质量和比热的乘积。
            ca_t: Cell的温度属性的ID。
            *args: 可变参数
            **kwargs: 关键字参数

        Returns:
            float: 推荐的时间步长
        """
        warn("Seepage.get_recommended_dt is deprecated (will be removed after 2027-6-8).", DeprecationWarning,
                      stacklevel=2)
        if ca_t is not None and ca_mc is not None:
            thermal_sol = self.get_thermal_sol()
            return thermal_sol.get_recommended_dt(self, *args, ca_t=ca_t, ca_mc=ca_mc, **kwargs)
        else:
            flow_sol = self.get_flow_sol()
            return flow_sol.get_recommended_dt(*args, **kwargs)

    core.use(c_double, 'seepage_get_fluid_mass', c_void_p, c_size_t, c_size_t, c_size_t)

    def get_fluid_mass(self, fluid_id=None):
        """
        返回模型中所有Cell内的流体mass的和。
            当fluid_id指定的时候，则仅仅对给定的流体进行加和，否则，将加和所有的流体

        Args:
            fluid_id (int, optional): 流体的ID，默认为None

        Returns:
            float: 流体的总质量
        """
        return core.seepage_get_fluid_mass(self.handle, *parse_fid3(fluid_id))

    @property
    def fluid_mass(self):
        """
        返回模型中所有Cell内的流体mass的和

        Returns:
            float: 流体的总质量
        """
        return self.get_fluid_mass()

    core.use(c_double, 'seepage_get_fluid_vol', c_void_p, c_size_t, c_size_t, c_size_t)

    def get_fluid_vol(self, fluid_id=None) -> float:
        """
        返回模型中所有Cell内的流体vol的和
            当fluid_id指定的时候，则仅仅对给定的流体进行加和，否则，将加和所有的流体

        Args:
            fluid_id (int, optional): 流体的ID，默认为None

        Returns:
            float: 流体的总体积
        """
        return core.seepage_get_fluid_vol(self.handle, *parse_fid3(fluid_id))

    @property
    def fluid_vol(self) -> float:
        """
        返回模型中所有Cell内的流体vol的和

        Returns:
            float: 流体的总体积
        """
        return self.get_fluid_vol()

    core.use(None, 'seepage_find_inner_face_ids', c_void_p, c_void_p, c_void_p)

    def find_inner_face_ids(self, cell_ids, buffer=None):
        """
        给定多个Cell，返回这些Cell内部相互连接的Face的序号

        Args:
            cell_ids (UintVector): 包含多个Cell的UintVector对象
            buffer (UintVector, optional): 用于存储结果的UintVector对象，默认为None

        Returns:
            UintVector: 包含内部相互连接的Face序号的UintVector对象
        """
        assert isinstance(cell_ids, UintVector)
        if not isinstance(buffer, UintVector):
            buffer = UintVector()
        core.seepage_find_inner_face_ids(self.handle, buffer.handle, cell_ids.handle)
        return buffer

    core.use(None, 'seepage_get_cond_for_exchange',
             c_void_p, c_void_p,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t)

    def get_cond_for_exchange(self, fid0, fid1, buffer=None):
        """
        根据相对渗透率曲线、粘性系数，计算相邻两个Cell交换流体的时候的导流系数

        Args:
            fid0: 第一个Cell的相关标识
            fid1: 第二个Cell的相关标识
            buffer (Vector, optional): 用于存储结果的Vector对象，默认为None

        Returns:
            Vector: 包含导流系数的Vector对象
        """
        if not isinstance(buffer, Vector):
            buffer = Vector()
        core.seepage_get_cond_for_exchange(self.handle, buffer.handle, *parse_fid3(fid0), *parse_fid3(fid1))
        return buffer

    core.use(None, 'seepage_get_linear_dpre',
             c_void_p, c_void_p, c_void_p,
             c_size_t, c_size_t, c_size_t,
             c_size_t, c_size_t, c_size_t,
             c_void_p, c_size_t, c_double, c_void_p)

    def get_linear_dpre(self, fid0, fid1, s2p=None, ca_ipc=IDX_INF, vs0=None,
                        vk=None, ds=0.05, cell_ids=None):
        """
        更新两种流体之间压力差和饱和度之间的线性关系

        Args:
            fid0: 第一个Cell的相关标识
            fid1: 第二个Cell的相关标识
            s2p (Interp1, optional): 插值对象，默认为None
            ca_ipc (int, optional): 一个整数参数，默认为INT_INF
            vs0 (Vector, optional): 用于存储结果的Vector对象，默认为None
            vk (Vector, optional): 用于存储结果的Vector对象，默认为None
            ds (float, optional): 一个浮点数参数，默认为0.05
            cell_ids (UintVector, optional): 包含Cell序号的UintVector对象，
                默认为None

        Returns:
            Tuple[Vector, Vector]: 包含更新后结果的两个Vector对象
        """
        if not isinstance(vs0, Vector):
            vs0 = Vector()
        if not isinstance(vk, Vector):
            vk = Vector()
        if cell_ids is not None:
            if not isinstance(cell_ids, UintVector):
                cell_ids = UintVector(cell_ids)
        core.seepage_get_linear_dpre(
            self.handle, vs0.handle, vk.handle,
            *parse_fid3(fid0),
            *parse_fid3(fid1),
            s2p.handle if isinstance(s2p, Interp1) else 0,
            ca_ipc, ds,
            0 if cell_ids is None else cell_ids.handle)
        return vs0, vk

    core.use(None, 'seepage_get_vol_fraction',
             c_void_p, c_void_p, c_size_t, c_size_t, c_size_t)

    def get_vol_fraction(self, fid, buffer=None):
        """
        返回给定序号的流体的体积饱和度，并且作为一个Vector返回

        Args:
            fid: 流体的序号
            buffer (Vector, optional): 用于存储结果的Vector对象，默认为None

        Returns:
            Vector: 包含体积饱和度的Vector对象
        """
        if not isinstance(buffer, Vector):
            buffer = Vector()
        core.seepage_get_vol_fraction(self.handle, buffer.handle,
                                      *parse_fid3(fid))
        return buffer

    core.use(None, 'seepage_cells_write', c_void_p, c_void_p, c_int64)

    def cells_write(self, *, index, pointer):
        """
        导出属性(所有的Cell): 当 index >= 0 的时候，为属性ID; 如果index < 0，则：
            index=-1, x坐标
            index=-2, y坐标
            index=-3, z坐标
            index=-4, v0 of pore
            index=-5, k  of pore
            index=-6, inner_prod(pos, gravity)
        --- (以下为只读属性):
            index=-10, 所有流体的总的质量 (只读)
            index=-11, 所有流体的总的体积 (只读)
            index=-12, 根据流体的体积和pore，来计算的Cell的压力 (只读)

        Args:
            index (int or str): 属性的索引或名称
            pointer: 指向存储数据的指针
        """
        if isinstance(index, str):
            index = self.get_cell_key(key=index)
            assert index is not None
        core.seepage_cells_write(self.handle, f64_ptr(pointer), index)

    core.use(None, 'seepage_cells_read', c_void_p, c_void_p, c_double, c_int64)

    def cells_read(self, *, index, pointer=None, value=None):
        """
        导入属性: 当 index >= 0 的时候，为属性ID；如果index < 0，则：
            index=-1, x坐标
            index=-2, y坐标
            index=-3, z坐标
            index=-4, v0 of pore
            index=-5, k  of pore

        Args:
            index (int or str): 属性的索引或名称
            pointer: 指向存储数据的指针，默认为None
            value: 要导入的值，默认为None
        """
        if isinstance(index, str):
            index = self.reg_cell_key(key=index)
        if pointer is not None:
            core.seepage_cells_read(self.handle, const_f64_ptr(pointer), 0, index)
        else:
            assert value is not None
            core.seepage_cells_read(self.handle, 0, value, index)

    core.use(None, 'seepage_faces_write', c_void_p, c_void_p, c_int64)

    def faces_write(self, *, index, pointer):
        """
        导出属性:
            index >= 0 的时候，为属性ID；
        如果index < 0，则：
            index=-1, cond
            index=-2, dr
            index=-3, face两侧的cell的距离
            index=-4, 重力的分量与face两侧Cell距离的乘积.
                inner_prod(gravity, cell1.pos - cell0.pos)
            ...
            index=-10, dv of fluid 0
            index=-11, dv of fluid 1
            index=-12, dv of fluid 2
            ...
            index=-19, dv of fluid ALL

        Args:
            index (int or str): 属性的索引或名称
            pointer: 指向存储数据的指针
        """
        if isinstance(index, str):
            index = self.get_face_key(key=index)
            assert index is not None
        core.seepage_faces_write(self.handle, f64_ptr(pointer), index)

    core.use(None, 'seepage_faces_read', c_void_p, c_void_p, c_double, c_int64)

    def faces_read(self, *, index, pointer=None, value=None):
        """
        导入属性: 当 index >= 0 的时候，为属性ID；如果index < 0，则：
            index=-1, cond
            index=-2, dr

        Args:
            index (int or str): 属性的索引或名称
            pointer: 指向存储数据的指针，默认为None
            value: 要导入的值，默认为None
        """
        if isinstance(index, str):
            index = self.reg_face_key(key=index)
        if pointer is not None:
            core.seepage_faces_read(self.handle, const_f64_ptr(pointer), 0, index)
        else:
            assert value is not None
            core.seepage_faces_read(self.handle, 0, value, index)

    core.use(None, 'seepage_fluids_write',
             c_void_p, c_void_p, c_int64,
             c_size_t, c_size_t, c_size_t)

    def fluids_write(self, *, fluid_id, index, pointer):
        """
        导出属性: 当 index >= 0 的时候，为属性ID；如果index < 0，则：
            index=-1, 质量
            index=-2, 密度
            index=-3, 体积
            index=-4, 粘性

        Args:
            fluid_id: 流体的ID
            index (int or str): 属性的索引或名称
            pointer: 指向存储数据的指针
        """
        if isinstance(index, str):
            index = self.get_flu_key(key=index)
            assert index is not None
        core.seepage_fluids_write(self.handle, f64_ptr(pointer), index, *parse_fid3(fluid_id))

    core.use(None, 'seepage_fluids_read',
             c_void_p, c_void_p, c_double, c_int64,
             c_size_t, c_size_t, c_size_t)

    def fluids_read(self, *, fluid_id, index, pointer=None, value=None):
        """
        导入属性

        Args:
            fluid_id: 流体的ID
            index (int or str): 属性的索引或名称
            pointer: 指向存储数据的指针，默认为None
            value: 要导入的值，默认为None
        """
        if isinstance(index, str):
            index = self.reg_flu_key(key=index)
        if pointer is not None:
            core.seepage_fluids_read(self.handle, const_f64_ptr(pointer), 0, index, *parse_fid3(fluid_id))
        else:
            assert value is not None
            core.seepage_fluids_read(self.handle, 0, value, index, *parse_fid3(fluid_id))

    @property
    def numpy(self):
        """
        用以和numpy交互数据

        警告: Seepage.numpy将在2025-1-21之后移除。
            请使用zmlx.as_numpy。

        Returns:
            SeepageNumpy: 用于和numpy交互数据的SeepageNumpy对象
        """
        warn(
            'Seepage.numpy will be removed after 2025-1-21. '
            'Use zmlx.as_numpy Instead.'
            , DeprecationWarning, stacklevel=2)
        from zmlx.tfc._base import SeepageNumpy
        return SeepageNumpy(model=self)

    core.use(None, 'seepage_get_cells_v0',
             c_void_p, c_void_p)
    core.use(None, 'seepage_get_cells_k',
             c_void_p, c_void_p)
    core.use(None, 'seepage_get_cells_fv',
             c_void_p, c_void_p)
    core.use(None, 'seepage_get_cells_attr',
             c_void_p, c_size_t, c_void_p)
    core.use(None, 'seepage_get_faces_attr',
             c_void_p, c_size_t, c_void_p)
    core.use(None, 'seepage_set_cells_attr',
             c_void_p, c_size_t, c_void_p)
    core.use(None, 'seepage_set_faces_attr',
             c_void_p, c_size_t, c_void_p)

    def get_attrs(self, key, index=None, buffer=None):
        """
        返回所有指定元素的属性 <作为Vector返回>.

        警告: 请使用 <Seepage.cells_write> 和 <Seepage.faces_write> 函数代替。
        ⚠️ 注意接口不同：新接口把属性写进调用方给的 ``pointer``，**不再返回 Vector**。
        此函数将在2024-6-14之后移除。

        Args:
            key (str): 指定元素的键
            index (int, optional): 属性的索引，默认为None
            buffer (Vector, optional): 用于存储结果的Vector对象，默认为None

        Returns:
            Vector: 包含指定元素属性的Vector对象
        """
        warn(
            'please use <Seepage.cells_write> / <Seepage.faces_write> instead '
            '(note: they write into the given pointer — the new API no longer returns a Vector). '
            'Will remove after 2024-6-14', DeprecationWarning, stacklevel=2)
        if not isinstance(buffer, Vector):
            buffer = Vector()
        if key == 'cells_v0':
            core.seepage_get_cells_v0(self.handle, buffer.handle)
            return buffer
        if key == 'cells_k':
            core.seepage_get_cells_k(self.handle, buffer.handle)
            return buffer
        if key == 'cells_fv':
            core.seepage_get_cells_fv(self.handle, buffer.handle)
            return buffer
        if key == 'cells':
            core.seepage_get_cells_attr(self.handle, index, buffer.handle)
            return buffer
        if key == 'faces':
            core.seepage_get_faces_attr(self.handle, index, buffer.handle)
            return buffer
        else:
            return None

    def set_attrs(self, key, value=None, index=None):
        """
        设置所有指定元素的属性

        警告: 请使用 <Seepage.cells_read> 和 <Seepage.faces_read> 函数代替。
        ⚠️ 注意接口不同：新接口从调用方给的 ``pointer`` 读入，**不再接收 Vector**。
        此函数将在2024-6-14之后移除。

        Args:
            key (str): 指定元素的键
            value (Vector): 要设置的属性值
            index (int, optional): 属性的索引，默认为None
        """
        warn(
            'please use <Seepage.cells_read> / <Seepage.faces_read> instead '
            '(note: they read from the given pointer — the new API no longer takes a Vector). '
            'will be removed after 2024-6-14', DeprecationWarning, stacklevel=2)
        assert isinstance(value, Vector)
        if key == 'cells':
            core.seepage_set_cells_attr(self.handle, index, value.handle)
        if key == 'faces':
            core.seepage_set_faces_attr(self.handle, index, value.handle)

    def print_cells(self, path, get=None, properties=None):
        """
        输出cell的属性（前三列固定为x y z坐标）. 默认第4列为pre，第5列为体积，
            后面依次为各流体组分的体积饱和度.

        Args:
            path (str): 输出文件的路径
            get (Callable, optional): 用于获取cell属性字符串的函数，
                默认为None
            properties (List[Callable], optional): 额外的属性获取函数列表，
                默认为None
        """
        if path is None:
            return

        def get_vols(flu):
            if flu.component_number == 0:
                return [flu.vol]
            else:
                vols = []
                for i in range(flu.component_number):
                    vols.extend(get_vols(flu.get_component(i)))
                return vols

        def to_str(c):
            vols = []
            for i in range(c.fluid_number):
                vols.extend(get_vols(c.get_fluid(i)))
            vol = sum(vols)
            s = f'{c.pre}\t{vol}'
            for v in vols:
                s = f'{s}\t{v / vol}'
            return s

        if get is None:
            get = to_str
        with open(path, 'w') as file:
            for cell in self.cells:
                x, y, z = cell.pos
                file.write(f'{x}\t{y}\t{z}\t{get(cell)}')
                if properties is not None:
                    for prop in properties:
                        file.write(f'\t{prop(cell)}')
                file.write('\n')

    core.use(None, 'seepage_group_cells', c_void_p, c_void_p)

    def get_cell_groups(self):
        """
        对所有的cell进行分区，使得对于任意一个cell，都不会和与它相关的cell分在一组
        (用于并行)

        Returns:
            Groups: 包含分区结果的Groups对象
        """
        g = Groups()
        core.seepage_group_cells(self.handle, g.handle)
        return g

    core.use(None, 'seepage_group_faces', c_void_p, c_void_p)

    def get_face_groups(self):
        """
        对所有的face进行分区，使得对于任意一个face，都不会和与它相关的face分在一组
         (用于并行)

        Returns:
            Groups: 包含分区结果的Groups对象
        """
        g = Groups()
        core.seepage_group_faces(self.handle, g.handle)
        return g

    core.use(None, 'seepage_get_cell_flu_vel',
             c_void_p, c_void_p, c_size_t, c_double)

    def get_cell_flu_vel(self, fid, last_dt, buf=None):
        """
        根据上一个时间步各个face内流过的流体的体积，来计算各个cell位置流体流动的速度.

        Args:
            fid: 流体的ID
            last_dt: 上一个时间步的时间间隔
            buf (Vector, optional): 用于存储结果的Vector对象，默认为None

        Returns:
            Vector: 包含流体流动速度的Vector对象
        """
        if isinstance(fid, str):
            fid = self.find_fludef(name=fid)
        if is_array(fid):
            assert len(fid) == 1
            fid = fid[0]
        assert 0 <= fid < self.fludef_number
        if buf is None:
            buf = Vector(size=self.cell_number)
            core.seepage_get_cell_flu_vel(self.handle, buf.pointer, fid,
                                          last_dt)
            return buf
        elif isinstance(buf, Vector):
            buf.size = self.cell_number
            core.seepage_get_cell_flu_vel(self.handle, buf.pointer, fid,
                                          last_dt)
            return buf
        else:  # 此时，buf应该为一个长度为cell_number的指针类型
            core.seepage_get_cell_flu_vel(self.handle, buf, fid, last_dt)
            return None

    core.use(None, 'seepage_get_cell_gradient', c_void_p, c_void_p, c_void_p)

    def get_cell_gradient(self, data, buf=None):
        """
        计算cell位置各个物理量的梯度. 这里，给定的data和buf都应该为长度等于
        cell_number的double指针

        Args:
            data: 包含物理量数据的指针
            buf (Vector, optional): 用于存储结果的Vector对象，默认为None

        Returns:
            Vector: 包含梯度数据的Vector对象
        """
        if isinstance(data, Vector):
            data = data.pointer
        if buf is None:
            buf = Vector(size=self.cell_number)
            core.seepage_get_cell_gradient(self.handle, buf.pointer, data)
            return buf
        elif isinstance(buf, Vector):
            buf.size = self.cell_number
            core.seepage_get_cell_gradient(self.handle, buf.pointer, data)
            return buf
        else:  # 此时，buf应该为一个长度为cell_number的指针类型
            core.seepage_get_cell_gradient(self.handle, buf, data)
            return None

    core.use(None, 'seepage_get_cell_average', c_void_p, c_void_p, c_void_p)

    def get_cell_average(self, fa, *, buf=None):
        """
        计算cell周围face的平均值

        其中:
            fa为face的属性(指针，用于输入)
            buf为各个cell的属性(指针，用于输出)

        Args:
            fa: 包含face属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含平均值数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.cell_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_cell_average(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(fa, c_void_p))
        return data

    core.use(None, 'seepage_get_cell_max', c_void_p, c_void_p, c_void_p)

    def get_cell_max(self, fa, *, buf=None):
        """
        计算cell周围face的属性的最大值

        其中:
            fa为face的属性(指针，用于输入)
            buf为各个cell的属性(指针，用于输出)

        Args:
            fa: 包含face属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含最大值数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.cell_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_cell_max(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(fa, c_void_p))
        return data

    core.use(None, 'seepage_get_face_gradient', c_void_p, c_void_p, c_void_p)

    def get_face_gradient(self, ca, *, buf=None):
        """
        根据cell中心位置的属性的值来计算各个face位置的梯度.
            (c1 - c0) / dist
        其中:
            c1和c0分别位face右侧和左侧的cell的属性.
            buf为face的属性(指针，用于输出)
            ca为各个cell的属性(指针，用于输入)
        注意：
            这里计算梯度的时候，并未计算绝对值，即返回的gradient可能是负值.

        Args:
            ca: 包含cell属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含梯度数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.face_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_face_gradient(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(ca, c_void_p))
        return data

    core.use(None, 'seepage_get_face_diff', c_void_p, c_void_p, c_void_p)

    def get_face_diff(self, ca, *, buf=None):
        """
        计算face两侧的cell的属性的值的差异。
            c1 - c0
        其中:
            c1和c0分别位face右侧和左侧的cell的属性.
            buf为face的属性(指针，用于输出)
            ca为各个cell的属性(指针，用于输入)
        注意：
            并未计算绝对值，及返回的数值可能是负值.

        Args:
            ca: 包含cell属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含差异数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.face_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_face_diff(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(ca, c_void_p))
        return data

    core.use(None, 'seepage_get_face_sum', c_void_p, c_void_p, c_void_p)

    def get_face_sum(self, ca, *, buf=None):
        """
        计算face两侧的cell的属性的值的和。
            c1 + c0
        其中:
            buf为face的属性(指针，用于输出)
            ca为各个cell的属性(指针，用于输入)

        Args:
            ca: 包含cell属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含和数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.face_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_face_sum(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(ca, c_void_p))
        return data

    core.use(None, 'seepage_get_face_average', c_void_p, c_void_p, c_void_p)

    def get_face_average(self, ca, *, buf=None):
        """
        计算face两侧的cell的属性的值的平均值。
            (c1 + c0) / 2
        其中:
            buf为face的属性(指针，用于输出)
            ca为各个cell的属性(指针，用于输入)

        Args:
            ca: 包含cell属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含平均值数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.face_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_face_average(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(ca, c_void_p))
        return data

    core.use(None, 'seepage_get_face_left', c_void_p, c_void_p, c_void_p)

    def get_face_left(self, ca, *, buf=None):
        """
        计算face左侧的cell属性

        其中:
            buf为face的属性(指针，用于输出)
            ca为各个cell的属性(指针，用于输入)

        Args:
            ca: 包含cell属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含左侧cell属性数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.face_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_face_left(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(ca, c_void_p))
        return data

    core.use(None, 'seepage_get_face_right', c_void_p, c_void_p, c_void_p)

    def get_face_right(self, ca, *, buf=None):
        """
        计算face右侧的cell属性

        其中:
            buf为face的属性(指针，用于输出)
            ca为各个cell的属性(指针，用于输入)

        Args:
            ca: 包含cell属性数据的指针
            buf: 用于存储结果的指针，默认为None

        Returns:
            numpy.ndarray: 包含右侧cell属性数据的numpy数组
        """
        if buf is None and np is not None:
            data = np.zeros(self.face_number)
            buf = f64_ptr(data)
        else:
            data = None
        assert buf is not None
        core.seepage_get_face_right(self.handle, ctypes.cast(buf, c_void_p), ctypes.cast(ca, c_void_p))
        return data


class Thermal(HasHandle):
    """
    独立的热传导温度场模型，对应内核的 ``thermal``。

    与 :class:`ThermalSol`（挂在 Seepage 网格上的热求解器）不同：Thermal 自己
    持有一套 Cell / Face 结构，用 :meth:`add_cell` / :meth:`add_face` 手工搭建，
    用 :meth:`iterate` 推进温度，用 :meth:`save` / :meth:`load` 序列化，
    还可以用 :meth:`exchange_heat` 与 Seepage 模型耦合。

    最小用法::

        t = Thermal()
        c0, c1 = t.add_cell(), t.add_cell()
        c0.mc, c1.mc = 1.0e6, 1.0e6        # J/K
        c0.temperature, c1.temperature = 300.0, 280.0  # K
        f = t.add_face(c0, c1)
        f.cond = 1.0                       # W/K，E = cond*dT*dt [J]
        t.iterate(3600.0, solver)          # dt [s]；solver 需提供 fn / ctx

    内部的 :class:`Thermal.Cell` / :class:`Thermal.Face` 通过
    :meth:`get_cell` / :meth:`get_face` 或 :attr:`cells` / :attr:`faces` 获取。

    Modified by DeepSeek, 2026-11-20: 补类的职责、与 ThermalSol 的区别、最小用法与内部类。

    内核里是 ``zml::thermal::model_ty``：

    - ``zml::thermal::node_ty``：``mc``（J/K，读时下限
      ``1e-40``、构造默认 ``1e-30``）、``T``（Python 的 ``temperature``，K，默认 0）；
    - ``zml::thermal::bond_ty``：``cond``（W/K），读写都夹在
      ``[1e-30, 1e20]``，默认 ``1e-30``（几乎绝热，所以要显式赋值）；
    - 网格同样是 ``pnw::data_ty``（``std::vector`` + 拓扑）；``add_cell`` / ``add_face`` /
      ``clear`` 会顺手清掉缓存的线性求解器（``__clear_solver``）；
    - ``iterate`` 先做 ``ZML_LIC_CHECK_WEB("thermal")``；模型没有 Cell 或 Face 时内核
      直接返回空报告（``thermal_iterate`` 导出把报告丢掉，所以 Python 侧返回 ``None``）；
    - 存档只序列化网格（``_Mydata``，即 Cell 的 ``mc`` / ``T`` 与 Face 的 ``cond``），
      不存求解器缓存与中间缓冲；格式分派见模块文档。

    Modified by DeepSeek, 2026-11-20: 补内核类型、node / bond 的字段与夹紧范围、
    "add / clear 会清 solver"、license 检查与存档范围。
    """

    class Cell(Object):
        """
        控制体单元

        该类表示热传导模型中的一个控制体单元，包含与该单元相连的面和其他单元的信息，
        以及该单元的热容量和温度等属性。

        内核里是 ``zml::thermal::node_ty``，只有两个量：
        ``mc``（热容，J/K；``set_mc`` / ``get_mc`` 的下限都是 ``1e-40``，构造默认
        ``1e-30``）和 ``T``（温度，K；默认 0，Python 里叫 ``temperature``）。
        邻接关系在拓扑里，``get_cell(i)`` / ``get_face(i)`` 是同一个 link 的两端。

        Modified by DeepSeek, 2026-11-20: 补内核类型、mc / temperature 的单位与
        夹紧下限，以及邻接关系的来源。
        """

        def __init__(self, model, index):
            """
            初始化控制体单元

            Args:
                model (Thermal): 所属的热传导模型
                index (int): 单元的索引，必须小于模型中的单元数量
            """
            assert isinstance(model, Thermal)
            assert index < model.cell_number
            self.model = model
            self.index = index

        def __str__(self):
            """
            返回控制体单元的字符串表示

            Returns:
                str: 包含模型句柄和单元索引的字符串
            """
            return (f'zml.Thermal.Cell(handle = {self.model.handle}, '
                    f'index = {self.index})')

        core.use(c_size_t, 'thermal_get_cell_face_n',
                 c_void_p, c_size_t)

        @property
        def face_number(self):
            """
            连接的Face数量

            Returns:
                int: 与该单元相连的面的数量
            """
            return core.thermal_get_cell_face_n(self.model.handle, self.index)

        @property
        def cell_number(self):
            """
            连接的Cell数量

            Returns:
                int: 与该单元相连的其他单元的数量，等于相连面的数量
            """
            return self.face_number

        core.use(c_size_t, 'thermal_get_cell_face_id',
                 c_void_p, c_size_t,
                 c_size_t)
        core.use(c_size_t, 'thermal_get_cell_cell_id',
                 c_void_p, c_size_t,
                 c_size_t)

        def get_cell(self, index):
            """
            连接的第index个Cell

            Args:
                index (int): 要获取的相邻单元的索引

            Returns:
                Thermal.Cell: 第index个相邻单元，如果索引有效；否则返回None
            """
            index = get_index(index, self.cell_number)
            if index is not None:
                cell_id = core.thermal_get_cell_cell_id(self.model.handle,
                                                        self.index, index)
                return self.model.get_cell(cell_id)
            else:
                return None

        def get_face(self, index):
            """
            连接的第index个Face

            Args:
                index (int): 要获取的相邻面的索引

            Returns:
                Thermal.Face: 第index个相邻面，如果索引有效；否则返回None
            """
            index = get_index(index, self.face_number)
            if index is not None:
                face_id = core.thermal_get_cell_face_id(self.model.handle,
                                                        self.index, index)
                return self.model.get_face(face_id)
            else:
                return None

        @property
        def cells(self) -> Iterable['Thermal.Cell']:
            """
            所有相邻的Cell

            Returns:
                Iterator: 包含所有相邻单元的迭代器
            """
            return Iterator(self, self.cell_number,
                            lambda m, ind: m.get_cell(ind))

        @property
        def faces(self) -> Iterable['Thermal.Face']:
            """
            所有相邻的Face

            Returns:
                Iterator: 包含所有相邻面的迭代器
            """
            return Iterator(self, self.face_number,
                            lambda m, ind: m.get_face(ind))

        core.use(c_double, 'thermal_get_cell_mc',
                 c_void_p, c_size_t)
        core.use(None, 'thermal_set_cell_mc',
                 c_void_p, c_size_t, c_double)

        @property
        def mc(self):
            """
            控制体内物质的热容量，等于物质的质量乘以比热

            Returns:
                float: 控制体的热容量
            """
            return core.thermal_get_cell_mc(self.model.handle, self.index)

        @mc.setter
        def mc(self, value):
            """
            设置控制体内物质的热容量，等于物质的质量乘以比热

            Args:
                value (float): 要设置的热容量值
            """
            core.thermal_set_cell_mc(self.model.handle, self.index, value)

        core.use(c_double, 'thermal_get_cell_T',
                 c_void_p, c_size_t)
        core.use(None, 'thermal_set_cell_T',
                 c_void_p, c_size_t, c_double)

        @property
        def temperature(self):
            """
            控制体内物质的温度 K

            Returns:
                float: 控制体的温度
            """
            return core.thermal_get_cell_T(self.model.handle, self.index)

        @temperature.setter
        def temperature(self, value):
            """
            设置控制体内物质的温度 K

            Args:
                value (float): 要设置的温度值
            """
            core.thermal_set_cell_T(self.model.handle, self.index, value)

    class Face(Object):
        """
        表示热传导模型中的一个界面，包含与该界面相连的单元信息，以及该界面的导热能力等属性。

        内核里是 ``zml::thermal::bond_ty``，只有一个成员
        ``cond``（W/K，``dE = cond*dT*dt``）。读写都被夹在 ``[1e-30, 1e20]``，
        构造默认 ``1e-30``（几乎绝热）——新加的 Face 必须显式赋 ``cond``，
        否则两端不会传热。

        Modified by DeepSeek, 2026-11-20: 补内核类型、单位、夹紧范围与"默认几乎绝热"
        的提醒。
        """

        def __init__(self, model, index):
            """
            初始化界面

            Args:
                model (Thermal): 所属的热传导模型
                index (int): 界面的索引，必须小于模型中的界面数量
            """
            assert isinstance(model, Thermal)
            assert isinstance(index, int)
            assert index < model.face_number
            self.model = model
            self.index = index

        def __str__(self):
            """
            返回界面的字符串表示

            Returns:
                str: 包含模型句柄和界面索引的字符串
            """
            return (f'zml.Thermal.Face(handle = {self.model.handle}, '
                    f'index = {self.index}) ')

        core.use(c_size_t, 'thermal_get_face_cell_id',
                 c_void_p, c_size_t,
                 c_size_t)

        @property
        def cell_number(self):
            """
            连接的Cell的数量

            Returns:
                int: 与该界面相连的单元数量，固定为2
            """
            return 2

        def get_cell(self, index):
            """
            连接的第index个Cell

            Args:
                index (int): 要获取的相邻单元的索引

            Returns:
                Thermal.Cell: 第index个相邻单元，如果索引有效；否则返回None
            """
            index = get_index(index, self.cell_number)
            if index is not None:
                cell_id = core.thermal_get_face_cell_id(self.model.handle,
                                                        self.index, index)
                return self.model.get_cell(cell_id)
            else:
                return None

        @property
        def cells(self):
            """
            连接的所有的Cell

            Returns:
                tuple: 包含与该界面相连的两个单元的元组
            """
            return self.get_cell(0), self.get_cell(1)

        core.use(c_double, 'thermal_get_face_cond',
                 c_void_p, c_size_t)
        core.use(None, 'thermal_set_face_cond',
                 c_void_p, c_size_t, c_double)

        @property
        def cond(self):
            """
            Face的导热能力. E=cond*dT*dt，其中dT为Face两端的温度差，
            dt为时间步长，E为通过该Face输运的能量(J)

            Returns:
                float: 界面的导热能力
            """
            return core.thermal_get_face_cond(self.model.handle, self.index)

        @cond.setter
        def cond(self, value):
            """
            设置Face的导热能力. E=cond*dT*dt，其中dT为Face两端的温度差，
            dt为时间步长，E为通过该Face输运的能量(J)

            Args:
                value (float): 要设置的导热能力值
            """
            core.thermal_set_face_cond(self.model.handle, self.index, value)

    core.use(c_void_p, 'new_thermal')
    core.use(None, 'del_thermal', c_void_p)

    def __init__(self, path=None, handle=None):
        """
        初始化热传导模型

        Args:
            path (str, optional): 要加载的模型文件路径，如果提供则加载该文件
            handle (c_void_p, optional): 模型的句柄，如果提供则使用该句柄
        """
        super().__init__(handle, core.new_thermal,
                         core.del_thermal)
        if handle is None:
            if isinstance(path, str):
                self.load(path)
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __repr__(self):
        """
        返回调试用的字符串表示。

        内容为 ``Thermal(handle=<句柄>, cell_n=<Cell数>, face_n=<Face数>)``。

        Returns:
            str: 包含句柄与 Cell/Face 数量的字符串。

        Modified by DeepSeek, 2026-11-20: 补字符串内容与返回说明。
        """
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'cell_n={self.cell_number}, '
                f'face_n={self.face_number})')

    core.use(None, 'thermal_save',
             c_void_p, c_char_p)

    def save(self, path):
        """
        序列化保存。可选扩展格式：
            1：.txt
            .TXT 格式
            （跨平台，基本不可读）

            2：.xml
            .XML 格式
            （特定可读性，文件体积最大，读写速度最慢，跨平台）

            3：.其他
            二进制格式
            （最快且最小，但在 Windows 和 Linux 下生成的文件无法互相读取）

        Args:
            path (str): 要保存的文件路径
        """
        if isinstance(path, str):
            make_parent(path)
            core.thermal_save(self.handle, make_c_char_p(path))

    core.use(None, 'thermal_load',
             c_void_p, c_char_p)

    def load(self, path):
        """
        读取序列化文件。
            根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 要加载的文件路径
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.thermal_load(self.handle, make_c_char_p(path))

    core.use(None, 'thermal_clear',
             c_void_p)

    def clear(self):
        """
        删除模型中的所有 Cell 和 Face。

        Returns:
            None

        Notes:
            只清空 Cell / Face（清空后 ``cell_number`` / ``face_number`` 均为 0，
            可以重新 :meth:`add_cell`）；模型句柄本身保留。

        Modified by DeepSeek, 2026-11-20: 补返回、清空后的状态与保留项。
        """
        core.thermal_clear(self.handle)

    core.use(c_size_t, 'thermal_get_cell_n',
             c_void_p)

    @property
    def cell_number(self):
        """
        模型中Cell的数量

        Returns:
            int: 模型中控制体单元的数量
        """
        return core.thermal_get_cell_n(self.handle)

    core.use(c_size_t, 'thermal_get_face_n',
             c_void_p)

    @property
    def face_number(self):
        """
        模型中Face的数量

        Returns:
            int: 模型中界面的数量
        """
        return core.thermal_get_face_n(self.handle)

    def get_cell(self, index):
        """
        模型中第index个Cell

        Args:
            index (int): 要获取的单元的索引

        Returns:
            Thermal.Cell: 第index个单元，如果索引有效；否则返回None
        """
        index = get_index(index, self.cell_number)
        if index is not None:
            return Thermal.Cell(self, index)
        else:
            return None

    def get_face(self, index):
        """
        模型中第index个Face

        Args:
            index (int): 要获取的界面的索引

        Returns:
            Thermal.Face: 第index个界面，如果索引有效；否则返回None
        """
        index = get_index(index, self.face_number)
        if index is not None:
            return Thermal.Face(self, index)
        else:
            return None

    core.use(c_size_t, 'thermal_add_cell',
             c_void_p)

    def add_cell(self):
        """
        添加一个Cell

        Returns:
            Thermal.Cell: 新添加的单元
        """
        cell_id = core.thermal_add_cell(self.handle)
        return self.get_cell(cell_id)

    core.use(c_size_t, 'thermal_add_face',
             c_void_p, c_size_t, c_size_t)

    def add_face(self, cell0, cell1):
        """
        在两个Cell之间添加Face以连接

        Args:
            cell0 (Thermal.Cell): 第一个单元
            cell1 (Thermal.Cell): 第二个单元

        Returns:
            Thermal.Face: 新添加的界面
        """
        assert isinstance(cell0, Thermal.Cell)
        assert isinstance(cell1, Thermal.Cell)
        assert cell0.model.handle == self.handle
        assert cell1.model.handle == self.handle
        assert cell0.index < self.cell_number
        assert cell1.index < self.cell_number
        assert cell0.index != cell1.index
        face_id = core.thermal_add_face(self.handle, cell0.index, cell1.index)
        return self.get_face(face_id)

    core.use(None, 'thermal_iterate',
             c_void_p, c_double, FuncSol, c_void_p)

    def iterate(self, dt, solver):
        """
        利用给定的时间步长dt，向前迭代一步

        Args:
            dt (float): 时间步长
            solver: 求解器对象，必须提供 fn/ctx
        """
        # 检查传热功能是否有授权（feature='thermal'，与 ThermalSol.iterate 同一个
        # feature：同一个功能名共用一套闸门，每次运行只会真正查一次）
        web_license.check_once(feature='thermal')
        assert solver is not None
        core.thermal_iterate(self.handle, dt, solver.fn, solver.ctx)

    @property
    def cells(self) -> Iterable['Thermal.Cell']:
        """
        返回所有的Cell

        Returns:
            Iterator: 包含所有控制体单元的迭代器
        """
        return Iterator(self, self.cell_number,
                        lambda m, ind: m.get_cell(ind))

    @property
    def faces(self) -> Iterable['Thermal.Face']:
        """
        返回所有的Face

        Returns:
            Iterator: 包含所有界面的迭代器
        """
        return Iterator(self, self.face_number,
                        lambda m, ind: m.get_face(ind))

    def print_cells(self, path):
        """
        将所有的Cell的信息打印到文件

        Args:
            path (str): 要打印到的文件路径
        """
        with open(path, 'w') as file:
            for cell in self.cells:
                file.write(f'{cell.temperature}\t{cell.mc}\n')

    def exchange_heat(self, model, dt, fid=None,
                      ca_g=None, fa_t=None,
                      fa_c=None):
        """
        与另外一个模型交换热量

        Args:
            model (Seepage): 要交换热量的模型
            dt (float): 时间步长
            fid (optional): 流体ID，默认为None
            ca_g (optional): Cell 的**流体-固体换热系数**属性的ID（``g_heat``）
            fa_t (optional): **流体**的温度属性的ID（``temperature``）
            fa_c (optional): **流体**的比热属性的ID（``specific_heat``）

        Modified by DeepSeek, 2026-11-19: 更正参数说明 —— ca_g 是 Cell 的 g_heat，
        fa_t / fa_c 是流体属性（不是"界面"属性）。
        """
        if isinstance(model, Seepage):
            model.exchange_heat(fid=fid, thermal_model=self,
                                dt=dt, ca_g=ca_g,
                                fa_t=fa_t, fa_c=fa_c)
