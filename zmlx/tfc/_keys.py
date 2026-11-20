"""
用于管理Seepage的动态属性

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-10-17: warnings.warn -> zmlx.system.warn（弃用统计）
"""


from zmlx.system import warn
from zmlx.exts import Seepage


class DynKeys:
    """
    动态属性键的注册器：把「键名」映射到模型内分配的整数 ID。

    模型里的自定义属性没有固定 ID，首次注册时按顺序分配，键名带实体前缀
    （``m_`` 模型 / ``n_`` Cell / ``b_`` Face / ``f_`` 流体 / ``fr_`` 裂缝 /
    ``ve_`` 顶点，后缀是键名，如 ``m_dt``）。**同一个键重复注册返回同一个 ID**，
    所以可以每次用到时现取。

    一般不要直接构造，用 :func:`model_keys` / :func:`cell_keys` /
    :func:`face_keys` / :func:`flu_keys` 拿到对应实体的注册器::

        mk = model_keys(model)
        ca = cell_keys(model)
        model.set_attr(mk.dt, 3600.0)          # mk.dt 即 model.reg_model_key('dt')
        cell.set_attr(ca.temperature, 280.0)   # ca.temperature 即 Cell 的键

    Modified by DeepSeek, 2026-11-20: 补类文档 —— 前缀表、重复注册返回同 ID、
    与 model_keys / cell_keys 的关系和用法（原为一句「用于管理Seepage的动态属性」）。
    """

    def __init__(self, model=None, ty=None):
        """
        绑定一个模型与前缀。

        Args:
            model: Seepage 模型；不是 Seepage 时内部新建一个空模型（仅用于取键名）。
            ty: 键前缀（``'m_'`` / ``'n_'`` / ``'b_'`` / ``'f_'`` 等）；
                不是字符串时用空串。

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
        """
        if isinstance(model, Seepage):
            self.model = model
        else:
            self.model = Seepage()

        if isinstance(ty, str):
            self.ty = ty
        else:
            self.ty = ''

    def reg_key(self, item):
        """
        注册一个键并返回它的整数 ID（已注册过则返回原 ID）。

        Args:
            item: 键名（不带前缀，如 ``'dt'`` / ``'temperature'``）。

        Returns:
            int: 模型内该键的 ID

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns 与「重复注册返回原 ID」。
        """
        assert isinstance(item, str)
        return self.model.reg_key(self.ty, item)

    def reg_keys(self, *keys):
        """
        批量注册多个键（不返回 ID；之后用 :meth:`reg_key` / 属性访问取）。

        Args:
            *keys: 键名（不带前缀）。

        Returns:
            None

        Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 25 字）。
        """
        for key in keys:
            self.reg_key(key)

    def __getattr__(self, item):
        """
        属性式取键：``mk.dt`` 等价于 ``mk.reg_key('dt')``（注册并返回 ID）。

        Args:
            item: 键名（Python 属性名，**不能带前缀**）。

        Returns:
            int: 该键的 ID

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前是魔法方法、无文档）。
        """
        return self.reg_key(item)

    def __getitem__(self, item):
        """
        下标式取键：``mk['dt']`` 等价于 ``mk.reg_key('dt')``。

        Args:
            item: 键名（字符串）。

        Returns:
            int: 该键的 ID

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无文档）。
        """
        return self.reg_key(item)

    def get_keys(self):
        """
        返回模型上已注册的全部键（原样转给 ``model.get_keys()``）。

        Returns:
            dict: 键信息（由 C++ 侧返回，结构与 ``Seepage.get_keys`` 一致）

        Modified by DeepSeek, 2026-11-20: 补 docstring（此前无文档）。
        """
        return self.model.get_keys()


def model_keys(m=None):
    """
    注册并返回用于model的键值 (与 model.reg_model_key 保持一致)

    用法：``mk = model_keys(model)`` 之后，``mk.dt`` / ``mk.time`` 等每次访问都会
    注册并返回该模型上的属性ID（前缀 ``m_``，所以 ``dt`` 的模型键名是 ``m_dt``）。

    tfc 的标准模型属性：``dt`` / ``time`` / ``step``（时间推进）、``cfl`` /
    ``flow_cfl`` / ``thermal_cfl``（CFL）、``dt_min`` / ``dt_max``（步长硬约束）、
    ``vis_min`` / ``vis_max``（粘性上下限），以及已弃用的 ``dv_relative``
    （= cfl，2027-6-17 移除）。``dt_next`` **不是**模型属性（存在 text 配置里）。
    每个键的含义、写入方与消费方见 :mod:`zmlx.tfc._main` 的模块文档。


    Args:
        m: Seepage 模型；None 时新建一个空模型（只用于取键）。

    Returns:
        DynKeys: 绑定 ``m_`` 前缀的注册器
    Modified by DeepSeek, 2026-11-19: 补 ``m_`` 前缀、标准模型属性清单、dv_relative
    弃用与 dt_next 不是属性的说明。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    return DynKeys(m, 'm_')


def cell_keys(m=None):
    """
    注册并返回用于cell的键值 (与 model.reg_cell_key 保持一致)

    用法：``ca = cell_keys(model)`` 之后，``ca.temperature`` / ``ca.mc`` 等每次访问
    都会注册并返回该模型上的属性ID（前缀 ``n_``，所以 ``temperature`` 的模型键名是
    ``n_temperature``）。

    ⚠️ ``ca.temperature`` **不是** ``Cell.temperature``（``Cell`` 没有这个成员），
    它是自定义属性的ID；读写要用 ``cell.set_attr(ca.temperature, 值)`` /
    ``cell.get_attr(ca.temperature)``。

    tfc 的标准 Cell 键：``temperature`` / ``mc`` / ``g_heat``（由 ``set_cell`` /
    ``set_model`` / ``create`` 写）、``fv0``（``bk_fv=True`` 时写）、``vol``（由
    ``add_mesh`` / ``set_cell`` 写）、``pre``（由流动求解写回），以及历史遗留的
    ``temp_variable``（tfc 不使用）。每个键的含义、写入方与消费方见
    :mod:`zmlx.tfc._main` 的模块文档。


    Args:
        m: Seepage 模型；None 时新建一个空模型。

    Returns:
        DynKeys: 绑定 ``n_`` 前缀的注册器
    Modified by DeepSeek, 2026-11-19: 补 Cell 键前缀 ``n_``、标准键清单、与 Cell
    成员的区别，并指向 ``zmlx.tfc._main`` 的逐键说明；``fv0`` 注明只在
    ``bk_fv=True`` 时写。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    return DynKeys(m, 'n_')


def face_keys(m=None):
    """
    注册并返回用于face的键值(与 model.reg_face_key 保持一致)

    用法：``fa = face_keys(model)`` 之后，``fa.area`` / ``fa.g0`` 等每次访问都会
    注册并返回该模型上的属性ID（前缀 ``b_``，所以 ``g0`` 的模型键名是 ``b_g0``）。

    ⚠️ ``fa.g0`` **不是** ``Face.g0`` —— ``Face`` 没有这个成员，它是一个自定义
    属性的ID；读写要用 ``face.set_attr(fa.g0, 值)`` / ``face.get_attr(fa.g0)``。
    ``g0``（基准导流系数）的语义见 ``Seepage.update_cond`` / ``update_g0``。

    tfc 的标准 Face 键：``area`` / ``length``（``add_mesh`` 或 ``set_face`` 写）、
    ``perm`` / ``g_heat``（``set_face`` / ``set_model`` / ``create`` 写）、``g0``
    （还要 ``bk_g=True``）、``igr``（还要显式给 ``igr``）；``rate`` / ``inertia``
    只在要算惯性时由用户自己注册、赋值（tfc 不写）。每个键的含义、写入方与消费方
    见 :mod:`zmlx.tfc._main` 的模块文档。


    Args:
        m: Seepage 模型；None 时新建一个空模型。

    Returns:
        DynKeys: 绑定 ``b_`` 前缀的注册器
    Modified by DeepSeek, 2026-11-19: 补充标准 Face 键清单，并指向
    ``zmlx.tfc._main`` 的逐键说明；``g0`` / ``igr`` 注明额外的写入前提。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    return DynKeys(m, 'b_')


def flu_keys(m=None):
    """
    注册并返回用于flu的键值(与 model.reg_flu_key 保持一致)

    用法：``fa = flu_keys(model)`` 之后，``fa.temperature`` / ``fa.specific_heat``
    等每次访问都会注册并返回该模型上的属性ID（前缀 ``f_``，所以 ``temperature``
    的模型键名是 ``f_temperature``）。

    ⚠️ ``FluData`` 没有 ``temperature`` / ``specific_heat`` 的同名 Python 属性；
    读写要用 ``flu.get_attr(fa.temperature)`` / ``flu.set_attr(fa.temperature, 值)``
    （``Fluid`` 实例的 ``get_attr`` 也可以直接传字符串 ``'temperature'``）。

    tfc 的标准流体键只有两个：``temperature``（温度 K，由 set_cell / _heating /
    exchange_heat 写）与 ``specific_heat``（比热 J/(kg·K)，初始化时从 FluDef 复制）。
    详见 :mod:`zmlx.tfc._main` 的模块文档；``mass`` / ``den`` / ``vis`` / ``vol``
    是原生量，不是属性键。


    Args:
        m: Seepage 模型；None 时新建一个空模型。

    Returns:
        DynKeys: 绑定 ``f_`` 前缀的注册器
    Modified by DeepSeek, 2026-11-19: 补 ``f_`` 前缀、标准键清单、与原生量的区别，
    并指向 ``zmlx.tfc._main`` 的逐键说明。

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns 等说明。
    """
    return DynKeys(m, 'f_')


def frac_keys(m=None):
    """
    注册并返回用于 Fracture 的键值（前缀 ``fr_``）。

    ⚠️ 已弃用（2026-4-9 后移除）：请改用 :class:`zmlx.utils.AttrKeys`；
    将裂缝属性塞进 seepage 并不是好做法。

    Args:
        m: Seepage 模型；None 时内部新建一个空模型（只用于取键）。

    Returns:
        DynKeys: 绑定 ``fr_`` 前缀的注册器

    Modified by DeepSeek, 2026-11-20: 补弃用说明与 Args / Returns（原为 53 字）。
    """
    warn(
        'please use zmlx.utils.AttrKeys instead, '
        'this function will be removed after 2026-4-9',
        DeprecationWarning, stacklevel=2)
    return DynKeys(m, 'fr_')


def vtx_keys(m=None):
    """
    注册并返回用于 Vertex 的键值（前缀 ``ve_``）。

    ⚠️ 已弃用（2026-4-9 后移除）：请改用 :class:`zmlx.utils.AttrKeys`；
    将顶点属性塞进 seepage 并不是好做法。

    Args:
        m: Seepage 模型；None 时内部新建一个空模型（只用于取键）。

    Returns:
        DynKeys: 绑定 ``ve_`` 前缀的注册器

    Modified by DeepSeek, 2026-11-20: 补弃用说明与 Args / Returns（原为 50 字）。
    """
    warn(
        'please use zmlx.utils.AttrKeys instead, '
        'this function will be removed after 2026-4-9',
        DeprecationWarning, stacklevel=2)
    return DynKeys(m, 've_')


def test():
    """
    自测入口（直接运行本模块时调用），不参与正式流程。

    Modified by DeepSeek, 2026-11-20: 补 docstring（此前无）。
    """
    ck = cell_keys()
    print(ck.x, ck.y, ck.z)
    print(ck.v)
    print(ck.s)
    print(ck.x, ck.y, ck.z)
    print(ck.v)
    print(ck.s)
    print(ck.get_keys())


if __name__ == '__main__':
    test()
