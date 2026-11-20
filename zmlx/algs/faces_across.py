"""查找跨裂缝两侧的 Face（裂缝面两侧配对）.

Modified by Claude, 2026-08-12
"""

from zmlx.geometries.base import point_distance, seg_point_distance


def get_faces_across(model, p0, p1):
    """返回从 ``p0`` 到 ``p1`` 的线段所穿越的 Face 的序号列表。

    做法是从离 ``p0`` 最近的 Cell 出发，每一步走向「到线段距离 + 到终点 Cell 距离」
    最小的相邻 Cell，并取连接这两个 Cell 的 Face，直到走到离 ``p1`` 最近的 Cell。
    这些 Face 连起来就是两个 Cell 之间的通道。

    Args:
        model: 网格/模型对象，需支持 ``get_nearest_cell``、``add_face``、
            ``face_number`` 等（如 ``Seepage``）。
        p0: 起点坐标。
        p1: 终点坐标。

    Returns:
        list[int]: 沿途 Face 的 index，顺序即行走顺序。

    Notes:
        要求 ``p0`` / ``p1`` 都在网格内（各自能找到最近的 Cell）；遍历中
        ``add_face`` 不允许新建 Face，否则断言失败。

        since 2024-7-16

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（算法与断言前提）。
    """
    cell_beg = model.get_nearest_cell(pos=p0)
    cell_end = model.get_nearest_cell(pos=p1)

    def get_dist(cell_pos):
        return seg_point_distance([p0, p1], cell_pos) + point_distance(
            cell_pos, cell_end.pos)

    face_ids = []
    while cell_beg.index != cell_end.index:  # 遍历的目标，是利用这些face建立这两个cell之间的通道.
        dist = [get_dist(c.pos) for c in cell_beg.cells]
        idx = 0
        for i in range(1, len(dist)):
            if dist[i] < dist[idx]:
                idx = i
        cell = cell_beg.get_cell(idx)
        # face的数量(备份以供后续检查)
        face_n = model.face_number
        face = model.add_face(cell_beg, cell)  # 此时，一定不会创建新的face
        assert face_n == model.face_number
        face_ids.append(face.index)
        cell_beg = cell

    # 返回所有的face的index
    return face_ids


def test():
    """
    测试
    """
    from zmlx.seepage_meshes.cube import create_xz
    mesh = create_xz(x_min=0, dx=1, x_max=30, z_min=0, dz=1, z_max=30, y_min=-1,
                     y_max=1)
    face_ids = get_faces_across(mesh, p0=[0, 0, 0], p1=[10, 0, 20])
    for idx in face_ids:
        face = mesh.get_face(idx)
        print(f'{idx}     {face.pos}')


if __name__ == '__main__':
    test()
