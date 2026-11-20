"""Stone Model I 三相相对渗透率模型.

Modified by Claude, 2026-08-12
"""
from zmlx.exts import np


def stone_model_I(swir, sorg, sorw, sgc, krwro, kroiw, krgro, nw, nsorw, ng,
                  nog):
    """
    油-气-水三相相对渗透率模型（Stone Model I）。

    先用 Corey 两相模型分别算出水-油、气-油两组曲线，再按 Stone Model I
    （Aziz & Settari 1979 的归一化形式，残余油饱和度用 Fayers & Matthews
    1984 的插值）合成油相相对渗透率。

    Args:
        swir: 束缚水饱和度（要求 < 1）。
        sorg: 残余气饱和度。
        sorw: 残余油饱和度。
        sgc: 临界（残余）气饱和度。
        krwro: 水相端点相对渗透率（``sw = 1 - sorw`` 处）。
        kroiw: 油相相对渗透率的端点系数（krow、krog 共用）。
        krgro: 气相端点相对渗透率。
        nw: 水相 Corey 指数。
        nsorw: 油相（水-油系统）Corey 指数。
        ng: 气相 Corey 指数。
        nog: 油相（气-油系统）Corey 指数。

    Returns:
        tuple: 6 个长度为 20 的数组 ``(sw, krw, sg, krg, so, kro)`` ——
        水相饱和度/相对渗透率、气相饱和度/相对渗透率、油相饱和度/相对渗透率。
        水、气两组各自在自己的饱和度区间上采样，油相为两者的合成结果。

    Notes:
        原作者：Maryelin。
        返回值是 20 个采样点、不做插值；需要连续曲线时请自行插值。
        代码中 ``so = 1 - sg``（并非严格的三相归一化），沿用原实现。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns 文档（原 docstring 只有一句说明）。
    """

    assert swir < 1
    # oil-water system and gas-oil system Corey two phases model
    # variables
    sw = np.linspace(swir, 1 - sorw, 20, endpoint=True)
    sg = np.linspace(sgc, 1 - sorg, 20, endpoint=True)
    so = 1 - sg
    # Models Corey, 1954
    krw = krwro * ((sw - swir) / (1 - sorw - swir)) ** nw

    krow = kroiw * ((1 - sw - sorw) / (1 - sorw - swir)) ** nsorw

    krg = krgro * ((sg - sgc) / (1 - sgc - sorg - swir)) ** ng
    krg[krg >= 1] = 1

    krog = kroiw * ((1 - sg - sorg - swir) / (1 - sgc - sorg - swir)) ** nog

    # Stone Model I normalized by Aziz and Settari, 1979
    # swc = swir
    # Fayers and Mattews 1984
    a = 1 - (sg / (1 - swir - sorg))
    som = (a * sorw) + ((1 - a) * sorg)
    s_o = np.abs(so - som) / (1 - swir - som)  # so>= som
    s_w = np.abs(sw - swir) / (1 - swir - som)  # sw >= swir
    s_g = (sg) / (1 - swir - som)
    s_o[s_o >= 1.0] = 1 - swir
    s_w[s_w >= 1.0] = 1 - sorw
    s_g[s_g >= 1.0] = 1 - sorg
    kro0 = kroiw
    kro = (s_o / kro0) * (krow / (1 - s_w)) * (krog / (1 - s_g))
    kro[kro >= 1] = 1
    return sw, krw, sg, krg, so, kro


if __name__ == '__main__':
    try:
        sw, krw, sg, krg, so, kro = stone_model_I(swir=0.1, sorg=0.1, sorw=0.1,
                                                  sgc=0.1, krwro=0.9, kroiw=1,
                                                  krgro=0.9,
                                                  nw=2,
                                                  nsorw=2, ng=2, nog=2)


        def f(fig):
            ax = fig.subplots()
            ax.plot(sw, krw)
            ax.plot(sg, krg)
            ax.plot(so, kro)


        from zmlx.exts import plot

        plot(f)
    except Exception as err:
        print(err)
