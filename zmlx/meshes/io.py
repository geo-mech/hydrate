"""Mesh3 文件读写（trimesh 格式）.

Modified by Claude, 2026-08-12
"""
from zmlx.exts import Mesh3


def load_trimesh(node_file, triangle_file, i_beg=0, encoding=None):
    """
    从文本文件读取节点和三角形，构建 ``Mesh3``（每个三角形一个 Face）。

    节点文件每行 2 或 3 个浮点数（x y [z]），不足 3 列时 z 补 0；
    三角形文件每行 3 个编号，按编号建 Link 与 Face。**不创建 Body**。

    Args:
        node_file: 节点文件路径。
        triangle_file: 三角形文件路径。
        i_beg: 三角形文件中节点编号的起始值（读取时减去它），默认 0。
        encoding: 打开文件用的编码，None 表示使用平台默认。

    Returns:
        Mesh3: 含 Node、Link、Face 的网格（不含 Body）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档。
    """
    mesh = Mesh3()

    with open(node_file, 'r', encoding=encoding) as file:
        for line in file.readlines():
            values = [float(w) for w in line.split()]
            if len(values) > 0:
                pos = []
                for i in range(3):
                    if i < len(values):
                        pos.append(values[i])
                    else:
                        pos.append(0)
                mesh.add_node(*pos)

    with open(triangle_file, 'r', encoding=encoding) as file:
        for line in file.readlines():
            values = [float(w) for w in line.split()]
            if len(values) == 3:
                nodes = [mesh.get_node(round(x - i_beg)) for x in values]
                l01 = mesh.add_link(nodes=[nodes[0], nodes[1]])
                l12 = mesh.add_link(nodes=[nodes[1], nodes[2]])
                l20 = mesh.add_link(nodes=[nodes[2], nodes[0]])
                mesh.add_face(links=[l01, l12, l20])

    return mesh
