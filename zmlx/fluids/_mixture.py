"""混合物的定义（把多个单组分 FluDef 合成一个多组分 FluDef）。

与 :func:`zmlx.fluids._aqueous.create_aqueous` 的区别：本函数不做“溶质”推导，
只把给定的组分逐个 ``add_component``（内部是拷贝），组分的密度/粘度/比热保持
原样，混合物整体属性由 C++ 侧按组分混合规则计算。

⚠ 这里**只定义组分树，不定义配比**：``fludef_ty`` 里没有质量/体积分数（那些在
``fluid_ty`` 的每个 ``fludata_ty`` 上，是模型初始化时才设定的），所以“怎么混”
要等到 ``tfc`` 里给每个 Cell 赋质量之后才确定；本函数只决定“混合物的组分是谁、
各组分的 p-T 物性表长什么样”。

**C++ 对应**：内核 ``zml/fluid.h`` 的 ``fludef_ty`` 组分树（``components`` 是
可递归的 ``std::vector<fludef_ty>``，Python ``add_component`` → ``fludef_ty::append``）。
多组分 ``fludef_ty`` 的 ``den`` / ``vis`` / ``specific_heat`` 都不可直接读
（C++ 里 ``get_den`` 等带 ``ZML_ASSERT(_Mycomponents.empty())``）；真正的混合发生在
``fluid_ty``（Cell 里的流体实例）上：

- 密度 ``get_den()`` = Σ质量 / Σ体积（体积可加）；
- 粘度 ``get_vis()`` = **体积加权**平均；
- 比热/其它属性 ``get_attr()`` = **质量加权**平均。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: 补“只定义组分树、不定义配比”的说明与 C++ 对应
（``fludef_ty`` 组分树 + ``fluid_ty`` 的三条混合规则）。
"""

from zmlx.exts import FluDef


def create_mixture(name: str, *components: FluDef, **others) -> FluDef:
    """
    创建混合物的定义

    Args:
        name: 混合物的名字，写入返回 FluDef 的 ``name``；不能为空。
        *components: 若干单组分 FluDef（要求 ``component_number == 0`` 且名字
            非空）；非 FluDef 的实参会被静默忽略。
        **others: 以关键字给出的组分，键名即组分名，例如
            ``create_mixture('gas', ch4=..., h2o=...)``；值必须是单组分 FluDef，
            否则静默忽略。

    Returns:
        FluDef: 多组分流体定义（``component_number`` = 实际加入的组分数），可直接
        用于 ``tfc.create(fludefs=[...])``。因为是多组分，整体 ``den`` / ``vis``
        由组分混合计算，不能再通过 ``.den`` / ``.vis`` 取插值表。

    Notes:
        配比不在返回值里：``FluDef`` 只有组分树，每个组分的质量是模型初始化时
        由 ``tfc`` 设定的。把本定义交给 ``tfc.create(fludefs=[...])`` 后，每个
        Cell 里会按组分数建出对应的 ``FluData`` 分量，混合规则由内核
        ``fluid_ty`` 决定（密度体积可加、粘度体积加权、其它属性质量加权）。

    Raises:
        AssertionError: ``name`` 为空，或位置参数里的组分名字为空 / 不是单组分。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns、静默忽略规则与断言条件。

    Modified by DeepSeek, 2026-11-20: 补 Notes —— 配比不在 FluDef 里、由模型初始化
    时设定，混合发生在内核 ``fluid_ty``。
    """
    assert len(name) > 0, "The name of the mixture is empty."
    res = FluDef(name=name)

    for c in components:
        if isinstance(c, FluDef):
            assert len(c.name) > 0, "The name of the component is not empty."
            assert c.component_number == 0, "The component of the mixture must be a single component."
            res.add_component(c)

    for k, v in others.items():
        if isinstance(v, FluDef):
            assert isinstance(k, str), "The component of the mixture must be a string."
            assert isinstance(v, FluDef), "The component of the mixture must be a FluDef."
            assert v.component_number == 0, "The component of the mixture must be a single component."
            res.add_component(name=k, flu=v)
    return res


def test():
    from zmlx.fluids import h2o, ch4
    gas = create_mixture('gas', ch4=ch4.create(), h2o=h2o.create())
    print(gas)


if __name__ == '__main__':
    test()
