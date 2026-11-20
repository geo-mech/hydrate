"""极坐标网格生成.

Modified by Claude, 2026-08-12
"""
import math

from zmlx.exts import Mesh3, np


def create_ring(vr, angle_step=math.pi / 20.0, z=0.0):
    """
    建立一个圆环在极坐标下的规则网格。

    返回的仍然是 ``Mesh3``，但坐标含义被改写为：**x = 半径，y = 角度 [rad]，
    z = 给定值**。角度方向按 ``2π/angle_step`` 均分并周期闭合（最后一圈连回
    第 0 圈）。因此 ``Mesh3`` 的面积、体积等几何属性对本网格**不适用**。

    Args:
        vr: 半径序列（至少 2 个值）。
        angle_step: 角度步长 [rad]，默认 ``π/20``（18°）。
        z: 所有节点的 z 坐标，默认 0.0。

    Returns:
        Mesh3: 极坐标规则网格（只含 Node、Link、Face，不含 Body）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    ja = max(round(math.pi * 2.0 / angle_step), 1) + 1

    # 半径的node
    assert len(vr) >= 2

    # 角度的node
    va = np.linspace(0, math.pi * 2, ja)

    mesh = Mesh3()

    # 暂存，将所有的node的ID放入到矩阵中，方便后续建立link
    node_ids = []

    # 添加所有的node
    for ia in range(len(va) - 1):
        node_ids.append([mesh.add_node(x=r, y=va[ia], z=z).index for r in vr])

    # 添加所有的link和face
    for ia in range(len(va) - 1):
        for ir in range(len(vr) - 1):
            n00 = mesh.get_node(node_ids[ia][ir])
            n01 = mesh.get_node(node_ids[ia][ir + 1])
            n10 = mesh.get_node(
                node_ids[ia + 1 if ia + 1 < len(node_ids) else 0][ir])
            n11 = mesh.get_node(
                node_ids[ia + 1 if ia + 1 < len(node_ids) else 0][ir + 1])
            mesh.add_face(links=[
                mesh.add_link([n00, n10]),
                mesh.add_link([n00, n01]),
                mesh.add_link([n11, n10]),
                mesh.add_link([n11, n01])])

    # 完成
    return mesh


def _test1():
    assert np is not None
    vr = np.linspace(1.0, 2.0, 20)
    mesh = create_ring(vr)
    print(mesh)


if __name__ == '__main__':
    _test1()
