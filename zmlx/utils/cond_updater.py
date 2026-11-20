"""导流系数更新器（已废弃）。

``__call__`` 与 ``update_g0`` 抛出 ``NotImplementedError``，
如需此功能可用 numpy 实现。``set_v0`` / ``set_g0`` / ``set_s1`` / ``set_fk``
等初始化方法仍可正常使用（能取值，但没人消费）。

⚠️ **为什么废弃：它的数据模型与现在的 C++ 接口对不上。** 本类把
"基准"存成 Python 侧的 :class:`Vector` —— ``v0`` 是每个 Cell 的流体体积、
``g0`` 是每个 Face 的 cond 值、``s1`` 是 ``area/length``、``fk`` 是反算的渗透率。
而现在的 ``Seepage.update_cond(ca_v0, fa_g0, fa_igr, ...)`` 要的是**属性 ID（int）**，
基准值必须作为**模型内的自定义属性**存在（``tfc`` 里分别是 ``fv0`` / ``g0`` / ``igr``），
由 C++ ``update_cond`` 逐 bond 读取。两者不兼容，因此 ``__call__`` 里那行
``model.update_cond(ca_v0=self.v0, fa_g0=self.g0, fa_igr=self.krf)`` 传的是 Vector，
**即使不 raise 也会在 ctypes 层报类型错误**。

现在该怎么做：用 ``tfc.create(gr=...)``（自动 ``add_gr`` + 写 ``igr`` + 备份 ``g0``/``fv0``）；
或者手工 ``face.set_attr('g0', ...)`` / ``model.update_g0(...)`` 维护基准，
再由 ``tfc`` 每步的 ``_cond.iterate`` 去改 ``cond``。若需要"每步额外的 cond 修正"，
用 ``tfc`` 的 ``cond_updaters``（callable(model) 列表），不要再用这个类。

Modified by Claude, 2026-08-12
"""

from zmlx.exts import Seepage, Vector


class CondUpdater:
    """Face 导流系数更新器（已废弃）。

    原本用于管理基准孔隙体积、基准导流系数和渗透率折减，
    核心更新方法已废弃，如需此功能请用 numpy 重新实现。
    """

    def __init__(self, v0=None, g0=None, krf=None):
        """构造导流系数更新器（已废弃，见模块文档）。

        Args:
            v0: 基准孔隙体积（Vector，每个 Cell 一个值）。
                对应现在模型里的 ``fv0`` **属性**，而不是一个 Vector。
            g0: 基准导流系数（Vector，每个 Face 一个值）。
                对应现在模型里的 ``g0`` **属性**；注意它只是 Face 自定义属性数组里的
                一个槽位（C++ 未设置时是哨兵 ``1e200``），不是 bond 的专用字段。
            krf: 渗透率折减因子（本类里当"gr 编号"用，可能是一个 Interp1 或编号）。
        """
        self.v0 = v0
        self.g0 = g0
        self.krf = krf
        self.fk = None
        self.s1 = None

    def __call__(self, model, relax_factor=1.0):
        """更新 Face cond（已废弃）。

        Raises:
            NotImplementedError: 此功能已废弃。
        """
        raise NotImplementedError
        assert isinstance(model, Seepage)
        if self.v0 is not None and self.g0 is not None and self.krf is not None:
            model.update_cond(ca_v0=self.v0, fa_g0=self.g0, fa_igr=self.krf,
                              relax_factor=relax_factor)

    def set_v0(self, model):
        """将此刻各 Cell 的流体体积保存为 v0。

        注意：将全部流体视为可流动；如有固体组分请先移除。

        Args:
            model: 渗流模型（Seepage）。
        """
        assert isinstance(model, Seepage)
        self.v0 = Vector(value=[cell.fluid_vol for cell in model.cells])

    def set_g0(self, model):
        """将此刻各 Face 的 cond 保存为 g0（本类的 Vector 副本，已废弃）。

        ⚠️ 它**只把值抄进本对象的 Vector**，不会写进模型的 ``g0`` 属性，
        所以对后续的 ``update_cond`` 没有任何作用。若目的是"把当前 cond 固定成
        新的基准"，正确做法是遍历 Face 写属性::

            for face in model.faces:
                face.set_attr('g0', face.cond)

        Args:
            model: 渗流模型（Seepage）。
        """
        assert isinstance(model, Seepage)
        self.g0 = Vector(value=[face.cond for face in model.faces])

    def set_s1(self, mesh):
        """计算 Face 在长度为 1 时的面积（area / length）。

        Args:
            mesh: 网格。
        """
        self.s1 = Vector(value=[face.area / face.length for face in mesh.faces])

    def set_fk(self, model, mesh):
        """根据当前 cond 反算 Face 位置的渗透率。

        Args:
            model: 渗流模型（Seepage）。
            mesh: 网格。
        """
        vs1 = [face.area / face.length for face in mesh.faces]
        count = min(len(vs1), model.face_number)
        self.fk = Vector(
            value=[model.get_face(i).cond / vs1[i] for i in range(count)])

    # core.use(None, 'update_g0', c_void_p, c_void_p, c_void_p)

    def update_g0(self, fk=None, s1=None):
        """更新 g0（已废弃）。

        原本打算 ``g0 = fk * s1``（渗透率 × area/length）再写回模型。
        现在这个功能的**正规入口**是 :meth:`Seepage.update_g0
        <zmlx.exts.Seepage.update_g0>`（C++ ``zml::seepage::update_g0``，
        ``g0 = (area/length) * perm``，只写 g0 属性、不动 cond），
        或者直接用 numpy 批量算好再走 ``faces`` 通道写属性。

        Raises:
            NotImplementedError: 此功能已废弃，可用 numpy 重新实现。
        """
        if fk is None:
            fk = self.fk
        if s1 is None:
            s1 = self.s1
        if isinstance(fk, Vector) and isinstance(s1, Vector) and isinstance(
                self.g0, Vector):
            raise NotImplementedError
            # now, let  g0 = k * s1
            # core.update_g0(self.g0.handle, fk.handle, s1.handle)
            # 注意，此类暂时废弃了，如果必要，可以利用numpy来实现它所有的功能
