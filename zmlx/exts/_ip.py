"""入侵渗流（Invasion Percolation, IP）绑定.

C++ 对应（内核只读，定义在仓库根的 ``zml/`` 下）:
    模型与数据
        ``zml/ip/model.h`` 的 ``model_ty``（全部状态）、``zml/ip/node.h`` 的 ``node_ty``、
        ``zml/ip/bond.h`` 的 ``bond_ty``、``zml/ip/injector.h`` 的 ``injector_ty``、
        ``zml/ip/fluid_library.h`` 的 ``fluid_library_ty``（全局两相流体库）。
        Node / Bond / Injector 分别存在 ``model_ty`` 内部的三个 ``std::vector`` 里
        （容器见 ``zml/pnw/data.h``；键的拓扑关系见 ``zml/pnw/topology.h``，C++ 里叫
        ``link``，下标与 ``bond_ty`` 一一对应）。
    算法
        ``zml/ip/iterate.h`` 的 ``iterate()``（推进一个事件）、
        ``zml/ip/invade.h`` 的 ``invade()``（在前缘键里挑毛管阻力最小的一条）、
        ``zml/ip/update_dp.h`` 的 ``update_dp()``（并行刷新所有键的毛管压力）、
        ``zml/ip/get_pc.h`` 的 ``get_pc()``（杨-拉普拉斯公式）、
        ``zml/ip/update_cid.h`` 的 ``update_cid()``（按 phase + 连通性重编簇号）。
    DLL 导出
        ``zml/dll/exports/ip.h``：本文件每个 ``core.use(...)`` 的导出名都能在其中按
        ``ip_*`` 找到，例如 ``ip_iterate`` / ``ip_add_bond`` / ``ip_write_phase``。

物理模型:
    **拟静态、事件驱动的侵入渗流**。Node 是孔隙（流体存储空间，只装**一种**相态
    ``phase``），Bond 是连接两个 Node 的吼道；两者都只存**半径**，不存体积/面积。模型按
    ``phase`` + 连通性把 Node 划分成一个个 cluster（``cid``），每一步让每个注入簇从它的
    **前缘键**（一端在簇内、一端在簇外）中挑**阻力最小**的一条侵入，把外侧 Node 的相态
    改成注入相。整个过程**不求解压力场 / 流量场 / 饱和度场**：``qinj`` 不进入侵入判据，
    只决定时间步长（以及多注入点之间的随机挑选）。

侵入准则（C++ ``invade`` + ``update_dp``）:
    对每条前缘键计算标量阻力 ``dp``::

        dp = dp0（或 dp1）
             + (den_out - den_in) * <gravity, pos_out>
             + gradp_vis * |pos_out - pos_seed|

    取 ``dp`` 最小的键侵入。``dp0`` 是「键的左端相态侵入右端」时该键的毛管阻力，``dp1``
    反之。毛管压力按杨-拉普拉斯公式（``zml/ip/get_pc.h``）::

        pc = -2 * tension * cos(angle) / r          # 单位 Pa（N/m ÷ m）

    单条键的 ``dp0`` / ``dp1`` 取「用吼道半径算出的 pc」与「用**被侵入侧** Node 半径算出
    的 pc」中的**较大值**（C++ ``std::max``，``update_dp``）。``tension`` /
    ``angle`` 优先用键上的局部值，局部值无效（``tension <= 0``；角度 < -1e-5 或 >
    PI+1e-5）时回退全局 ``fluid_library`` 的值，角度最后夹到 ``[0, PI]``。
    ``ip_iterate`` 调的是 ``invade(model, node_id, 0)``，所以 ``gradp_vis`` 恒为 0 ——
    粘性项在 DLL 的迭代路径里**不生效**；重力项用被侵入侧（``pos_out``）的密度与位置。

围困（trap）:
    ``outlet_n > 0`` 且 :attr:`InvasionPercolation.trap_enabled` 为 True 时，一个簇只有
    与某个出口 Node 属于同一 cluster 才能继续侵入；注入簇若已与出口连通，该注入点在本次
    迭代中**不产生任何操作**（C++ ``invade`` 提前返回 ``bond_n``）。

单位（除特别说明外均为 SI）:
    - Node ``pos`` / ``radi``、Bond ``radi``：m（半径下限 1e-100 m，内核用
      ``max(1e-100, value)`` 夹住）。
    - ``density``：kg/m³；``tension``：N/m；``contact_angle``：rad；``gravity``：m/s²。
    - ``qinj``：**Node 数 / 时间**（「单位时间内侵入的 Node 个数」），不是体积流量；
      因此 :attr:`InvasionPercolation.time` 与 ``time_invaded`` 的时间单位也由 ``qinj``
      决定（一次推进的增量是 ``1 / max(qinj)``）。
    - ``rate_invaded``：与 ``qinj`` 同单位（Node 数 / 时间）。
    - IP 模型**没有**体积、面积、孔隙度、渗透率字段，它们只以半径的形式间接出现。

索引规则:
    Node / Bond / Injector / InvadeOperation 的编号都是 **0 基连续整数**；``node_n`` /
    ``bond_n`` / ``inj_n`` / ``oper_n`` 直接取自内核容器大小（只读）。Python 侧统一用
    :func:`zmlx.exts._utils.get_index` 归一化：支持负索引（``-1`` 是最后一个），越界时
    **读返回 None、写静默忽略**（不是 ``IndexError``）；只有代码里显式写出的 ``assert``
    才抛 ``AssertionError``。

数据所有权与生命周期:
    :class:`InvasionPercolation` 拥有内核 ``model_ty``（``new_ip`` / ``del_ip``，对象销毁
    时由 :class:`~zmlx.exts._utils.HasHandle` ``delete``，传入 ``handle`` 包装的除外）。
    ``NodeData`` / ``BondData`` / ``InjectorData`` 的 ``handle`` 是**指向模型内部
    ``std::vector`` 元素的裸指针**（``ip_get_node`` 返回 ``&model.get_node(ind)``），
    Python 侧**不拥有**它也不负责释放；模型销毁、或增删元素导致 vector 重新分配后，旧
    ``handle`` 立刻悬空。``Node`` / ``Bond`` / ``Injector`` / ``InvadeOperation`` 另外保存
    ``model`` + ``index``，用的时候重新经 ``ip_get_node`` / ``ip_get_bond`` / ``ip_get_inj``
    取指针。:meth:`InvasionPercolation.save` / :meth:`load` 把整个模型交给 C++
    ``archive::write`` / ``archive::read``（``zml/archive.h``），扩展名决定格式。

⚠️ 删除会让**索引重排**:
    ``remove_node`` / ``remove_bond`` 在 C++ 里是 swap-back 删除（``zml/vector_oper.h``
    的 ``copy_back`` + ``pop_back``）：被删位置由**最后一个元素**补上，其他元素的索引随之
    变化。所以不要在遍历（或持有 ``Node`` / ``Bond`` 对象）的过程中删除；删完要按新索引
    重新取对象。

线程安全:
    - **同一个模型不能并发修改**：``iterate`` 与所有 ``read_*`` / ``write_*`` 都直接改模型
      状态，Python 侧不加锁。
    - :meth:`InvasionPercolation.iterate` 尤其要注意：DLL 导出 ``ip_iterate`` 内部有一个
      **函数级 static** 的 ``zml::pnw::floodfill_ty``（``zml/dll/exports/ip.h``），被
      **所有模型、所有调用**共享 —— 即使操作的是不同模型，多线程同时调用 ``iterate`` 也
      不安全，必须自己串行化。
    - 其余导出内部大量用 ``zml::parallel_for``（内核线程池）逐元素读写，前提是调用方保证
      调用期间没有别的线程在改同一模型。

迭代与终止:
    :meth:`InvasionPercolation.iterate` 每次推进**一个事件**，没有“收敛判据”：调用方通常
    循环到 :attr:`InvasionPercolation.oper_n` 变成 0（本次没有任何侵入），或按时间/出口
    条件自己停。⚠️ C++ 在「没有注入点」和「所有 ``qinj < 1e-30``」两条提前返回路径上
    **还没清空**上一次的操作列表，所以这两种情况下 ``oper_n`` 仍是上一步的值，不能用它
    判断“是否刚发生侵入”。

与 Seepage 的关系:
    **没有** C++ 层耦合：``zml/ip/*.h`` 不引用 seepage，``zml/dll/exports/ip.h`` 也不导出
    任何渗流接口；二者是独立物理模型（IP = 孔隙网络事件模型，``Seepage`` = 连续介质 FVM）。
    需要交换数据时只能在 Python 侧搬数组 —— 本文件提供 ``write_pos`` / ``read_pos`` /
    ``write_phase`` / ``read_phase`` / ``write_node_radi`` 等批量接口（统一 ``double*``，
    单位与模型内部一致）以及 :func:`get_x` / :func:`get_phase` 等便利函数；
    ``zmlx.exts`` **没有**现成的 IP ↔ Seepage 转换函数。

本文件的定位:
    一个 C++ 导出对应一个方法，只做 ctypes 声明与极薄的参数检查；**不补 C++ 没有的默认
    值**，也不改写内核状态机的语义。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补模块文档 —— C++ 出处、侵入渗流物理模型与侵入准则、
围困条件、各物理量单位、0 基索引与越界规则、视图对象的裸指针所有权与失效条件、删除导致
索引重排、``ip_iterate`` 的 static floodfill 导致的线程安全限制、无收敛判据与 ``oper_n``
在提前返回时可能滞留的问题，以及 IP 与 Seepage 无 C++ 层耦合的边界。
"""

from zmlx.system import warn
from ctypes import c_double, c_void_p, c_size_t, c_bool, c_char_p, POINTER
from typing import Union

from zmlx.exts._dll import core, make_c_char_p
from zmlx.exts._utils import (
    HasHandle, Object, f64_ptr, const_f64_ptr, get_index, IDX_INF, log, make_parent, check_ipath, np
)
from zmlx.exts._vec import Vector


class InvasionPercolation(HasHandle):
    """
    IP 模型（C++ ``zml::ip::model_ty``，见 ``zml/ip/model.h``）。该模型定义了所有用于
    求解的数据以及方法。

    建模流程（``add_*``）:
        1. :meth:`add_node` 建孔隙（每个 Node 一个相态 + 一个半径 + 一个位置）；
        2. :meth:`add_bond` 建吼道（连接两个 Node，只存半径）；
        3. :meth:`set_density` / :meth:`set_tension` / :meth:`set_contact_angle` 配置全局
           流体库（C++ 只支持 **2 种相态**，编号 0/1），需要时再用 Node/Bond 上的局部值
           覆盖；
        4. :meth:`add_inj` 加注入点（必须绑定 Node），:meth:`add_outlet` 加出口；
        5. :meth:`set_gravity` 设置重力向量（与 Node 的 ``pos`` 同一坐标系）。

    推进（step）:
        :meth:`iterate` 一次推进一个侵入事件；:attr:`time` 增加 ``1 / max(qinj)``；
        :attr:`oper_n` / :meth:`get_oper` 给出本次执行的操作（C++ 只保留**最后一次**迭代
        的操作列表）。没有收敛判据，终止条件由调用方决定。

    读取（``get_*``）:
        - 单个对象：:meth:`get_node` / :meth:`get_bond` / :meth:`get_inj` / :meth:`get_oper`，
          返回**视图对象**（``Node`` / ``Bond`` / ``Injector`` / ``InvadeOperation``），
          不复制内核数据；越界返回 ``None``。生命周期见模块文档。
        - 计数：``node_n`` / ``bond_n`` / ``inj_n`` / ``outlet_n`` / ``oper_n``。
        - 批量数组：``write_pos`` / ``write_phase`` / ``write_node_radi`` / ... 写进
          ``double*``（通常是 numpy 缓冲）；模块级 :func:`get_x` / :func:`get_phase` 是便利
          封装；:meth:`get_node_pos` 返回三个 :class:`~zmlx.exts._vec.Vector`。
        - 序列化：:meth:`save` / :meth:`load`。

    构造:
        ``InvasionPercolation()`` 用 ``new_ip`` 新建空模型（无 Node / Bond / 注入点 /
        出口，``time = 0``、``gravity = (0, 0, 0)``、``trap_enabled = True``，均为 C++
        成员初值）；``InvasionPercolation(handle=...)`` 则包装已存在的内核对象、不接管
        所有权。

    返回的容器类型:
        - ``Node`` / ``Bond`` / ``Injector`` / ``InvadeOperation``：轻量视图类，不是
          list / dict，按需重新取内核指针。
        - :meth:`NodeData.get_pos` / :meth:`get_gravity`：``list[float]``（长度 3）。
        - :meth:`get_node_pos`：``tuple[Vector, Vector, Vector]``。
        - 模块级 ``get_*``：numpy ``ndarray``（``dtype=float64``，长度 = ``node_n``）。

    Note:
        与 ``Seepage`` **没有** C++ 层数据交换，只能按模块文档的批量接口在 Python 侧搬运。

    Modified by DeepSeek, 2026-11-20: 补建模/推进/读取总览、构造语义、返回容器类型与 C++
    出处（原仅一句“IP模型计算模型”）。
    """

    class NodeData(Object):
        """
        IP模型中的节点，也对应于Pore(相应地，Bond类型也可以对应于throat)；
        Node为流体的存储空间。

        C++ 对应 ``zml/ip/node.h`` 的 ``node_ty``。每个 Node 只存：一个相态 ``phase``
        （从 0 开始的流体编号）、一个三维位置 ``pos``、一个孔隙半径 ``radi``、一个簇号
        ``cid``，以及最近一次相态改变时的 ``time_invaded`` / ``rate_invaded``。内核初值：
        ``phase = 0``、``pos = (0, 0, 0)``、``radi = 1e-100``、``cid = 0``、两个侵入记录
        都是 0（``zml/ip/node.h``）。

        Attributes:
            handle (c_void_p): 节点的句柄。

        Note:
            ``handle`` 是指向模型内部 ``std::vector<node_ty>`` 元素的裸指针，**不拥有**
            该对象；模型销毁或增删节点后可能悬空（见模块文档）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与字段初值，并说明 handle 的所有权。
        """

        def __init__(self, handle):
            """
            初始化节点数据

            Args:
                handle (c_void_p): 节点的句柄。
            """
            self.handle = handle

        def __eq__(self, rhs):
            """
            判断两个Node是否是同一个

            Args:
                rhs (NodeData): 要比较的另一个节点数据对象。

            Returns:
                bool: 如果两个节点的句柄相同，则返回True；否则返回False。
            """
            return self.handle == rhs.handle

        def __ne__(self, rhs):
            """
            判断两个Node是否不是同一个

            Args:
                rhs (NodeData): 要比较的另一个节点数据对象。

            Returns:
                bool: 如果两个节点的句柄不同，则返回True；否则返回False。
            """
            return not (self == rhs)

        def __str__(self):
            """
            返回节点数据的字符串表示

            Returns:
                str: 包含节点句柄、位置和半径的字符串。
            """
            return (f'zml.InvasionPercolation.NodeData('
                    f'handle = {int(self.handle)}, pos = {self.pos}, '
                    f'radi = {self.radi})')

        core.use(c_size_t, 'ip_node_get_phase',
                 c_void_p)
        core.use(None, 'ip_node_set_phase',
                 c_void_p, c_size_t)

        def get_phase(self):
            """
            获取此Node中流体的相态。相态用一个整数(>=0)来表示。

            Returns:
                int: 节点中流体的相态；内核初值为 0。

            Note:
                C++ 侧 ``phase_ty`` 是 ``std::size_t``，不校验是否超出流体库的相态个数。

            Modified by DeepSeek, 2026-11-20: 补初值与类型说明。
            """
            return core.ip_node_get_phase(self.handle)

        def set_phase(self, value):
            """
            设置此Node中流体的相态。相态用一个整数(>=0)来表示。

            Args:
                value (int): 要设置的相态，必须大于等于0。

            Raises:
                AssertionError: 如果提供的值小于0。
            """
            assert value >= 0
            core.ip_node_set_phase(self.handle, value)

        @property
        def phase(self):
            """
            获取或设置此Node中流体的相态。相态用一个整数(>=0)来表示。

            Returns:
                int: 节点中流体的相态。

            Raises:
                AssertionError: 如果设置的值小于0。
            """
            return self.get_phase()

        @phase.setter
        def phase(self, value):
            self.set_phase(value)

        core.use(c_size_t, 'ip_node_get_cid',
                 c_void_p)
        core.use(None, 'ip_node_set_cid',
                 c_void_p, c_size_t)

        def get_cid(self):
            """
            获取Node所在的cluster的ID (从0开始编号)。程序会将各个Node，
            根据流体的phase和相互的连接关系，划分成为一个个cluster。
            每一个cluster都是一个流体相态一样，且相互联通的一系列Node。

            Returns:
                int: 节点所在的cluster的ID。
            """
            return core.ip_node_get_cid(self.handle)

        def set_cid(self, value):
            """
            设置Node所在的cluster的ID （注意：此函数仅供作者测试，
            且随时都可能被移除。在任何情况下，此函数都不应被调用）

            Args:
                value (int): 要设置的cluster的ID。
            """
            core.ip_node_set_cid(self.handle, value)

        @property
        def cid(self):
            """
            获取或设置Node所在的cluster的ID (从0开始编号)。

            Returns:
                int: 节点所在的cluster的ID。
            """
            return self.get_cid()

        @cid.setter
        def cid(self, value):
            self.set_cid(value)

        core.use(c_double, 'ip_node_get_radi',
                 c_void_p)
        core.use(None, 'ip_node_set_radi',
                 c_void_p, c_double)

        def get_radi(self):
            """
            获取此Node内孔隙的半径（单位：米）。
            这个内部半径主要用来计算流体侵入到该Node所必须克服的毛管压力。

            Returns:
                float: 节点内孔隙的半径。
            """
            return core.ip_node_get_radi(self.handle)

        def set_radi(self, value):
            """
            设置此Node内孔隙的半径（单位：米）。
            这个内部半径主要用来计算流体侵入到该Node所必须克服的毛管压力。

            Args:
                value (float): 要设置的半径，必须大于0。

            Raises:
                AssertionError: 如果提供的值小于等于0。

            Note:
                内核还有一层下限：实际存进去的是 ``max(1e-100, value)``（``zml/ip/node.h``）。

            Modified by DeepSeek, 2026-11-20: 补内核 1e-100 m 下限（C++ 出处）。
            """
            assert value > 0
            core.ip_node_set_radi(self.handle, value)

        @property
        def radi(self):
            """
            获取或设置此Node内孔隙的半径（单位：米）。

            Returns:
                float: 节点内孔隙的半径。

            Raises:
                AssertionError: 如果设置的值小于等于0。
            """
            return self.get_radi()

        @radi.setter
        def radi(self, value):
            self.set_radi(value)

        core.use(c_double, 'ip_node_get_time_invaded',
                 c_void_p)

        @property
        def time_invaded(self):
            """
            获取最后一个set_phase的时间

            Returns:
                float: 最后一个set_phase的时间。

            Note:
                时间单位由注入点的 ``qinj`` 决定（``qinj`` 是「Node 数 / 时间」）；内核初值
                为 0。``iterate`` 内部改写相态时（注入点直接充注、或侵入事件）会写入当时的
                :attr:`InvasionPercolation.time`（``zml/ip/iterate.h``）；直接用 Python 的
                :meth:`set_phase` 改相态**不会**更新它。

            Modified by DeepSeek, 2026-11-20: 补写入时机、单位与初值。
            """
            return core.ip_node_get_time_invaded(self.handle)

        @property
        def time(self):
            """
            获取最后一个set_phase的时间

            Returns:
                float: 最后一个set_phase的时间。
            """
            return self.time_invaded

        core.use(c_double, 'ip_node_get_rate_invaded',
                 c_void_p)

        @property
        def rate_invaded(self):
            """
            获取节点的侵入速率

            Returns:
                float: 节点的侵入速率。

            Note:
                单位与 ``qinj`` 相同（Node 数 / 时间）；内核初值 0。由注入点充注时写入该
                注入点的 ``qinj``，由侵入事件触发时写入**执行该操作的注入点**的 ``qinj``
                （``zml/ip/iterate.h`` 的 ``oper_rates``）。

            Modified by DeepSeek, 2026-11-20: 补单位、初值与写入来源。
            """
            return core.ip_node_get_rate_invaded(self.handle)

        core.use(c_double, 'ip_node_get_pos',
                 c_void_p, c_size_t)
        core.use(None, 'ip_node_set_pos',
                 c_void_p, c_size_t, c_double)

        def get_pos(self):
            """
            获取此Node在三维空间的位置

            Returns:
                list: 包含节点在三维空间位置的列表。
            """
            return [core.ip_node_get_pos(self.handle, i) for i in range(3)]

        def set_pos(self, value):
            """
            设置此Node在三维空间的位置

            Args:
                value (list): 要设置的位置，列表长度必须大于等于3。

            Raises:
                AssertionError: 如果提供的列表长度小于3。
            """
            assert len(value) >= 3
            for i in range(3):
                core.ip_node_set_pos(self.handle, i, value[i])

        @property
        def pos(self):
            """
            获取或设置此Node在三维空间的位置

            Returns:
                list: 包含节点在三维空间位置的列表。

            Raises:
                AssertionError: 如果设置的列表长度小于3。
            """
            return self.get_pos()

        @pos.setter
        def pos(self, value):
            self.set_pos(value)

    class Node(NodeData):
        """
        IP模型中的节点，继承自NodeData。

        构造时从模型取一次 ``ip_get_node(model.handle, index)`` 的裸指针存进 ``handle``；
        之后所有属性读写都直接用这个指针。C++ 对应 ``zml/ip/node.h`` 的 ``node_ty``。

        Attributes:
            model (InvasionPercolation): 所属的IP模型。
            index (int): 节点的索引。

        Note:
            - 索引是 **0 基**的；传入负数虽然能通过本类的 ``index < node_number`` 检查，但
              会被 C++ 当成极大的 ``size_t``，触发内核断言 —— 请不要用负索引构造。
            - 模型增删节点（尤其 ``remove_node``）后 ``index`` 可能指向别的 Node，需要重新
              用 :meth:`InvasionPercolation.get_node` 取。

        Modified by DeepSeek, 2026-11-20: 补指针语义、负索引风险与删除后的失效说明。
        """

        core.use(c_void_p, 'ip_get_node',
                 c_void_p, c_size_t)

        def __init__(self, model, index):
            """
            初始化节点

            Args:
                model (InvasionPercolation): 所属的IP模型。
                index (int): 节点的索引。
            """
            super().__init__(
                handle=core.ip_get_node(model.handle, index))
            self.model = model
            self.index = index

        core.use(c_size_t, 'ip_get_node_bond_n',
                 c_void_p, c_size_t)

        @property
        def bond_n(self):
            """
            获取此Node连接的Bond的数量

            Returns:
                int: 节点连接的Bond的数量。
            """
            return core.ip_get_node_bond_n(self.model.handle, self.index)

        @property
        def node_n(self):
            """
            获取此Node连接的Node的数量

            Returns:
                int: 节点连接的Node的数量。
            """
            return self.bond_n

        core.use(c_size_t, 'ip_get_node_node_id',
                 c_void_p, c_size_t, c_size_t)

        def get_node(self, index):
            """
            获取此Node连接的第idx个Node

            Args:
                index (int): 要获取的相邻节点的索引。

            Returns:
                Node: 第index个相邻节点，如果索引有效；否则返回None。
            """
            index = get_index(index, self.node_n)
            if index is not None:
                i_node = core.ip_get_node_node_id(self.model.handle, self.index,
                                                  index)
                return self.model.get_node(i_node)
            else:
                return None

        core.use(c_size_t, 'ip_get_node_bond_id',
                 c_void_p, c_size_t, c_size_t)

        def get_bond(self, index):
            """
            获取此Node连接的第idx个Bond

            Args:
                index (int): 要获取的相邻Bond的索引。

            Returns:
                Bond: 第idx个相邻Bond，如果索引有效；否则返回None。
            """
            index = get_index(index, self.bond_n)
            if index is not None:
                i_bond = core.ip_get_node_bond_id(self.model.handle, self.index,
                                                  index)
                return self.model.get_bond(i_bond)
            else:
                return None

    class BondData(Object):
        """
        在IP模型中，连接两个Node的流体流动通道。

        C++ 对应 ``zml/ip/bond.h`` 的 ``bond_ty``。每个 Bond 只存：喉道半径 ``radi``、
        两个方向的毛管阻力 ``dp0`` / ``dp1``（由 ``update_dp`` 在每次迭代开始时计算）、
        一个局部界面张力 ``tension`` 和两个局部接触角 ``contact_angles``。内核初值：
        ``radi = 1e-100``、``dp0 = dp1 = 1e100``（相当于“尚未计算 / 不可侵入”）、
        ``tension = -1.0``、``contact_angles = {-1, -1}`` —— 后两者是**无效标记**，计算时
        会回退到全局 ``fluid_library`` 的值（``zml/ip/update_dp.h``）。

        Attributes:
            handle (c_void_p): 通道的句柄。

        Note:
            与 :class:`NodeData` 一样，``handle`` 是模型内部 ``std::vector<bond_ty>`` 元素的
            裸指针，不拥有对象。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、字段初值与“-1 表示回退全局”的含义。
        """

        def __init__(self, handle):
            """
            初始化通道数据

            Args:
                handle (c_void_p): 通道的句柄。
            """
            self.handle = handle

        def __eq__(self, rhs):
            """
            判断两个Bond是否为同一个

            Args:
                rhs (BondData): 要比较的另一个通道数据对象。

            Returns:
                bool: 如果两个通道的句柄相同，则返回True；否则返回False。
            """
            return self.handle == rhs.handle

        def __ne__(self, rhs):
            """
            判断两个Bond是否不是同一个

            Args:
                rhs (BondData): 要比较的另一个通道数据对象。

            Returns:
                bool: 如果两个通道的句柄不同，则返回True；否则返回False。
            """
            return not (self == rhs)

        def __str__(self):
            """
            返回通道数据的字符串表示

            Returns:
                str: 包含通道句柄和半径的字符串。
            """
            return (f'zml.InvasionPercolation.Bond('
                    f'handle = {int(self.handle)}, '
                    f'radi = {self.radi})')

        core.use(c_double, 'ip_bond_get_radi',
                 c_void_p)
        core.use(None, 'ip_bond_set_radi',
                 c_void_p, c_double)

        def get_radi(self):
            """
            获取此Bond所在位置吼道的内部半径
            （主要用来计算流体界面通过这个Bond所必须克服的毛管压力）

            Returns:
                float: 通道所在位置吼道的内部半径。
            """
            return core.ip_bond_get_radi(self.handle)

        def set_radi(self, value):
            """
            设置此Bond所在位置吼道的内部半径
            （主要用来计算流体界面通过这个Bond所必须克服的毛管压力）

            Args:
                value (float): 要设置的半径，必须大于0。

            Raises:
                AssertionError: 如果提供的值小于等于0。
            """
            assert value > 0
            core.ip_bond_set_radi(self.handle, value)

        @property
        def radi(self):
            """
            获取或设置此Bond所在位置吼道的内部半径

            Returns:
                float: 通道所在位置吼道的内部半径。

            Raises:
                AssertionError: 如果设置的值小于等于0。
            """
            return self.get_radi()

        @radi.setter
        def radi(self, value):
            self.set_radi(value)

        core.use(c_double, 'ip_bond_get_dp0',
                 c_void_p)
        core.use(None, 'ip_bond_set_dp0',
                 c_void_p, c_double)

        def get_dp0(self):
            """
            获取此Bond左侧的流体侵入右侧时，在该Bond内必须克服的毛管阻力
            （注意：该属性仅供作者测试，请勿调用）

            Returns:
                float: 左侧流体侵入右侧时的毛管阻力。
            """
            return core.ip_bond_get_dp0(self.handle)

        def set_dp0(self, value):
            """
            设置此Bond左侧的流体侵入右侧时，在该Bond内必须克服的毛管阻力
            （注意：该属性仅供作者测试，请勿调用）

            Args:
                value (float): 要设置的毛管阻力。
            """
            core.ip_bond_set_dp0(self.handle, value)

        @property
        def dp0(self):
            """
            获取或设置此Bond左侧的流体侵入右侧时，在该Bond内必须克服的毛管阻力。

            Returns:
                float: 左侧流体侵入右侧时的毛管阻力。

            Note:
                该属性仅供作者测试，请勿调用。
            """
            return self.get_dp0()

        @dp0.setter
        def dp0(self, value):
            self.set_dp0(value)

        core.use(c_double, 'ip_bond_get_dp1',
                 c_void_p)
        core.use(None, 'ip_bond_set_dp1',
                 c_void_p, c_double)

        def get_dp1(self):
            """
            获取此Bond右侧的流体侵入左侧时，在该Bond内必须克服的毛管阻力
            （注意：该属性仅供作者测试，请勿调用）

            Returns:
                float: 右侧流体侵入左侧时的毛管阻力。
            """
            return core.ip_bond_get_dp1(self.handle)

        def set_dp1(self, value):
            """
            设置此Bond右侧的流体侵入左侧时，在该Bond内必须克服的毛管阻力
            （注意：该属性仅供作者测试，请勿调用）

            Args:
                value (float): 要设置的毛管阻力。
            """
            core.ip_bond_set_dp1(self.handle, value)

        @property
        def dp1(self):
            """
            获取或设置此Bond右侧的流体侵入左侧时，在该Bond内必须克服的毛管阻力。

            Returns:
                float: 右侧流体侵入左侧时的毛管阻力。

            Note:
                该属性仅供作者测试，请勿调用。
            """
            return self.get_dp1()

        @dp1.setter
        def dp1(self, value):
            self.set_dp1(value)

        core.use(c_double, 'ip_bond_get_contact_angle',
                 c_void_p, c_size_t,
                 c_size_t)

        def get_contact_angle(self, ph0, ph1):
            """
            获取当ph0驱替ph1的时候，在ph0中的接触角。
            当此处的值设置位0到PI之间时，将覆盖全局的设置

            Args:
                ph0 (int): 驱替流体的相态，必须大于等于0。
                ph1 (int): 被驱替流体的相态，必须大于等于0且不等于ph0。

            Returns:
                float: 接触角（rad）；局部无效时返回 -1.0。

            Raises:
                AssertionError: 如果ph0或ph1小于0，或者ph0等于ph1。

            Note:
                内核 ``bond_ty::get_contact_angle`` 还要求 ``ph0 < 2``（只支持两种相态），
                否则触发内核断言（``zml/ip/bond.h``）。另有别名 :attr:`ca0` / :attr:`ca1`。

            Modified by DeepSeek, 2026-11-20: 补返回值、ph0 < 2 的内核限制与单位。
            """
            assert 0 <= ph0 != ph1 >= 0
            return core.ip_bond_get_contact_angle(self.handle, ph0, ph1)

        core.use(None, 'ip_bond_set_contact_angle',
                 c_void_p, c_size_t,
                 c_size_t, c_double)

        def set_contact_angle(self, ph0, ph1, value):
            """
            设置当ph0驱替ph1的时候，在ph0中的接触角。
            当此处的值设置位0到PI之间时，将覆盖全局的设置

            Args:
                ph0 (int): 驱替流体的相态，必须大于等于0。
                ph1 (int): 被驱替流体的相态，必须大于等于0且不等于ph0。
                value (float): 要设置的接触角。

            Raises:
                AssertionError: 如果ph0或ph1小于0，或者ph0等于ph1。
            """
            assert 0 <= ph0 != ph1 >= 0
            core.ip_bond_set_contact_angle(self.handle, ph0, ph1, value)

        core.use(c_double, 'ip_bond_get_tension',
                 c_void_p, c_size_t, c_size_t)

        def get_tension(self, ph0, ph1):
            """
            获取流体ph0和ph1之间的表面张力，当值大于0时，将覆盖全局的参数

            Args:
                ph0 (int): 第一种流体的相态，必须大于等于0。
                ph1 (int): 第二种流体的相态，必须大于等于0且不等于ph0。

            Returns:
                float: 表面张力（N/m）；局部无效时返回 -1.0。

            Raises:
                AssertionError: 如果ph0或ph1小于0，或者ph0等于ph1。

            Note:
                C++ 的 ``bond_ty`` 每个键只存**一个** ``tension``，``_Ph0`` / ``_Ph1``
                两个参数会被忽略，两个方向读到的是同一个值（``zml/ip/bond.h``）。

            Modified by DeepSeek, 2026-11-20: 补单位、无效标记与“参数被 C++ 忽略”这一事实。
            """
            assert 0 <= ph0 != ph1 >= 0
            return core.ip_bond_get_tension(self.handle, ph0, ph1)

        core.use(None, 'ip_bond_set_tension',
                 c_void_p, c_size_t, c_size_t,
                 c_double)

        def set_tension(self, ph0, ph1, value):
            """
            设置流体ph0和ph1之间的表面张力，当值大于0时，将覆盖全局的参数

            Args:
                ph0 (int): 第一种流体的相态，必须大于等于0。
                ph1 (int): 第二种流体的相态，必须大于等于0且不等于ph0。
                value (float): 要设置的表面张力，必须大于等于0。

            Raises:
                AssertionError: 如果ph0或ph1小于0，或者ph0等于ph1，或者value小于0。
            """
            assert 0 <= ph0 != ph1 >= 0
            assert value >= 0
            core.ip_bond_set_tension(self.handle, ph0, ph1, value)

        @property
        def tension(self):
            """
            获取或设置界面张力

            Returns:
                float: 界面张力。

            Raises:
                AssertionError: 如果设置的值小于0。
            """
            return self.get_tension(0, 1)

        @tension.setter
        def tension(self, value):
            assert value >= 0
            self.set_tension(0, 1, value)

        @property
        def ca0(self):
            """
            获取或设置当流体0驱替流体1的时候，在流体0中的接触角度

            Returns:
                float: 接触角度。
            """
            return self.get_contact_angle(0, 1)

        @ca0.setter
        def ca0(self, value):
            self.set_contact_angle(0, 1, value)

        @property
        def ca1(self):
            """
            获取或设置当流体1驱替流体0的时候，在流体1中的接触角度

            Returns:
                float: 接触角度。
            """
            return self.get_contact_angle(1, 0)

        @ca1.setter
        def ca1(self, value):
            self.set_contact_angle(1, 0, value)

    class Bond(BondData):
        """
        IP模型中的通道，继承自BondData。

        C++ 对应 ``zml/ip/bond.h`` 的 ``bond_ty``，拓扑上对应 ``pnw::topology_ty`` 的一条
        ``link``（两个 Node 索引）。一个 Bond **固定连接 2 个 Node**（:attr:`node_n` 恒为
        2），且同一对 Node 之间最多只有一条 Bond。

        Attributes:
            model (InvasionPercolation): 所属的IP模型。
            index (int): 通道的索引。

        Note:
            与 :class:`Node` 一样，``index`` 是 0 基的，删除 bond 后可能指向别的 Bond。

        Modified by DeepSeek, 2026-11-20: 补拓扑语义、固定 2 个节点与 C++ 出处。
        """

        core.use(c_void_p, 'ip_get_bond',
                 c_void_p, c_size_t)

        def __init__(self, model, index):
            """
            初始化通道

            Args:
                model (InvasionPercolation): 所属的IP模型。
                index (int): 通道的索引。
            """
            super().__init__(
                handle=core.ip_get_bond(model.handle, index))
            self.model = model
            self.index = index

        @property
        def node_n(self):
            """
            获取此Bond连接的Node的数量

            Returns:
                int: 通道连接的Node的数量，固定为2。
            """
            return 2

        core.use(c_size_t, 'ip_get_bond_node_id',
                 c_void_p, c_size_t, c_size_t)

        def get_node(self, index):
            """
            获取此Bond连接的第idx个Node

            Args:
                index (int): 要获取的相邻节点的索引。

            Returns:
                Node: 第idx个相邻节点，如果索引有效；否则返回None。
            """
            index = get_index(index, self.node_n)
            if index is not None:
                i_node = core.ip_get_bond_node_id(
                    self.model.handle, self.index, index)
                return self.model.get_node(i_node)
            else:
                return None

    class InjectorData(Object):
        """
        代表一个注入点。注意：一个注入点必须依赖于一个Node，即流体只能注入到Node里面。
        所以，注入点必须设置其作用的Node。

        C++ 对应 ``zml/ip/injector.h`` 的 ``injector_ty``。内核初值：``node_id`` 为
        ``size_t`` 的最大值（**无效**，必须显式设置）、``phase = 0``、``qinj = 0``；
        ``qinj`` 在存取时都被夹到 ``>= 1e-100``，所以新建注入点读出来是 ``1e-100``。

        Attributes:
            handle (c_void_p): 注入点的句柄。

        Note:
            ``handle`` 指向模型内部 ``std::vector<injector_ty>`` 元素，不拥有对象；修改
            ``inj_n``（扩容）可能让旧指针失效。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处与三个字段的内核初值/夹取规则。
        """

        def __init__(self, handle):
            """
            初始化注入点数据

            Args:
                handle (c_void_p): 注入点的句柄。
            """
            self.handle = handle

        def __eq__(self, rhs):
            """
            判断两个注入点是否为同一个

            Args:
                rhs (InjectorData): 要比较的另一个注入点数据对象。

            Returns:
                bool: 如果两个注入点的句柄相同，则返回True；否则返回False。
            """
            return self.handle == rhs.handle

        def __ne__(self, rhs):
            """
            判断两个注入点是否不是同一个

            Args:
                rhs (InjectorData): 要比较的另一个注入点数据对象。

            Returns:
                bool: 如果两个注入点的句柄不同，则返回True；否则返回False。
            """
            return not (self == rhs)

        def __str__(self):
            """
            返回注入点数据的字符串表示

            Returns:
                str: 包含注入点句柄的字符串。
            """
            return f'zml.InvasionPercolation.Injector(handle = {int(self.handle)})'

        core.use(c_size_t, 'ip_inj_get_node_id', c_void_p)
        core.use(None, 'ip_inj_set_node_id',
                 c_void_p, c_size_t)

        def get_node_id(self):
            """
            获取注入点作用的Node的ID

            Returns:
                int: 注入点作用的Node的ID。
            """
            return core.ip_inj_get_node_id(self.handle)

        def set_node_id(self, value):
            """
            设置注入点作用的Node的ID

            Args:
                value (int): 要设置的Node的ID。
            """
            core.ip_inj_set_node_id(self.handle, value)

        @property
        def node_id(self):
            """
            获取或设置注入点作用的Node的ID

            Returns:
                int: 注入点作用的Node的ID。
            """
            return self.get_node_id()

        @node_id.setter
        def node_id(self, value):
            self.set_node_id(value)

        core.use(c_size_t, 'ip_inj_get_phase', c_void_p)

        def get_phase(self):
            """
            获取通过该注入点注入的流体的类型(整数，从0开始编号)

            Returns:
                int: 注入流体的类型。
            """
            return core.ip_inj_get_phase(self.handle)

        core.use(None, 'ip_inj_set_phase',
                 c_void_p, c_size_t)

        def set_phase(self, value):
            """
            设置通过该注入点注入的流体的类型(整数，从0开始编号)

            Args:
                value (int): 要设置的流体类型，必须大于等于0。

            Raises:
                AssertionError: 如果提供的值小于0。
            """
            assert value >= 0
            core.ip_inj_set_phase(self.handle, value)

        @property
        def phase(self):
            """
            获取或设置通过该注入点注入的流体的类型(整数，从0开始编号)

            Returns:
                int: 注入流体的类型。

            Raises:
                AssertionError: 如果设置的值小于0。
            """
            return self.get_phase()

        @phase.setter
        def phase(self, value):
            self.set_phase(value)

        core.use(c_double, 'ip_inj_get_q', c_void_p)

        def get_qinj(self):
            """
            获取通过该注入点注入流体的速度。单位为 n/time。
            其中n为invade的node的个数。即表示单位时间内invade的node的个数。取值 > 0

            Returns:
                float: 注入流体的速度。

            Note:
                内核在读取时做 ``max(1e-100, qinj)``，因此新建（未设置）的注入点返回
                ``1e-100`` 而不是 0（``zml/ip/injector.h``）。``qinj`` 只影响时间步长和
                多注入点之间的随机选择，不进入侵入判据。

            Modified by DeepSeek, 2026-11-20: 补单位、1e-100 下限与“不进入侵入判据”。
            """
            return core.ip_inj_get_q(self.handle)

        core.use(None, 'ip_inj_set_q',
                 c_void_p, c_double)

        def set_qinj(self, value):
            """
            设置通过该注入点注入流体的速度。单位为 n/time。
            其中n为invade的node的个数。即表示单位时间内invade的node的个数。取值 > 0

            Args:
                value (float): 要设置的注入速度，必须大于0。

            Raises:
                AssertionError: 如果提供的值小于等于0。

            Note:
                内核另有一层下限：实际存的是 ``max(1e-100, value)``（``zml/ip/injector.h``）；
                且 :meth:`InvasionPercolation.iterate` 会跳过 ``qinj < 1e-30`` 的注入点。

            Modified by DeepSeek, 2026-11-20: 补内核 1e-100 下限与 iterate 的 1e-30 门槛。
            """
            assert value > 0
            core.ip_inj_set_q(self.handle, value)

        @property
        def qinj(self):
            """
            获取或设置通过该注入点注入流体的速度。

            Returns:
                float: 注入流体的速度。

            Raises:
                AssertionError: 如果设置的值小于等于0。
            """
            return self.get_qinj()

        @qinj.setter
        def qinj(self, value):
            self.set_qinj(value)

    class Injector(InjectorData):
        """
        IP模型中的注入点，继承自InjectorData。

        Attributes:
            model (InvasionPercolation): 所属的IP模型。
            index (int): 注入点的索引。
        """
        core.use(c_void_p, 'ip_get_inj',
                 c_void_p, c_size_t)

        def __init__(self, model, index):
            """
            初始化注入点

            Args:
                model (InvasionPercolation): 所属的IP模型。
                index (int): 注入点的索引。
            """
            super().__init__(
                handle=core.ip_get_inj(model.handle, index))
            self.model = model
            self.index = index

    class InvadeOperation(Object):
        """
        一个侵入操作。

        C++ 里操作就是一个 ``std::pair<std::size_t, bool>``（``model_ty::_Myopers``，
        见 ``zml/ip/model.h``）：第一个是 **Bond 的编号**，第二个是**侵入方向** ——
        True 表示「Bond 的 ``first`` 端节点在簇内、侵入 ``second`` 端」，False 反之。
        ``model.opers`` 只保存**最后一次** ``iterate`` 实际执行的操作。

        Attributes:
            model (InvasionPercolation): 所属的IP模型。
            index (int): 侵入操作的索引。

        Modified by DeepSeek, 2026-11-20: 补 C++ 里 pair<bond_id, dir> 的表示与“仅最后一次”。
        """

        def __init__(self, model, index):
            """
            初始化侵入操作

            Args:
                model (InvasionPercolation): 所属的IP模型。
                index (int): 侵入操作的索引。

            Modified by DeepSeek, 2026-11-20: 补修改记录（方法本身未改）。
            """
            self.model = model
            self.index = index

        def __eq__(self, rhs):
            """
            判断两个侵入操作是否为同一个

            Args:
                rhs (InvadeOperation): 要比较的另一个侵入操作对象。

            Returns:
                bool: 如果两个侵入操作所属的模型句柄和索引都相同，
                    则返回True；否则返回False。
            """
            return (self.model.handle == rhs.model.handle
                    and self.index == rhs.index)

        def __ne__(self, rhs):
            """
            判断两个侵入操作是否不是同一个

            Args:
                rhs (InvadeOperation): 要比较的另一个侵入操作对象。

            Returns:
                bool: 如果两个侵入操作所属的模型句柄和索引不同，
                    则返回True；否则返回False。
            """
            return not (self == rhs)

        def __str__(self):
            """
            返回侵入操作的字符串表示

            Returns:
                str: 包含侵入操作索引的字符串。
            """
            return (f'zml.InvasionPercolation.InvadeOperation('
                    f'index = {self.index})')

        core.use(c_size_t, 'ip_get_oper_bond_id',
                 c_void_p, c_size_t)

        def get_bond(self):
            """
            获取侵入操作对应的Bond

            Returns:
                Bond: 侵入操作对应的Bond。
            """
            bond_id = core.ip_get_oper_bond_id(self.model.handle, self.index)
            return self.model.get_bond(bond_id)

        @property
        def bond(self):
            """
            获取侵入操作对应的Bond

            Returns:
                Bond: 侵入操作对应的Bond。
            """
            return self.get_bond()

        core.use(c_bool, 'ip_get_oper_dir',
                 c_void_p, c_size_t)

        @property
        def dir(self):
            """
            获取侵入操作的方向

            Returns:
                bool: 侵入操作的方向。

            Note:
                True 表示 Bond 在拓扑里的 ``first`` 端在簇内（即 ``first`` 的相态侵入
                ``second``），False 表示 ``second`` 在簇内。C++ 里由 ``invade`` 返回
                ``cid0 == cid``（``zml/ip/invade.h``）。

            Modified by DeepSeek, 2026-11-20: 补方向的物理含义（对应 topo link 的 first/second）。
            """
            return core.ip_get_oper_dir(self.model.handle, self.index)

        def get_node(self, index):
            """
            当idx==0时，返回上游的node；否则，返回下游的node

            Args:
                index (int): 节点索引，必须为0或1。

            Returns:
                Node: 对应的节点，如果Bond存在；否则返回None。

            Raises:
                AssertionError: 如果idx不等于0且不等于1。

            Note:
                “上游”指**侵入侧**（相态保持不变的那个簇内的 Node），“下游”指**被侵入侧**。
                实现上先按 :attr:`dir` 决定是否把 index 翻成 ``1 - index``，再取
                ``Bond.get_node(index)`` —— 而 Bond 的 0/1 端就是拓扑 link 的
                ``first`` / ``second``（``zml/ip/invade.h``）。

            Modified by DeepSeek, 2026-11-20: 补上下游的定义与 dir → Bond 端点的换算方式。
            """
            assert index == 0 or index == 1
            if not self.dir:
                index = 1 - index
            bond = self.bond
            if bond is not None:
                return bond.get_node(index)
            else:
                return None

    core.use(c_void_p, 'new_ip')
    core.use(None, 'del_ip', c_void_p)

    def __init__(self, handle=None):
        """
        新建一个IP模型。

        Args:
            handle (c_void_p, optional): 模型的句柄。如果提供，
                将使用该句柄初始化模型。默认为None。

        Note:
            ``handle`` 为 None 时调用内核 ``new_ip`` 新建空模型；提供 ``handle`` 时只包装、
            **不接管**所有权（``HasHandle`` 的 release 被置空），即不会 ``delete`` 它。
            新建后内核状态：无 Node / Bond / 注入点 / 出口，``time = 0``，
            ``gravity = (0, 0, 0)``，``trap_enabled = True``（``zml/ip/model.h``）。

        Modified by DeepSeek, 2026-11-20: 补 new_ip 语义、handle 包装不接管所有权与初始状态。
        """
        super().__init__(handle, core.new_ip,
                         core.del_ip)
        try:
            name = type(self).__name__
            log(f'{name} created', tag=f'{name}_Init')
        except Exception:
            pass

    def __eq__(self, rhs):
        """
        判断两个IP模型是否为同一个

        Args:
            rhs (InvasionPercolation): 要比较的另一个IP模型。

        Returns:
            bool: 如果两个模型的句柄相同，则返回True；否则返回False。
        """
        return self.handle == rhs.handle

    def __ne__(self, rhs):
        """
        判断两个IP模型是否不是同一个

        Args:
            rhs (InvasionPercolation): 要比较的另一个IP模型。

        Returns:
            bool: 如果两个模型的句柄不同，则返回True；否则返回False。
        """
        return not (self == rhs)

    def __repr__(self):
        return (f'{type(self).__name__}(handle={int(self.handle)}, '
                f'node_n={self.node_n}, bond_n={self.bond_n})')

    core.use(None, 'ip_save',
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
            path (str): 要保存的文件路径。

        Raises:
            AssertionError: 如果提供的路径不是字符串类型。
            RuntimeError: 内核序列化失败（``ZML_VERIFY`` / ``ZML_CATCH`` 把消息压入错误
                队列后由 ``check_error`` 抛出）。

        Note:
            格式由 C++ 的 ``archive::write``（``zml/archive.h``）按**扩展名**选择，导出函数
            是 ``ip_save``。会自动创建父目录（Python 侧 ``make_parent``）。

        Modified by DeepSeek, 2026-11-20: 补 C++ 出处、格式由扩展名决定与 RuntimeError。
        """
        assert isinstance(path, str)
        make_parent(path)
        core.ip_save(self.handle, make_c_char_p(path))

    core.use(None, 'ip_load',
             c_void_p, c_char_p)

    def load(self, path):
        """
        读取序列化文件。根据扩展名确定文件格式（txt、xml 和二进制），请参考save函数。

        Args:
            path (str): 要加载的文件路径。
        """
        if isinstance(path, str):
            check_ipath(path, self)
            core.ip_load(self.handle, make_c_char_p(path))

    core.use(None, 'ip_print_nodes',
             c_void_p, c_char_p)

    def print_nodes(self, path):
        """
        将node的数据打印到文件

        Args:
            path (str): 要打印到的文件路径。

        Raises:
            AssertionError: 如果提供的路径不是字符串类型。
        """
        assert isinstance(path, str)
        core.ip_print_nodes(self.handle, make_c_char_p(path))

    core.use(None, 'ip_iterate', c_void_p)

    def iterate(self):
        """
        向前迭代一步。这个模型求解所需要的全部操作。

        对应 C++ ``zml/ip/iterate.h`` 的 ``iterate(model, ff)``（导出 ``ip_iterate``）。
        一次调用推进**一个事件**，算法（按 C++ 顺序）：

        1. **注入点充注**：对每个注入点，若 ``node_id`` 有效、``qinj >= 1e-30`` 且该 Node
           的相态与注入相不同，就把该 Node 的相态改成注入相，并记录
           ``time_invaded = model.time``、``rate_invaded = qinj``。并行执行，用互斥量保护。
           （注释指出这可能一次充注很多 Node，建议每个注入点单独加虚拟节点。）
        2. **更新簇号**：``update_cid`` 按 ``phase`` + 连通性把全部 Node 重新编号
           （``cid`` 从 0 连续编号）。
        3. **合并同簇注入点**：同一 cluster 上的多个注入点把 ``qinj`` **相加**，只保留一个；
           若合并后没有有效注入点则直接返回。
        4. **时间步长**：``global_dt = min(1 / max(1e-100, qinj_i))``，
           即 ``1 / max(qinj)``；随后 ``model.time += global_dt``（在实际发生侵入时）。
        5. **刷新毛管压力**：``update_dp`` 并行重算所有 Bond 的 ``dp0`` / ``dp1``。
        6. **选择操作**：对每个合并后的注入点，以概率 ``global_dt / (1 / qinj_i)`` 随机决定
           本次是否执行；被选中的调用 ``invade(model, node_id, 0)``，得到该簇前缘里
           ``dp`` 最小的 Bond 及方向；若该簇已与出口连通则**不产生**操作。
        7. **执行侵入**：把被侵入侧 Node 的相态改成侵入侧的相态，写入
           ``time_invaded`` 与执行该操作的注入点的 ``qinj``；本次的操作列表保存在
           ``model.opers``（可用 :attr:`oper_n` / :meth:`get_oper` 读取）。

        Returns:
            None（C++ 的导出也没有返回值）。

        Raises:
            RuntimeError: 内核断言 / 异常被压入错误队列后由 ``check_error`` 抛出。

        Note:
            - **没有收敛判据**：每次只推进一个事件，是否继续由调用方决定（常见做法是
              ``while model.oper_n > 0``）。
            - ⚠️ 两条提前返回路径（没有注入点；合并后注入点为空，即所有 ``qinj < 1e-30``）
              发生在 C++ 清空 ``opers`` **之前**，此时 :attr:`oper_n` 仍是上一次迭代的值。
            - 时间单位由 ``qinj`` 决定（``qinj`` 是 Node 数 / 时间），不是秒。
            - 线程安全：导出内部使用函数级 static 的 floodfill，不可跨线程并发调用。

        Modified by DeepSeek, 2026-11-20: 按 C++ ``iterate.h`` 补完整 7 步算法、时间增量
        ``1/max(qinj)``、随机选点、无收敛判据、提前返回时 oper_n 滞留、单位与线程安全
        （原仅一句“向前迭代一步”）。
        """
        core.ip_iterate(self.handle)

    core.use(c_double, 'ip_get_time', c_void_p)

    def get_time(self):
        """
        获取模型内部的时间。模型每充注一次，则时间time的增量为 1.0/max(qinj)。
        其中max(qinj)为所有的注入点中qinj的最大值。

        Returns:
            float: 模型内部的时间。
        """
        return core.ip_get_time(self.handle)

    core.use(None, 'ip_set_time',
             c_void_p, c_double)

    def set_time(self, value):
        """
        设置模型内部的时间

        Args:
            value (float): 要设置的时间，必须大于等于0。

        Raises:
            AssertionError: 如果提供的值小于0。
        """
        assert value >= 0
        core.ip_set_time(self.handle, value)

    @property
    def time(self):
        """
        获取或设置模型内部的时间。

        Returns:
            float: 模型内部的时间。

        Raises:
            AssertionError: 如果设置的值小于0。
        """
        return self.get_time()

    @time.setter
    def time(self, value):
        self.set_time(value)

    core.use(None, 'ip_clear_nodes_and_bonds', c_void_p)

    def clear_nodes_and_bonds(self):
        """
        清除模型内所有的node和bond。
        Returns:
            None
        """
        core.ip_clear_nodes_and_bonds(self.handle)

    core.use(c_size_t, 'ip_add_node', c_void_p)
    core.use(None, 'ip_add_nodes', c_void_p, c_size_t)

    def add_node(self, count=None):
        """
        添加一个Node，并返回新添加的Node对象

        Args:
            count: 当需要批量添加的时候，添加的数量

        Returns:
            Node: 新添加的Node对象。
            None: 当给了 ``count`` 时（批量模式只建 Node，不返回对象）。

        Raises:
            AssertionError: ``count`` 不是 ``int`` 或小于 0。

        Note:
            单个模式走 ``ip_add_node``，编号 = 添加前的 ``node_n``；批量模式走
            ``ip_add_nodes``（C++ 内部循环逐个 ``add_node``）。新增 Node 的内核初值见
            :class:`NodeData`。

        Modified by DeepSeek, 2026-11-20: 补批量模式的返回值与两个导出名。
        """
        if count is None:
            index = core.ip_add_node(self.handle)
            return self.get_node(index)
        else:
            assert isinstance(count, int) and count >= 0
            if count > 0:
                core.ip_add_nodes(self.handle, count)
            return None

    def get_node(self, index):
        """
        返回序号为index的Node对象

        Args:
            index (int): 要获取的节点的索引。

        Returns:
            Node: 序号为index的Node对象，如果索引有效；否则返回None。
        """
        index = get_index(index, self.node_n)
        if index is not None:
            return InvasionPercolation.Node(self, index)
        else:
            return None

    core.use(c_size_t, 'ip_add_bond',
             c_void_p, c_size_t, c_size_t)
    core.use(None, 'ip_add_bonds',
             c_void_p, c_size_t,
             c_void_p, c_void_p, c_void_p)

    def add_bond(self, node0, node1, *,
                 count=None, p_bond_ids=None):
        """
        添加一个Bond，来连接给定序号的两个Node。

        Args:
            node0 (Node or int or pointer): 第一个节点或其索引。
            node1 (Node or int or pointer): 第二个节点或其索引。
            count: 当需要批量添加的时候，添加的数量
            p_bond_ids: 批量添加的时候返回的bond的index

        Returns:
            Bond: 新添加的Bond对象。
            None: 批量模式（给了 ``count``）时。

        Raises:
            AssertionError: 如果节点索引超出范围或两个节点索引相同。

        Note:
            尽管node0、node1、p_bond_ids应该是int类型的指针，但是为了保持zml中接口
            的一致性，这里仍假设它们是指向float64类型的指针。
            批量添加的功能(2025-4-8)尚未测试

            - **已存在的节点对不会重复建键**：C++ ``topology_ty::add_link`` 发现两端已连
              时直接返回**已有**的 bond 编号（``zml/pnw/topology.h``）。
            - 单个模式下若节点编号非法（例如在 ``-O`` 下跳过 Python 断言），C++
              ``ip_add_bond`` 返回 ``size_t`` 最大值，本方法经 :meth:`get_bond` 得到
              ``None``。
            - 批量模式下 C++ 用 ``llround`` 把 ``double`` 指针里的值转成节点号，``count``
              个 bond 的编号写回 ``p_bond_ids``（同样是 ``double*``）。

        Modified by DeepSeek, 2026-11-20: 补“已存在则复用”的语义、单/批量失败时的返回值，
        以及批量模式 llround 与 double* 的约定。
        """
        if count is None:
            if isinstance(node0, InvasionPercolation.Node):
                node0 = node0.index
            if isinstance(node1, InvasionPercolation.Node):
                node1 = node1.index
            assert self.node_n > node0 != node1 < self.node_n
            index = core.ip_add_bond(self.handle, node0, node1)
            return self.get_bond(index)
        else:
            assert isinstance(count, int) and count >= 0
            if count > 0:
                core.ip_add_bonds(
                    self.handle,
                    count,
                    const_f64_ptr(node0),
                    const_f64_ptr(node1),
                    0 if p_bond_ids is None else f64_ptr(p_bond_ids)
                )
            return None

    def get_bond(self, index):
        """
        返回给定序号的Bond

        Args:
            index (int): 要获取的通道的索引。

        Returns:
            Bond: 给定序号的Bond对象，如果索引有效；否则返回None。
        """
        index = get_index(index, self.bond_n)
        if index is not None:
            return InvasionPercolation.Bond(self, index)
        else:
            return None

    core.use(c_size_t, 'ip_get_bond_id',
             c_void_p, c_size_t, c_size_t)

    def get_bond_id(self, node0, node1):
        """
        返回两个node中间的bond的id（如果不存在，则返回无穷大）

        Args:
            node0 (Node or int): 第一个节点或其索引。
            node1 (Node or int): 第二个节点或其索引。

        Returns:
            int: 两个节点中间的bond的id，如果不存在则返回无穷大。

        Note:
            “无穷大”是 C++ 的 ``std::numeric_limits<std::size_t>::max()``
            （18446744073709551615），不是 ``math.inf``；:meth:`find_bond` 正是靠
            :func:`~zmlx.exts._utils.get_index` 把它变成 ``None``。同一对节点只可能有一条
            Bond（``zml/pnw/topology.h`` 的 ``get_link_id``）。

        Modified by DeepSeek, 2026-11-20: 补“无穷大”的具体数值与单键约束。
        """
        if isinstance(node0, InvasionPercolation.Node):
            node0 = node0.index
        if isinstance(node1, InvasionPercolation.Node):
            node1 = node1.index
        return core.ip_get_bond_id(self.handle, node0, node1)

    def find_bond(self, node0, node1):
        """
        返回两个node中间的bond

        Args:
            node0 (Node or int): 第一个节点或其索引。
            node1 (Node or int): 第二个节点或其索引。

        Returns:
            Bond: 两个节点中间的bond对象，如果存在；否则返回None。
        """
        if isinstance(node0, InvasionPercolation.Node):
            node0 = node0.index
        if isinstance(node1, InvasionPercolation.Node):
            node1 = node1.index
        index = self.get_bond_id(node0, node1)
        return self.get_bond(index)

    core.use(c_size_t, 'ip_get_node_n', c_void_p)

    def get_node_n(self):
        """
        获取模型中节点的数量

        Returns:
            int: 模型中节点的数量。
        """
        return core.ip_get_node_n(self.handle)

    @property
    def node_n(self):
        """
        获取模型中节点的数量

        Returns:
            int: 模型中节点的数量。
        """
        return self.get_node_n()

    core.use(c_size_t, 'ip_get_bond_n', c_void_p)

    def get_bond_n(self):
        """
        获取模型中键（bond）的数量。

        Returns:
            int: 模型中键的数量。
        """
        return core.ip_get_bond_n(self.handle)

    @property
    def bond_n(self):
        """
        获取模型中键（bond）的数量。

        Returns:
            int: 模型中键的数量。
        """
        return self.get_bond_n()

    core.use(c_size_t, 'ip_get_outlet_n',
             c_void_p)
    core.use(None, 'ip_set_outlet_n',
             c_void_p, c_size_t)

    def get_outlet_n(self):
        """
        获取模型内被视为“出口”的节点（Node）的数量。

        Returns:
            int: 模型内被视为“出口”的节点的数量。
        """
        return core.ip_get_outlet_n(self.handle)

    def set_outlet_n(self, value):
        """
        设置模型内被视为“出口”的节点（Node）的数量。

        Args:
            value (int): 要设置的“出口”节点数量，必须大于等于0。

        Raises:
            AssertionError: 如果提供的值小于0。

        Note:
            只是把 ``std::vector<size_t> outlet_ids`` resize 到 ``value``（C++
            ``ip_set_outlet_n``）：新增的槽位填 ``size_t`` 最大值（无效编号），需要再用
            :meth:`set_outlet` 逐个赋值；缩小时截断。``invade`` 会跳过 >= ``node_n`` 的
            无效编号，``write_outlet`` 则原样写出。

        Modified by DeepSeek, 2026-11-20: 补 resize 语义、新增槽位为无效编号，并区分
        ``invade``（跳过）与 ``write_outlet``（原样写出）。
        """
        assert value >= 0
        core.ip_set_outlet_n(self.handle, value)

    @property
    def outlet_n(self):
        """
        获取或设置模型内被视为“出口”的节点（Node）的数量。

        Returns:
            int: 模型内被视为“出口”的节点的数量。

        Raises:
            AssertionError: 如果设置的值小于0。
        """
        return self.get_outlet_n()

    @outlet_n.setter
    def outlet_n(self, value):
        """
        设置模型内被视为“出口”的节点（Node）的数量。

        Args:
            value (int): 要设置的“出口”节点数量，必须大于等于0。

        Raises:
            AssertionError: 如果提供的值小于0。
        """
        self.set_outlet_n(value)

    core.use(None, 'ip_set_outlet',
             c_void_p, c_size_t, c_size_t)

    def set_outlet(self, index, value):
        """
        设置第index个出口对应的节点（Node）的序号。

        Args:
            index (int): 出口的索引。
            value (int): 节点的索引。

        Note:
            索引经 :func:`~zmlx.exts._utils.get_index` 归一化（支持负索引）：``index`` 或
            ``value`` 越界时**静默忽略**，不会抛异常（原 docstring 里写的 AssertionError
            与实际行为不符）。C++ ``ip_set_outlet`` 本身还会二次检查
            ``index < outlet_ids.size()``。

        Modified by DeepSeek, 2026-11-20: 纠正 Raises —— 越界是静默忽略而不是 AssertionError，
        并补负索引与 C++ 的二次检查。
        """
        index = get_index(index, self.outlet_n)
        if index is not None:
            value = get_index(value, self.node_n)
            if value is not None:
                core.ip_set_outlet(self.handle, index, value)

    core.use(c_size_t, 'ip_get_outlet',
             c_void_p, c_size_t)

    def get_outlet(self, index):
        """
        获取第index个出口对应的节点（Node）的序号。

        Args:
            index (int): 出口的索引。

        Returns:
            int: 第index个出口对应的节点的序号，如果索引有效；否则返回None。
        """
        index = get_index(index, self.outlet_n)
        if index is not None:
            return core.ip_get_outlet(self.handle, index)
        else:
            return None

    def add_outlet(self, node_id):
        """
        添加一个出口点，并返回这个出口点的序号。

        Args:
            node_id (int): 要添加为出口的节点的索引。

        Returns:
            int: 新添加的出口点的序号。

        Raises:
            AssertionError: 如果节点索引超出范围。

        Note:
            Python 侧实现：``index = outlet_n; outlet_n += 1; set_outlet(index, node_id)``，
            即先扩容再填槽。出口只登记编号，是否“围困”由 :attr:`trap_enabled` 决定。

        Modified by DeepSeek, 2026-11-20: 补 Python 侧“先扩容再填槽”的实现方式与出口作用。
        """
        assert node_id < self.node_n
        index = self.outlet_n
        self.outlet_n = index + 1
        self.set_outlet(index, node_id)
        return index

    core.use(c_double, 'ip_get_tension',
             c_void_p, c_size_t, c_size_t)

    def get_tension(self, ph0, ph1):
        """
        获取两种相态ph0和ph1之间的界面张力。

        Args:
            ph0 (int): 第一种相态，必须大于等于0。
            ph1 (int): 第二种相态，必须大于等于0且不等于ph0。

        Returns:
            float: 两种相态之间的界面张力。

        Raises:
            AssertionError: 如果相态索引无效。

        Note:
            这是**全局** ``fluid_library`` 的值（C++ ``ip_get_tension`` →
            ``p_self->get_flulib().get_tension``）。内核里只有一个 ``_Mytension``，所以
            任何相态组合读到的是同一个数；初值 ``72.0e-3`` N/m（``zml/ip/fluid_library.h``）。
            键上还有局部覆盖值（:meth:`BondData.get_tension`），计算时优先用局部值。

        Modified by DeepSeek, 2026-11-20: 补“全局且只有一个值”、初值与局部覆盖的关系。
        """
        assert 0 <= ph0 != ph1 >= 0
        return core.ip_get_tension(self.handle, ph0, ph1)

    core.use(None, 'ip_set_tension',
             c_void_p, c_size_t, c_size_t, c_double)

    def set_tension(self, ph0, ph1, value):
        """
        设置两种相态ph0和ph1之间的界面张力。

        Args:
            ph0 (int): 第一种相态，必须大于等于0。
            ph1 (int): 第二种相态，必须大于等于0且不等于ph0。
            value (float): 要设置的界面张力值，必须为正数。

        Raises:
            AssertionError: 如果相态索引无效或界面张力值为负数。

        Note:
            本方法**没有**对 ``value`` 的 Python 断言；C++ ``set_tension`` 内部做
            ``max(0, value)``，所以负数会被静默夹成 0（``zml/ip/fluid_library.h``）。
            设置的是全局值，对所有键生效（键上的局部值仍优先）。

        Modified by DeepSeek, 2026-11-20: 纠正“必须为正数”的说法 —— Python 无断言、C++ 只夹到 0。
        """
        assert 0 <= ph0 != ph1 >= 0
        core.ip_set_tension(self.handle, ph0, ph1, value)

    core.use(c_double, 'ip_get_contact_angle',
             c_void_p, c_size_t, c_size_t)

    def get_contact_angle(self, ph0, ph1):
        """
        获取当ph0驱替ph1时，在ph0中的接触角。注意，这是一个全局设置，
        后续会被各个节点（Node）和键（Bond）内的设置覆盖。

        Args:
            ph0 (int): 驱替相态，必须大于等于0。
            ph1 (int): 被驱替相态，必须大于等于0且不等于ph0。

        Returns:
            float: 接触角的值。

        Raises:
            AssertionError: 如果相态索引无效。

        Note:
            C++ ``fluid_library_ty::get_contact_angle`` 还要求 ``ph0 < 2``（只支持两种
            相态），否则触发内核断言。单位 rad；初值 ``PI``（``zml/ip/fluid_library.h``）。
            返回值不会再被夹取，设置时才会（见 :meth:`set_contact_angle`）。

        Modified by DeepSeek, 2026-11-20: 补 ph0 < 2 的内核限制、单位与初值。
        """
        assert 0 <= ph0 != ph1 >= 0
        return core.ip_get_contact_angle(self.handle, ph0, ph1)

    core.use(None, 'ip_set_contact_angle',
             c_void_p, c_size_t, c_size_t,
             c_double)

    def set_contact_angle(self, ph0, ph1, value):
        """
        设置当ph0驱替ph1时，在ph0中的接触角。注意，这是一个全局设置，
        后续会被各个节点（Node）和键（Bond）内的设置覆盖。

        Args:
            ph0 (int): 驱替相态，必须大于等于0。
            ph1 (int): 被驱替相态，必须大于等于0且不等于ph0。
            value (float): 要设置的接触角的值。

        Raises:
            AssertionError: 如果相态索引无效。

        Note:
            C++ 在存储前把角度夹到 ``[0, PI]``（``get_modified<double>(value, 0, PI)``，
            ``zml/ip/fluid_library.h``），因此越界角度不会报错、会被静默修正。单位 rad。

        Modified by DeepSeek, 2026-11-20: 补 C++ 的 [0, PI] 夹取与单位（原无 Note）。
        """
        assert 0 <= ph0 != ph1 >= 0
        core.ip_set_contact_angle(self.handle, ph0, ph1, value)

    core.use(c_double, 'ip_get_density',
             c_void_p, c_size_t)

    def get_density(self, ph):
        """
        获取流体ph的密度。

        Args:
            ph (int): 流体相态，必须大于等于0。

        Returns:
            float: 流体的密度。

        Raises:
            AssertionError: 如果相态索引无效。

        Note:
            C++ ``fluid_library_ty`` 的密度数组长度**固定为 2**，``get_density`` 会
            ``ZML_VERIFY(ph < 2)``，所以 ``ph >= 2`` 会触发内核断言（表现为
            ``RuntimeError``）。单位 kg/m³；初值 ``{1, 1}``（``zml/ip/fluid_library.h``）。

        Modified by DeepSeek, 2026-11-20: 纠正“ph 只需 >= 0”为“还必须 < 2”，并补单位/初值。
        """
        assert ph >= 0
        return core.ip_get_density(self.handle, ph)

    core.use(None, 'ip_set_density',
             c_void_p, c_size_t, c_double)

    def set_density(self, ph, value):
        """
        设置流体ph的密度。

        Args:
            ph (int): 流体相态，必须大于等于0。
            value (float): 要设置的流体密度值，必须为正数。

        Returns:
            self: 返回当前对象实例。

        Raises:
            AssertionError: 如果相态索引无效或密度值为负数。

        Note:
            相态数组长度固定为 2，``ph >= 2`` 会触发内核断言；C++ 侧把密度夹到
            ``max(0, value)``（即允许 0），但本方法的 Python 断言要求 ``value > 0``。
            单位 kg/m³。

        Modified by DeepSeek, 2026-11-20: 补 ph < 2 的内核限制、max(0, value) 夹取与单位。
        """
        assert ph >= 0
        assert value > 0
        core.ip_set_density(self.handle, ph, value)
        return self

    core.use(c_double, 'ip_get_gravity', c_void_p, c_size_t)

    def get_gravity(self):
        """
        获取重力向量。注意，这个三维向量要和节点（Node）中pos属性的含义保持一致。

        Returns:
            list: 包含三个浮点数的列表，表示重力向量。
        """
        return [core.ip_get_gravity(self.handle, i) for i in range(3)]

    core.use(None, 'ip_set_gravity',
             c_void_p, c_size_t, c_double)

    def set_gravity(self, value):
        """
        设置重力向量。注意，这个三维向量要和节点（Node）中pos属性的含义保持一致。

        Args:
            value (list): 包含三个浮点数的列表，表示要设置的重力向量。

        Returns:
            self: 返回当前对象实例。
        """
        for i in range(3):
            core.ip_set_gravity(self.handle, i, value[i])
        return self

    @property
    def gravity(self):
        """
        获取或设置重力向量。注意，这个三维向量要和节点（Node）中pos属性的含义保持一致。

        Returns:
            list: 包含三个浮点数的列表，表示重力向量。
        """
        return self.get_gravity()

    @gravity.setter
    def gravity(self, value):
        """
        设置重力向量。注意，这个三维向量要和节点（Node）中pos属性的含义保持一致。

        Args:
            value (list): 包含三个浮点数的列表，表示要设置的重力向量。
        """
        self.set_gravity(value)

    core.use(c_size_t, 'ip_get_inj_n',
             c_void_p)
    core.use(None, 'ip_set_inj_n',
             c_void_p, c_size_t)

    def get_inj_n(self):
        """
        获取模型中注入点的数量。

        Returns:
            int: 模型中注入点的数量。
        """
        return core.ip_get_inj_n(self.handle)

    def set_inj_n(self, value):
        """
        设置模型中注入点的数量。

        Args:
            value (int): 要设置的注入点数量，必须大于等于0。

        Returns:
            self: 返回当前对象实例。

        Raises:
            AssertionError: 如果提供的值小于0。
        """
        assert value >= 0
        core.ip_set_inj_n(self.handle, value)
        return self

    @property
    def inj_n(self):
        """
        获取或设置模型中注入点的数量。

        Returns:
            int: 模型中注入点的数量。

        Raises:
            AssertionError: 如果设置的值小于0。
        """
        return self.get_inj_n()

    @inj_n.setter
    def inj_n(self, value):
        """
        设置模型中注入点的数量。

        Args:
            value (int): 要设置的注入点数量，必须大于等于0。

        Raises:
            AssertionError: 如果提供的值小于0。
        """
        self.set_inj_n(value)

    def get_inj(self, index):
        """
        返回第index个注入点。

        Args:
            index (int): 注入点的索引。

        Returns:
            InvasionPercolation.Injector: 第index个注入点对象，
            如果索引有效；否则返回None。
        """
        index = get_index(index, self.inj_n)
        if index is not None:
            return InvasionPercolation.Injector(self, index)
        else:
            return None

    def add_inj(self, node_id=None, phase=None, qinj=None):
        """
        添加一个注入点，并返回注入点对象。

        Args:
            node_id (int, 可选): 注入点所在的节点索引。
            phase (int, 可选): 注入流体的相态。
            qinj (float, 可选): 注入流量。

        Returns:
            InvasionPercolation.Injector: 新添加的注入点对象。

        Note:
            未给的参数保留内核默认值 —— ``node_id`` 无效（``size_t`` 最大值）、``phase = 0``、
            ``qinj = 0``（读出为 1e-100）。⚠️ 无效 ``node_id`` 的注入点会被 ``iterate``
            跳过，所以实际使用至少要设置 ``node_id``。``qinj`` 的单位是 Node 数 / 时间。

        Modified by DeepSeek, 2026-11-20: 补未给参数时的内核默认值、无效 node_id 会被跳过
        以及 qinj 单位。
        """
        index = self.inj_n
        self.inj_n = self.inj_n + 1
        inj = self.get_inj(index)
        if node_id is not None:
            inj.node_id = node_id
        if phase is not None:
            inj.phase = phase
        if qinj is not None:
            inj.qinj = qinj
        return inj

    core.use(c_bool, 'ip_trap_enabled', c_void_p)

    @property
    def trap_enabled(self):
        """
        获取是否允许围困。当此开关为True，且出口（outlet）的数量不为0时，围困生效。

        Returns:
            bool: 是否允许围困。

        Note:
            内核初值为 **True**（``zml/ip/model.h`` 的 ``_Mytrap_enabled = true``）。
            ``outlet_n == 0`` 时该开关不起作用（没有“出口簇”可判断）。

        Modified by DeepSeek, 2026-11-20: 补内核初值 True 与 outlet_n == 0 时的无效性。
        """
        return core.ip_trap_enabled(self.handle)

    core.use(None, 'ip_set_trap_enabled',
             c_void_p, c_bool)

    @trap_enabled.setter
    def trap_enabled(self, value):
        """
        设置是否允许围困。当此开关为True，且出口（outlet）的数量不为0时，围困生效。

        Args:
            value (bool): 是否允许围困。
        """
        core.ip_set_trap_enabled(self.handle, value)

    core.use(c_size_t, 'ip_get_oper_n',
             c_void_p)

    def get_oper_n(self):
        """
        获取模型中操作（operation）的数量。

        Returns:
            int: 模型中操作的数量。

        Note:
            这就是 C++ ``model_ty::_Myopers`` 的长度 —— **最后一次** ``iterate`` 实际执行的
            操作个数，不是历史累计。⚠️ 若上次 ``iterate`` 因“没有注入点”或“所有 qinj <
            1e-30”提前返回，C++ 还没清空它，读到的是更早一次的值（见 :meth:`iterate`）。

        Modified by DeepSeek, 2026-11-20: 补“仅最后一次”语义与提前返回时的滞留问题。
        """
        return core.ip_get_oper_n(self.handle)

    @property
    def oper_n(self):
        """
        获取模型中操作（operation）的数量。

        Returns:
            int: 模型中操作的数量。
        """
        return self.get_oper_n()

    def get_oper(self, index):
        """
        返回第idx个操作。

        Args:
            index (int): 操作的索引。

        Returns:
            InvasionPercolation.InvadeOperation: 第idx个操作对象，
            如果索引有效；否则返回None。

        Note:
            操作 = ``(bond_id, dir)``，见 :class:`InvadeOperation`；内容属于**最后一次**
            ``iterate``。索引越界返回 ``None``。

        Modified by DeepSeek, 2026-11-20: 补操作的 pair 本质与“仅最后一次”语义。
        """
        index = get_index(index, self.oper_n)
        if index is not None:
            return InvasionPercolation.InvadeOperation(self, index)
        else:
            return None

    core.use(None, 'ip_remove_node',
             c_void_p, c_size_t)
    core.use(None, 'ip_remove_bond',
             c_void_p, c_size_t)

    def remove_node(self, node):
        """
        删除给定节点（Node）连接的所有键（Bond），然后删除该节点。

        Args:
            node (InvasionPercolation.Node or int): 要删除的节点对象或其索引。

        Note:
            - 先 ``remove_bonds_of_node`` 再 ``remove_node``（C++ ``ip_remove_node``）。
            - ⚠️ 删除是 **swap-back**：被删位置由**最后一个** Node 补上，其余节点的索引会
              变；Bond 的删除同理。删除后不要再用旧索引/旧对象（``zml/vector_oper.h``）。
            - 传入对象时校验它属于本模型；索引越界静默忽略。``node is None`` 直接返回。

        Modified by DeepSeek, 2026-11-20: 补两步删除、swap-back 索引重排与越界静默忽略。
        """
        if node is None:
            return
        if isinstance(node, InvasionPercolation.Node):
            assert node.model.handle == self.handle
            node = node.index
        if node < self.node_n:
            core.ip_remove_node(self.handle, node)

    def remove_bond(self, bond):
        """
        删除给定的键（Bond）。

        Args:
            bond (InvasionPercolation.Bond or int): 要删除的键对象或其索引。

        Note:
            ⚠️ 同样是 swap-back 删除：被删位置由**最后一个** Bond 补上，其余 Bond 的索引
            会变（``zml/vector_oper.h``），之后要重新按新索引取对象。

        Modified by DeepSeek, 2026-11-20: 补 swap-back 索引重排提醒。
        """
        if bond is None:
            return
        if isinstance(bond, InvasionPercolation.Bond):
            assert bond.model.handle == self.handle
            bond = bond.index
        if bond < self.bond_n:
            core.ip_remove_bond(self.handle, bond)

    core.use(c_size_t, 'ip_get_nearest_node_id', c_void_p, c_double, c_double, c_double)

    def get_nearest_node(self, pos):
        """
        返回距离给定点最近的节点（Node）。

        Args:
            pos (list | tuple): 包含三个浮点数的列表，表示点的三维坐标。

        Returns:
            InvasionPercolation.Node: 距离给定点最近的节点对象。

        Raises:
            AssertionError: 如果坐标列表的长度不为3。
        """
        assert len(pos) == 3
        pos = [1.0e210 if pos[i] is None else pos[i] for i in range(3)]
        index = core.ip_get_nearest_node_id(self.handle, pos[0], pos[1], pos[2])
        return self.get_node(index)

    core.use(None, 'ip_get_node_pos',
             c_void_p, c_void_p, c_void_p, c_void_p,
             c_size_t)

    def get_node_pos(self, x=None, y=None, z=None, phase=IDX_INF):
        """
        获得给定相态（phase）的节点（Node）的位置；如果相态大于INT_INF，
        则返回所有节点的位置。

        Args:
            x (Vector, 可选): 存储x坐标的向量对象。
            y (Vector, 可选): 存储y坐标的向量对象。
            z (Vector, 可选): 存储z坐标的向量对象。
            phase (int, 可选): 相态索引，默认为INT_INF。

        Returns:
            tuple: 包含三个Vector对象的元组，表示节点的x、y、z坐标。

        Note:
            C++ 的筛选条件是 ``node.phase == phase or phase > 99999999``（不是
            ``INT_INF`` 本身），默认值 ``IDX_INF = 2147483647`` 满足后者，所以默认返回
            **全部**节点。三个 Vector 会被 ``clear`` 后重新填充，长度 = 命中的节点数
            （``zml/dll/exports/ip.h`` 的 ``ip_get_node_pos``）。

        Modified by DeepSeek, 2026-11-20: 纠正筛选阈值（是 99999999，不是 INT_INF），并补
        输出向量的清空/长度语义。
        """
        if not isinstance(x, Vector):
            x = Vector()
        if not isinstance(y, Vector):
            y = Vector()
        if not isinstance(z, Vector):
            z = Vector()
        core.ip_get_node_pos(self.handle, x.handle, y.handle, z.handle, phase)
        return x, y, z

    core.use(None, 'ip_write_pos',
             c_void_p, c_size_t, POINTER(c_double))

    def write_pos(self, dim: int, pointer):
        """
        批量获得位置信息。

        方向：**模型 → 指针**（``ip_write_pos``）；``pointer[k]`` 写入第 k 个 Node 在
        ``dim`` 方向上的坐标。

        Args:
            dim (int): 维度。
            pointer (POINTER(c_double)): 指向存储位置信息的指针。

        Raises:
            AssertionError: ``dim`` 不是 0 / 1 / 2。

        Note:
            缓冲区长度必须 >= ``node_n``，``dtype=float64`` 且 C 连续（``f64_ptr`` 会检查后
            两点）；内核用 ``parallel_for`` 并行写，调用期间不能被别的线程改模型。单位 m。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区长度/类型要求、并行写与单位。
        """
        assert dim in [0, 1, 2], f'dim must be 0, 1, or 2, but got {dim}'
        core.ip_write_pos(self.handle, dim, f64_ptr(pointer))

    core.use(None, 'ip_read_pos', c_void_p, c_size_t, POINTER(c_double))

    def read_pos(self, dim, pointer):
        """
        批量修改位置信息。

        方向：**指针 → 模型**（``ip_read_pos``），与 :meth:`write_pos` 相反。

        Args:
            dim (int): 维度。
            pointer (POINTER(c_double)): 指向存储位置信息的指针。

        Raises:
            AssertionError: ``dim`` 不是 0 / 1 / 2。

        Note:
            从 ``pointer[k]`` 读出第 k 个 Node 在 ``dim`` 方向的坐标；缓冲区长度必须 >=
            ``node_n``。内核并行写模型，调用期间不能被别的线程改同一模型。单位 m。

        Modified by DeepSeek, 2026-11-20: 补数据方向、长度要求与并行写说明。
        """
        assert dim in [0, 1, 2], f'dim must be 0, 1, or 2, but got {dim}'
        core.ip_read_pos(self.handle, dim, const_f64_ptr(pointer))

    core.use(None, 'ip_write_phase', c_void_p, POINTER(c_double))

    def write_phase(self, pointer):
        """
        获得相态（phase）信息，并将其写入到给定的指针。
        注意，虽然相态在模型内部的存储为int类型，但此函数使用的是double类型的指针。

        方向：**模型 → 指针**（``ip_write_phase``）。

        Args:
            pointer (POINTER(c_double)): 指向存储相态信息的指针。

        Note:
            缓冲区长度必须 >= ``node_n``；内核把 ``size_t`` 相态逐个转成 ``double`` 再写。

        Modified by DeepSeek, 2026-11-20: 补数据方向、缓冲区长度与 int→double 转换。
        """
        core.ip_write_phase(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_phase',
             c_void_p, POINTER(c_double))

    def read_phase(self, pointer):
        """
        从给定的指针读取相态（phase）信息并设置到模型中。
        注意，虽然相态在模型内部的存储为int类型，但此函数使用的是double类型的指针。

        方向：**指针 → 模型**（``ip_read_phase``），与 :meth:`write_phase` 相反。

        Args:
            pointer (POINTER(c_double)): 指向存储相态信息的指针。

        Note:
            C++ 侧直接做 ``phase_ty(p_data[node_id])``（``size_t`` 构造），**不做**四舍五入
            或范围校验；传负数/小数的后果由 C++ 转换规则决定，请只传合法的整数相态。

        Modified by DeepSeek, 2026-11-20: 补数据方向与“无取整/无校验”的转换语义。
        """
        core.ip_read_phase(self.handle, const_f64_ptr(pointer))

    def nodes_write(self, *args, **kwargs):
        """
        此方法已弃用，将于2025-6-2之后移除。

        Args:
            *args: 可变位置参数。
            **kwargs: 可变关键字参数。

        Returns:
            调用zmlx.alg.ip_nodes_write模块的ip_nodes_write函数的结果。
        """
        warn('remove after 2025-6-2', DeprecationWarning, stacklevel=2)
        return ip_nodes_write(self, *args, **kwargs)

    core.use(None, 'ip_write_node_radi', c_void_p, POINTER(c_double))

    def write_node_radi(self, pointer):
        """
        将节点（Node）的半径数据写入到给定的指针。

        Args:
            pointer (POINTER(c_double)): 指向存储节点半径数据的指针。
        """
        core.ip_write_node_radi(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_node_radi',
             c_void_p, POINTER(c_double))

    def read_node_radi(self, pointer):
        """
        从给定的指针读取节点（Node）的半径数据。

        Args:
            pointer (POINTER(c_double)): 指向存储节点半径数据的指针。
        """
        core.ip_read_node_radi(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_bond_radi',
             c_void_p, POINTER(c_double))

    def write_bond_radi(self, pointer):
        """
        将键（Bond）的半径数据写入到给定的指针。

        Args:
            pointer (POINTER(c_double)): 指向存储键半径数据的指针。
        """
        core.ip_write_bond_radi(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_bond_radi',
             c_void_p, POINTER(c_double))

    def read_bond_radi(self, pointer):
        """
        从给定的指针读取键（Bond）的半径数据。

        Args:
            pointer (POINTER(c_double)): 指向存储键半径数据的指针。
        """
        core.ip_read_bond_radi(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_node_rate_invaded',
             c_void_p, POINTER(c_double))

    def write_node_rate_invaded(self, pointer):
        """
        将节点（Node）的侵入速率数据写入到给定的指针。

        Args:
            pointer (POINTER(c_double)): 指向存储节点侵入速率数据的指针。
        """
        core.ip_write_node_rate_invaded(self.handle,
                                        f64_ptr(pointer))

    core.use(None, 'ip_read_node_rate_invaded',
             c_void_p, POINTER(c_double))

    def read_node_rate_invaded(self, pointer):
        """
        从给定的指针读取节点（Node）的侵入速率数据。

        Args:
            pointer (POINTER(c_double)): 指向存储节点侵入速率数据的指针。
        """
        core.ip_read_node_rate_invaded(self.handle,
                                       const_f64_ptr(pointer))

    core.use(None, 'ip_write_node_time_invaded',
             c_void_p, POINTER(c_double))

    def write_node_time_invaded(self, pointer):
        """
        将节点（Node）的侵入时间数据写入到给定的指针。

        Args:
            pointer (POINTER(c_double)): 指向存储节点侵入时间数据的指针。
        """
        core.ip_write_node_time_invaded(self.handle,
                                        f64_ptr(pointer))

    core.use(None, 'ip_read_node_time_invaded',
             c_void_p, POINTER(c_double))

    def read_node_time_invaded(self, pointer):
        """
        从给定的指针读取节点（Node）的侵入时间数据。

        Args:
            pointer (POINTER(c_double)): 指向存储节点侵入时间数据的指针。
        """
        core.ip_read_node_time_invaded(self.handle,
                                       const_f64_ptr(pointer))

    core.use(None, 'ip_write_bond_dp0',
             c_void_p, POINTER(c_double))

    def write_bond_dp0(self, pointer):
        """
        将键（Bond）的dp0数据写入到给定的指针。

        Args:
            pointer (POINTER(c_double)): 指向存储键dp0数据的指针。
        """
        core.ip_write_bond_dp0(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_bond_dp0',
             c_void_p, POINTER(c_double))

    def read_bond_dp0(self, pointer):
        """
        从给定的指针读取键（Bond）的dp0数据。

        Args:
            pointer (POINTER(c_double)): 指向存储键dp0数据的指针。
        """
        core.ip_read_bond_dp0(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_bond_dp1',
             c_void_p, POINTER(c_double))

    def write_bond_dp1(self, pointer):
        """
        将键（Bond）的dp1数据写入到给定的指针。

        Args:
            pointer (POINTER(c_double)): 指向存储键dp1数据的指针。
        """
        core.ip_write_bond_dp1(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_bond_dp1',
             c_void_p, POINTER(c_double))

    def read_bond_dp1(self, pointer):
        """
        从给定的指针读取键（Bond）的dp1数据。

        Args:
            pointer (POINTER(c_double)): 指向存储键dp1数据的指针。
        """
        core.ip_read_bond_dp1(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_bond_tension',
             c_void_p, c_size_t, c_size_t,
             POINTER(c_double))

    def write_bond_tension(self, ph0, ph1, pointer):
        """
        将两种相态ph0和ph1之间键（Bond）的界面张力数据写入到给定的指针。

        Args:
            ph0 (int): 第一种相态，必须大于等于0。
            ph1 (int): 第二种相态，必须大于等于0且不等于ph0。
            pointer (POINTER(c_double)): 指向存储界面张力数据的指针。
        """
        core.ip_write_bond_tension(self.handle, ph0, ph1,
                                   f64_ptr(pointer))

    core.use(None, 'ip_read_bond_tension',
             c_void_p, c_size_t, c_size_t,
             POINTER(c_double))

    def read_bond_tension(self, ph0, ph1, pointer):
        """
        从给定的指针读取两种相态ph0和ph1之间键（Bond）的界面张力数据。

        Args:
            ph0 (int): 第一种相态，必须大于等于0。
            ph1 (int): 第二种相态，必须大于等于0且不等于ph0。
            pointer (POINTER(c_double)): 指向存储界面张力数据的指针。
        """
        core.ip_read_bond_tension(self.handle, ph0, ph1,
                                  const_f64_ptr(pointer))

    core.use(None, 'ip_write_bond_contact_angle',
             c_void_p, c_size_t, c_size_t,
             POINTER(c_double))

    def write_bond_contact_angle(self, ph0, ph1, pointer):
        """
        将两种相态ph0和ph1之间键（Bond）的接触角数据写入到给定的指针。

        Args:
            ph0 (int): 第一种相态，必须大于等于0。
            ph1 (int): 第二种相态，必须大于等于0且不等于ph0。
            pointer (POINTER(c_double)): 指向存储接触角数据的指针。
        """
        core.ip_write_bond_contact_angle(self.handle, ph0, ph1,
                                         f64_ptr(pointer))

    core.use(None, 'ip_read_bond_contact_angle',
             c_void_p, c_size_t, c_size_t,
             POINTER(c_double))

    def read_bond_contact_angle(self, ph0, ph1, pointer):
        """
        从给定的指针读取两种相态ph0和ph1之间键（Bond）的接触角数据。

        Args:
            ph0 (int): 第一种相态，必须大于等于0。
            ph1 (int): 第二种相态，必须大于等于0且不等于ph0。
            pointer (POINTER(c_double)): 指向存储接触角数据的指针。
        """
        core.ip_read_bond_contact_angle(self.handle, ph0, ph1,
                                        const_f64_ptr(pointer))

    core.use(None, 'ip_write_inj_node_id',
             c_void_p, POINTER(c_double))

    def write_inj_node_id(self, pointer):
        """
        将Injector的node_id写入到给定的指针

        Args:
            pointer (POINTER(c_double)): 指向存储数据的指针

        Note:
            尽管node_id是整形数据，但是为了zml接口的一致性，这里接受的pointer仍然是
            浮点型double的指针
            since 2025-4-8  尚未测试
        """
        core.ip_write_inj_node_id(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_inj_node_id',
             c_void_p, POINTER(c_double))

    def read_inj_node_id(self, pointer):
        """
        从给定的指针读取Injector的node_id

        Args:
            pointer (POINTER(c_double)): 指向读取数据的指针。

        Note:
            尽管node_id是整形数据，但是为了zml接口的一致性，这里接受的pointer仍然是
            浮点型double的指针
            since 2025-4-8  尚未测试
        """
        core.ip_read_inj_node_id(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_inj_phase',
             c_void_p, POINTER(c_double))

    def write_inj_phase(self, pointer):
        """
        将Injector的phase写入到给定的指针

        Args:
            pointer (POINTER(c_double)): 指向存储数据的指针

        Note:
            尽管phase是整形数据，但是为了zml接口的一致性，这里接受的pointer仍然是
            浮点型double的指针
            since 2025-4-8  尚未测试
        """
        core.ip_write_inj_phase(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_inj_phase',
             c_void_p, POINTER(c_double))

    def read_inj_phase(self, pointer):
        """
        从给定的指针读取Injector的phase

        Args:
            pointer (POINTER(c_double)): 指向读取数据的指针。

        Note:
            尽管phase是整形数据，但是为了zml接口的一致性，这里接受的pointer仍然是
            浮点型double的指针
            since 2025-4-8  尚未测试
        """
        core.ip_read_inj_phase(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_inj_q',
             c_void_p, POINTER(c_double))

    def write_inj_q(self, pointer):
        """
        将Injector的q写入到给定的指针

        Args:
            pointer (POINTER(c_double)): 指向存储数据的指针

        Note:
            since 2025-4-8  尚未测试
        """
        core.ip_write_inj_q(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_inj_q',
             c_void_p, POINTER(c_double))

    def read_inj_q(self, pointer):
        """
        从给定的指针读取Injector的q

        Args:
            pointer (POINTER(c_double)): 指向读取数据的指针。

        Note:
            since 2025-4-8  尚未测试
        """
        core.ip_read_inj_q(self.handle, const_f64_ptr(pointer))

    core.use(None, 'ip_write_outlet',
             c_void_p, POINTER(c_double))

    def write_outlet(self, pointer):
        """
        将各个Outlet对应的node_id写入到给定的指针

        Args:
            pointer (POINTER(c_double)): 指向存储数据的指针

        Note:
            尽管node_id是整形数据，但是为了zml接口的一致性，这里接受的pointer仍然是
            浮点型double的指针
            since 2025-4-8  尚未测试
        """
        core.ip_write_outlet(self.handle, f64_ptr(pointer))

    core.use(None, 'ip_read_outlet',
             c_void_p, POINTER(c_double))

    def read_outlet(self, pointer):
        """
        从给定的指针读取各个Outlet对应的node_id

        Args:
            pointer (POINTER(c_double)): 指向读取数据的指针。

        Note:
            尽管node_id是整形数据，但是为了zml接口的一致性，这里接受的pointer仍然是
            浮点型double的指针
            since 2025-4-8  尚未测试
        """
        core.ip_read_outlet(self.handle, const_f64_ptr(pointer))


def ip_nodes_write(model: InvasionPercolation, index: Union[int, str], pointer=None, buf=None):
    """
    导出InvasionPercolation模型的节点的属性:
        index=-1, x坐标
        index=-2, y坐标
        index=-3, z坐标
        index=-4, phase

    Args:
        model (InvasionPercolation): 要导出的模型。
        index (int | str): 属性编号，或名字 ``'x'`` / ``'y'`` / ``'z'`` / ``'phase'``
            （内部映射到 -1 / -2 / -3 / -4）。
        pointer (POINTER(c_double), 可选): 调用方给的输出缓冲区指针；为 None 时用 ``buf``
            或新建 numpy 数组。必须能容纳 ``model.node_n`` 个 ``float64``。
        buf (numpy.ndarray, 可选): 输出缓冲区；给定时长度必须等于 ``model.node_n``，
            内部会 ``ascontiguousarray`` 转成 C 连续。

    Returns:
        numpy.ndarray: 写入的缓冲区；``index`` 不是上述四个值之一时返回 ``None``。

    Note:
        ``index=-1/-2/-3`` 走 :meth:`InvasionPercolation.write_pos`（dim = 0/1/2），
        ``index=-4`` 走 :meth:`InvasionPercolation.write_phase`。
        坐标单位 m，相态是整数（浮点缓冲区里存 ``float64``）。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns / 缓冲区约定与两个底层接口。
    """
    if pointer is None:
        assert np is not None
        if buf is None:
            buf = np.zeros(shape=model.node_n, dtype=np.float64)
            buf = np.ascontiguousarray(buf)
        else:
            assert len(buf) == model.node_n
            buf = np.ascontiguousarray(buf)
        assert buf.flags.c_contiguous, f'The buffer must be contiguous for save'
        pointer = buf.ctypes.data_as(POINTER(c_double))

    if isinstance(index, str):
        if index == 'x':
            index = -1
        elif index == 'y':
            index = -2
        elif index == 'z':
            index = -3
        elif index == 'phase':
            index = -4

    if index == -1 or index == -2 or index == -3:
        model.write_pos(-index - 1, pointer)
        return buf
    elif index == -4:
        model.write_phase(pointer)
        return buf
    else:
        return None


def _get_buf(count: int, buf=None):
    assert np is not None
    if buf is None:
        buf = np.zeros(shape=count, dtype=np.float64)
        buf = np.ascontiguousarray(buf)
    else:
        assert len(buf) == count
        buf = np.ascontiguousarray(buf)
    return buf


def get_pos(model: InvasionPercolation, dim: int, buf=None):
    """
    获得节点的坐标.

    Args:
        model: InvasionPercolation 模型.
        dim: 需要导出的维度 0、1、2
        buf: 结果缓冲区

    Returns:
        ndarray: 使用numpy的数组表示的坐标

    Raises:
        AssertionError: ``dim`` 不是 0 / 1 / 2，或 ``buf`` 长度不等于 ``model.node_n``。

    Note:
        等价于 ``model.write_pos(dim, f64_ptr(buf))``（``ip_write_pos``），长度 = ``node_n``，
        ``dtype=float64``，单位 m。

    Modified by DeepSeek, 2026-11-20: 补 Raises、与 write_pos 的等价关系及单位。
    """
    assert dim in [0, 1, 2], f'dim must be 0, 1, or 2, but got {dim}'
    buf = _get_buf(model.node_n, buf)
    model.write_pos(dim, f64_ptr(buf))
    return buf


def get_x(model: InvasionPercolation, buf=None):
    """
    返回所有节点 x 坐标的 numpy 数组（单位 m）。

    Args:
        model: InvasionPercolation 模型.
        buf: 结果缓冲区（长度须等于 ``model.node_n``），可选。

    Returns:
        ndarray: 形状 ``(node_n,)`` 的 ``float64`` 数组。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    return get_pos(model, 0, buf)


def get_y(model: InvasionPercolation, buf=None):
    """
    返回所有节点 y 坐标的 numpy 数组（单位 m）。

    Args:
        model: InvasionPercolation 模型.
        buf: 结果缓冲区（长度须等于 ``model.node_n``），可选。

    Returns:
        ndarray: 形状 ``(node_n,)`` 的 ``float64`` 数组。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    return get_pos(model, 1, buf)


def get_z(model: InvasionPercolation, buf=None):
    """
    返回所有节点 z 坐标的 numpy 数组（单位 m）。

    Args:
        model: InvasionPercolation 模型.
        buf: 结果缓冲区（长度须等于 ``model.node_n``），可选。

    Returns:
        ndarray: 形状 ``(node_n,)`` 的 ``float64`` 数组。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    return get_pos(model, 2, buf)


def get_phase(model: InvasionPercolation, buf=None):
    """
    返回所有节点相态（phase）的 numpy 数组。

    Args:
        model: InvasionPercolation 模型.
        buf: 结果缓冲区（长度须等于 ``model.node_n``），可选。

    Returns:
        ndarray: 形状 ``(node_n,)`` 的 ``float64`` 数组；元素是相态编号（内核里是整数，
        这里以浮点存放）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    buf = _get_buf(model.node_n, buf)
    model.write_phase(f64_ptr(buf))
    return buf


def set_pos(model: InvasionPercolation, dim, pos):
    """
    批量设置节点在某个维度的坐标。

    Args:
        model: InvasionPercolation 模型.
        dim: 维度 0、1、2。
        pos: 标量（所有节点取同一值）或长度 ``node_n`` 的数组（单位 m）。

    Raises:
        AssertionError: ``dim`` 不是 0 / 1 / 2，或 numpy 不可用。

    Note:
        标量会用 ``np.full`` 铺成整列；数组必须是 C 连续的 ``float64``（``const_f64_ptr``
        会做转换/检查）。底层是 ``ip_read_pos``。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），含标量广播与单位。
    """
    assert np is not None
    assert dim in [0, 1, 2], f'dim must be 0, 1, or 2, but got {dim}'
    if np.isscalar(pos):
        pos = np.full(shape=model.node_n, fill_value=pos)
    model.read_pos(dim, const_f64_ptr(pos))


def set_x(model: InvasionPercolation, pos):
    """
    批量设置所有节点的 x 坐标（等价 ``set_pos(model, 0, pos)``）。

    Args:
        model: InvasionPercolation 模型.
        pos: 标量或长度 ``node_n`` 的数组（单位 m）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    set_pos(model, 0, pos)


def set_y(model: InvasionPercolation, pos):
    """
    批量设置所有节点的 y 坐标（等价 ``set_pos(model, 1, pos)``）。

    Args:
        model: InvasionPercolation 模型.
        pos: 标量或长度 ``node_n`` 的数组（单位 m）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    set_pos(model, 1, pos)


def set_z(model: InvasionPercolation, pos):
    """
    批量设置所有节点的 z 坐标（等价 ``set_pos(model, 2, pos)``）。

    Args:
        model: InvasionPercolation 模型.
        pos: 标量或长度 ``node_n`` 的数组（单位 m）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    set_pos(model, 2, pos)


def set_phase(model: InvasionPercolation, phase):
    """
    批量设置所有节点的相态。

    Args:
        model: InvasionPercolation 模型.
        phase: 标量（所有节点同一相态）或长度 ``node_n`` 的数组。

    Raises:
        AssertionError: numpy 不可用。

    Note:
        标量用 ``np.full`` 广播；底层 ``ip_read_phase`` 直接做 ``size_t`` 转换，不校验相态
        是否在流体库范围内（见 :meth:`InvasionPercolation.read_phase`）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    assert np is not None
    if np.isscalar(phase):
        phase = np.full(shape=model.node_n, fill_value=phase)
    model.read_phase(const_f64_ptr(phase))


def set_node_radi(model: InvasionPercolation, radi):
    """
    批量设置所有节点的孔隙半径。

    Args:
        model: InvasionPercolation 模型.
        radi: 标量（m）或长度 ``node_n`` 的数组（单位 m）。

    Raises:
        AssertionError: numpy 不可用。

    Note:
        内核会把每个值夹到 ``>= 1e-100``（``zml/ip/node.h``）。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），含标量广播、单位与内核下限。
    """
    assert np is not None
    if np.isscalar(radi):
        radi = np.full(shape=model.node_n, fill_value=radi)
    model.read_node_radi(const_f64_ptr(radi))


def set_nodes(model: InvasionPercolation, count, x=None, y=None, z=None, phase=None, radi=None):
    """
    一次性建立 ``count`` 个节点并批量赋初值（建模用的快捷函数）。

    Args:
        model: InvasionPercolation 模型（必须还没有节点）。
        count (int): 节点数量。
        x: x 坐标，标量或长度 ``count`` 的数组（单位 m）。
        y: y 坐标，标量或长度 ``count`` 的数组（单位 m）。
        z: z 坐标，标量或长度 ``count`` 的数组（单位 m）。
        phase: 相态，标量或长度 ``count`` 的数组。
        radi: 孔隙半径，标量或长度 ``count`` 的数组（单位 m）。

    Raises:
        AssertionError: 模型里已有节点（``node_n != 0``），或某个数组长度不等于
            ``count``（由 ``set_*`` 里的缓冲区检查触发）。

    Note:
        依次调用 ``add_node(count)`` 与 ``set_x`` / ``set_y`` / ``set_z`` / ``set_phase`` /
        ``set_node_radi``，只对非 None 的参数赋值；没给的字段保留内核默认值。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），含前置条件与默认值说明。
    """
    assert model.node_n == 0
    model.add_node(count)
    if x is not None:
        set_x(model, x)
    if y is not None:
        set_y(model, y)
    if z is not None:
        set_z(model, z)
    if phase is not None:
        set_phase(model, phase)
    if radi is not None:
        set_node_radi(model, radi)


def set_bonds(model: InvasionPercolation, count, node0, node1, radi=None):
    """
    一次性建立 ``count`` 条键（Bond）并可选地批量设置半径。

    Args:
        model: InvasionPercolation 模型（必须还没有键）。
        count (int): 要建立的键数量。
        node0: 每条键第一个端点的节点编号（长度 ``count`` 的 ``float64`` 数组；C++ 用
            ``llround`` 取整）。
        node1: 每条键第二个端点的节点编号（同上）。
        radi: 键半径，长度 ``count`` 的数组（单位 m），可选。

    Raises:
        AssertionError: 模型里已有键（``bond_n != 0``）或 numpy 不可用。

    Note:
        底层是 ``model.add_bond(node0=const_f64_ptr(node0), node1=..., count=count)``
        （``ip_add_bonds``）。C++ 对非法节点对返回 ``size_t`` 最大值，这里**不检查**；
        键半径在 C++ 里夹到 ``>= 1e-100``。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），含 llround、前置条件与失败语义。
    """
    assert model.bond_n == 0
    model.add_bond(
        node0=const_f64_ptr(node0),
        node1=const_f64_ptr(node1),
        count=count)
    if radi is not None:
        model.read_bond_radi(const_f64_ptr(radi))


def show_xy(
        model: InvasionPercolation, caption='Invasion Process',
        jx=None, jy=None, cmap=None, clabel='Phase', grid=True,
        xlabel='x (m)', ylabel='y (m)', title='Fluid Invasion'
):
    """
    把模型的相态画成 xy 平面上的填色图（调 :mod:`zmlx.fig`）。

    Args:
        model: InvasionPercolation 模型.
        caption (str): 图窗标题（``plot2d`` 用）。
        jx (int, 可选): 网格 x 方向节点数；与 ``jy`` 同时给出时按 ``(jx, jy)`` 重塑后画
            ``contourf``，否则用 ``tricontourf``。
        jy (int, 可选): 网格 y 方向节点数。
        cmap: 颜色表；None 时用 ``'coolwarm'``。
        clabel (str): 色标标题。
        grid (bool): 是否画网格。
        xlabel (str): x 轴标题。
        ylabel (str): y 轴标题。
        title (str): 图标题。

    Returns:
        None

    Note:
        只取 x / y 两个坐标与 phase，忽略 z；节点坐标由 :func:`get_x` / :func:`get_y` /
        :func:`get_phase` 读出（单位 m）。绘图本身走 ``plot2d``，GUI / 无头模式都可用。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无），含参数、返回与绘图分支说明。
    """
    from zmlx.fig import contourf, tricontourf, plot2d
    x = get_x(model)
    y = get_y(model)
    v = get_phase(model)
    if cmap is None:
        cmap = 'coolwarm'
    if jx is not None and jy is not None:
        assert np is not None
        o = contourf(np.reshape(x, (jx, jy)),
                     np.reshape(y, (jx, jy)),
                     np.reshape(v, (jx, jy)), cmap=cmap, cbar=dict(label=clabel))
    else:
        o = tricontourf(x, y, v, cmap=cmap, cbar=dict(label=clabel))

    plot2d(o, aspect='equal', xlabel=xlabel, ylabel=ylabel, title=title, grid=grid, caption=caption)
