"""
base模块定义渗流类Seepage的一些基础的接口。注意，此模块不依赖其它顶层的模块。

**本模块提供四类东西**：
    1. ``SeepageNumpy`` / ``as_numpy``：Seepage 与 numpy 之间的批量读写适配器；
    2. 模型属性与时间：``get_dt`` / ``set_dt`` / ``get_time`` / ``get_step`` /
       ``get_cfl`` / ``get_dt_next`` / ``get_vis_min`` …（以及对应的 setter）；
    3. 配置列表：``get_configs`` / ``put_configs`` / ``add_config``（各模块的设置
       都存在模型 text 里），以及 ``dt_next`` 建议步长；
    4. 场量/网格工具：``get_face_sum`` / ``get_face_diff`` / ``get_cell_average`` /
       ``get_x`` / ``get_p`` / ``get_den`` 等按属性 ID 批量取值的函数。

对于多场耦合过程，我们采用工作流模式 (Workflow Pattern)-各流程像流水线一样处理数据。因此，关于数据的定义是非常关键的。
对于流体计算，我们采用Seepage类来定义所有的数据状态。因此，这里定义的接口，是后续进行流体计算的基础。这里，定义最核心
的数据接口。当然，一切的定义，本质上都是基于Seepage类的成员函数。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 文档开头补四类内容的索引，方便在 `_base.py`
（2500 行）里定位要用的函数。
"""

import ctypes
import os
from ctypes import c_void_p
from typing import Dict, Optional

from zmlx.algs import clamp, time2str
from zmlx.exts import (
    FluDef,
    Map,
    Seepage,
    ThreadPool,
    Vector,
    calc_recommended_dt,
    clock,
    const_f64_ptr,
    f64_ptr,
    is_array,
    np,
)
from zmlx.system import warn
from zmlx.tfc._opts import merge_opts


class SeepageNumpy:
    """
    用以Seepage类和Numpy之间交换数据的适配器。 要使用此适配器，需要确保正确安装了numpy库。

    属性用"属性ID"寻址（不是名字）：批量读写 ``g0`` / ``perm`` / ``rate`` /
    ``inertia`` 这类自定义属性时，先用 ``model.get_face_key('键名')`` /
    ``model.reg_face_key('键名')`` 拿到ID，再 ``faces.set(index, values)`` /
    ``faces.get(index)``。⚠️ 这条通道只读写属性本身，**不会**同步 ``Face.cond``
    （见 :attr:`Faces.cond` 的说明）；反过来，批量写 ``cond`` 也不会更新 ``g0``。

    Modified by DeepSeek, 2026-11-19: 自定义属性举例补 perm / rate / inertia，
    说明标准 Face 键都能走这条通道。
    """

    class Cells:
        """
        用以批量读取或者设置 Cells 的属性。

        正索引是 **Cell 自定义属性**（先用 ``model.get_cell_key('键名')`` 拿 ID），
        负索引是原生量：``-1``~``-3`` 是 x/y/z、``-4``/``-5`` 是 v0/k（这几项可读可写）；
        ``-6`` 是 ``g_pos``，``-10``/``-11``/``-12`` 是 fluid_mass/fluid_vol/pre，
        这几项**只读**（对应 ``cells_read`` 分支直接返回，写入是静默 no-op）。
        ⚠️ ``cells.pre``（-12）是**按孔隙弹性算出的压力**，不是 ``pre`` 属性
        （后者是流动迭代写回的结果，可能略有不同）。

        Modified by DeepSeek, 2026-11-19: 补正/负索引的含义、只读项，以及 cells.pre
        与 pre 属性的区别。
        """

        def __init__(self, model):
            """
            绑定一个 Seepage 模型；后续 ``get`` / ``set`` 都作用在它的 Cell 上。

            Args:
                model: Seepage 模型。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            assert isinstance(model, Seepage)
            self.model = model

        def get(self, index, buf=None):
            """
            Cell属性。index的含义参考 Seepage.cells_write
            Args:
                index: 属性索引
                buf: 输出缓冲区，默认None

            Returns:
                如果buf为None，则返回一个新的numpy数组，否则将数据写入buf并返回buf

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            assert np is not None
            if buf is None:
                buf = np.zeros(shape=self.model.cell_number, dtype=float)
            else:
                assert len(buf) == self.model.cell_number
            self.model.cells_write(pointer=f64_ptr(buf), index=index)
            return buf

        def set(self, index, buf):
            """
            Cell属性。index的含义参考 Seepage.cells_write
            Args:
                index: 属性索引
                buf: 输入缓冲区

            Returns:
                None

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            if not is_array(buf):
                self.model.cells_read(value=buf, index=index)
            else:
                assert len(buf) == self.model.cell_number
                self.model.cells_read(pointer=const_f64_ptr(buf), index=index)

        def get_attr(self, *args, **kwargs):
            """
            ``get`` 的别名（按属性 ID 批量读取）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            return self.get(*args, **kwargs)

        def set_attr(self, *args, **kwargs):
            """
            ``set`` 的别名（按属性 ID 批量写入）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(*args, **kwargs)

        @property
        def x(self):
            """
            Cell 的 x 坐标（读 / 写；长度必须等于 cell_number）。

            Modified by DeepSeek, 2026-11-20: 补读写方向与数组长度（原为 10 字）。
            """
            return self.get(-1)

        @x.setter
        def x(self, value):
            """
            Cell 的 x 坐标（读 / 写；长度必须等于 cell_number）。

            Modified by DeepSeek, 2026-11-20: 补读写方向与数组长度（原为 10 字）。
            """
            self.set(-1, value)

        @property
        def y(self):
            """
            Cell 的 y 坐标（读 / 写；长度必须等于 cell_number）。

            Modified by DeepSeek, 2026-11-20: 补读写方向与数组长度（原为 10 字）。
            """
            return self.get(-2)

        @y.setter
        def y(self, value):
            """
            Cell 的 y 坐标（读 / 写；长度必须等于 cell_number）。

            Modified by DeepSeek, 2026-11-20: 补读写方向与数组长度（原为 10 字）。
            """
            self.set(-2, value)

        @property
        def z(self):
            """
            Cell 的 z 坐标（读 / 写；长度必须等于 cell_number）。

            Modified by DeepSeek, 2026-11-20: 补读写方向与数组长度（原为 10 字）。
            """
            return self.get(-3)

        @z.setter
        def z(self, value):
            """
            Cell 的 z 坐标（读 / 写；长度必须等于 cell_number）。

            Modified by DeepSeek, 2026-11-20: 补读写方向与数组长度（原为 10 字）。
            """
            self.set(-3, value)

        @property
        def v0(self):
            """
            各个 Cell 的 v0（原生孔隙体积 [m³]，初始压力下的孔隙体积；可读写）。

            Modified by DeepSeek, 2026-11-20: 补单位与含义（原为 27 字）。
            """
            return self.get(-4)

        @v0.setter
        def v0(self, value):
            """
            写入 Cell 的 v0（原生孔隙体积 [m³]）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(-4, value)

        @property
        def k(self):
            """
            各个 Cell 的 k（孔隙刚度 [Pa]；可读写）。

            Modified by DeepSeek, 2026-11-20: 补单位与含义（原为 25 字）。
            """
            return self.get(-5)

        @k.setter
        def k(self, value):
            """
            写入 Cell 的 k（孔隙刚度 [Pa]）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(-5, value)

        @property
        def g_pos(self):
            """
            各个 Cell 的 ``inner_prod(gravity, pos)``（重力势 [m²/s²]；只读）。

            Modified by DeepSeek, 2026-11-20: 补单位与只读说明（原为 24 字）。
            """
            return self.get(-6)

        @property
        def fluid_mass(self):
            """
            所有流体的总质量 [kg]（只读；写入会被静默忽略）。

            Modified by DeepSeek, 2026-11-20: 补单位与只读说明（原为 13 字）。
            """
            return self.get(-10)

        @property
        def fluid_vol(self):
            """
            所有流体的总体积 [m³]（只读；写入会被静默忽略）。

            Modified by DeepSeek, 2026-11-20: 补单位与只读说明（原为 13 字）。
            """
            return self.get(-11)

        @property
        def pre(self):
            """
            各个 Cell 的压力 [Pa]（按孔隙弹性从流体体积反算；只读）。

            ⚠️ 这是**按孔隙弹性算出的压力**，不是流动迭代写回的 ``pre`` 属性。

            Modified by DeepSeek, 2026-11-20: 补单位与与 pre 属性的区别（原为 21 字）。
            """
            return self.get(-12)

    class Faces:
        """
        用以批量读取 / 设置 Face 的属性。

        正索引是 **Face 自定义属性 ID**（``model.get_face_key('键名')``）；负索引是原生量：
        ``-1`` = cond、``-2`` = dr、``-3`` = dist、``-4`` = gravity；``get_dv`` 读上一次迭代
        每个 Face 流过的体积。批量写这些量**不会**自动同步派生量（例如写 ``cond`` 不会改
        ``g0``，vice versa）。

        Modified by DeepSeek, 2026-11-20: 补负索引与派生量的同步规则（原为 18 字）。
        """

        def __init__(self, model):
            """
            绑定一个 Seepage 模型；需要 numpy 可用（Cell 侧对应的是 :class:`Cells`）。

            Args:
                model: Seepage 模型。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            assert isinstance(model, Seepage)
            assert np is not None
            self.model = model

        def get(self, index, buf=None):
            """
            读取各个Face的属性
            Args:
                index: 属性索引
                buf: 输出缓冲区，默认None

            Returns:
                如果buf为None，则返回一个新的numpy数组，否则将数据写入buf并返回buf

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            assert np is not None
            if buf is None:
                buf = np.zeros(shape=self.model.face_number, dtype=float)
            else:
                assert len(buf) == self.model.face_number
            self.model.faces_write(pointer=f64_ptr(buf), index=index)
            return buf

        def set(self, index, buf):
            """
            设置各个Face的属性
            Args:
                index: 属性索引
                buf: 输入缓冲区

            Returns:
                None

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            if not is_array(buf):
                self.model.faces_read(value=buf, index=index)
            else:
                assert len(buf) == self.model.face_number
                self.model.faces_read(pointer=const_f64_ptr(buf), index=index)

        def get_attr(self, *args, **kwargs):
            """
            ``get`` 的别名（按属性 ID 批量读取）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            return self.get(*args, **kwargs)

        def set_attr(self, *args, **kwargs):
            """
            ``set`` 的别名（按属性 ID 批量写入）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(*args, **kwargs)

        @property
        def cond(self):
            """
            各个Face位置的导流系数（批量版本，等价于对每个Face读取 ``Face.cond``）。
            对应 ``faces_write(index=-1)``，返回形状为 (face_number,) 的 numpy 数组。

            cond的含义（内核中为 ``zml::seepage::bond_ty::_Mycond``）：
                dv = cond * dp * dt / vis，即"粘性为1的时候"的体积导流能力，
                常用算法为 cond = area * perm / dist，量纲 **m³**（不是
                m³/(Pa·s)；乘除粘性之后才是 m³/(Pa·s)）。
                它**不含粘性和相对渗透率**，求解时会再乘上 kr/vis（dp中还含dr）。
                默认值0表示这条Face不导流；负值会被截为0（内核断言还要求
                >= -1e-10，Debug 下更小的负值会报错）。

            注意：
                1. 当模型配置了gr（以及Face的g0/igr、Cell的fv0属性）时，
                   ``tfc`` 每一步都会以g0为基准按"v/fv0"（流体体积/初始压力下的孔隙体积）
                   改写cond，因此批量读出的值反映的是"当前步"的导流，而不是最初
                   建模时写入的常数。
                2. 用本属性批量赋值的字面量会直接写入Face的cond，但不会更新g0，
                   所以如果同时启用了gr更新，下一轮更新依然以旧的g0为准。

            Modified by DeepSeek, 2026-11-19: 更正 —— gr 的自变量是"v/fv0"，
            不是饱和度；cond 的量纲是 m³（不是 m³/(Pa·s)）。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            return self.get(-1)

        @cond.setter
        def cond(self, value):
            """
            各个Face位置的导流系数（批量赋值，等价于 ``faces_read(index=-1)``）。
            value可以是长度为 face_number 的数组，也可以是单个标量（写入所有Face）。

            cond的完整含义见 getter 的说明：它是"粘性为1时"的导流能力，
            求解时会再乘上 kr/vis；如果要让它随"v/fv0"按gr更新，
            还需要已经存在g0/igr/fv0属性（参见 ``tfc.set_face`` 的 bk_g 参数）。

            Modified by DeepSeek, 2026-11-19: 更正 —— gr 的自变量是"v/fv0"，
            不是饱和度；cond 的量纲是 m³（不是 m³/(Pa·s)）。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            self.set(-1, value)

        @property
        def dr(self):
            """
            各个Face的额外驱动力（批量版本，等价于对每个Face读取 ``Face.dr``）。
            对应 ``faces_write(index=-2)``，返回形状为 (face_number,) 的 numpy 数组。

            dr的含义（内核中为 ``zml::seepage::bond_ty::_Mydr``）：
                一条面上**加在两端压力差上的恒定等效压差**（Pa，可负，默认 0）。
                求解时它随 cond 一起进入流量：dv = cond*kr/vis*dt*(p0 - p1 + dr)。
                dr>0 表示流体倾向于从 get_cell(0) 流向 get_cell(1)。

            注意：
                1. 重力/浮力**不需要**在这里设置：那是 model.gravity 每步算出的
                   bonds_dr，与 dr 相加（且不写回本属性）。dr 只用于外加的、
                   不随时间步重算的恒定驱动。
                2. dr 只服务流动；导热（thermal_sol）的驱动压差恒为 0，不受它影响。
                3. 它不会像 cond 那样被 gr/g0 的 update_cond 覆盖，赋值即长期生效。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            return self.get(-2)

        @dr.setter
        def dr(self, value):
            """
            各个Face的额外驱动力（批量赋值，等价于 ``faces_read(index=-2)``）。
            value可以是长度为 face_number 的数组，也可以是单个标量（写入所有Face），
            单位为 Pa，允许为负值（重力/浮力请不要写在这里，见 getter 的说明）。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            self.set(-2, value)

        def get_dv(self, index=None, buf=None):
            """
            上一次迭代经过 Face 的流体体积 [m³]。

            Args:
                index: 0 = 所有流体；1..8 = 第 index 种流体；None = 所有流体。
                buf: 输出缓冲区，None 时新建数组。

            Returns:
                numpy 数组（长度 = face_number）

            Modified by DeepSeek, 2026-11-20: 补单位与 Returns（原为 47 字）。
            """
            if index is None:
                return self.get(-19, buf=buf)
            else:
                assert 0 <= index < 9, f'index = {index} is not permitted'
                return self.get(-10 - index, buf=buf)

        @property
        def dist(self):
            """
            Face 两侧 Cell 之间的距离 [m]（读 / 写；长度 = face_number）。

            Modified by DeepSeek, 2026-11-20: 补单位与数组长度（原为 14 字）。
            """
            return self.get(-3)

        @property
        def gravity(self):
            """
            重力在 Face 方向上的势差：``inner_prod(gravity, cell1.pos - cell0.pos)`` [m²/s²]。

            Returns:
                numpy 数组（长度 = face_number）

            Modified by DeepSeek, 2026-11-20: 补单位与 Returns（原为 24 字）。
            """
            return self.get(-4)

    class Fluids:
        """
        用以批量读取或者设置某一种流体的属性。

        正索引是 **FluData 自定义属性**（先用 ``model.get_flu_key('键名')`` 拿 ID），
        负索引是原生量：``mass``（-1）、``den``（-2）、``vol``（-3）、``vis``（-4）。
        ⚠️ ``vol`` 是 mass/den 算出来的；没有 ``fluids.temperature`` 这种属性名，
        要读流体温度请用 ``fluids.get(model.get_flu_key('temperature'))``。

        Modified by DeepSeek, 2026-11-19: 补正/负索引含义，以及流体温度只能按
        属性 ID 读取。
        """

        def __init__(self, model, fluid_id):
            """
            绑定模型与流体；之后 ``get`` / ``set`` 都按这一种流体读写。

            Args:
                model: Seepage 模型。
                fluid_id: 流体 ID、名字，或 ``(fid, component)`` 形式的组分路径。

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            assert isinstance(model, Seepage)
            assert np is not None
            self.model = model
            if isinstance(fluid_id, str):
                fluid_id = self.model.find_fludef(name=fluid_id)
                assert fluid_id is not None
                assert len(fluid_id) > 0
            self.fluid_id = fluid_id

        def get(self, index, buf=None):
            """
            返回属性
            Args:
                index: 属性索引
                buf: 输出缓冲区，默认None

            Returns:
                如果buf为None，则返回一个新的numpy数组，否则将数据写入buf并返回buf

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            assert np is not None
            if buf is None:
                buf = np.zeros(shape=self.model.cell_number, dtype=float)
            else:
                assert len(buf) == self.model.cell_number
            self.model.fluids_write(
                fluid_id=self.fluid_id, index=index,
                pointer=f64_ptr(buf))
            return buf

        def set(self, index, buf):
            """
            设置属性
            Args:
                index: 属性索引
                buf: 输入缓冲区

            Returns:
                None

            Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
            """
            if not is_array(buf):
                self.model.fluids_read(
                    fluid_id=self.fluid_id, value=buf,
                    index=index)
            else:
                assert len(buf) == self.model.cell_number
                self.model.fluids_read(
                    fluid_id=self.fluid_id, index=index,
                    pointer=const_f64_ptr(buf))

        def get_attr(self, *args, **kwargs):
            """
            ``get`` 的别名（按属性 ID 批量读取）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            return self.get(*args, **kwargs)

        def set_attr(self, *args, **kwargs):
            """
            ``set`` 的别名（按属性 ID 批量写入）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(*args, **kwargs)

        @property
        def mass(self):
            """
            流体质量 [kg]（读 / 写；长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补单位、读写与数组长度（原为 4 字）。
            """
            return self.get(-1)

        @mass.setter
        def mass(self, value):
            """
            写入流体质量 [kg]（长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(-1, value)

        @property
        def den(self):
            """
            流体密度 [kg/m³]（读 / 写；长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补单位、读写与数组长度（原为 4 字）。
            """
            return self.get(-2)

        @den.setter
        def den(self, value):
            """
            写入流体密度 [kg/m³]（长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(-2, value)

        @property
        def vol(self):
            """
            流体体积 [m³]（= mass / den；写它等价于改质量，长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补单位、与 mass 的关系（原为 4 字）。
            """
            return self.get(-3)

        @vol.setter
        def vol(self, value):
            """
            写入流体体积 [m³]（内部按质量处理；长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(-3, value)

        @property
        def vis(self):
            """
            流体粘性系数 [Pa·s]（读 / 写；长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补单位、读写与数组长度（原为 6 字）。
            """
            return self.get(-4)

        @vis.setter
        def vis(self, value):
            """
            写入流体粘性系数 [Pa·s]（长度 = cell_number）。

            Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
            """
            self.set(-4, value)

    def __init__(self, model):
        """
        包装一个模型；一般用 :func:`as_numpy` 而不是直接构造。

        Args:
            model: Seepage 模型。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        self.model = model

    @property
    def cells(self):
        """
        返回 Cell 属性的批量适配器（``get`` / ``set``，以及 x/y/z/v0/k/...）。

        Modified by DeepSeek, 2026-11-20: 补说明（原为 11 字）。
        """
        return SeepageNumpy.Cells(model=self.model)

    @property
    def faces(self):
        """
        返回 Face 属性的批量适配器（``get`` / ``set``，以及 cond/dr/dist/...）。

        Modified by DeepSeek, 2026-11-20: 补说明（原为 11 字）。
        """
        return SeepageNumpy.Faces(model=self.model)

    def fluids(self, *fluid_id):
        """
        返回第 ``fluid_id`` 种流体（或组分）的适配器。

        Args:
            *fluid_id: 流体索引，``(fid,)``；也可 ``(fid, component)`` 取组分。

        Returns:
            SeepageNumpy.Fluids: 可读写 mass / den / vol / vis 的适配器

        Modified by DeepSeek, 2026-11-20: 补参数与返回（原为 16 字）。
        """
        if len(fluid_id) == 1:
            if isinstance(fluid_id[0], str):
                return SeepageNumpy.Fluids(
                    model=self.model,
                    fluid_id=fluid_id[0])
        return SeepageNumpy.Fluids(model=self.model, fluid_id=fluid_id)


def as_numpy(model: Seepage):
    """
    返回 ``Seepage`` 与 NumPy 之间的批量读写适配器（``SeepageNumpy``）。

    位置参数是模型；返回对象有 ``cells`` / ``faces`` / ``fluids(fid)`` 三个
    适配器，各自用 ``get(index)`` / ``set(index, values)`` 读写一整列属性
    （长度为 cell_number / face_number 的 float 数组）。用法::

        cells = as_numpy(model).cells
        x = cells.x                       # 读 x 坐标（长度 = cell_number）
        cells.temperature = t             # 写 Cell 的 temperature 属性（数组）
        mass = as_numpy(model).fluids(0).mass   # 第 0 种流体的质量

    Returns:
        SeepageNumpy: 适配器（不复制模型数据，写入立即生效）

    Modified by DeepSeek, 2026-11-20: 补签名、返回值与用法示例（原 17 字，没说
    返回什么、怎么用）。
    """
    assert isinstance(model, Seepage), f'as_numpy expect Seepage, but got {type(model).__name__}'
    return SeepageNumpy(model)


def get_configs(model: Seepage, *, text_key: str) -> list:
    """
    读取存在模型 text 里的配置列表（dict 组成的 list）；没有配置时返回空 list。

    Args:
        model: Seepage 模型。
        text_key: 配置名（各模块自己的约定，如 ``'timers'`` / ``'cap_settings'``）。

    Returns:
        list[dict]: 配置列表；模型里没有该字串时返回 ``[]``

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 5 字占位说明）。
    """
    assert isinstance(text_key, str) and len(text_key) >= 1
    text = model.get_text(text_key)
    if len(text) >= 2:
        data = eval(text)
        assert isinstance(data, list)
        return data
    else:
        return []


def put_configs(model: Seepage, *, data: Optional[list] = None, text_key: str):
    """
    把配置列表整体写回模型 text；``data=None`` 表示清空。

    Args:
        model: Seepage 模型。
        data: 要写入的 dict 列表；None 时把该 text 清空。
        text_key: 配置名（与 :func:`get_configs` 的 key 对应）。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 与 ``data=None`` 的语义
    （原为 4 字占位说明）。
    """
    assert isinstance(text_key, str) and len(text_key) >= 1
    if isinstance(data, list):
        model.set_text(text_key, f'{data}')
    else:
        assert data is None
        model.set_text(text_key, '')


def add_config(model: Seepage, *, text_key: str, **kwargs):
    """
    往配置列表末尾追加一条（内容就是 ``**kwargs``）。

    Args:
        model: Seepage 模型。
        text_key: 配置名（与 :func:`get_configs` / :func:`put_configs` 对应）。
        **kwargs: 这一条配置的键值；为空时**什么也不做**。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 与「kwargs 为空不追加」
    的边界（原为 4 字占位说明）。
    """
    if len(kwargs) > 0:
        data = get_configs(model, text_key=text_key)
        assert isinstance(data, list)
        data.append(kwargs)
        put_configs(model, text_key=text_key, data=data)


def list_dt_next(model: Seepage) -> list:
    """
    列出当前记录的所有**建议步长**（存在 text 配置 ``'dt_next'``）。

    Args:
        model: Seepage 模型。

    Returns:
        list[dict]: 每项含 ``dt``（建议步长 [s]）与 ``desc``（来源说明）

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 48 字）。
    """
    return get_configs(model, text_key='dt_next')


def clear_dt_next(model: Seepage):
    """
    清空当前记录的所有建议步长（``tfc.iterate`` 每步开头会调用）。

    Args:
        model: Seepage 模型。

    Returns:
        None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 30 字）。
    """
    put_configs(model, text_key='dt_next', data=None)


def add_dt_next(model: Seepage, dt: float, desc: Optional[str] = None):
    """
    提交一个**建议步长**（存进模型的 text 配置 ``text_key='dt_next'``，
    **不是**模型属性）。

    Args:
        model: Seepage 模型。
        dt: 建议步长 [s]；``<= 0`` 会被忽略。
        desc: 说明文字（可选，便于 ``list_dt_next`` 里辨认来源）。

    各子过程（流动 / 传热 / 扩散）在每步结束时各提交一个建议；``dt <= 0`` 会被忽略。
    建议列表在每步开始时由 ``clear_dt_next`` 清空，结束时由 ``get_dt_next`` 取最小值。

    Modified by DeepSeek, 2026-11-19: 补说明 —— 存的是 text 配置而非模型属性、
    非正值忽略、与 clear/get 的配合。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    if dt > 0:
        if not isinstance(desc, str):
            desc = ""
        add_config(model, text_key='dt_next', dt=dt, desc=desc)


def get_dt_next(model: Seepage, clear: bool = True) -> float:
    """
    取所有**建议步长**的最小值（建议存在 text 配置 ``text_key='dt_next'``）。

    流程：没有建议 → 沿用当前 ``dt``；有建议 → 取最小值；最后夹到
    ``[dt_min, dt_max]``（模型属性）。``clear=True`` 时读完立即清空建议列表
    （``tfc.iterate`` 的下一步开头也会再清一次）。注意 ``clamp`` 在
    ``dt_min > dt_max`` 时会按交换后的区间处理，不会报错。

    Args:
        model: Seepage 模型。
        clear: 读完是否立即清空建议列表（默认 True）。

    Returns:
        float: 建议步长 [s]（已夹到 ``[dt_min, dt_max]``）

    Modified by DeepSeek, 2026-11-19: 补说明 —— 建议存在 text 配置、无建议回退
    当前 dt、夹到 dt_min/dt_max，以及 clear 的语义；并补两界颠倒时 clamp 的交换
    语义。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    items = list_dt_next(model)
    if clear:
        clear_dt_next(model)

    dt_next = None
    for item in items:
        assert isinstance(item, dict)
        dt = item.get('dt')
        assert isinstance(dt, (str, float, int)), f"dt must be str, float, or int, but got {type(dt).__name__}"

        # dt 是str或者是float
        try:
            dt = float(dt)
        except ValueError:
            continue  # 忽略无效的dt

        if dt_next is None:
            dt_next = dt
            continue

        if dt < dt_next:  # 寻找最小值
            dt_next = dt
            continue

    if dt_next is None:  # 确保有一个值，默认使用上一个时间步的数值
        dt_next = get_dt(model)

    _min = get_dt_min(model)  # 最小dt的硬约束
    _max = get_dt_max(model)  # 最大dt的硬约束

    return clamp(dt_next, _min, _max)


def get_attr(model: Seepage, key, default_val=None, cast=None,
             *,
             show_warning: bool=True,
             **valid_range):
    """
    返回模型的属性。其中 key 可以是字符串，也可以是一个 int。
    valid_range 主要用来定义范围，即 left 和 right 两个属性
    (也包括弃用的 min 和 max 两个属性)

    Args:
        model (Seepage): 要获取属性的渗流模型对象
        key (int|str): 属性键值，字符串会被转换为模型内部键
        default_val (Any): 属性不存在时返回的默认值（默认为None）
        cast (Callable): 用于转换属性值的类型转换函数（可选）
        show_warning (bool): 是否在属性不存在时发出警告（默认为True）
        **valid_range: 数值验证范围参数 (left/right)

    Returns:
        Any: 属性值。当属性不存在且未提供默认值时返回None

    Raises:
        AssertionError: 当key不是int或str类型时抛出

    Notes:
        该函数首先检查 key 是否为字符串或整数。如果是字符串，它会将其转换为模型内部使用的键。
        然后，它尝试从模型中获取属性值，如果属性不存在，它会返回默认值或发出警告。
        如果提供了类型转换函数 cast，它会将属性值转换为指定的类型。最后，它返回属性值或默认值。
    """
    assert isinstance(model, Seepage), f'get_attr expect Seepage, but got {type(model).__name__}'
    assert isinstance(key, (int, str))
    key_backup = key
    if isinstance(key, str):
        key = model.get_model_key(key)
    if key is not None:
        value = model.get_attr(
            index=key,
            default_val=default_val,
            **valid_range)
    else:
        if default_val is None and show_warning:
            warn(
                f'The key ({key_backup}) is None '
                f'and default_val is None when get_attr')
        value = default_val
    if cast is None:
        return value
    else:
        return cast(value)


def set_attr(model: Seepage, key=None, value=None, **key_values):
    """
    设置模型的属性. 其中key可以是字符串，也可以是一个int

    Args:
        model (Seepage): 要设置属性的渗流模型对象
        key (int|str): 属性键值（字符串会被注册为模型内部键）
        value (Any): 要设置的属性值
        **key_values: 批量设置的键值对参数

    Returns:
        None: 没有返回值

    Notes:
        当value为None时会触发警告但不会设置属性
        该函数首先检查是否提供了单个键值对。如果提供了键，它会将键转换为模型内部使用的键，
        并尝试设置属性值。如果值为 None，它会发出警告。如果提供了多个键值对，
        它会遍历这些键值对，并调用自身来设置每个属性。
    """
    assert isinstance(model, Seepage), f'set_attr expect Seepage, but got {type(model).__name__}'
    if key is not None:
        if isinstance(key, str):
            key = model.reg_model_key(key)
        assert key is not None
        if value is not None:
            model.set_attr(key, value)
        else:
            warn(f'The value is None while set key = {key}')

    # 如果给定了关键词列表，那么就设置多个属性.
    if len(key_values) > 0:
        for key, value in key_values.items():
            set_attr(model, key=key, value=value)


def set_dt(model: Seepage, dt: float):
    """
    设置模型的时间步长（模型属性 ``dt``，注册键 ``m_dt``）。

    属性直接存在模型里；每步结束 ``tfc.iterate`` 会用 ``dt_next`` 覆盖它
    （除非 ``model.has_tag('disable_update_dt')``）。

    Args:
        model (Seepage): 要设置时间步长的渗流模型对象
        dt (float): 要设置的时间步长值（单位：秒）

    Returns:
        None: 没有返回值

    Modified by DeepSeek, 2026-11-19: 补键名、存储方式，以及每步结束会被 dt_next
    覆盖（disable_update_dt 时跳过）。
    """
    assert isinstance(model, Seepage), f'set_dt expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'dt', dt)


def get_dt(model: Seepage, as_str=False):
    """
    获取模型的时间步长（模型属性 ``dt``，注册键 ``m_dt``）。

    属性不存在时返回 **1.0e-10**（不是 0）。

    Args:
        model (Seepage): 要获取时间步长的渗流模型对象
        as_str (bool): 是否返回格式化的时间字符串（默认返回浮点数）

    Returns:
        float|str: 当as_str为True时返回格式化的时间字符串，否则返回浮点数

    Modified by DeepSeek, 2026-11-19: 补键名与默认值 1.0e-10。
    """
    assert isinstance(model, Seepage), f'get_dt expect Seepage, but got {type(model).__name__}'
    result = get_attr(model, key='dt', default_val=1.0e-10)
    return time2str(result) if as_str else result


def get_dt_str(model: Seepage):
    """
    获取模型的时间步长，返回格式化的时间字符串。

    Args:
        model: 渗流模型对象

    Returns:
        str: 格式化的时间字符串
    """
    assert isinstance(model, Seepage), f'get_dt_str expect Seepage, but got {type(model).__name__}'
    return get_dt(model, as_str=True)


def get_time(model: Seepage, as_str=False):
    """获取模型当前的计算时间（模型属性 ``time``，注册键 ``m_time``）。

    该属性由 ``tfc.iterate`` 每步末尾执行 ``time += dt``（见 ``_main.iterate``），
    默认值为 0.0 秒；定时器 / 注入器 / 生产制度 / solve 主循环都读它。

    Args:
        model (Seepage): 渗流模型对象
        as_str (bool, optional): 是否返回格式化时间字符串，默认为False

    Returns:
        float | str: 当as_str=False时返回浮点型时间值（秒），
        当as_str=True时返回格式化的时间字符串

    Notes:
        底层通过get_attr获取'time'属性，默认值为0.0秒

    Modified by DeepSeek, 2026-11-19: 补键名、写入时机（每步 time += dt）与消费方。
    """
    assert isinstance(model, Seepage), f'get_time expect Seepage, but got {type(model).__name__}'
    result = get_attr(model, key='time', default_val=0.0)
    return time2str(result) if as_str else result


def get_time_str(model: Seepage):
    """
    获取模型当前的计算时间，返回格式化的时间字符串。

    Args:
        model: 渗流模型对象

    Returns:
        str: 格式化的时间字符串
    """
    assert isinstance(model, Seepage), f'get_time_str expect Seepage, but got {type(model).__name__}'
    return get_time(model, as_str=True)


def set_time(model: Seepage, value):
    """设置模型的计算时间（模型属性 ``time``，注册键 ``m_time``）。

    Args:
        model (Seepage): 渗流模型对象
        value (float): 要设置的时间值（单位：秒）

    Notes:
        本函数不做数值校验（负值也会被原样写入）；``value=None`` 时底层
        ``set_attr`` 只发警告、不写入。

    Modified by DeepSeek, 2026-11-19: 补键名与单位；删除与实现不符的 Raises
    ValueError（本函数不做负值校验，value=None 只是不写入）。
    """
    assert isinstance(model, Seepage), f'set_time expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'time', value)


def update_time(model: Seepage, dt=None):
    """
    更新模型的时间

    参数:
    - model: Seepage 模型对象
    - dt: 要更新的时间步长，如果为 None，则使用模型当前的时间步长

    返回值:
    - 无

    该函数首先检查是否提供了时间步长。如果没有提供，它会获取模型当前的时间步长。
    然后，它将模型的时间更新为当前时间加上时间步长。
    """
    assert isinstance(model, Seepage), f'update_time expect Seepage, but got {type(model).__name__}'
    if dt is None:
        dt = get_dt(model)
    t0 = get_time(model)
    assert isinstance(t0, float)
    set_time(model, t0 + dt)


def get_step(model: Seepage):
    """获取模型已完成的计算步数（模型属性 ``step``，注册键 ``m_step``）。

    该属性由 ``tfc.iterate`` 每步末尾 +1，默认 0；按步触发的槽（``tfc._step``）与
    solve 主循环都读它。

    Args:
        model (Seepage): 渗流模型对象

    Returns:
        int: 整型迭代步数，若模型未初始化则返回0

    Notes:
        通过round函数对获取值进行四舍五入处理

    Modified by DeepSeek, 2026-11-19: 补键名、写入时机（每步 +1）与消费方。
    """
    assert isinstance(model, Seepage), f'get_step expect Seepage, but got {type(model).__name__}'
    return get_attr(model, 'step', default_val=0, cast=round)


def set_step(model: Seepage, step):
    """设置模型的计算步数（模型属性 ``step``，注册键 ``m_step``）。

    Args:
        model (Seepage): 渗流模型对象
        step (int): 要设置的迭代步数

    Raises:
        TypeError: 当输入值无法转换为整数时会触发异常（通过底层set_attr实现）

    Modified by DeepSeek, 2026-11-19: 补键名。
    """
    assert isinstance(model, Seepage), f'set_step expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'step', step)


def get_cfl(model: Seepage) -> float:
    """
    获取模型的**全局** CFL 数值（模型属性 ``cfl``，注册键 ``m_cfl``）。

    缺省时回退到已弃用的 ``dv_relative``（并发出 DeprecationWarning），再缺省
    返回 **0.1**。``cfl`` 只是 tfc 的默认值：``flow_cfl`` / ``thermal_cfl`` 未设时
    也会回退到它，最终作为参数传给内核求解器（内核不读这个属性）。

    Args:
        model: 渗流模型对象

    Returns:
        float: 当前的 CFL 数值，默认值为0.1

    Modified by DeepSeek, 2026-11-19: 补键名、回退链（dv_relative → 0.1）、以及
    flow_cfl / thermal_cfl 也会回退到它。
    """
    assert isinstance(model, Seepage), f'get_cfl expect Seepage, but got {type(model).__name__}'
    value = get_attr(model, key='cfl', default_val=None, left=1.0e-10, right=1.0e20, show_warning=False)
    if value is not None:
        return value
    value = get_attr(model, key='dv_relative', default_val=None, left=1.0e-10, right=1.0e20, show_warning=False)
    if value is not None:
        warn("cfl not defined, using previous dv_relative value", DeprecationWarning, stacklevel=2)
        return value
    else:
        return 0.1


def set_cfl(model: Seepage, value):
    """
    设置模型的**全局** CFL 数值（模型属性 ``cfl``，注册键 ``m_cfl``）。

    写入前会被夹到 ``[2e-10, 0.5e20]``（保证 ``get_cfl`` 的有效范围）。

    Args:
        model: 渗流模型对象
        value: 新的 CFL 数值（必须为正数）。

    Returns:
        None

    Modified by DeepSeek, 2026-11-19: 补键名与写入前的夹取范围。
    """
    assert isinstance(model, Seepage), f'set_cfl expect Seepage, but got {type(model).__name__}'
    value = max(2.0e-10, min(0.5e20, value))  # 确保数值对于get_cfl有效
    set_attr(model, 'cfl', value)


def get_dv_relative(model: Seepage):
    """
    读取已弃用的 ``dv_relative`` 模型属性（**2027-6-17 后移除**）。

    它现在等价于 ``get_cfl(model)``（读的是 ``cfl``，不再单独存 ``dv_relative``）；
    仅为兼容旧代码保留，新代码请直接用 ``get_cfl``。


    Args:
        model: Seepage 模型。

    Returns:
        float: 等价于 ``get_cfl(model)`` 的全局 CFL
    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 标明弃用日期与等价关系。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    warn("dv_relative is deprecated (remove after 2027-6-17), please use cfl instead",
                  DeprecationWarning, stacklevel=2)
    return get_cfl(model)


def set_dv_relative(model: Seepage, value):
    """
    设置已弃用的 ``dv_relative``（**2027-6-17 后移除**）。

    它现在等价于 ``set_cfl(model, value)``（写的是 ``cfl``）；新代码请直接用
    ``set_cfl``。


    Args:
        model: Seepage 模型。
        value: 目标 CFL（等价写给 ``cfl``）。

    Returns:
        None
    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 标明弃用日期与等价关系。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    warn("dv_relative is deprecated (remove after 2027-6-17), please use cfl instead",
                  DeprecationWarning, stacklevel=2)
    set_cfl(model, value)


def get_flow_cfl(model: Seepage) -> float:
    """
    返回**流动**使用的 CFL（模型属性 ``flow_cfl``，注册键 ``m_flow_cfl``）。

    未设置时回退到全局 ``get_cfl(model)``；被 ``iterate_flow`` 读取，最终作为
    ``iterate(..., cfl=...)`` 的参数传给内核流动求解器（内核不读这个属性）。

    Args:
        model: 渗流模型对象
    Returns:
        float: 流动计算的CFL

    Modified by DeepSeek, 2026-11-19: 补键名、回退关系（→ get_cfl）与消费方。
    """
    assert isinstance(model, Seepage), f'get_flow_cfl expect Seepage, but got {type(model).__name__}'
    value = get_attr(model, key='flow_cfl', default_val=None, left=1.0e-10, right=1.0e20, show_warning=False)
    if value is not None:
        return value
    else:
        return get_cfl(model)


def set_flow_cfl(model: Seepage, value):
    """
    设置**流动**的 CFL（模型属性 ``flow_cfl``，注册键 ``m_flow_cfl``）。

    写入前夹到 ``[2e-10, 0.5e20]``。

    Args:
        model: 渗流模型对象
        value: 流动计算的CFL
    Returns:
        None

    Modified by DeepSeek, 2026-11-19: 补键名与写入前的夹取范围。
    """
    assert isinstance(model, Seepage), f'set_flow_cfl expect Seepage, but got {type(model).__name__}'
    value = max(2.0e-10, min(0.5e20, value))  # 确保数值对于get_flow_cfl有效
    set_attr(model, 'flow_cfl', value)


def get_thermal_cfl(model: Seepage) -> float:
    """
    返回**传热**使用的 CFL（模型属性 ``thermal_cfl``，注册键 ``m_thermal_cfl``）。

    未设置时回退到全局 ``get_cfl(model)``；被 ``iterate_thermal`` 读取，最终作为
    ``ThermalSol.iterate(..., cfl=...)`` 的参数传给内核传热求解器。

    Args:
        model: 渗流模型对象
    Returns:
        float: 热计算的CFL

    Modified by DeepSeek, 2026-11-19: 补键名、回退关系（→ get_cfl）与消费方。
    """
    assert isinstance(model, Seepage), f'get_thermal_cfl expect Seepage, but got {type(model).__name__}'
    value = get_attr(model, key='thermal_cfl', default_val=None, left=1.0e-10, right=1.0e20, show_warning=False)
    if value is not None:
        return value
    else:
        return get_cfl(model)


def set_thermal_cfl(model: Seepage, value):
    """
    设置**传热**的 CFL（模型属性 ``thermal_cfl``，注册键 ``m_thermal_cfl``）。

    写入前夹到 ``[2e-10, 0.5e20]``。

    Args:
        model: 渗流模型对象
        value: 热计算的CFL
    Returns:
        None

    Modified by DeepSeek, 2026-11-19: 补键名与写入前的夹取范围。
    """
    assert isinstance(model, Seepage), f'set_thermal_cfl expect Seepage, but got {type(model).__name__}'
    value = max(2.0e-10, min(0.5e20, value))  # 确保数值对于get_thermal_cfl有效
    set_attr(model, 'thermal_cfl', value)


def get_dt_min(model: Seepage):
    """获取允许的最小时间步长（硬约束，模型属性 ``dt_min``，注册键 ``m_dt_min``）。

    建议步长（``get_dt_next`` 取各子过程建议的最小值）小于此值时会被夹到 `dt_min`。

    Args:
        model (Seepage): 要查询的渗流模型实例。

    Returns:
        float: 允许的最小时间步长。若未设置，默认返回 `1.0e-15`。

    Note:
        实际通过 `get_attr(model, 'dt_min', default_val=1.0e-15)` 获取该值。

    Modified by DeepSeek, 2026-11-19: 补键名，并把"通过 dv_relative 计算"改为
    get_dt_next 的夹取语义。
    """
    assert isinstance(model, Seepage), f'get_dt_min expect Seepage, but got {type(model).__name__}'
    return get_attr(model, key='dt_min', default_val=1.0e-15)


def set_dt_min(model: Seepage, value):
    """设置允许的最小时间步长（模型属性 ``dt_min``，注册键 ``m_dt_min``）。

    ⚠️ 本函数**不做数值校验**（不会与 dt_max 比较）；需要自洽请自己保证
    ``dt_min <= dt_max``。若两界颠倒，``get_dt_next`` 用的 ``clamp`` 会把它们
    当成交换后的区间 [dt_max, dt_min] 处理，不会报错，也不会一定取 dt_min。

    Args:
        model (Seepage): 要修改的渗流模型实例。
        value (float): 新的最小时间步长。

    Note:
        实际通过 `set_attr(model, 'dt_min', value)` 存储该值。

    Modified by DeepSeek, 2026-11-19: 补键名；删除与实现不符的 Raises ValueError
    （本函数不校验、也不与 dt_max 比较），并说明两界颠倒时 clamp 的交换语义。
    """
    assert isinstance(model, Seepage), f'set_dt_min expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'dt_min', value)


def get_dt_max(model: Seepage):
    """获取允许的最大时间步长（硬约束，模型属性 ``dt_max``，注册键 ``m_dt_max``）。

    建议步长（``get_dt_next`` 取各子过程建议的最小值）大于此值时会被夹到 `dt_max`。

    Args:
        model (Seepage): 要查询的渗流模型实例。

    Returns:
        float: 允许的最大时间步长。若未设置，默认返回 `1.0e10`。

    Note:
        实际通过 `get_attr(model, 'dt_max', default_val=1.0e10)` 获取该值。

    Modified by DeepSeek, 2026-11-19: 补键名，并把"通过 dv_relative 计算"改为
    get_dt_next 的夹取语义。
    """
    assert isinstance(model, Seepage), f'get_dt_max expect Seepage, but got {type(model).__name__}'
    return get_attr(model, key='dt_max', default_val=1.0e10)


def set_dt_max(model: Seepage, value):
    """设置允许的最大时间步长（模型属性 ``dt_max``，注册键 ``m_dt_max``）。

    ⚠️ 本函数**不做数值校验**（不会与 dt_min 比较）；需要自洽请自己保证
    ``dt_min <= dt_max``。

    Args:
        model (Seepage): 要修改的渗流模型实例。
        value (float): 新的最大时间步长。

    Note:
        实际通过 `set_attr(model, 'dt_max', value)` 存储该值。

    Modified by DeepSeek, 2026-11-19: 补键名；删除与实现不符的 Raises ValueError
    （本函数不校验、也不与 dt_min 比较）。
    """
    assert isinstance(model, Seepage), f'set_dt_max expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'dt_max', value)


def get_vis_min(model: Seepage):
    """获取流体粘性的**下限**（模型属性 ``vis_min``，注册键 ``m_vis_min``）。

    默认 1.0e-7 Pa·s；被 ``_fluid.iterate`` 传给 ``update_vis``，内核会把粘性
    夹在 [vis_min, vis_max] 内。


    Args:
        model: Seepage 模型。

    Returns:
        float: 粘性下限 [Pa·s]
    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 键名、默认值与消费方。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    assert isinstance(model, Seepage), f'get_vis_min expect Seepage, but got {type(model).__name__}'
    return get_attr(model, 'vis_min', default_val=1.0e-7)


def set_vis_min(model: Seepage, value):
    """设置流体粘性的**下限**（模型属性 ``vis_min``，注册键 ``m_vis_min``）。

    被 ``_fluid.iterate`` 用于 ``update_vis`` 的 ``min`` 参数。

    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 键名与消费方。
    """
    assert isinstance(model, Seepage), f'set_vis_min expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'vis_min', value)


def get_vis_max(model: Seepage):
    """获取流体粘性的**上限**（模型属性 ``vis_max``，注册键 ``m_vis_max``）。

    默认 1.0e30 Pa·s（固体相通常用这个量级）；被 ``_fluid.iterate`` 传给
    ``update_vis`` 的 ``max`` 参数。


    Args:
        model: Seepage 模型。

    Returns:
        float: 粘性上限 [Pa·s]
    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 键名、默认值与消费方。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    assert isinstance(model, Seepage), f'get_vis_max expect Seepage, but got {type(model).__name__}'
    return get_attr(model, 'vis_max', default_val=1.0e30)


def set_vis_max(model: Seepage, value):
    """设置流体粘性的**上限**（模型属性 ``vis_max``，注册键 ``m_vis_max``）。

    被 ``_fluid.iterate`` 用于 ``update_vis`` 的 ``max`` 参数。

    Modified by DeepSeek, 2026-11-19: 新增 docstring —— 键名与消费方。
    """
    assert isinstance(model, Seepage), f'set_vis_max expect Seepage, but got {type(model).__name__}'
    set_attr(model, 'vis_max', value)


def get_func_opts(model: Seepage, key: str):
    """
    获取模型的迭代参数。
    Args:
        model: 要获取参数的模型
        key: 迭代参数的键

    Returns:
        一个字典，包含模型的迭代参数
    """
    assert isinstance(model, Seepage), f'get_func_opts expect Seepage, but got {type(model).__name__}'
    text = model.get_text(key)
    if len(text) > 1:
        opts = eval(text)
        assert isinstance(opts, dict)
        return opts
    else:
        return {}


def set_func_opts(model: Seepage, key: str, **opts):
    """
    设置模型的迭代参数。
    Args:
        model: 要设置参数的模型
        key: 迭代参数的键
        **opts: 迭代的参数，会被设置到模型的key文本中.

    Returns:
        None
    """
    assert isinstance(model, Seepage), f'set_func_opts expect Seepage, but got {type(model).__name__}'
    model.set_text(key, str(opts) if len(opts) > 0 else '')


def add_func_opts(model: Seepage, key: str, **opts):
    """
    添加迭代的参数到模型中。
    Args:
        model: 要添加参数的模型
        key: 迭代参数的键
        **opts: 迭代的参数，会被添加到模型的key文本中.

    Returns:
        None
    """
    assert isinstance(model, Seepage), f'add_func_opts expect Seepage, but got {type(model).__name__}'
    new_opts = {**get_func_opts(model, key), **opts}
    set_func_opts(model, key, **new_opts)


@clock
def iterate_flow(*local_opts, pool=None, **global_opts):
    """
    保持当前所有的流体性质不变，迭代模型的流动状态。如果给定pool，则尝试并行执行。

    实现说明：``flow_sol_ty::iterate``
    （Python 的 ``FlowSol.iterate``）。本函数只负责按 tag/选项组装参数、把结果写回
    Cell 的 ``pre`` 属性并提交 ``dt_next`` 建议。

    Args:
        *local_opts: 每个模型一个参数：``Seepage`` 或 ``dict(model=..., **选项)``。
        pool: 线程池；多个模型时并行。
        **global_opts: 额外选项（``cfl`` / ``dt`` / ``disable_flow`` / ``check_dt`` /
            ``recommend_dt`` / ``fa_s`` / ``fa_q`` / ``fa_k`` / ``ca_p`` 等），
            优先级低于每个模型自己的设置。

    Returns:
        None

    Notes:
        默认的 Face 属性ID（可在 ``model.temps['flow_opt']`` 里覆盖）：

        - ``fa_s = model.get_face_key('area')`` —— 横截面积，惯性项的"受力面积"；
        - ``fa_q = model.get_face_key('rate')`` —— 面内体积流量 q；
        - ``fa_k = model.get_face_key('inertia')`` —— 惯性系数 k。

        注意 ``get_face_key`` **不注册**：键没注册时返回 None，``FlowSol.iterate``
        会把它换成 1e9（>= ``ZML_ATTR_NMAX``），于是走静态分支。
        内核的 ``iterate_auto`` 只有在**三个ID都有效**（< ``ZML_ATTR_NMAX``）时才走
        "动态（含惯性）"分支，否则退化为静态达西分支。因此：

        - 模型里没有 ``rate`` / ``inertia`` 键 ⇒ 不启用惯性（``tfc.create`` 默认如此）；
        - 三者齐备 ⇒ 每步用 ``area`` 算受力、``inertia`` 算动量，并把新的
          ``dv/dt`` 写回 ``rate``（它既是初值也是结果）。
        - ⚠️ “ID 有效”只表示走动态分支，不保证每条 Face 都有这三个属性；缺值时
          内核读到哨兵后按 clamp 处理（area→1e10、rate→0、inertia→1e-30），
          不报错但结果无意义。

        另外 ``ca_p`` 默认走 ``model.reg_cell_key('pre')``：流动结束后把压力写回
        Cell 的 ``pre`` **属性**（不是 ``cell.pre`` 这个按孔隙弹性算出的值）。

        ⚠️ ``fa_s`` 里的 s 是"横截面积"（``area``），不是"惯性系数"（那是 ``fa_k``）。
        详见 ``FlowSol.iterate`` 的 Notes。

        控制开关（模型 tag）：``disable_flow`` → 整段跳过；``check_dt`` → 决定 cfl 是否
        传给内核；``recommend_dt`` → 是否在迭代后提交 ``dt_next`` 建议。

    Modified by DeepSeek, 2026-11-19: 补 Notes —— 三个默认 Face 键、内核的动态/静态
    判定，以及 rate 既作初值又作结果；另补 ``ca_p`` 默认写 Cell 的 ``pre`` 属性；
    补 disable_flow / check_dt / recommend_dt 三个 tag 开关。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— get_face_key 未注册返回 None
    （进而退化为静态分支），以及“ID 有效”不等于“每条 Face 都有属性值”的 clamp 行为。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。

    Modified by DeepSeek, 2026-11-20: 补实现说明。
    """
    if len(local_opts) <= 1:  # 仅有一个任务，则直接执行，不使用线程池
        pool = None

    key_opt = 'flow_opt'
    models = []  # 所有的模型

    for local_opt in local_opts:
        # 解析出model
        if isinstance(local_opt, dict):
            model = local_opt.pop('model', None)
            assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        else:
            assert isinstance(local_opt, Seepage)
            model = local_opt
            local_opt = {}

        # 记录模型
        models.append(model)

        # 获得内部定义的选项
        inner_opts = get_func_opts(model, key_opt)

        # 默认选项
        default_opts = dict(
            disable_flow=model.has_tag('disable_flow'),
            check_dt=model.has_tag('check_dt'),
            recommend_dt=model.has_tag('recommend_dt'),  # 在流动迭代之后，添加建议的dt，对于自动步长管理很关键
            dt=get_dt(model),
            fa_s=model.get_face_key('area'),
            fa_q=model.get_face_key('rate'),
            fa_k=model.get_face_key('inertia'),
        )

        # 所有用来迭代的选项
        opts = merge_opts(default_opts, inner_opts, global_opts, local_opt)

        # 确定cfl
        cfl = opts.get('cfl')
        if cfl is None:
            cfl = opts.get('dv_rela')
        if cfl is None:
            cfl = get_flow_cfl(model)
        assert cfl is not None
        opts['cfl'] = cfl  # 将cfl写入opts，后续使用

        # 准备其它参数
        if opts.get('ca_p') is None:
            opts['ca_p'] = model.reg_cell_key('pre')

        if opts['disable_flow']:
            model.temps[key_opt] = None
            continue

        sol = model.get_flow_sol()
        assert isinstance(sol, Seepage.FlowSol)

        # 备份参数，后续使用
        opts['result'] = sol.get_report()
        model.temps[key_opt] = opts

        sol.iterate(
            model, dt=opts['dt'],
            fa_s=opts['fa_s'],
            fa_q=opts['fa_q'],
            fa_k=opts['fa_k'],
            ca_p=opts['ca_p'],
            solver=opts.get('solver'),
            cfl=opts['cfl'] if opts['check_dt'] else None,
            pool=pool, report=opts['result']
        )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕

    # 将报告转化为dict，以及一切其它的操作
    for model in models:
        assert isinstance(model, Seepage)

        # 设置缺省值
        set_attr(model, 'flow_real_dt', -1)

        opts = model.temps.get(key_opt)
        if opts is None:
            continue

        assert isinstance(opts, dict)
        result = opts.get('result')
        assert isinstance(result, Map)
        result = result.to_dict()
        real_dt: Optional[float] = result.get('dt')
        if real_dt is None:
            continue

        set_attr(model, 'flow_real_dt', real_dt)  # 实际向前迭代的dt. 如果check_dt的时候，这个值可能和给定的dt不同.

        if opts['recommend_dt']:  # 建议新的dt.
            target_cfl = opts['cfl']
            if 0 < target_cfl < 1.0e3:
                real_cfl: Optional[float] = result.get('cfl')
                assert real_cfl is not None
                dt_next = calc_recommended_dt(prev_dt=real_dt, prev_cfl=real_cfl, target_cfl=target_cfl)
                add_dt_next(model, dt=dt_next, desc="flow")


@clock
def iterate_thermal(*local_opts, pool=None, **global_opts):
    """
    对于多个模型，并行地更新模型的温度场。

    实现说明：``thermal_sol_ty::iterate``
    （Python 的 ``ThermalSol.iterate``）。本函数按 tag/选项组装参数、把温度写回
    Cell 的 ``temperature`` 属性。

    Args:
        *local_opts: 每个模型一个参数：``Seepage`` 或 ``dict(model=..., **选项)``。
        pool: 线程池；多个模型时并行。
        **global_opts: 额外选项（``dt`` / ``cfl`` / ``ca_t`` / ``ca_mc`` / ``fa_g`` 等），
            优先级低于每个模型自己的设置。

    Returns:
        None

    Notes:
        默认的 Face 属性ID（可在 ``model.temps['thermal_opt']`` 里覆盖）：

        - ``ca_t = model.get_cell_key('temperature')`` —— Cell 温度 [K]（前缀 ``n_``）；
        - ``ca_mc = model.get_cell_key('mc')`` —— Cell 热容 [J/K]（= ``vol*denc``）；
        - ``fa_g = model.get_face_key('g_heat')`` —— Face 的**导热通量**（W/K），
          ``dH = g_heat * dT``。

        控制开关（模型 tag）：``disable_ther`` → 整段跳过；``check_dt`` / ``recommend_dt``
        同 ``iterate_flow``。

        ``g_heat`` 由 ``tfc.set_face(heat_cond=...)`` 按
        ``area * heat_cond / length`` 写入（``tfc.create`` / ``set_model`` 默认
        ``heat_cond=1.0``，所以通常都有）。``g_heat`` 键**未注册**时
        ``get_face_key`` 返回 None，``ThermalSol.iterate`` 会直接返回 None
        （不报错、不迭代）；``dt <= 0`` 或 ``ca_t`` / ``ca_mc`` 为 None 时同样跳过。

        ⚠️ 别和 Cell 的同名 ``g_heat`` 混：Cell 那个是流体-固体换热系数，
        由 ``Seepage.exchange_heat(ca_g=...)`` 消费，不是这里用的导热通量。

    Modified by DeepSeek, 2026-11-19: 补 Notes —— 默认读 Cell 的 temperature / mc
    与 Face 的 g_heat、缺失时静默不迭代，并区分 Cell 的同名 g_heat；补
    disable_ther / check_dt / recommend_dt 三个 tag 开关。

    Modified by DeepSeek, 2026-11-19: 复核修正 —— 缺的是 g_heat 键（get_face_key
    返回 None），并补 dt<=0 / ca_t / ca_mc 为 None 的跳过条件。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。

    Modified by DeepSeek, 2026-11-20: 补实现说明。
    """
    if len(local_opts) <= 1:  # 仅有一个任务，则直接执行，不使用线程池
        pool = None

    key_opt = 'thermal_opt'
    models = []  # 所有的模型

    for local_opt in local_opts:  # 执行检查
        # 解析出model
        if isinstance(local_opt, dict):
            model = local_opt.pop('model', None)
            assert isinstance(model, Seepage), f'The model is not Seepage. model = {model}'
        else:
            assert isinstance(local_opt, Seepage)
            model = local_opt
            local_opt = {}

        # 记录模型
        models.append(model)

        # 获得内部定义的选项
        inner_opts = get_func_opts(model, key_opt)

        # 默认选项
        default_opts = dict(
            disable_ther=model.has_tag('disable_ther'),
            check_dt=model.has_tag('check_dt'),
            recommend_dt=model.has_tag('recommend_dt'),  # 在传热迭代之后，添加建议的dt，对于自动步长管理很关键
            dt=get_dt(model),
            ca_t=model.get_cell_key('temperature'),
            ca_mc=model.get_cell_key('mc'),
            fa_g=model.get_face_key('g_heat'),
        )

        # 所有用来迭代的选项
        opts = merge_opts(default_opts, inner_opts, global_opts, local_opt)

        # 确定cfl
        cfl = opts.get('cfl')
        if cfl is None:
            cfl = opts.get('dv_rela')
        if cfl is None:
            cfl = get_thermal_cfl(model)
        assert cfl is not None
        opts['cfl'] = cfl  # 将cfl写入opts，后续使用

        # 检查是否主动声明禁止迭代流场
        if opts['disable_ther']:
            model.temps[key_opt] = None
            continue

        # 准备求解器
        sol = model.get_thermal_sol()
        assert isinstance(sol, Seepage.ThermalSol)

        # 备份参数，后续使用
        opts['result'] = sol.get_report()
        model.temps[key_opt] = opts

        sol.iterate(
            model, dt=opts['dt'],
            pool=pool,
            report=opts['result'],
            ca_t=opts['ca_t'],
            ca_mc=opts['ca_mc'],
            fa_g=opts['fa_g'],
            solver=opts.get('solver'),
            cfl=opts['cfl'] if opts['check_dt'] else None,
        )

    if isinstance(pool, ThreadPool):
        pool.sync()  # 等待放入pool中的任务执行完毕

    # 将报告转化为dict
    for model in models:
        assert isinstance(model, Seepage)

        opts = model.temps[key_opt]
        if opts is None:
            continue

        assert isinstance(opts, dict)
        result = opts.get('result')
        assert isinstance(result, Map)
        result = result.to_dict()
        real_dt: Optional[float] = result.get('dt')
        if real_dt is None:
            continue

        if opts['recommend_dt']:  # 建议新的dt.
            target_cfl = opts['cfl']  # 设置的目标值
            if 0 < target_cfl < 1.0e3:
                real_cfl: Optional[float] = result.get('cfl')
                assert real_cfl is not None
                dt_next = calc_recommended_dt(prev_dt=real_dt, prev_cfl=real_cfl, target_cfl=target_cfl)
                add_dt_next(model, dt=dt_next, desc="thermal")


class FloatBuffer:
    """
    准备一个数据的缓冲区

    Attributes:
        data (Vector | None): 存储数据的 Vector 对象，如果没有则为 None。
        pointer (ctypes.c_void_p): 指向数据的指针。

    Args:
        value (Vector | array-like | ctypes.c_void_p | None):
            输入的数据，可以是 Vector 对象、数组、指针或者 None。
        is_input (bool | None): 指示数据是否为输入数据，
            当 value 为 None 时必须提供。
        length (int | None): 数据的长度，当 value 为 None 时必须提供。

    Raises:
        AssertionError:
            - 当 value 为 None 时，is_input 或 length 未提供，
                或者 is_input 为 True。
            - 当 value 为 Vector 时，is_input 或 length 未提供，
                或者 is_input 为 True 但 Vector 的大小不等于 length。
            - 当 value 为数组时，is_input 或 length 未提供，
                或者 is_input 为 True 但数组长度不等于 length，或者 is_input 为 False。
            - 当 value 为其他类型时，不是指针类型。
    """

    def __init__(self, value, is_input=None, length=None):
        """
        Args:
            value: Vector / 数组 / ctypes 指针 / None（None 时按 length 新分配）。
            is_input: 是否作为输入。
            length: 数据长度（元素个数）。

        （完整约束见类文档的 Args / Raises）

        Modified by DeepSeek, 2026-11-20: 补 Args（此前无）。
        """
        self.data = None
        self.pointer = None

        # 设置数据
        if value is None:
            assert is_input is not None and length is not None
            assert not is_input  # 此时，只能用于输出
            self.data = Vector(size=length)
            self.pointer = ctypes.cast(self.data.pointer, c_void_p)
            return
        elif isinstance(value, Vector):
            assert is_input is not None and length is not None
            if is_input:
                assert value.size == length
            else:
                value.size = length  # 输出，所以可以重新设置长度
            self.data = value
            self.pointer = ctypes.cast(self.data.pointer, c_void_p)
            return
        elif is_array(value):
            assert is_input is not None and length is not None
            if is_input:
                assert len(value) == length
                self.data = Vector(value=value)
                self.pointer = ctypes.cast(self.data.pointer, c_void_p)
                return
            else:
                # 作为输出，这并非一个可以接受的类型
                assert False
        else:
            # 此时，必须确保value已经是指针类型了
            self.data = None
            self.pointer = ctypes.cast(value, c_void_p)
            return


def get_face_gradient(model: Seepage, ca, fa=None):
    """
    根据cell中心位置的属性的值来计算各个face位置的梯度.
        (c1 - c0) / dist
    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        ca (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示单元格中心位置的属性值。可以是指针或者 Vector 对象。
        fa (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示面位置的梯度结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个面位置梯度结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `ca` 长度必须等于模型的单元格数量。
        输出的 `fa` 长度必须等于模型的面数量。
    """
    assert isinstance(model, Seepage), f'get_face_gradient expect Seepage, but got {type(model).__name__}'
    ca = FloatBuffer(value=ca, is_input=True, length=model.cell_number)
    fa = FloatBuffer(value=fa, is_input=False, length=model.face_number)
    model.get_face_gradient(buf=fa.pointer, ca=ca.pointer)
    return fa.data


def get_face_diff(model: Seepage, ca, fa=None):
    """
    根据单元格中心位置的属性值计算各个面位置的差异。计算公式为 c1 - c0。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        ca (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示单元格中心位置的属性值。可以是指针或者 Vector 对象。
        fa (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示面位置的差异结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个面位置差异结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `ca` 长度必须等于模型的单元格数量。
        输出的 `fa` 长度必须等于模型的面数量。
    """
    assert isinstance(model, Seepage), f'get_face_diff expect Seepage, but got {type(model).__name__}'
    ca = FloatBuffer(value=ca, is_input=True, length=model.cell_number)
    fa = FloatBuffer(value=fa, is_input=False, length=model.face_number)
    model.get_face_diff(buf=fa.pointer, ca=ca.pointer)
    return fa.data


def get_face_sum(model: Seepage, ca, fa=None):
    """
    根据单元格中心位置的属性值计算各个面位置的和。计算公式为 c1 + c0。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        ca (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示单元格中心位置的属性值。可以是指针或者 Vector 对象。
        fa (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示面位置的和结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个面位置和结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `ca` 长度必须等于模型的单元格数量。
        输出的 `fa` 长度必须等于模型的面数量。
    """
    assert isinstance(model, Seepage), f'get_face_sum expect Seepage, but got {type(model).__name__}'
    ca = FloatBuffer(value=ca, is_input=True, length=model.cell_number)
    fa = FloatBuffer(value=fa, is_input=False, length=model.face_number)
    model.get_face_sum(buf=fa.pointer, ca=ca.pointer)
    return fa.data


def get_face_average(model: Seepage, ca, fa=None):
    """
    根据cell中心位置的属性的值来计算各个face位置的平均值。计算公式为 (c1 + c0) / 2。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        ca (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示单元格中心位置的属性值。可以是指针或者 Vector 对象。
        fa (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示面位置的平均值结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个面位置平均值结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `ca` 长度必须等于模型的单元格数量。
        输出的 `fa` 长度必须等于模型的面数量。
    """
    assert isinstance(model, Seepage), f'get_face_average expect Seepage, but got {type(model).__name__}'
    ca = FloatBuffer(value=ca, is_input=True, length=model.cell_number)
    fa = FloatBuffer(value=fa, is_input=False, length=model.face_number)
    model.get_face_average(buf=fa.pointer, ca=ca.pointer)
    return fa.data


def get_face_left(model: Seepage, ca, fa=None):
    """
    根据单元格中心位置的属性值计算各个面位置的左侧值。计算公式为 c0。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        ca (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示单元格中心位置的属性值。可以是指针或者 Vector 对象。
        fa (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示面位置的左侧值结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个面位置左侧值结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `ca` 长度必须等于模型的单元格数量。
        输出的 `fa` 长度必须等于模型的面数量。
    """
    assert isinstance(model, Seepage), f'get_face_left expect Seepage, but got {type(model).__name__}'
    ca = FloatBuffer(value=ca, is_input=True, length=model.cell_number)
    fa = FloatBuffer(value=fa, is_input=False, length=model.face_number)
    model.get_face_left(buf=fa.pointer, ca=ca.pointer)
    return fa.data


def get_face_right(model: Seepage, ca, fa=None):
    """
    根据单元格中心位置的属性值计算各个面位置的右侧值。计算公式为 c1。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        ca (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示单元格中心位置的属性值。可以是指针或者 Vector 对象。
        fa (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示面位置的右侧值结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个面位置右侧值结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `ca` 长度必须等于模型的单元格数量。
        输出的 `fa` 长度必须等于模型的面数量。
    """
    assert isinstance(model, Seepage), f'get_face_right expect Seepage, but got {type(model).__name__}'
    ca = FloatBuffer(value=ca, is_input=True, length=model.cell_number)
    fa = FloatBuffer(value=fa, is_input=False, length=model.face_number)
    model.get_face_right(buf=fa.pointer, ca=ca.pointer)
    return fa.data


def get_cell_average(model: Seepage, fa, ca=None):
    """
    根据面位置的属性值计算各个单元格中心位置的平均值。计算公式为 (f0 + f1 + .. Fn) / N。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        fa (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示面位置的属性值。可以是指针或者 Vector 对象。
        ca (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示单元格中心位置的平均值结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个单元格中心位置平均值结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `fa` 长度必须等于模型的面数量。
        输出的 `ca` 长度必须等于模型的单元格数量。
    """
    assert isinstance(model, Seepage), f'get_cell_average expect Seepage, but got {type(model).__name__}'
    fa = FloatBuffer(value=fa, is_input=True, length=model.face_number)
    ca = FloatBuffer(value=ca, is_input=False, length=model.cell_number)
    model.get_cell_average(fa=fa.pointer, buf=ca.pointer)
    return ca.data


def get_cell_max(model: Seepage, fa, ca=None):
    """
    根据面位置的属性值计算各个单元格中心位置的最大值。

    Args:
        model (Seepage): 渗流模型对象，用于获取单元格数量和面数量等信息。
        fa (Union[ctypes.c_void_p, Vector]): 输入参数，
            表示面位置的属性值。可以是指针或者 Vector 对象。
        ca (Optional[Union[ctypes.c_void_p, Vector]]): 输出参数，
            表示单元格中心位置的最大值结果。可以是指针或者 Vector 对象，默认为 None。

    Returns:
        Vector: 包含各个单元格中心位置最大值结果的 Vector 对象。

    Notes:
        该函数会调用 `FloatBuffer` 类来处理输入和输出数据。
        输入的 `fa` 长度必须等于模型的面数量。
        输出的 `ca` 长度必须等于模型的单元格数量。
    """
    assert isinstance(model, Seepage), f'get_cell_max expect Seepage, but got {type(model).__name__}'
    fa = FloatBuffer(value=fa, is_input=True, length=model.face_number)
    ca = FloatBuffer(value=ca, is_input=False, length=model.cell_number)
    model.get_cell_max(fa=fa.pointer, buf=ca.pointer)
    return ca.data


def set_text(model: Seepage, **kwargs):
    """
    设置模型中的文本属性。

    Args:
        model: 渗流模型对象，用于设置文本属性。
        **kwargs: 关键字参数，每个参数表示一个文本属性，键为属性名，值为属性值。

    Returns:
        None

    """
    assert isinstance(model, Seepage), f'set_text expect Seepage, but got {type(model).__name__}'
    for key, text in kwargs.items():
        model.set_text(key=key, text=text)


def __list(fluid_def: FluDef):
    """
    递归列出流体定义中的所有组分。

    Args:
        fluid_def (FluDef): 流体定义对象。

    Returns:
        dict: 包含所有组分属性的字典
    """
    data = {}
    for i in range(fluid_def.component_number):
        c = fluid_def.get_component(i)
        assert isinstance(c, FluDef)
        name = c.name
        data[name if len(name) > 0 else f'<{i}>'] = __list(c)
    return data


def list_fludefs(model):
    """
    列出模型中流体的定义。

    Args:
        model: 渗流模型对象，用于获取流体定义。

    Returns:
        dict: 包含所有流体定义的字典，键为流体名，值为该流体的组分属性字典。
    """
    assert isinstance(model, Seepage), f'list_fludefs expect Seepage, but got {type(model).__name__}'
    data = {}
    for i in range(model.fludef_number):
        name = model.get_fludef(i).name
        data[f'{name}' if len(name) > 0 else f'<{i}>'] = __list(
            model.get_fludef(i))
    return data


def seepage2txt(path=None, processes=None):
    """
    将seepage文件转化为txt （注意，文件必须存储在models中）
    Args:
        path: 要转换的文件路径，默认当前目录
        processes: 并行进程数，默认None

    Returns:
        None
    """
    from zmlx.algs.fsys import change_fmt
    if path is None:
        path = os.getcwd()
    change_fmt(
        path=path, ext='.txt', keywords=['.seepage', 'models'],
        keep_file=False, create_data=Seepage,
        processes=processes)


def txt2seepage(path=None, processes=None):
    """
    把 ``models/`` 目录下的 ``.txt`` 模型文件批量转成 ``.seepage``。

    Args:
        path: 工作目录；None 表示当前目录。
        processes: 并行进程数；None 表示串行。

    Returns:
        None（就地生成文件；原 ``.txt`` 是否保留由底层 ``change_fmt`` 决定）

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 36 字）。
    """
    from zmlx.algs.fsys import change_fmt
    if path is None:
        path = os.getcwd()
    change_fmt(
        path=path, ext='.seepage', keywords=['.txt', 'models'],
        keep_file=False, create_data=Seepage,
        processes=processes)


def _get_names(fluid_def: FluDef):
    """
    返回给定流体定义的所有的组分的名字 (since 2024-7-25)
    Args:
        fluid_def: 流体定义

    Returns:
        如果f_def没有组分，则返回f_def的名字；否则，将所有组分的名字作为list返回
    """
    if fluid_def.component_number == 0:
        return fluid_def.name
    else:
        names = []
        for idx in range(fluid_def.component_number):
            c = fluid_def.get_component(idx)
            assert isinstance(c, FluDef)
            names.append(_get_names(c))
        return names


def _flatten_comp(name):
    """
    用在list_comp中，去除组分的结构

    Args:
        name: 组分的名字，可以是字符串或列表

    Returns:
        一个列表，包含所有组分的名字，去除了嵌套结构
        如果输入的是字符串，则直接返回一个包含该字符串的列表；
        如果输入的是列表，则遍历该列表，递归地展开所有嵌套的子列表，并将结果合并成一个平面列表。
    """
    if isinstance(name, str):
        return [name]
    else:
        assert isinstance(name, list)
        temp = []
        for item in name:
            temp = temp + _flatten_comp(item)
        return temp


def list_comp(model: Seepage, keep_structure=True):
    """
    列出所有组分的名字 (since 2024-7-25)
    Args:
        keep_structure: 返回的结构是否保持流体的结构 (since 2024-7-25)
        model: 需要列出组分的模型

    Returns:
        所有组分的名字作为list返回(注意，会维持流体和组分的组成结构)
    """
    assert isinstance(model, Seepage), f'list_comp expect Seepage, but got {type(model).__name__}'
    names = []
    for idx in range(model.fludef_number):
        names.append(_get_names(model.get_fludef(idx)))
    if keep_structure:
        return names
    else:
        return _flatten_comp(names)


def _list_comp_ids(fluid_def: FluDef):
    """
    用在list_comp_ids中，列出组分中具有子组分的id (since 2024-7-25)
    """
    if fluid_def.component_number == 0:
        return [[]]
    result = []
    for idx in range(fluid_def.component_number):
        c = fluid_def.get_component(idx)
        assert isinstance(c, FluDef)
        ids = _list_comp_ids(c)
        for item in ids:
            result.append([idx] + item)
    return result


def list_comp_ids(model: Seepage):
    """
    列出模型里所有流体的「ID 路径」（每一项是 list，可含组分下标）。

    Args:
        model: Seepage 模型。

    Returns:
        list[list[int]]: 每一项形如 ``[fid]`` 或 ``[fid, comp]``，可直接喂给
        :func:`as_numpy` 的 ``fluids(*item)``

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 47 字）。
    """
    assert isinstance(model, Seepage), f'list_comp_ids expect Seepage, but got {type(model).__name__}'
    result = []
    for idx in range(model.fludef_number):
        ids = _list_comp_ids(model.get_fludef(idx))
        for item in ids:
            result.append([idx] + item)
    return result


def get_cell_mask(model: Seepage, xr=None, yr=None, zr=None):
    """
    返回给定坐标范围内的cell的index。主要用来辅助绘图。since 2024-6-12

    Args:
        model: Seepage 模型对象
        xr: x 坐标范围（可选）
        yr: y 坐标范围（可选）
        zr: z 坐标范围（可选）

    Returns:
        一个列表，包含给定坐标范围内的单元格索引
        如果 xr、yr 或 zr 为 None，则表示该方向上没有限制
    """
    assert isinstance(model, Seepage), f'get_cell_mask expect Seepage, but got {type(model).__name__}'

    def get_(v, r):
        """
        辅助函数，用于判断每个坐标是否在给定范围内

        Args:
            v: 坐标值列表
            r: 坐标范围（可选）

        Returns:
            一个列表，包含每个坐标是否在给定范围内的布尔值

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if r is None:
            return [True] * len(v)  # 此时为所有
        else:
            return [r[0] <= v[i] <= r[1] for i in range(len(v))]

    # 三个方向分别的mask
    x_mask = get_(as_numpy(model).cells.x, xr)
    y_mask = get_(as_numpy(model).cells.y, yr)
    z_mask = get_(as_numpy(model).cells.z, zr)

    # 返回结果
    return [x_mask[i] and y_mask[i] and z_mask[i] for i in range(len(x_mask))]


def get_cell_pos(model: Seepage, dim, mask=None, shape=None):
    """
    返回cell的位置向量

    Args:
        model: Seepage 模型对象
        dim: 维度索引（0, 1, 2 分别对应 x, y, z 维度）
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含给定维度上单元格的位置向量
        如果 mask 为 None，则返回所有单元格的位置向量；否则，返回掩码指定的单元格的位置向量
    """
    assert isinstance(model, Seepage), f'get_cell_pos expect Seepage, but got {type(model).__name__}'
    assert 0 <= dim < 3, 'dim must be 0, 1, or 2'
    v = as_numpy(model).cells.get(-(dim + 1))
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


def get_x(model: Seepage, mask=None, shape=None):
    """
    返回模型中单元格的x坐标。

    Args:
        model: Seepage 模型对象
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含模型中所有单元格的x坐标。
        如果提供了掩码，则返回掩码指定的单元格的x坐标。
    """
    assert isinstance(model, Seepage), f'get_x expect Seepage, but got {type(model).__name__}'
    return get_cell_pos(model, dim=0, mask=mask, shape=shape)


def get_y(model: Seepage, mask=None, shape=None):
    """
    返回模型中单元格的y坐标。

    Args:
        model: Seepage 模型对象
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含模型中所有单元格的y坐标。
        如果提供了掩码，则返回掩码指定的单元格的y坐标。
    """
    assert isinstance(model, Seepage), f'get_y expect Seepage, but got {type(model).__name__}'
    return get_cell_pos(model, dim=1, mask=mask, shape=shape)


def get_z(model: Seepage, mask=None, shape=None):
    """
    返回模型中单元格的z坐标。

    Args:
        model: Seepage 模型对象
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含模型中所有单元格的z坐标。
        如果提供了掩码，则返回掩码指定的单元格的z坐标。
    """
    assert isinstance(model, Seepage), f'get_z expect Seepage, but got {type(model).__name__}'
    return get_cell_pos(model, dim=2, mask=mask, shape=shape)


def get_cell_pre(model: Seepage, mask=None, shape=None):
    """
    返回模型中单元格的压力值。

    Args:
        model: Seepage 模型对象
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度
    Returns:
        一个 numpy 数组，包含模型中所有单元格的压力值。
        如果提供了掩码，则返回掩码指定的单元格的压力值。
    """
    assert isinstance(model, Seepage), f'get_cell_pre expect Seepage, but got {type(model).__name__}'
    v = as_numpy(model).cells.pre
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


get_p = get_cell_pre


def get_cell_temp(model: Seepage, mask=None, shape=None):
    """
    返回模型中单元格的温度值。

    Args:
        model: Seepage 模型对象
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度
    Returns:
        一个 numpy 数组，包含模型中所有单元格的温度值。
        如果提供了掩码，则返回掩码指定的单元格的温度值。
    """
    assert isinstance(model, Seepage), f'get_cell_temp expect Seepage, but got {type(model).__name__}'
    v = as_numpy(model).cells.get(model.get_cell_key('temperature'))
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


get_t = get_cell_temp


def get_cell_fv(model: Seepage, fid=None, mask=None, shape=None):
    """
    返回模型中单元格的流体体积。

    Args:
        model: Seepage 模型对象
        fid: 流体 ID（可选），如果未提供，则返回所有流体的总体积
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度
    Returns:
        一个 numpy 数组，包含模型中所有单元格的流体体积。
        如果提供了流体 ID，则返回该流体在所有单元格中的体积。
        如果提供了掩码，则返回掩码指定的单元格的流体体积。
    """
    assert isinstance(model, Seepage), f'get_cell_fv expect Seepage, but got {type(model).__name__}'
    if fid is None:
        v = as_numpy(model).cells.fluid_vol
    else:
        if isinstance(fid, str):
            fid = model.find_fludef(name=fid)
            assert fid is not None
        if not is_array(fid):
            fid = [fid]
        v = as_numpy(model).fluids(*fid).vol
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


get_v = get_cell_fv


def get_cell_fm(model: Seepage, fid=None, mask=None, shape=None):
    """
    返回模型中单元格的流体质量。
    Args:
        model: Seepage 模型对象
        fid: 流体 ID（可选），如果未提供，则返回所有流体的总质量
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度
    Returns:
        一个 numpy 数组，包含模型中所有单元格的流体质量。
        如果提供了流体 ID，则返回该流体在所有单元格中的质量。
        如果提供了掩码，则返回掩码指定的单元格的流体质量。
    """
    assert isinstance(model, Seepage), f'get_cell_fm expect Seepage, but got {type(model).__name__}'
    if fid is None:
        v = as_numpy(model).cells.fluid_mass
    else:
        if isinstance(fid, str):
            fid = model.find_fludef(name=fid)
            assert fid is not None
        if not is_array(fid):
            fid = [fid]
        v = as_numpy(model).fluids(*fid).mass
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


get_m = get_cell_fm


def get_cell_fc(model: Seepage, sol, liq, mask=None, shape=None):
    """
    返回模型中单元格的流体质量浓度。
    Args:
        model: Seepage 模型对象
        sol: 溶质ID
        liq: 溶液ID
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度
    """
    assert np is not None, 'numpy is not imported'
    v0 = get_cell_fm(model, fid=sol, mask=mask, shape=shape)
    v1 = get_cell_fm(model, fid=liq, mask=mask, shape=shape)
    return v0 / np.maximum(1.0e-10, v1)


get_c = get_cell_fc


def get_ca(model: Seepage, ca, mask=None, shape=None):
    """
    返回cell的属性

    Args:
        model: Seepage 模型对象
        ca: 单元格属性索引（例如 CellAttrs.temperature）
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含给定维度上单元格的属性值
        如果 mask 为 None，则返回所有单元格的属性值；否则，返回掩码指定的单元格的属性值
    """
    assert isinstance(model, Seepage), f'get_ca expect Seepage, but got {type(model).__name__}'
    v = as_numpy(model).cells.get(ca)
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


def get_den(model: Seepage, fid, mask=None, shape=None):
    """
    返回模型中单元格的流体密度。

    Args:
        model: Seepage 模型对象
        fid: 流体 ID（可选），如果未提供，则返回所有流体的总密度
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含模型中所有单元格的流体密度。
        如果提供了流体 ID，则返回该流体在所有单元格中的密度。
        如果提供了掩码，则返回掩码指定的单元格的流体密度。
    """
    assert isinstance(model, Seepage), f'get_den expect Seepage, but got {type(model).__name__}'
    if isinstance(fid, str):
        fid = model.find_fludef(name=fid)
        assert fid is not None
    if not is_array(fid):
        fid = [fid]
    v = as_numpy(model).fluids(*fid).den
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


def set_fa(model: Seepage, fid, fa, value):
    """
    设置模型中单元格的流体属性值。

    Args:
        model: Seepage 模型对象
        fid: 流体 ID（可选），如果未提供，则设置所有流体的总属性值
        fa: 流体属性索引（例如 FluidAttrs.density）
        value: 要设置的属性值
    """
    assert isinstance(model, Seepage), f'set_fa expect Seepage, but got {type(model).__name__}'
    if isinstance(fid, str):
        fid = model.find_fludef(name=fid)
        assert fid is not None
    if not is_array(fid):
        fid = [fid]
    as_numpy(model).fluids(*fid).set(fa, value)


def get_fa(model: Seepage, fid, fa, mask=None, shape=None):
    """
    返回模型中单元格的流体属性值。

    Args:
        model: Seepage 模型对象
        fid: 流体 ID（可选），如果未提供，则返回所有流体的总属性值
        fa: 流体属性索引（例如 FluidAttrs.density）
        mask: 可选的掩码，用于筛选特定的单元格
        shape: 可选的形状，用于将结果重新整形为指定的维度

    Returns:
        一个 numpy 数组，包含模型中所有单元格的流体属性值。
        如果提供了流体 ID，则返回该流体在所有单元格中的属性值。
        如果提供了掩码，则返回掩码指定的单元格的流体属性值。
    """
    assert isinstance(model, Seepage), f'get_fa expect Seepage, but got {type(model).__name__}'
    if isinstance(fid, str):
        fid = model.find_fludef(name=fid)
    if not is_array(fid):
        fid = [fid]
    v = as_numpy(model).fluids(*fid).get(fa)
    res = v if mask is None else v[mask]
    if shape is not None:
        assert np is not None
        res = np.reshape(res, shape)
    return res


def _pop_sat(name, table: dict):
    """
    从饱和度表中获取指定流体或流体组分的饱和度值。
    Args:
        name: 流体或流体组分的名称，可以是字符串或列表。
        table: 饱和度表，一个字典，其中键是流体或流体组分的名称，值是对应的饱和度值。

    Returns:
        如果 name 是字符串，则返回该流体的饱和度值；如果 name 是列表，
        则返回一个列表，包含每个流体组分的饱和度值。
    Notes:
        如果指定的流体或流体组分名称不在饱和度表中，则返回默认值 0.0。
        该函数首先检查 name 是否为字符串。如果是字符串，它会验证名称是否为空，
        并从饱和度表中获取相应的饱和度值。如果 name 不在表中，它会返回默认值 0.0。
        如果 name 是列表，函数会遍历列表中的每个元素，递归调用 _pop_sat
        函数获取每个流体组分的饱和度值，并将这些值收集到一个列表中返回。

    Modified by DeepSeek, 2026-11-27: 空名字从 assert 改为 ValueError，消息说明
    「每个 FluDef 都要给 name」；assert 在 python -O 下会被剥掉，等于不校验。
    """
    if isinstance(name, str):
        if len(name) == 0:
            raise ValueError(
                '有 FluDef 没有设置 name（name 是空字符串）。按名字给 s 时，每个 FluDef '
                "都必须有名字，例如 create_h2o(name='h2o')、create_ch4(name='ch4')。")
        return table.pop(name, 0.0)
    else:
        values = []
        for item in name:
            values.append(_pop_sat(item, table))
        return values


def get_sat(names, table: Dict[str, float]):
    """
    返回各个组分的饱和度数值
    Args:
        names: 组分的名字列表
        table: 饱和度表

    Returns:
        各个组分的饱和度（维持和name相同的结构，默认为0）
    Notes:
        如果指定的流体或流体组分名称不在饱和度表中，则返回默认值 0.0。

    Modified by DeepSeek, 2026-11-27: 有未知名字时从 assert 改为 ValueError（消息含
    未知名字、当前模型的名字与修法）；assert 在 python -O 下会被剥掉，名字写错会静默
    按 0 处理。
    """
    the_copy = table.copy()
    values = _pop_sat(names, the_copy)
    if len(the_copy) > 0:
        # 用 ValueError 而不是 assert：assert 在 python -O 下会被剥掉，于是「名字写错」
        # 变成静默忽略（错的那一项按 0 算），比直接报错危险得多。
        known = list(names) if isinstance(names, (list, tuple)) else [names]
        raise ValueError(
            f'饱和度表里有模型中不存在的流体名: {list(the_copy.keys())}。'
            f'当前模型的流体名是: {known}。名字必须与 fludefs 里 FluDef 的 name 一致'
            f"（例如 create_h2o(name='h2o')）；没给 name 的 FluDef 名字是空字符串。")
    return values


def get_recommended_dt(
        model: Seepage, previous_dt,
        dv_relative=0.1,
        using_flow=True, using_ther=True):
    """
    在调用了 iterate 函数之后，调用此函数，来获取更优的时间步长。

    Args:
        model: Seepage 模型对象
        previous_dt: 之前的时间步长
        dv_relative: 相对体积变化率，默认为 0.1
        using_flow: 是否使用流动模型，默认为 True
        using_ther: 是否使用热模型，默认为 True

    Returns:
        更优的时间步长

    Notes:
        该函数首先断言 `using_flow` 或 `using_ther` 至少有一个为真。
        然后，根据是否使用流动模型和热模型，分别计算推荐的时间步长 `dt1` 和 `dt2`。
        最后，返回 `dt1` 和 `dt2` 中的较小值。

        ``using_ther=True`` 时读 Cell 的 ``temperature`` / ``mc``（用
        ``reg_cell_key`` 拿键；属性不存在时会被注册，但值仍缺失）。

    Modified by DeepSeek, 2026-11-19: 补 Notes —— 热模型推荐步长读 Cell 的
    temperature / mc。
    """
    assert isinstance(model, Seepage), f'get_recommended_dt expect Seepage, but got {type(model).__name__}'
    assert using_flow or using_ther
    if using_flow:
        dt1 = model.get_recommended_dt(
            previous_dt=previous_dt,
            dv_relative=dv_relative)
    else:
        dt1 = 1.0e100

    if using_ther:
        ca_t = model.reg_cell_key('temperature')
        ca_mc = model.reg_cell_key('mc')
        dt2 = model.get_recommended_dt(
            previous_dt=previous_dt,
            dv_relative=dv_relative,
            ca_t=ca_t, ca_mc=ca_mc)
    else:
        dt2 = 1.0e100
    return min(dt1, dt2)


# backward compatibility
parallel_update_flow = iterate_flow
parallel_update_thermal = iterate_thermal


class CellCopyTask:
    """
    在多个 Seepage 模型之间**并行**拷贝 Cell 数据（sources[i] -> targets[i]）。

    用 :func:`create_copy_task` 构造；``run(positive=True)`` 正向拷贝，False 反向。
    子域模型（``zmlx.tfc.subdomain``）用它把虚拟模型和真实模型的数据同步。

    Modified by DeepSeek, 2026-11-20: 补用途、方向与构造方式（原为 28 字）。
    """

    def __init__(self, sources=None, targets=None):
        """
        Args:
            sources: 源 Cell 列表（按索引与 targets 对应）。
            targets: 目标 Cell 列表；长度必须与 sources 相同。

        Modified by DeepSeek, 2026-11-20: 补 Args（此前无）。
        """
        self._sources = None
        self._targets = None
        self._count = None
        if sources is not None and targets is not None:
            assert len(sources) == len(targets)
            self.create(sources, targets)

    def create(self, sources, targets):
        """
        创建拷贝任务
        Args:
            sources: 作为源的Cells
            targets: 作为目标的Cells

        Returns:
            None（结果存在 ``self._sources`` / ``self._targets`` / ``self._count``）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        assert len(sources) == len(targets)
        self._count = len(sources)

        # 检查所有handle是否重复
        all_handles = []

        # 收集所有source handle
        for cell in sources:
            all_handles.append(cell.handle)

        # 收集所有target handle
        for cell in targets:
            all_handles.append(cell.handle)

        # 检查是否有重复
        if len(set(all_handles)) != len(all_handles):
            # 找出重复的handle
            seen = set()
            duplicates = set()
            for handle in all_handles:
                if handle in seen:
                    duplicates.add(handle)
                else:
                    seen.add(handle)
            raise ValueError(f"发现重复的handle: {duplicates}")

        self._sources = (ctypes.c_void_p * self._count)()
        self._targets = (ctypes.c_void_p * self._count)()

        for idx, cell in enumerate(sources):
            self._sources[idx] = cell.handle
        for idx, cell in enumerate(targets):
            self._targets[idx] = cell.handle

    def run(self, positive=True):
        """
        执行复制：``positive=True`` 时 sources → targets，否则 targets → sources。

        Args:
            positive: 复制方向。

        Returns:
            CellCopyTask: self（便于链式调用）

        Modified by DeepSeek, 2026-11-20: 补方向与返回值（原为 4 字）。
        """
        if self._targets is None or self._sources is None or self._count is None:  # 尚未初始化
            return self
        if positive:
            Seepage.Cell.clone_all(targets=self._targets, sources=self._sources, count=self._count)
        else:
            Seepage.Cell.clone_all(sources=self._targets, targets=self._sources, count=self._count)
        return self

    def __call__(self, *args, **kwargs):
        """
        等价于 ``run(*args, **kwargs)``。

        Returns:
            CellCopyTask: self

        Modified by DeepSeek, 2026-11-20: 补 Returns（原为 4 字）。
        """
        return self.run(*args, **kwargs)


def create_copy_task(sources, targets):
    """
    创建Cell的拷贝任务
    Args:
        sources: 所有作为的源的Cells
        targets: 所有作为目标的Cells

    Returns:
        CellCopyTask
    """
    return CellCopyTask(sources=sources, targets=targets)


def reg_cell_tmp(model: Seepage, index):
    """
    注册一个Cell的临时属性
    Args:
        model: 渗流模型，Seepage类的对象
        index: 临时属性的索引

    Returns:
        临时属性的索引
    """
    assert isinstance(model, Seepage), f'reg_cell_tmp expect Seepage, but got {type(model).__name__}'
    return model.reg_cell_key(f'tmp_{index}')


def reg_face_tmp(model: Seepage, index):
    """
    注册一个Face的临时属性
    Args:
        model: 渗流模型，Seepage类的对象
        index: 临时属性的索引

    Returns:
        临时属性的索引
    """
    assert isinstance(model, Seepage), f'reg_face_tmp expect Seepage, but got {type(model).__name__}'
    return model.reg_face_key(f'tmp_{index}')


def reg_flu_tmp(model: Seepage, index):
    """
    注册一个Fluid的临时属性
    Args:
        model: 渗流模型，Seepage类的对象
        index: 临时属性的索引

    Returns:
        临时属性的索引
    """
    assert isinstance(model, Seepage), f'reg_flu_tmp expect Seepage, but got {type(model).__name__}'
    return model.reg_flu_key(f'tmp_{index}')


def summary(model: Seepage) -> Dict[str, object]:
    """返回模型当前状态的**数值快照**（时间 / 步长 / 压力温度范围 / 各相体积）。

    只做统计，**不做物理判断**（「模型建得对不对」用 :func:`zmlx.tfc.check_seepage`）；
    用于「建完模型先看一眼量级」和「长算例中途确认结果是否在动」。返回的键都是
    JSON 可序列化的 Python 原生类型（float / int / str / list），可以直接
    ``json.dumps`` 或原样打印给调用方。

    Args:
        model: ``Seepage`` 模型（``tfc.create`` / 场景创建器的返回值）。

    Returns:
        dict: 固定含 ``time`` / ``step`` / ``dt`` / ``cell_number`` / ``face_number``；
        有 Cell 时还有 ``p_min`` / ``p_mean`` / ``p_max``；有 Cell 且已注册
        ``temperature`` 属性时还有 ``t_min`` / ``t_mean`` / ``t_max``；以及
        ``fluid_names`` / ``fluid_volume``（按 FluDef 顺序，总体积 [m³]）。

    Raises:
        TypeError: ``model`` 不是 ``Seepage``。

    Note:
        ⚠️ 压力/温度是**全体 Cell 的算术统计**：分区模型（储层 + 盖层 + 边界）里
        ``p_mean`` 会被边界 Cell 拉偏，判读时结合 ``p_min`` / ``p_max`` 一起看。
        ⚠️ 每次调用都会做一次全量取值（O(Cell 数)），不要在很长的循环里每步都调。

    示例::

        model = tfc.create(mesh, fludefs=[...], p=10e6, s={'h2o': 1})
        print(tfc.summary(model))       # 建完先看量级
        tfc.solve(model, step_max=10)
        print(tfc.summary(model))       # 确认 time / step / 压力确实在变

    Created by DeepSeek, 2026-11-27

    Modified by core-audit, 2026-12-22: 只有 Cell 的 ``temperature`` 键已注册时才
        读取温度统计；低层 Seepage（只设位置/体积，或空模型）不再因给 cells.get()
        传 None 而抛出 ctypes.ArgumentError。
    """
    if not isinstance(model, Seepage):
        raise TypeError(f'summary expects Seepage, but got {type(model).__name__}')

    result: Dict[str, object] = {
        'time': float(get_time(model)),
        'step': int(get_step(model)),
        'dt': float(get_dt(model)),
        'cell_number': int(model.cell_number),
        'face_number': int(model.face_number),
    }

    p = get_cell_pre(model)
    if p.size > 0:
        result['p_min'] = float(np.min(p))
        result['p_mean'] = float(np.mean(p))
        result['p_max'] = float(np.max(p))

    if model.get_cell_key('temperature') is not None:
        t = get_cell_temp(model)
        if t.size > 0:
            result['t_min'] = float(np.min(t))
            result['t_mean'] = float(np.mean(t))
            result['t_max'] = float(np.max(t))

    names = []
    volumes = []
    for index in range(model.fludef_number):
        try:
            names.append(str(model.get_fludef(index).name))
        except Exception:  # noqa: BLE001 - 取不到名字不影响体积统计
            names.append('')
        volumes.append(float(np.sum(get_cell_fv(model, fid=index))))
    result['fluid_names'] = names
    result['fluid_volume'] = volumes
    return result
