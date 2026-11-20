"""
定义水溶液中的溶质。主要处理密度和粘度. 假设：
溶质的质量相对于水的质量是一个比较小的量，因此：
    1、溶液的密度/粘性随着溶质的浓度而线性变化；
    2、而溶液的比热等于水的比热。

实现方式（:func:`create_solute`）：以“溶剂”的 FluDef 为模板，用二分法反解出
“纯溶质”自身的密度/粘度倍数 d，使得“质量分数 1-c 的溶剂 + c 的溶质”这一
混合物恰好等于溶剂值的 ``den_times`` / ``vis_times`` 倍；返回的 FluDef 是
**纯溶质**（不是溶液），它保留溶剂的 P×T 依赖，只是把密度表、粘度表各乘一个
常数 d，比热与溶剂相同。

**C++ 对应**：本模块不引入任何新公式，它反解的目标就是内核 ``zml/fluid.h`` 里
``fluid_ty`` 的混合规则，所以两边的数**必然一致**：

- 密度：``fluid_ty::get_den()`` = 总质量 / 总体积（体积可加，``get_vol()`` 是
  各组分体积之和）→ 由此解出 ``d = c / (1/den_times - (1 - c))``；
- 粘度：``fluid_ty::get_vis()`` = **体积加权**平均 ``Σ(v_i·μ_i)/Σv_i``
  （不是质量加权，也不是调和平均）；
- 比热：``fludef_ty::get_specific_heat()`` 只在“无组分”时可用
  （``ZML_ASSERT(_Mycomponents.empty())``）；多组分时由 ``set_fluid_property``
  把**每个叶子组分**的 cp 写进流体实例属性，``fluid_ty::get_attr()`` 再按
  **质量加权**平均 —— 而本模块让溶质沿用溶剂的 cp，所以溶液 cp 仍等于水的 cp
  （这正是上面第 2 条假设的落地方式）；
- 缩放：``res.den *= d`` / ``res.vis *= d`` 走 ``interp2_imul`` →
  ``linterp2d *= double``，即把整张 p-T 表乘同一个常数；
- 组分树：Python 的 ``FluDef.add_component`` 对应 ``fludef_ty::append``
  （``std::vector<fludef_ty> components``）。

@2025-11-20  张召彬

Modified by DeepSeek, 2026-11-20: 补实现方式（二分法反解纯溶质、按常数倍缩放、
比热不变），原有假设与署名保留。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应 —— 反解目标就是 ``fluid_ty`` 的
 den/vis 混合规则（体积可加 + 体积加权粘度）与 cp 的质量加权，以及组分树/整表
 缩放的对应关系。
"""

from zmlx.exts import FluDef, FluData


def create_solute(
        solvent: FluDef,
        c=0.01, den_times=1.0, vis_times=1.0, name=None
):
    """
    创建一个“溶质”对象。

    Args:
        solvent: “溶剂”的流体定义 (返回的“溶质”对象，将参考这个“溶剂”的密度/粘性/比热).
        c: “溶质”的质量浓度：“溶质”质量/“溶液”质量
        den_times: “溶液”的密度变化量（相对于“溶剂”）
        vis_times: “溶液”的粘性变化量（相对于“溶剂”）
        name: “溶质”的名称。如果为None，则使用“溶剂”的名称。

    Returns:
        FluDef: “溶质”的流体定义

    Notes:
        ``c`` 是**质量分数**（溶质质量 / 溶液质量），实现里断言
        ``0.0 < c <= 0.2``。``den_times`` / ``vis_times`` 是**倍数**（浓度 c 下
        溶液值 ÷ 纯溶剂值），必须为正，不是绝对密度/粘度。

        按“体积可加”的混合规则，反解出的纯溶质倍数
        ``d = c / (1/den_times - (1 - c))``，且必须落在 ``(1e-5, 1e5)`` 内
        （实现里的断言）。由此 ``den_times`` 的可行上限是 ``1/(1-c)``
        （如 c=0.1 时必须 < 1.111…），贴上限会让 ``d`` 趋于无穷而报错。
        ``vis_times`` 同理。

        返回的是**纯溶质**，不是溶液：``den`` / ``vis`` 仍是 P×T 插值表
        （溶剂表整体乘常数 d），``specific_heat`` 沿用溶剂的值；``name`` 为
        None 时沿用溶剂的名字。把它按质量分数 c 与溶剂混合，才得到
        ``den_times`` / ``vis_times`` 倍的溶液（见 :func:`zmlx.fluids._aqueous.create_aqueous`）。

        二分法比较的是 ``FluData``（内核 ``zml/fluid.h`` 的 ``fluid_ty``）上的
        混合结果：密度按“体积可加”求（``get_den``），粘度按“体积加权平均”求
        （``get_vis``），与 :mod:`zmlx.fluids._aqueous` / ``tfc`` 里最终用的规则
        完全相同，所以这里反解出的 d 拿到内核里也成立。

    Raises:
        AssertionError: ``c`` 不在 ``(0, 0.2]`` 内，或反解出的倍数超出
            ``(1e-5, 1e5)``。

    Modified by DeepSeek, 2026-11-20: 补 c 的断言范围、倍数的语义（含反解公式与
    可行上限）、以及“返回纯溶质而非溶液”的说明。

    Modified by DeepSeek, 2026-11-20: 补“二分法比较的就是内核 ``fluid_ty`` 的
    混合规则”这一对应关系。
    """
    assert 0.0 < c <= 0.2, 'c must be in (0, 0.2]'

    # 溶质的定义
    res = solvent.get_copy(name=name)

    # 定义一个包含了两个组分的流体来测试
    flu = FluData()
    flu.component_number = 2
    flu.get_component(0).mass = 1.0 - c
    flu.get_component(1).mass = c
    flu.get_component(0).den = 1
    flu.get_component(0).vis = 1

    # 计算密度(通过二分法来寻找)
    lr, rr = 1.0e-6, 1.0e6
    while rr - lr > 1.0e-8:
        den = (lr + rr) / 2.0
        flu.get_component(1).den = den
        if flu.den < den_times:
            lr = den
        else:
            rr = den
    assert 1.0e-5 < lr < rr < 1.0e5, f'density min: {lr}, max: {rr}'
    flu.get_component(1).den = (lr + rr) / 2.0

    # 计算粘性(通过二分法来寻找)
    lr, rr = 1.0e-6, 1.0e6
    while rr - lr > 1.0e-8:
        vis = (lr + rr) / 2.0
        flu.get_component(1).vis = vis
        if flu.vis < vis_times:
            lr = vis
        else:
            rr = vis
    assert 1.0e-5 < lr < rr < 1.0e5, f'viscosity min: {lr}, max: {rr}'
    flu.get_component(1).vis = (lr + rr) / 2.0

    # 根据组分1的密度和粘性来定义
    res.den *= flu.get_component(1).den
    res.vis *= flu.get_component(1).vis

    # 返回
    return res


def test():
    from zmlx import plot, add_axes2, curve
    import numpy as np

    c = 0.05

    # 溶剂
    solvent = FluDef(den=1000.0, vis=1, specific_heat=4200)

    # 溶质
    solute = create_solute(
        solvent, c=c,
        den_times=1.05, vis_times=1.05)

    # 流体的定义
    flu = FluData()
    flu.component_number = 2
    flu.get_component(0).den = solvent.get_den(10e6, 300)
    flu.get_component(0).vis = solvent.get_vis(10e6, 300)
    flu.get_component(1).den = solute.get_den(10e6, 300)
    flu.get_component(1).vis = solute.get_vis(10e6, 300)

    # 计算溶液的密度和粘性随着浓度的变化趋势
    vx = np.linspace(0.0, c * 2, 100)
    y1 = []
    y2 = []

    for x in vx:
        # 创建流体
        flu.get_component(0).mass = 1.0 - x
        flu.get_component(1).mass = x
        y1.append(flu.den)
        y2.append(flu.vis)

    def show(fig):
        add_axes2(fig, curve, vx, y1, nrows=2, ncols=1, index=1,
                  xlabel='c', ylabel='Density')
        add_axes2(fig, curve, vx, y2, nrows=2, ncols=1, index=2,
                  xlabel='c', ylabel='Viscosity')

    plot(show, tight_layout=True)


if __name__ == '__main__':
    test()
