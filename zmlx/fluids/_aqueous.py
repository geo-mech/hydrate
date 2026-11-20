"""水溶液的定义（水 + 若干溶质）。

把一个“水”的 FluDef 与若干“溶质”组合成一个**多组分**的 FluDef：组分 0 是水，
其后每个溶质由 :func:`zmlx.fluids.solution.create_solute` 生成（即对纯水的密度/
粘度表按常数倍缩放，比热沿用水的比热）。

**浓度定义**：每个溶质的 ``c`` 是**质量分数**（溶质质量 / 溶液质量，``0 < c <= 0.2``），
不是体积分数、也不是摩尔浓度。``den_times`` / ``vis_times`` 是在该浓度下“溶液值 ÷
纯水值”的**倍数**，不是绝对物性。

**C++ 对应**：返回的是内核 ``zml/fluid.h`` 的 ``fludef_ty`` 组分树
（``std::vector<fludef_ty> components``，Python 的 ``add_component`` 对应
``fludef_ty::append``）。整体物性由内核按组分混合规则算，不在 Python 侧：

- 密度 ``fluid_ty::get_den()`` = Σ质量 / Σ体积（体积可加）；
- 粘度 ``fluid_ty::get_vis()`` = **体积加权**平均 ``Σ(v_i·μ_i)/Σv_i``；
- 比热 ``fluid_ty::get_attr()`` = 各组分 cp 的**质量加权**平均（cp 由
  ``set_fluid_property`` 写进每个叶子组分）。

因为溶质沿用水的 cp，所以“溶液 cp = 水 cp”这条假设就是这样落地的。

默认的水是 :func:`zmlx.fluids.h2o.create`（液态水，272~300 K、1~40 MPa）。
返回的 FluDef 可直接用于 ``tfc.create(fludefs=[...])``。

⚠ 组分树的 P×T 依赖来自水（以及按水表缩放的溶质），所以水的采样域（默认
272~300 K、1~40 MPa）就是整个溶液的有效范围；超出后查表被夹到边界值，不外推。

Modified by DeepSeek, 2026-11-20: 新增模块 docstring（原先没有）。

Modified by DeepSeek, 2026-11-20: 补浓度定义（质量分数）、C++ 组分树与三条混合
规则（密度体积可加 / 粘度体积加权 / 比热质量加权），以及有效范围随溶剂。
"""

from typing import Optional, List, Any

from zmlx.exts import FluDef
from zmlx.fluids.h2o import create as create_h2o
from zmlx.fluids.solution import create_solute


def create_aqueous(name: str = 'liq', *, h2o: Optional[FluDef] = None, solutes: Optional[List[List[Any]]] = None,
                   **others):
    """
    创建水溶液定义. 其中h2o是水的定义。在此基础上，添加各种溶质。每一个溶质都是一个List或者Tuple，格式为：
        name(名字), c(基准浓度), den_times(基准浓度下密度相对于纯水的比例), vis_times(基准浓度下粘度相对于纯水的比例)

    关于密度随浓度线性变化的文献依据，参见：
        zmlx/fluids/aqueous_density_linearity.md

    Args:
        name: 溶液的名字，写入返回 FluDef 的 ``name``（默认 ``'liq'``）。
        h2o: 水的流体定义，需为单组分（``component_number == 0``）。None 则用
            :func:`zmlx.fluids.h2o.create`（默认液态水）。添加为组分时用它自己的
            名字；若名字为空串，则组分名为 ``'h2o'``。
        solutes: 溶质列表，每项为 list/tuple：``[name, c, den_times, vis_times]``。
            ``name`` 必给；``c`` 默认 0.1、``den_times`` 默认 1.0、
            ``vis_times`` 默认 1.0（只给名字，如 ``['nacl']``，即全用默认值）。
            三个数值的含义见 :func:`zmlx.fluids.solution.create_solute`：
            ``c`` 是质量分数（0 < c <= 0.2），两个 times 是浓度 c 下溶液密度/
            粘度相对纯水的倍数。
        **others: 与 ``solutes`` 同格式的溶质，键名即溶质名，例如
            ``create_aqueous(nacl=[0.1, 1.1, 1.2])``；值需为可 ``len()`` 的序列，
            空 list 表示全用默认值。

    Returns:
        FluDef: 多组分流体定义，``component_number`` = 1 + 溶质个数；组分 0 是水，
        其余依次为各溶质。因为是多组分，整体 ``den`` / ``vis`` 由组分混合计算，
        不能再通过 ``.den`` / ``.vis`` 取插值表（会触发断言）。

    Notes:
        这里只负责“拼装”：组分的 ``den`` / ``vis`` 仍是各自的 p-T 表，混合发生在
        内核（``zml/fluid.h`` 的 ``fluid_ty``）——密度按体积可加、粘度按体积加权、
        cp 按质量加权。所以溶液的疏密/粘稠程度取决于每个溶质在 ``c`` 下反解出的
        那个倍数（见 :func:`zmlx.fluids.solution.create_solute`）。

    Raises:
        AssertionError: 某个溶质项为空（``len(solute) == 0``），或 ``c`` /
            ``den_times`` / ``vis_times`` 超出 :func:`create_solute` 的可行域。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（默认值、质量分数、倍数语义、
    多组分返回值的注意事项）。

    Modified by DeepSeek, 2026-11-20: 补 Notes —— “拼装”与“混合”的分工（混合在内核）。
    """
    if h2o is None:
        h2o = create_h2o()

    liq = FluDef(name=name)
    liq.add_component(h2o, name='h2o' if len(h2o.name) == 0 else h2o.name)

    if solutes is not None:
        for solute in solutes:
            assert len(solute) > 0
            name, opt = solute[0], solute[1:]
            sol = create_solute(
                solvent=h2o,
                c=opt[0] if 0 < len(opt) else 0.1,
                den_times=opt[1] if 1 < len(opt) else 1.0,
                vis_times=opt[2] if 2 < len(opt) else 1.0
            )
            liq.add_component(sol, name=name)

    for name, opt in others.items():
        sol = create_solute(
            solvent=h2o,
            c=opt[0] if 0 < len(opt) else 0.1,
            den_times=opt[1] if 1 < len(opt) else 1.0,
            vis_times=opt[2] if 2 < len(opt) else 1.0
        )
        liq.add_component(sol, name=name)
    return liq


def test_1():
    liq = create_aqueous(
        solutes=[
            ['co2'],
            ['Ca+'],
        ],
        he=[0.1, 1.1, 1.0],
        h2=[]
    )
    for c in liq.components:
        print(c)


if __name__ == '__main__':
    test_1()
