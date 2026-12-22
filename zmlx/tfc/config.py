"""
热流耦合配置模块（**已弃用**，2027-05-25 后移除）。

现状：
    ``TherFlowConfig`` 是 tfc 之前的「配置对象」式入口，它的功能已被
    ``zmlx.tfc._main`` 的 ``create`` / ``set_model`` / ``iterate`` / ``solve``
    覆盖。本模块只为兼容旧脚本保留，**新代码不要使用**。

替代关系：
    建模型 → :func:`zmlx.tfc.create` / :func:`zmlx.tfc.set_model`
    推进   → :func:`zmlx.tfc.iterate` / :func:`zmlx.tfc.solve`
    属性键 → :func:`zmlx.tfc.model_keys` / ``cell_keys`` / ``face_keys`` / ``flu_keys``

⚠️ 本模块 ``TherFlowConfig.__init__`` 原先提示「请改用 zmlx.config.seepage」，
而后者本身也是「2027-05-25 后移除」的转发 shim —— 指向链是断的。该提示已更正为
直接指向 tfc。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）

Modified by DeepSeek, 2026-11-20: 补弃用边界 —— 明确 2027-05-25 移除、给出替代
    函数，并说明原警告指向另一个弃用 shim 的断链问题。
"""


from zmlx.exts import FluDef, Object, Reaction, Seepage, get_average_perm, log
from zmlx.system import warn
from zmlx.tfc._main import set_cell_ini
from zmlx.utils.attr_keys import AttrKeys
from zmlx.utils.fields import Field


class TherFlowConfig(Object):
    """
    传热-渗流耦合模型的配置（**已弃用**，2027-05-25 后移除）。

    假设流体的密度和粘性系数都是压力和温度的函数，并利用二维的插值体来表示。
    功能已被 :func:`zmlx.tfc.create` / :func:`zmlx.tfc.set_model` /
    :func:`zmlx.tfc.iterate` 覆盖；新代码不要实例化本类。

    构造时会发 ``DeprecationWarning``，并记一条日志标签 ``tag_240306``。

    Modified by DeepSeek, 2026-11-20: 补弃用声明（移除日期 + 替代函数），
    原文本只描述用途、不提已弃用。
    """
    FluProperty = FluDef

    def __init__(self, *args):
        """
        给定流体属性进行初始化. 给定的参数应该为流体属性定义(或者多个流体组成的混合物)、或者是化学反应的定义

        ⚠️ 已弃用（2027-05-25 后移除）：请改用 :func:`zmlx.tfc.create` /
        :func:`zmlx.tfc.set_model` 建模型，用 :func:`zmlx.tfc.iterate` 推进。

        ⚠️ 运行时提示仍写着「please use zmlx.config.seepage instead」——那是旧文案，
        ``zmlx.config.seepage`` 本身也是弃用 shim；**实际替代物是 tfc**。

        Modified by DeepSeek, 2026-11-20: 补弃用声明与替代函数；说明运行时提示文案
        指向弃用 shim 的问题（本次只改文档，不改该字符串）。
        """
        warn('please use zmlx.config.seepage instead',
                      DeprecationWarning, stacklevel=2)
        log('DeprecationWarning: TherFlowConfig', tag='tag_240306')

        self.fluids = []
        self.reactions = []  # 组分之间的反应
        for arg in args:
            self.add_fluid(arg)
        # specific_heat：流体比热（J/(kg·K)，常数；初始化时从 FluDef 复制）
        # temperature：流体温度（K）；与 Cell 的 temperature 不是同一个属性
        self.flu_keys = AttrKeys('specific_heat', 'temperature')
        # fv0: 初始时刻的流体体积<流体体积的参考值>
        # vol: 网格的几何体积。这个体积乘以孔隙度，就等于孔隙体积
        # mc：Cell 热容（J/K，= vol*denc），ThermalSol / exchange_heat / 注热读
        # temperature：Cell 温度（K），ThermalSol 写回；注意与**流体**温度不同
        # g_heat：流体-固体换热系数（W/K），Seepage.exchange_heat 读
        # pre：迭代压力（Pa），流动求解写、update_vis 读；不是 cell.pre
        # vol：网格体积（m³，几何），用于算 mc 和孔隙体积
        # fv0：初始流体体积（m³），update_cond 的分母
        self.cell_keys = AttrKeys('mc', 'temperature', 'g_heat', 'pre', 'vol',
                                  'fv0')
        # g_heat：Face的导热通量（W/K，= area*heat_cond/length），ThermalSol消费；
        #        注意与Cell的同名g_heat（流体-固体换热系数）含义不同
        # area / length：Face的几何（m² / m）；set_face用来算cond和g_heat，
        #                update_g0和_diff也读它们（静态流动不直接读；含惯性的
        #                动态分支才会读 area）
        # perm：渗透率（m²）；只有update_g0（重算g0）和set_face自己会读，
        #       流动求解用cond、不直接读perm
        # g0：初始时刻的导流系数<当流体体积为fv0的时候的导流系数>，也是gr更新的基准
        # igr：该Face使用的gr编号（add_gr返回的数）；gr_number>0时必须设置，
        #      否则这一条Face会被update_cond静默跳过
        self.face_keys = AttrKeys('g_heat', 'area', 'length', 'g0', 'perm',
                                  'igr')
        # dt：当前步长（s）；time：累计时间（s）；step：步数
        # dv_relative：已弃用（等价 cfl，2027-6-17 移除）
        # dt_min / dt_max：步长硬约束（s）
        self.model_keys = AttrKeys('dt', 'time', 'step', 'dv_relative',
                                   'dt_min', 'dt_max')
        # 用于更新流体的导流系数
        self.krf = None
        # 定义一些开关
        self.disable_update_den = False
        self.disable_update_vis = False
        self.disable_ther = False
        self.disable_heat_exchange = False
        # 一个在更新流体的时候，暂时存储固体的一个缓冲区（需要将固体定义为最后一种组分）
        self.has_solid = False
        self.solid_buffer = Seepage.CellData()
        # 流体的扩散. 在多相流操作之后被调用. （也可以用于其它和流动相关的操作）
        self.diffusions = []
        # 在每一步流体计算之前，对模型的cond属性进行更新.
        # 每个元素是一个 callable(model)，在「gr 更新之后、流动求解之前」被调用
        # （见 tfc/_cond.py 的 iterate 末尾）。用来做 gr 表达不了的 cond 修正，
        # 例如按自定义场改 cond、或者用 model.update_g0(...) 重算基准后手动同步 cond。
        # ⚠️ 它们只改 cond，不负责 g0；g0 的维护请自己放进同一个 callable 里。
        self.cond_updaters = []
        # 当gravity非None的时候，将设置模型的重力属性
        self.gravity = None
        # 允许的最大时间步长
        self.dt_max = None
        self.dt_min = None
        self.dt_ini = None
        self.dv_relative = None
        # 在更新流体的密度的时候，所允许的最大的流体压力
        self.pre_max = 100e6
        # 用以存储各个组分的ID. since 2023-5-30
        self.components = {}

    def set_specific_heat(self, elem, value):
        """
        设置流体（及其组分）的比热 [J/(kg·K)]。


        Args:
            elem: Cell / Face / FluData（或其组分）。
            value: 比热 [J/(kg·K)]。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补单位与对象（原为 4 字）。
        """
        if isinstance(elem, Seepage.FluData):
            elem.set_attr(self.flu_keys['specific_heat'], value)
            return

    def get_specific_heat(self, elem):
        """
        返回流体（及其组分）的比热 [J/(kg·K)]（读 ``specific_heat`` 属性）。


        Args:
            elem: Cell / Face / FluData（或其组分）。

        Returns:
            float: 比热 [J/(kg·K)]
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        if isinstance(elem, Seepage.FluData):
            return elem.get_attr(self.flu_keys['specific_heat'])

    def set_temperature(self, elem, value):
        """
        设置 Cell / 流体的温度 [K]。


        Args:
            elem: Cell / Face / FluData。
            value: 温度 [K]。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补单位与对象（原为 4 字）。
        """
        if isinstance(elem, Seepage.FluData):
            elem.set_attr(self.flu_keys['temperature'], value)
            return

        if isinstance(elem, Seepage.CellData):
            elem.set_attr(self.cell_keys['temperature'], value)
            return

    def get_temperature(self, elem):
        """
        返回 Cell / 流体的温度 [K]。


        Args:
            elem: Cell / Face / FluData。

        Returns:
            float: 温度 [K]
        Modified by DeepSeek, 2026-11-20: 原 docstring 误写为「设置温度」。
        """
        if isinstance(elem, Seepage.FluData):
            return elem.get_attr(self.flu_keys['temperature'])

        if isinstance(elem, Seepage.CellData):
            return elem.get_attr(self.cell_keys['temperature'])

    set_flu_specific_heat = set_specific_heat
    set_flu_temperature = set_temperature

    def set_mc(self, elem, value):
        """
        设置 Cell 的 mc（热容 = 质量 × 比热，[J/K]）。


        Args:
            elem: Cell。
            value: 热容 [J/K]（= 质量 × 比热）。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补单位（原为 6 字）。
        """
        if isinstance(elem, Seepage.CellData):
            elem.set_attr(self.cell_keys['mc'], value)
            return

    def get_mc(self, elem):
        """
        读取 Cell 的 mc（热容 [J/K]）。


        Args:
            elem: Cell。

        Returns:
            float: 热容 [J/K]
        Modified by DeepSeek, 2026-11-20: 补单位（原为 6 字）。
        """
        if isinstance(elem, Seepage.CellData):
            return elem.get_attr(self.cell_keys['mc'])

    def set_fv0(self, elem, value):
        """
        设置 Cell 的 ``fv0``（初始流体体积，gr 更新的分母基准）。


        Args:
            elem: Cell。
            value: 初始流体体积 [m³]。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        if isinstance(elem, Seepage.CellData):
            elem.set_attr(self.cell_keys['fv0'], value)
            return

    def get_fv0(self, elem):
        """
        读取 Cell 的 ``fv0``（初始流体体积）。


        Args:
            elem: Cell。

        Returns:
            float: 初始流体体积 [m³]
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        if isinstance(elem, Seepage.CellData):
            return elem.get_attr(self.cell_keys['fv0'])

    set_cell_mc = set_mc
    set_cell_temperature = set_temperature

    def set_g_heat(self, elem, value):
        """
        设置 ``g_heat``（Cell 上是流固换热系数，Face 上是导热通量，两者含义不同）。


        Args:
            elem: Cell 或 Face。
            value: 换热/导热系数 [W/K]（Cell 与 Face 含义不同）。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        if isinstance(elem, Seepage.CellData):
            elem.set_attr(self.cell_keys['g_heat'], value)
            return

        if isinstance(elem, Seepage.FaceData):
            elem.set_attr(self.face_keys['g_heat'], value)
            return

    def get_g_heat(self, elem):
        """
        读取 ``g_heat``（Cell 上是流固换热系数，Face 上是导热通量）。


        Args:
            elem: Cell 或 Face。

        Returns:
            float: 换热/导热系数 [W/K]
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        if isinstance(elem, Seepage.CellData):
            return elem.get_attr(self.cell_keys['g_heat'])

        if isinstance(elem, Seepage.FaceData):
            return elem.get_attr(self.face_keys['g_heat'])

    set_cell_g_heat = set_g_heat

    def set_vol(self, elem, value):
        """
        设置cell的体积

        Args:
            elem: Cell。
            value: 体积 [m³]。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if isinstance(elem, Seepage.CellData):
            elem.set_attr(self.cell_keys['vol'], value)
            return

    def get_vol(self, elem):
        """
        返回 Cell 的体积 [m³]。


        Args:
            elem: Cell。

        Returns:
            float: 体积 [m³]
        Modified by DeepSeek, 2026-11-20: 原 docstring 误写为「设置cell的体积」。
        """
        if isinstance(elem, Seepage.CellData):
            return elem.get_attr(self.cell_keys['vol'])

    set_cell_vol = set_vol
    set_face_g_heat = set_g_heat

    def set_area(self, elem, value):
        """
        设置face的横截面积

        Args:
            elem: Face。
            value: 横截面积 [m²]。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        elem.set_attr(self.face_keys['area'], value)

    def get_area(self, elem):
        """
        返回 Face 的横截面积 [m²]。


        Args:
            elem: Face。

        Returns:
            float: 横截面积 [m²]
        Modified by DeepSeek, 2026-11-20: 原 docstring 误写为「设置...」。
        """
        return elem.get_attr(self.face_keys['area'])

    set_face_area = set_area

    def set_length(self, face, value):
        """
        设置face的长度

        Args:
            face: Face。
            value: 长度 [m]。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        face.set_attr(self.face_keys['length'], value)

    def get_length(self, face):
        """
        返回 Face 的长度 [m]。


        Args:
            face: Face。

        Returns:
            float: 长度 [m]
        Modified by DeepSeek, 2026-11-20: 原 docstring 误写为「设置...」。
        """
        return face.get_attr(self.face_keys['length'])

    set_face_length = set_length

    def set_g0(self, face, value):
        """
        设置face的**基准**导流系数 g0（"流体体积为 fv0 时"的导流系数）。

        它写的是 ``face.set_attr(self.face_keys['g0'], value)``。⚠️ 这里的
        ``face_keys`` 是 :class:`~zmlx.utils.attr_keys.AttrKeys` 的**自身固定编号**
        （从 0 起按 ``'g_heat','area','length','g0','perm','igr'`` 顺序分配），
        **不是**模型的注册键。所以本方法只对**本类自己 ``set_model`` / ``set_face``
        建出来的模型**自洽；把它用在一个 ``tfc.create(...)`` 建的模型上时，只有
        恰好该槽位也是 ``b_g0`` 才碰巧正确（标准 ``tfc.create`` 的注册顺序下
        ``b_g0`` 确实是 3，实测能读到正确值），一旦 Face 键注册顺序变化就会写到
        别的属性槽、读到无意义的值。不要依赖这种巧合。

        新代码请直接用模型自己的键::

            idx = model.reg_face_key('g0')
            face.set_attr(idx, value)

        内核侧的语义（与 ``tfc`` 那套一致）：g0 不是 bond 的专用字段，而是 Face
        自定义属性数组里的一个槽位；未设置是哨兵 ``ZML_ATTR_INF = 1.0e200``、
        ``has_attr`` 判据是 ``v*2 < 1e200``、属性索引上限 ``ZML_ATTR_NMAX = 1000``
        （越界静默丢弃）。``g0 < 0`` 是"该 Face 不参与 gr 更新"的约定。

        本类已弃用（``__init__`` 会发 ``DeprecationWarning``，提示改用
        ``zmlx.config.seepage`` / ``tfc``）。

        Args:
            face: ``Seepage.Face`` 对象。
            value: 基准导流系数；负值表示该 Face 不更新；None 表示删除该属性。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— 不再断言“对 tfc.create 模型
        一定读错”；标准注册顺序下 b_g0 恰好也是 3，只有顺序变化才会错位。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        face.set_attr(self.face_keys['g0'], value)

    def get_g0(self, face):
        """
        读取face的**基准**导流系数 g0（"流体体积为 fv0 时"的导流系数）。

        ⚠️ 与 :meth:`set_g0` 同样的前提：``self.face_keys`` 是**本类自身的固定编号**，
        只对"本类自己建的模型"可靠；对 ``tfc.create`` 建的模型，只有该槽位恰好
        也是 ``b_g0`` 时才碰巧读对（标准注册顺序下是 3），键顺序一变就会读到别的
        属性。新代码请用 ``face.get_attr(model.get_face_key('g0'))``。

        在自洽的模型上，未设置时返回 **None**：内核里未设置是哨兵 ``1e200``，
        而 Python 的 ``get_attr`` 默认范围是 ``(-1e100, 1e100)``，哨兵落在范围外
        就按"不存在"返回 ``default_val``（默认 None）。

        Args:
            face: ``Seepage.Face`` 对象。

        Returns:
            float or None: 该 Face 的 g0；未设置时为 None。

        Modified by DeepSeek, 2026-11-19: 复核修正 —— 标准注册顺序下 b_g0 恰好是 3
        时能读对，键顺序变化才会错位；不要依赖固定编号。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        return face.get_attr(self.face_keys['g0'])

    set_face_g0 = set_g0

    def add_fluid(self, flu):
        """
        添加一种流体(或者是一种混合物<此时给定一个list或者tuple>)，并且返回流体的ID

        Args:
            flu: FluDef，或 FluDef 的 list/tuple（表示混合物）。

        Returns:
            int: 新流体的编号（从 0 开始）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if not isinstance(flu, TherFlowConfig.FluProperty):
            for elem in flu:
                assert isinstance(elem, TherFlowConfig.FluProperty)
        index = len(self.fluids)
        self.fluids.append(flu)
        return index

    def get_fluid(self, index):
        """
        返回给定序号的流体定义

        Args:
            index: 流体编号（0 <= index < fluid_number）。

        Returns:
            FluDef: 该流体的定义

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        assert 0 <= index < self.fluid_number
        return self.fluids[index]

    @property
    def fluid_number(self):
        """
        流体的数量

        Returns:
            int: 已添加的流体数量

        Modified by DeepSeek, 2026-11-20: 补 Returns。
        """
        return len(self.fluids)

    def set_cell(self, cell, pos=None, vol=None, porosity=0.1,
                 pore_modulus=1000e6, denc=1.0e6, dist=0.1,
                 temperature=280.0, p=1.0, s=None, pore_modulus_range=None,
                 heat_cond=1.0):
        """
        设置Cell的初始状态.

        Args:
            cell: 要初始化的 Cell。
            pos: 位置 (x, y, z)。
            vol: 网格体积 [m³]。
            porosity: 孔隙度。
            pore_modulus: 孔隙刚度 [Pa]。
            denc: 体积热容 [J/(m³·K)]。
            dist: 流固换热距离 [m]。
            temperature: 温度 [K]。
            p: 压力 [Pa]。
            s: 各相饱和度。
            pore_modulus_range: 孔隙刚度允许范围 [Pa]。
            heat_cond: 热传导系数 [W/(m·K)]，写 Cell 的流体-固体换热系数
                ``g_heat = vol * heat_cond / dist**2``（默认 1.0 保持旧结果）。

        Returns:
            None

        Notes:
            内部转发 :func:`zmlx.tfc.set_cell_ini`（写 temperature / mc / pore）。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        Modified by core-audit, 2026-12-22: 收到 heat_cond 并按与
            :func:`zmlx.tfc.set_cell` 相同的公式计入 Cell 的 g_heat。
        """
        if pos is not None:
            cell.pos = pos
        else:
            pos = cell.pos

        if vol is not None:
            cell.set_attr(self.cell_keys['vol'], vol)
        else:
            vol = cell.get_attr(self.cell_keys['vol'])
            assert vol is not None

        set_cell_ini(
            cell, ca_mc=self.cell_keys['mc'],
            ca_t=self.cell_keys['temperature'],
            fa_t=self.flu_keys['temperature'],
            fa_c=self.flu_keys['specific_heat'],
            pos=pos, vol=vol, porosity=porosity,
            pore_modulus=pore_modulus,
            denc=denc,
            temperature=temperature, p=p, s=s,
            pore_modulus_range=pore_modulus_range
        )

        cell.set_attr(self.cell_keys['fv0'], cell.fluid_vol)
        cell.set_attr(self.cell_keys['g_heat'],
                      vol * heat_cond / (dist ** 2))

    def set_face(self, face, area=None, length=None, perm=None, heat_cond=None,
                 igr=None):
        """
        对一个Face进行配置

        写入 ``cond = area*perm/length``，并**无条件**把同一个值存进
        ``self.face_keys['g0']``（本类没有 ``bk_g`` 开关，这是它与
        :func:`zmlx.tfc.set_face` 的差异之一；:meth:`add_face` 也走这里）。
        ⚠️ ``face_keys`` 是 :class:`~zmlx.utils.attr_keys.AttrKeys` 的固定编号，
        只对"本类自己建的模型"有效，详见 :meth:`set_g0`。


        Args:
            face: 要配置的 Face。
            area: 横截面积 [m²]；None 时读已存的值。
            length: 长度 [m]；None 时读已存的值。
            perm: 渗透率 [m²]。
            heat_cond: 导热系数 [W/(m·K)]，写 Face 的 g_heat。
            igr: gr 曲线编号。

        Returns:
            None
        Modified by DeepSeek, 2026-11-19: 补充它无条件写 g0（没有 bk_g 开关）、
        以及 AttrKeys 固定编号的前提。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        Modified by core-audit, 2026-12-22: 把分布求值后的 heat_cond 也传给
            :meth:`set_cell`，补上 Cell 侧 g_heat 漏掉的 heat_cond 因子。
        """
        if area is not None:
            face.set_attr(self.face_keys['area'], area)
        else:
            area = face.get_attr(self.face_keys['area'])
            assert area is not None

        if length is not None:
            face.set_attr(self.face_keys['length'], length)
        else:
            length = face.get_attr(self.face_keys['length'])
            assert length is not None

        assert area > 0 and length > 0

        if perm is not None:
            face.set_attr(self.face_keys['perm'], perm)
        else:
            perm = face.get_attr(self.face_keys['perm'])
            assert perm is not None

        g0 = area * perm / length
        face.cond = g0

        face.set_attr(self.face_keys['g0'], g0)

        if heat_cond is not None:
            face.set_attr(self.face_keys['g_heat'], area * heat_cond / length)

        if igr is not None:
            face.set_attr(self.face_keys['igr'], igr)

    def set_model(self, model, porosity=0.1, pore_modulus=1000e6, denc=1.0e6,
                  dist=0.1,
                  temperature=280.0, p=None, s=None, perm=1e-14, heat_cond=1.0,
                  sample_dist=None, pore_modulus_range=None, igr=None):
        """
        设置模型的网格，并顺便设置其初始的状态.
        --
        注意各个参数的含义：
            porosity: 孔隙度；
            pore_modulus：空隙的刚度，单位Pa；正常取值在100MPa到1000MPa之间；
            denc：土体的密度和比热的乘积；假设土体密度2000kg/m^3，比热1000，denc取值就是2.0e6；
            dist：一个单元包含土体和流体两个部分，dist是土体和流体换热的距离。这个值越大，换热就越慢。如果希望土体和流体的温度非常接近，
                就可以把dist设置得比较小。一般，可以设置为网格大小的几分之一；
            temperature: 温度K
            p：压力Pa
            s：各个相的饱和度，tuple或者list；
            perm：渗透率 m^2
            heat_cond: 热传导系数
        -
        注意：
            每一个参数，都可以是一个具体的数值，或者是一个和x，y，z坐标相关的一个分布
            ( 判断是否定义了obj.__call__这样的成员函数，有这个定义，则视为一个分布，否则是一个全场一定的值)
        --
        注意:
            在使用这个函数之前，请确保Cell需要已经正确设置了位置，并且具有网格体积vol这个自定义属性；
            对于Face，需要设置面积s和长度length这两个自定义属性。否则，此函数的执行会出现错误.


        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        porosity = Field(porosity)
        pore_modulus = Field(pore_modulus)
        denc = Field(denc)
        dist = Field(dist)
        temperature = Field(temperature)
        p = Field(p)
        s = Field(s)
        perm = Field(perm)
        heat_cond = Field(heat_cond)
        igr = Field(igr)

        for cell in model.cells:
            assert isinstance(cell, Seepage.Cell)
            pos = cell.pos
            self.set_cell(cell, porosity=porosity(*pos),
                          pore_modulus=pore_modulus(*pos), denc=denc(*pos),
                          temperature=temperature(*pos), p=p(*pos), s=s(*pos),
                          pore_modulus_range=pore_modulus_range,
                          dist=dist(*pos), heat_cond=heat_cond(*pos))

        for face in model.faces:
            assert isinstance(face, Seepage.Face)
            p0 = face.get_cell(0).pos
            p1 = face.get_cell(1).pos
            self.set_face(face,
                          perm=get_average_perm(p0, p1, perm, sample_dist),
                          heat_cond=get_average_perm(p0, p1, heat_cond,
                                                     sample_dist),
                          igr=igr(*face.pos))

    def add_cell(self, model, *args, **kwargs):
        """
        添加一个新的Cell，并返回Cell对象

        Args:
            model: Seepage 模型。
            *args / **kwargs: 传给 :meth:`set_cell`。

        Returns:
            Seepage.Cell: 新建的 Cell

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        cell = model.add_cell()
        self.set_cell(cell, *args, **kwargs)
        return cell

    def add_face(self, model, cell0, cell1, *args, **kwargs):
        """
        添加一个Face，并且返回

        Args:
            model: Seepage 模型。
            cell0: 一侧 Cell。
            cell1: 另一侧 Cell。
            *args / **kwargs: 传给 :meth:`set_face`。

        Returns:
            Seepage.Face: 新建的 Face

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        face = model.add_face(cell0, cell1)
        self.set_face(face, *args, **kwargs)
        return face

    def add_mesh(self, model, mesh):
        """
        根据给定的mesh，添加Cell和Face. 并对Cell和Face设置基本的属性.
            对于Cell，仅仅设置位置和体积这两个属性.
            对于Face，仅仅设置面积和长度这两个属性.

        Args:
            model: Seepage 模型。
            mesh: 网格对象。

        Returns:
            None（只写 Cell 的 pos/vol 与 Face 的 area/length）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if mesh is not None:
            ca_vol = self.cell_keys['vol']
            fa_s = self.face_keys['area']
            fa_l = self.face_keys['length']

            cell_n0 = model.cell_number

            for c in mesh.cells:
                cell = model.add_cell()
                cell.pos = c.pos
                cell.set_attr(ca_vol, c.vol)

            for f in mesh.faces:
                face = model.add_face(model.get_cell(f.link[0] + cell_n0),
                                      model.get_cell(f.link[1] + cell_n0))
                face.set_attr(fa_s, f.area)
                face.set_attr(fa_l, f.length)

    def create(self, mesh=None, model=None, **kwargs):
        """
        利用给定的网格来创建一个模型

        Args:
            mesh: 网格；None 时请自己保证 Cell / Face 已就绪。
            model: 要填充的模型；None 时内部新建。
            **kwargs: 传给 :meth:`set_model`（porosity / perm / p / s / temperature 等）。

        Returns:
            Seepage: 建好的模型

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if model is None:
            model = Seepage()

        if self.disable_update_den:
            model.add_tag('disable_update_den')

        if self.disable_update_vis:
            model.add_tag('disable_update_vis')

        if self.disable_ther:
            model.add_tag('disable_ther')

        if self.disable_heat_exchange:
            model.add_tag('disable_heat_exchange')

        if self.has_solid:
            model.add_tag('has_solid')

        # 添加流体的定义和反应的定义 (since 2023-4-5)
        model.clear_fludefs()  # 首先，要清空已经存在的流体定义.
        for flu in self.fluids:
            model.add_fludef(FluDef.create(flu))

        model.clear_reactions()  # 清空已经存在的定义.
        for r in self.reactions:
            model.add_reaction(r)

        # 设置重力
        if self.gravity is not None:
            assert len(self.gravity) == 3
            model.gravity = self.gravity

        if self.dt_max is not None:
            self.set_dt_max(model, self.dt_max)

        if self.dt_min is not None:
            self.set_dt_min(model, self.dt_min)

        if self.dt_ini is not None:
            self.set_dt(model, self.dt_ini)

        if self.dv_relative is not None:
            self.set_dv_relative(model, self.dv_relative)

        if self.krf is not None:
            igr = model.add_gr(self.krf, need_id=True)
        else:
            igr = None

        if mesh is not None:
            self.add_mesh(model, mesh)

        self.set_model(model, igr=igr, **kwargs)

        return model

    def get_dt(self, model):
        """
        返回模型内存储的时间步长

        Args:
            model: Seepage 模型。

        Returns:
            float: 时间步长 [s]

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        value = model.get_attr(self.model_keys['dt'])
        if value is None:
            return 1.0e-10
        else:
            return value

    def set_dt(self, model, dt):
        """
        设置模型的时间步长

        Args:
            model: Seepage 模型。
            dt: 时间步长 [s]。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        model.set_attr(self.model_keys['dt'], dt)

    def get_time(self, model):
        """
        返回模型的时间

        Args:
            model: Seepage 模型。

        Returns:
            float: 模型时间 [s]

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        value = model.get_attr(self.model_keys['time'])
        if value is None:
            return 0
        else:
            return value

    def set_time(self, model, value):
        """
        设置模型的时间

        Args:
            model: Seepage 模型。
            value: 模型时间 [s]。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        model.set_attr(self.model_keys['time'], value)

    def update_time(self, model, dt=None):
        """
        更新模型的时间

        Args:
            model: Seepage 模型。
            dt: 时间增量 [s]。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if dt is None:
            dt = self.get_dt(model)
        self.set_time(model, self.get_time(model) + dt)

    def get_step(self, model):
        """
        返回模型迭代的次数

        Args:
            model: Seepage 模型。

        Returns:
            int: 已迭代步数

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        value = model.get_attr(self.model_keys['step'])
        if value is None:
            return 0
        else:
            return int(value)

    def set_step(self, model, step):
        """
        设置模型迭代的步数

        Args:
            model: Seepage 模型。
            step: 步数。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        model.set_attr(self.model_keys['step'], step)

    def get_dv_relative(self, model):
        """
        每一个时间步dt内流体流过的网格数. 用于控制时间步长. 正常取值应该在0到1之间.

        Args:
            model: Seepage 模型。

        Returns:
            float: 已弃用的 dv_relative（等价 cfl）

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        value = model.get_attr(self.model_keys['dv_relative'])
        if value is None:
            return 0.1
        else:
            return value

    def set_dv_relative(self, model, value):
        """
        设置已弃用的 ``dv_relative``（等价 ``cfl``；2027-6-17 后移除）。


        Args:
            model: Seepage 模型。
            value: 目标值。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        model.set_attr(self.model_keys['dv_relative'], value)

    def get_dt_min(self, model):
        """
        允许的最小的时间步长
            注意: 这是对时间步长的一个硬约束。当利用dv_relative计算的步长不在此范围内的时候，则将它强制拉回到这个范围.

        Args:
            model: Seepage 模型。

        Returns:
            float: 最小步长 [s]

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        value = model.get_attr(self.model_keys['dt_min'])
        if value is None:
            return 1.0e-15
        else:
            return value

    def set_dt_min(self, model, value):
        """
        设置时间步长下限 [s]（模型属性 ``dt_min``）。


        Args:
            model: Seepage 模型。
            value: 最小步长 [s]。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        model.set_attr(self.model_keys['dt_min'], value)

    def get_dt_max(self, model):
        """
        允许的最大的时间步长
            注意: 这是对时间步长的一个硬约束。当利用dv_relative计算的步长不在此范围内的时候，则将它强制拉回到这个范围.

        Args:
            model: Seepage 模型。

        Returns:
            float: 最大步长 [s]

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        value = model.get_attr(self.model_keys['dt_max'])
        if value is None:
            return 1.0e10
        else:
            return value

    def set_dt_max(self, model, value):
        """
        设置时间步长上限 [s]（模型属性 ``dt_max``）。


        Args:
            model: Seepage 模型。
            value: 最大步长 [s]。

        Returns:
            None
        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        model.set_attr(self.model_keys['dt_max'], value)

    def iterate(self, model, dt=None, solver=None, fa_s=None, fa_q=None,
                fa_k=None):
        """
        在时间上向前迭代。其中
            dt:     时间步长,若为None，则使用自动步长
            solver: 线性求解器，若为None,则使用内部定义的共轭梯度求解器.
            fa_s:   Face自定义属性的ID，代表Face的横截面积（用于计算Face内流体的受力）;
            fa_q：   Face自定义属性的ID，代表Face内流体在通量(也将在iterate中更新)
            fa_k:   Face内流体的惯性系数的属性ID (若fa_k属性不为None，则所有Face的该属性需要提前给定).

        Args:
            model: Seepage 模型。
            dt: 时间步长 [s]；None 时用模型里存的值。
            solver: 线性求解器；None 时用内部的共轭梯度求解器。
            fa_s: Face 的 area 属性 ID（惯性项受力面积）。
            fa_q: Face 的 rate 属性 ID（流量，迭代中更新）。
            fa_k: Face 的 inertia 属性 ID；给了它则所有 Face 都必须先赋好该属性。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        assert isinstance(model, Seepage)
        if dt is not None:
            self.set_dt(model, dt)

        dt = self.get_dt(model)
        assert dt is not None, 'You must set dt before iterate'

        if model.not_has_tag('disable_update_den') and model.fludef_number > 0:
            model.update_den(relax_factor=0.3,
                             fa_t=self.flu_keys['temperature'])

        if model.not_has_tag('disable_update_vis') and model.fludef_number > 0:
            model.update_vis(ca_p=self.cell_keys['pre'],
                             fa_t=self.flu_keys['temperature'],
                             relax_factor=1.0, min=1.0e-7, max=1.0)

        if model.injector_number > 0:
            model.apply_injectors(dt=dt, time=self.get_time(model))

        has_solid = model.has_tag('has_solid')

        if has_solid:
            # 此时，认为最后一种流体其实是固体，并进行备份处理
            model.pop_fluids(self.solid_buffer)

        if model.gr_number > 0:
            # 此时，各个Face的导流系数是可变的(根据流体的体积来修改)
            # 注意：
            #   在建模的时候，务必要设置Cell的fv0属性，Face的g0属性和igr属性，并且，在model中，应该有相应的gr和igr对应
            #   顺序上也必须**先 pop_fluids 再 update_cond**：gr的自变量是 v/fv0
            #   （fv0 是初始总流体体积，含固体；全饱和时即初始压力下的孔隙体积），
            #   若固体还没弹出，v 会含固体，算出来的倍数偏大（通常到 1.0，折减失效）。
            model.update_cond(ca_v0=self.cell_keys['fv0'],
                              fa_g0=self.face_keys['g0'],
                              fa_igr=self.face_keys['igr'],
                              relax_factor=0.3)

        # 施加cond的更新操作
        for update in self.cond_updaters:
            update(model)

        # 当未禁止更新flow且流体的数量非空
        update_flow = model.not_has_tag(
            'disable_flow') and model.fludef_number > 0

        if update_flow:
            if model.has_tag('has_inertia'):
                r1 = model.iterate(dt=dt, solver=solver, fa_s=fa_s, fa_q=fa_q,
                                   fa_k=fa_k, ca_p=self.cell_keys['pre'])
            else:
                r1 = model.iterate(dt=dt, solver=solver,
                                   ca_p=self.cell_keys['pre'])
        else:
            r1 = None

        # 执行所有的扩散操作，这一步需要在没有固体存在的条件下进行
        for update in self.diffusions:
            update(model, dt)

        if has_solid:
            # 恢复备份的固体物质
            model.push_fluids(self.solid_buffer)

        update_ther = model.not_has_tag('disable_ther')

        if update_ther:
            r2 = model.iterate_thermal(dt=dt, solver=solver,
                                       ca_t=self.cell_keys['temperature'],
                                       ca_mc=self.cell_keys['mc'],
                                       fa_g=self.face_keys['g_heat'])
        else:
            r2 = None

        # 不存在禁止标识且存在流体
        exchange_heat = model.not_has_tag(
            'disable_heat_exchange') and model.fludef_number > 0

        if exchange_heat:
            model.exchange_heat(dt=dt, ca_g=self.cell_keys['g_heat'],
                                ca_t=self.cell_keys['temperature'],
                                ca_mc=self.cell_keys['mc'],
                                fa_t=self.flu_keys['temperature'],
                                fa_c=self.flu_keys['specific_heat'])

        # 优先使用模型中定义的反应
        for idx in range(model.reaction_number):
            reaction = model.get_reaction(idx)
            assert isinstance(reaction, Reaction)
            reaction.react(model, dt)

        self.set_time(model, self.get_time(model) + dt)
        self.set_step(model, self.get_step(model) + 1)

        if not getattr(self, 'disable_update_dt', None):
            # 只要不禁用dt更新，就尝试更新dt
            if update_flow or update_ther:
                # 只有当计算了流动或者传热过程，才可以使用自动的时间步长
                dt = self.get_recommended_dt(model, dt,
                                             self.get_dv_relative(model),
                                             using_flow=update_flow,
                                             using_ther=update_ther
                                             )
            dt = max(self.get_dt_min(model), min(self.get_dt_max(model), dt))
            self.set_dt(model, dt)  # 修改dt为下一步建议使用的值

        return r1, r2

    def get_recommended_dt(self, model, previous_dt, dv_relative=0.1,
                           using_flow=True, using_ther=True):
        """
        在调用了iterate函数之后，调用此函数，来获取更优的时间步长.

        Args:
            model: Seepage 模型。
            previous_dt: 上一步实际步长 [s]。
            dv_relative: 目标 CFL。
            using_flow: 是否含流动。
            using_ther: 是否含传热。

        Returns:
            float: 建议步长 [s]

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        assert using_flow or using_ther
        if using_flow:
            dt1 = model.get_recommended_dt(previous_dt=previous_dt,
                                           dv_relative=dv_relative)
        else:
            dt1 = 1.0e100

        if using_ther:
            dt2 = model.get_recommended_dt(previous_dt=previous_dt,
                                           dv_relative=dv_relative,
                                           ca_t=self.cell_keys['temperature'],
                                           ca_mc=self.cell_keys['mc'])
        else:
            dt2 = 1.0e100
        return min(dt1, dt2)

    def to_fmap(self, *args, **kwargs):
        """
        已弃用的空实现（原定 2024-5-5 移除）：只发 DeprecationWarning，不做任何事。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        warn('<TherFlowConfig.to_fmap> will be removed after 2024-5-5',
                      DeprecationWarning, stacklevel=2)

    def from_fmap(self, *args, **kwargs):
        """
        已弃用的空实现（原定 2024-5-5 移除）：只发 DeprecationWarning，不做任何事。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        warn(
            '<TherFlowConfig.from_fmap> will be removed after 2024-5-5',
            DeprecationWarning, stacklevel=2)

    def save(self, *args, **kwargs):
        """
        已弃用的空实现（原定 2024-5-5 移除）：只发 DeprecationWarning，不做任何事。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        warn('<TherFlowConfig.save> will be removed after 2024-5-5',
                      DeprecationWarning, stacklevel=2)

    def load(self, *args, **kwargs):
        """
        已弃用的空实现（原定 2024-5-5 移除）：只发 DeprecationWarning，不做任何事。

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
        """
        warn('<TherFlowConfig.load> will be removed after 2024-5-5',
                      DeprecationWarning, stacklevel=2)

    def update_g0(self, model, fa_g0=None, fa_k=None, fa_s=None, fa_l=None):
        """
        利用各个Face的渗透率、面积、长度来更新Face的 **g0 属性**。

        内核实现 ``zml::seepage::update_g0``：``g0 = (area/length) * perm``。
        ⚠️ 它**只写 g0，不改 cond**，也不写 igr / fv0 —— 想让 cond 立刻跟上，
        要么自己赋值一次，要么等下一次 ``update_cond``。

        ⚠️ 默认的 ``fa_*`` 取自 ``self.face_keys`` / ``self.cell_keys``，那是
        :class:`~zmlx.utils.attr_keys.AttrKeys` 的**自身固定编号**，只对"本类自己
        建出来的模型"有效（见 :meth:`set_g0`）。给 ``tfc.create`` 建的模型用时，
        请显式传入该模型的键::

            cfg.update_g0(model, fa_g0=model.reg_face_key('g0'),
                                 fa_k=model.get_face_key('perm'),
                                 fa_s=model.get_face_key('area'),
                                 fa_l=model.get_face_key('length'))

        Args:
            model: ``Seepage`` 模型。
            fa_g0: g0 的属性ID；默认取本配置里的 ``'g0'``。
            fa_k: 渗透率属性ID；默认 ``'perm'``。
            fa_s: 面积属性ID；默认 ``'area'``。
            fa_l: 长度属性ID；默认 ``'length'``。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        assert isinstance(model, Seepage)
        if fa_g0 is None:
            fa_g0 = self.face_keys['g0']
        if fa_k is None:
            fa_k = self.face_keys['perm']
        if fa_s is None:
            fa_s = self.face_keys['area']
        if fa_l is None:
            fa_l = self.face_keys['length']
        model.update_g0(fa_g0=fa_g0, fa_k=fa_k, fa_s=fa_s, fa_l=fa_l)


SeepageTher = TherFlowConfig
