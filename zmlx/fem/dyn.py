"""
用以构建有限元问题等价的DynSys对象
"""
from typing import List, Optional

from zmlx.exts import DynSys, LinearExpr


def add_elements(dyn, elements, matrices):
    """把各单元的刚度矩阵累加到 DynSys 的节点受力表达式。

    Args:
        dyn: 已设置好自由度数量的 DynSys。
        elements: 各单元关联的自由度索引列表。
        matrices: 与 elements 一一对应的单元刚度矩阵。

    Raises:
        IndexError, TypeError: 矩阵缺行/缺列或元素不可用，由索引/运算直接抛出。
        ValueError: 某单元刚度矩阵的对角元素为负。

    Modified by DeepSeek, 2026-12-22: 不再用 try/except 吞掉逐项组装异常；
        非法矩阵必须显式失败，避免返回缺少刚度项的错误模型。
    """
    # 设置单元刚度矩阵
    assert len(elements) == len(matrices), "单元的数量必须与单元刚度矩阵的数量相同"
    n_dof = dyn.size

    for i_elem in range(len(elements)):
        element = elements[i_elem]
        matrix = matrices[i_elem]  # 这里，不会检查矩阵的大小，必须确保矩阵的大小与单元关联的自由度的数量相同

        for i0 in range(len(element)):
            i_dof0 = element[i0]
            assert 0 <= i_dof0 < n_dof, f"单元{i_elem}的自由度索引{i_dof0}超出范围"
            lexpr = dyn.get_p2f(i_dof0)
            assert isinstance(lexpr, LinearExpr)

            for i1 in range(len(element)):
                i_dof1 = element[i1]
                assert 0 <= i_dof1 < n_dof, f"单元{i_elem}的自由度索引{i_dof1}超出范围"
                # 刚度矩阵的元素
                k = matrix[i0][i1]
                if i0 == i1 and not k >= 0:
                    raise ValueError(
                        f"单元{i_elem}的刚度矩阵元素({i0},{i1})必须非负")
                lexpr.add(index=i_dof1, weight=-k)


def create_dyn(
        masses: List[float],
        elements: List[List[int]],
        matrices,
        velocities: Optional[List[float]] = None,
        displacements: Optional[List[float]] = None,
        forces: Optional[List[float]] = None,
):
    """
    创建有限元问题等价的DynSys对象.
    其中DynSys的每一个自由度代表的是对应自由度的“位移”（或者“转角”），即相对于初始平衡位置的偏移的量。

    Args:
        masses: 自由度的质量（或者转动惯量）列表。函数将根据此List的长度来决定自由度的大小.
        elements: 单元列表。其中的每一个元素都是一个列表，包含了该单元关联的自由度的索引。
            注意，如果一个体系包含了多种单元，那么，就在这里全部给定.
            每一个element可以不同，但是必须和相应的matrix对应
        matrices: 单元刚度矩阵列表，每个元素都是一个二维数组，
            代表该单元的刚度矩阵
                （矩阵的大小，必须等于该单元关联的自由度的数量）.
            如果一个体系有多种单元，也全部在这里给定.
        displacements: 自由度的位移（或者转角）列表。
            如果为None，则默认所有自由度位移为0。
        velocities: 自由度的速度（或者角速度）列表。
            如果为None，则默认所有自由度速度为0。
        forces: 节点力（或者对应于转动的力矩）列表。
            如果为None，则默认所有节点力为0。

    Returns:
        有限元问题等价的DynSys对象
    """
    n_dof = len(masses)  # 自由度的数量

    # 参数检查
    if velocities is not None:
        assert n_dof == len(velocities), "自由度的速度的数量和自由度数量必须相同"
    if displacements is not None:
        assert n_dof == len(displacements), "自由度的位移的数量和自由度数量必须相同"
    if forces is not None:
        assert n_dof == len(forces), "节点力的数量和自由度数量必须相同"

    # 初始化DynSys对象
    dyn = DynSys()
    dyn.size = n_dof

    # 设置初始的状态
    for i_dof in range(n_dof):
        assert masses[i_dof] > 0, f"自由度{i_dof}的质量必须大于0"
        dyn.set_mass(i_dof, masses[i_dof])  # 必须设置质量
        if velocities is None:
            dyn.set_vel(i_dof, 0.0)
        else:
            dyn.set_vel(i_dof, velocities[i_dof])
        if displacements is None:
            dyn.set_pos(i_dof, 0.0)
        else:
            dyn.set_pos(i_dof, displacements[i_dof])
        if forces is not None:
            f = forces[i_dof]
            lexpr = dyn.get_p2f(i_dof)
            assert isinstance(lexpr, LinearExpr)
            lexpr.c = f  # 常数项c代表节点力f

    # 设置单元刚度矩阵
    add_elements(dyn, elements, matrices)

    # 返回DynSys对象
    return dyn
