"""
槽函数（slots）：按名字取回调的注册表。

``tfc`` 的定时器 / 步进器 / 砂运移等按名字在 ``model.temps['slots']`` 里找回调，找不到
时退回这里的 ``standard_slots``（目前只有 ``print``）。:func:`get_slots` 把两者合并成
一张表，:func:`get_slot` 先查用户的、再查标准表。``iterate(slots={...})`` /
``solve(slots={...})`` 传入的就是这张表。

预定义槽函数（standard_slots）.

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 补模块文档 —— 作用、在 iterate 里的位置/调用时机、关键约定。
"""
# 一些预定义函数
standard_slots = {'print': print}


def get_slots(slots=None):
    """
    返回合并后的槽函数表（自定义 + 标准）。

    Args:
        slots: 用户提供的 dict（名字 -> 可调用）；None 表示只用标准槽。

    Returns:
        dict: 新字典（标准槽在前、用户槽覆盖同名键）

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 24 字）。
    """
    if isinstance(slots, dict):
        return {**standard_slots, **slots}
    else:
        return standard_slots.copy()


def get_slot(name, *, slots=None):
    """
    按名字取槽函数：先查 ``slots``，再查标准槽。

    Args:
        name: 槽的名字（非字符串直接返回 None）。
        slots: 用户的槽字典（关键字参数）。

    Returns:
        可调用对象；两处都找不到时返回 None

    Modified by DeepSeek, 2026-11-20: 补 Args / Returns（原为 42 字）。
    """
    if not isinstance(name, str):
        return None

    if slots is not None:
        f = slots.get(name)
        if f is not None:
            return f

    return standard_slots.get(name)
