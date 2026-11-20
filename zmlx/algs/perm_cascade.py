"""渗透率级联平均（串联与并联等效渗透率计算）.

Modified by Claude, 2026-08-12
"""

def get_average2(l1, k1, l2, k2):
    """返回两段串联（长度 ``l1`` / ``l2``，渗透率 ``k1`` / ``k2``）的等效渗透率。

    串联公式：``k = k1*k2*(l1+l2) / (l1*k2 + l2*k1)``。

    Args:
        l1: 第一段长度，必须 ``> 0``。
        k1: 第一段渗透率；``<= 0`` 时按「不透水」处理。
        l2: 第二段长度，必须 ``> 0``。
        k2: 第二段渗透率；``<= 0`` 时按「不透水」处理。

    Returns:
        float: 等效渗透率；任一渗透率 ``<= 0`` 时返回 0。

    Raises:
        AssertionError: ``l1`` 或 ``l2`` 不为正。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises（公式与 k<=0 的处理）。
    """
    assert l1 > 0 and l2 > 0
    if k1 <= 0 or k2 <= 0:
        return 0
    else:
        return k1 * k2 * (l1 + l2) / (l1 * k2 + l2 * k1)


def get_average(*perm):
    """返回多段（每段长度相等）串联后的平均渗透率。

    Args:
        *perm: 各段渗透率（至少给一个）。

    Returns:
        float: 逐段用 :func:`get_average2` 串联得到的等效渗透率。

    Raises:
        AssertionError: 没有给任何渗透率。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Raises。
    """
    assert len(perm) > 0
    k1 = perm[0]
    l1 = 1
    for i in range(1, len(perm)):
        k2 = perm[i]
        l2 = 1
        k1 = get_average2(l1, k1, l2, k2)
        l1 += l2
    return k1


def test():
    perm = [10, 1, 0.1]
    print(get_average(*perm))


if __name__ == '__main__':
    test()
