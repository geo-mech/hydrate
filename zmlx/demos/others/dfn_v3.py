# ** desc = '创建三维离散裂隙网络（随机竖直裂缝面）并转换为RC3几何格式，裂缝面赋予随机颜色与透明度用于可视化'
# ** highlight = '#999999'

# 本案例演示三维离散裂隙网络（DFN）的创建和可视化。
# 物理问题：在三维空间中生成一组随机分布的竖直裂缝面，模拟天然裂缝性储层
# 中的裂缝网络结构。每个裂缝具有随机的位置、尺寸和方向。
# 建模方法：使用dfn_v3模块创建DFN模型，通过to_rc3函数将DFN转换为
# RC3格式（一种三维几何表示），然后使用pg（绘图引擎）进行三维可视化，
# 并对每个裂缝面赋予随机的颜色和透明度值以区分显示。

from zmlx import dfn_v3, gui, linspace
from zmlx.pg.show_rc3 import show_rc3


def main(height_min=5.0, height_max=25.0, seed=-1, logger=print):
    """
    主函数：创建三维DFN并可视化。

    生成一个DFN样例模型（两组近 x 向 / 近 y 向的竖直裂缝面），将裂缝网络
    转换为RC3三维几何格式，并为每个裂缝面赋予随机的颜色和透明度，使用pg
    引擎进行三维显示。通过随机颜色和透明度可以直观地区分不同的裂缝面，
    观察裂缝网络的空间分布特征（裂缝密度、走向、连通性等）。

    Args:
        height_min: 裂缝高度的下限，m。
        height_max: 裂缝高度的上限，m。
        seed: 随机种子；负数表示每次随机（保持原有行为）。只作用于 Python 侧的
            抽样（裂缝高度 / z 位置 / 颜色）；二维裂缝网络由内核 Dfn2 生成，
            不受这个种子控制。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。

    Raises:
        ValueError: 裂缝高度范围非法。

    Created by DeepSeek, 2026-11-26: 原入口 ``test()`` 无参数；改为 ``main``，
        把裂缝高度范围与随机种子提成带默认值的参数。默认 ``height_min=5`` /
        ``height_max=25`` 与 ``dfn_v3.create_demo`` 内部使用的
        ``linspace(5, 25, 100)`` 逐项一致；种子为负时不播种，保持原来的每次
        随机行为（二维网络仍由内核 Dfn2 生成，Python 侧种子管不到它）。
        随机颜色 / 透明度的生成方式与显示参数完全未改。
    """
    if height_min <= 0:
        raise ValueError(f'裂缝高度下限必须为正，实际 {height_min}')
    if height_max <= height_min:
        raise ValueError(
            f'裂缝高度上限必须大于下限，实际 {height_min}, {height_max}')

    import random

    seed = -1 if seed is None else int(seed)
    if seed >= 0:
        random.seed(seed)  # 只影响后续的随机抽样，不改任何物理设置

    # 创建DFN示例数据并转换为RC3几何格式
    heights = linspace(height_min, height_max, 100)
    rc3 = dfn_v3.to_rc3(dfn_v3.create_demo(heights=heights))
    color = []
    alpha = []
    # 为每个裂缝面生成随机颜色和透明度
    for _ in rc3:
        color.append(random.uniform(0, 1))      # 随机灰度颜色
        alpha.append(random.uniform(0, 1) ** 3)  # 随机透明度（立方映射使更多面偏透明）
    if logger is not None:
        logger(f'裂缝高度 {height_min:g}~{height_max:g} m，'
               f'共 {len(rc3)} 个裂缝面（种子 {"每次随机" if seed < 0 else seed}）。')
    show_rc3(rc3, color=color, alpha=alpha, caption='dfn_v3')


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
