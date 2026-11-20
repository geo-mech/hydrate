"""查找线段周围的 Cell 和 Face（用于裂缝-网格交互）.

Modified by Claude, 2026-08-12
"""

from zmlx.geometries.base import seg_point_distance as get_seg_point_distance


def get_cells_around_seg(seg, dist, model):
    """返回与给定线段距离不超过 ``dist`` 的所有 Cell（要求 Cell 有 ``pos`` 属性）。

    Args:
        seg: 线段，格式 ``[p0, p1]``（两个端点的坐标序列）。
        dist: 距离阈值（与坐标同单位）。
        model: 含 ``cells`` 的模型对象（如 ``Seepage``）。

    Returns:
        list: 满足 ``seg_point_distance(seg, cell.pos) <= dist`` 的 Cell 列表。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    return [cell for cell in model.cells if
            get_seg_point_distance(seg, cell.pos) <= dist]


def get_cell_ids_around_seg(seg, dist, model):
    """返回与给定线段距离不超过 ``dist`` 的所有 Cell 的 index。

    Args:
        seg: 线段，格式 ``[p0, p1]``。
        dist: 距离阈值。
        model: 含 ``cells`` 的模型对象。

    Returns:
        list[int]: Cell 的 ``index`` 列表（顺序同 :func:`get_cells_around_seg`）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    return [cell.index for cell in get_cells_around_seg(seg, dist, model)]


def get_faces_around_seg(seg, dist, model):
    """返回与给定线段距离不超过 ``dist`` 的所有 Face（要求 Face 有 ``pos`` 属性）。

    Args:
        seg: 线段，格式 ``[p0, p1]``。
        dist: 距离阈值。
        model: 含 ``faces`` 的模型对象（如 ``Seepage``）。

    Returns:
        list: 满足 ``seg_point_distance(seg, face.pos) <= dist`` 的 Face 列表。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    return [face for face in model.faces if
            get_seg_point_distance(seg, face.pos) <= dist]


def get_face_ids_around_seg(seg, dist, model):
    """返回与给定线段距离不超过 ``dist`` 的所有 Face 的 index。

    Args:
        seg: 线段，格式 ``[p0, p1]``。
        dist: 距离阈值。
        model: 含 ``faces`` 的模型对象。

    Returns:
        list[int]: Face 的 ``index`` 列表（顺序同 :func:`get_faces_around_seg`）。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    return [face.index for face in get_faces_around_seg(seg, dist, model)]
