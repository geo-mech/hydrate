"""水蒸气（H₂O 气相）的流体定义，基于 NIST 数据表。

相态：**气相侧数据表**（表内密度 6.6~258 kg/m³，全部是气相量级）。密度、粘度都是
本目录 ``den.txt`` / ``vis.txt`` 里的 P×T 插值表（:class:`zmlx.exts.Interp2`
序列化文件），比热取常数 1850 J/(kg·K)。**无采样参数** —— 表已经被固定下来，
``create`` 只接受 ``name``。

数值来源（见同目录 ``create_data.py`` 的模块 docstring）：

- 数据取自 NIST Chemistry WebBook；
- 状态方程：Wagner & Pruss (2002), *The IAPWS Formulation 1995 ...*,
  J. Phys. Chem. Ref. Data 31(2) 387-535；
- 粘度：Huber et al. (2009), *New International Formulation for the Viscosity
  of H2O*, J. Phys. Chem. Ref. Data 38(2) 101-125。

``create_data.py`` 用 30 个压力节点（1~30 MPa）× 8 个温度节点（250~600 K）做
线性二维插值，再把 **250~300 K 这一段**按 0.1 MPa / 1 K 采样存表。所以表里只有
高压段：实测有效域是 P 1.0e6~3.01e7 Pa、T 250~301 K（比 ``create_data.py`` 里
写的 ``p_max=30e6`` / ``t_max=300`` 各多一步，因为 ``.txt`` 是用旧版内核
``Interp2.create`` 存下来的）。**域外查询会被夹到最近的边界值**（Python 侧
``Interp2.get`` 默认 ``no_external=True``，内核 ``set_fluid_property`` 也走
``get_no_external``），不报错、不外推。

⚠ 该表只覆盖 250~300 K 的**高压**段（1 MPa 起），而且**不是该 (P, T) 下的平衡态
水**：300 K/1 MPa 的平衡态是液态，CoolProp（IAPWS-97）给 996.96 kg/m³，本表给
6.65 kg/m³（差约 150 倍）；250 K/1 MPa 更是低于冰点（Tmelt ≈ 273.09 K）。所以
本表只能当“气相水”的物性用，**不要**拿它算该 (P, T) 下真实的水 —— 那要用
:func:`zmlx.fluids.h2o.create`（液态，272~300 K）或
:func:`zmlx.fluids.nist.h2o.create`（NIST 表，274~329 K、2~99 MPa）。

另外，常压水蒸气不在表内：1 atm 会被夹到 1 MPa 的边界值。量级参考：1 MPa/300 K
约 6.6 kg/m³，30 MPa/250 K 约 258 kg/m³。

**C++ 对应**：**内核无对应实现**。``zml/data/`` 只有**液态**水的关联式
（``h2o.h`` 的 ``get_h2o_density`` / ``get_h2o_viscosity``，Sanchez et al. 2018
Eq. 1/17，另见别名 ``water.h``），没有水蒸气的 EOS 或数据表；``zml/dll/exports/
h2o.h`` 导出的也只有这两个液态函数。气相水在本仓库里纯粹是 Python 侧的数据表，
内核只通过 ``FluDef``（``zml/fluid.h`` 的 ``fludef_ty``）的 ``den`` / ``vis``
插值表和 ``specific_heat`` 常数消费它。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补相态、数据来源（NIST / IAPWS-95 / Huber
2009）、表的采样窗口与实测有效域、域外夹取行为，以及 C++ 无对应实现的说明。

Modified by DeepSeek, 2026-11-20: 补“表值不是该 (P, T) 下的平衡态水”的实测对比
（300 K/1 MPa：CoolProp 996.96 vs 本表 6.65 kg/m³；250 K 低于冰点），并写明该
用哪个模块算真实的水。
"""
import os

from zmlx.exts import Interp2, FluDef


def create(name=None):
    """创建气相水（水蒸气）的流体定义。

    密度、粘度直接从本子包目录下的 ``den.txt`` / ``vis.txt`` 读入，比热取常数
    1850 J/(kg·K)。

    Args:
        name: 写入 ``FluDef.name`` 的名字；None（默认）则保持空串 ``''``。

    Returns:
        FluDef: 气相水定义。``den`` / ``vis`` 是 P×T 插值表（有效域实测约
        P 1.0e6~3.01e7 Pa、T 250~301 K，域外夹到边界值），``specific_heat``
        为常数 1850 J/(kg·K)。可直接用于 ``tfc.create(fludefs=[...])``。

    Notes:
        本函数**不生成**数据，只加载同目录的序列化文件；要改范围或重算，得改
        ``create_data.py`` 并重新生成那两个 ``.txt``（再存一次即可）。
        比热 1850 是查表得到的常数（见函数内的参考链接），不随 P、T 变化。

    Modified by DeepSeek, 2026-11-20: 新增函数 docstring（原先没有），补 Args/
        Returns、表来源与有效域、域外夹取，以及“不生成数据、只加载”的说明。
    """
    # 水蒸气的比热参考：
    # https://zhidao.baidu.com/question/304769103441864644.html
    return FluDef(
        den=Interp2(path=os.path.join(os.path.dirname(__file__), 'den.txt')),
        vis=Interp2(path=os.path.join(os.path.dirname(__file__), 'vis.txt')),
        specific_heat=1850.0, name=name)


create_flu = create

if __name__ == '__main__':
    flu = create_flu()
    print(flu)
    try:
        from zmlx.plt import show_field2

        show_field2(flu.den, [1e6, 20e6], [270, 290])
        show_field2(flu.vis, [1e6, 20e6], [270, 290])
    except Exception:
        pass
