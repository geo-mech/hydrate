"""Stone 两相/三相相对渗透率模型.

Modified by Claude, 2026-08-12
"""
try:
    import numpy as np
except ImportError:
    np = None


def stone(sirg=0.02, sirw=0.2):
    """
    用 Stone/Corey 形式生成气水两相的相对渗透率表。

    自变量 ``s`` 从 0 到 1（步长 0.001，共 1001 个点），两相曲线为：
        s > sirw: krW = clamp(((s - sirw)/(1 - sirw))^4.5, 0, 1)，否则 0
        s > sirg: krG = clamp(((s - sirg)/(1 - sirw))^3.5, 0, 1)，否则 0
    指数（4.5 / 3.5）写死，不能通过参数调整。

    Args:
        sirg: 残余气饱和度，默认 0.02。
        sirw: 束缚水饱和度，默认 0.2。

    Returns:
        numpy.ndarray: 形状 ``(1001, 3)`` 的数组，列为
        ``[s, krW, krG]``（饱和度、水相、气相）。

    Notes:
        两条曲线的分母都用 ``1 - sirw``（与 :func:`zmlx.krs.base.create_kr` 一致），
        不是各自对应的 ``1 - sirg``。需要可调指数或直接生成曲线对象时，
        请改用 :func:`zmlx.krs.base.create_kr` / ``create_krf``。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档与列含义。
    """
    sat = np.arange(0, 1.001, 0.001)
    model = np.zeros(shape=(len(sat), 3))
    for i in range(len(sat)):
        model[i, 0] = sat[i]
        if sat[i] > sirw:
            krW = ((sat[i] - sirw) / (1 - sirw)) ** 4.5
            model[i, 1] = max(min(krW, 1), 0)
        else:
            model[i, 1] = 0

    for i in range(len(sat)):
        if sat[i] > sirg:
            krG = ((sat[i] - sirg) / (1 - sirw)) ** 3.5
            model[i, 2] = max(min(krG, 1), 0)
        else:
            model[i, 2] = 0
    return model


if __name__ == '__main__':
    data = stone()
    vs = data[:, 0]
    kg = data[:, 1]
    kw = data[:, 2]
    print(vs)
    print(kg)
    print(kw)
    try:
        def f(fig):
            ax = fig.subplots()
            ax.plot(vs, kg)
            ax.plot(vs, kw)


        from zmlx.exts import plot

        plot(f)
    except Exception:
        pass
