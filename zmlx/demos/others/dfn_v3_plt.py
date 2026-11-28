# ** desc = '创建三维的DFN(竖直的裂缝)并且基于plt来显示，测试绘图的效率'
# ** highlight = '#999999'

# 本案例测试使用matplotlib（plt）对三维离散裂隙网络（DFN）进行大量重复绘图的效率。
# 物理问题：在三维空间中生成随机分布的竖直裂缝面，每个裂缝具有随机的位置和尺寸，
# 模拟天然裂缝性储层中的裂缝网络。
# 建模方法：使用dfn_v3模块创建DFN模型并转换为RC3三维几何格式，通过show_rc3函数
# 使用matplotlib进行批量渲染。重复100次绘图中，每次生成新的随机颜色和透明度，
# 以测试大规模三维裂缝网络绘制的性能表现。
# 与dfn_v3.py不同，本案例侧重性能测试，使用了更完整的可视化配置（颜色条、标题等）。

from zmlx import dfn_v3, gui, linspace, show_rc3


def main(n_loop=100, height_min=5.0, height_max=25.0,
         alpha_min=0.3, alpha_max=1.0, seed=-1, logger=print):
    """
    主函数：反复生成DFN并用matplotlib绘制，评估绘图性能。

    循环 ``n_loop`` 次，每次重新生成DFN并绘制，以评估三维裂缝网络可视化性能。
    每个裂缝面使用随机的颜色和透明度值，并在图形中添加颜色条（colorbar）和标题。
    通过多次重复绘图测试：

    - 绘图引擎的渲染性能；
    - 大规模裂缝网络（约1500条裂缝）的显示效果；
    - 颜色条和标题等附加功能的正确性。

    Args:
        n_loop: 重复绘图的次数。
        height_min: 裂缝高度的下限，m。
        height_max: 裂缝高度的上限，m。
        alpha_min: 随机透明度的下限（0~1）。
        alpha_max: 随机透明度的上限（0~1）。
        seed: 随机种子；负数表示每次随机（保持原有行为）。只作用于 Python 侧的
            抽样（裂缝高度 / z 位置 / 颜色）；二维裂缝网络由内核 Dfn2 生成，
            不受这个种子控制。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。

    Raises:
        ValueError: 绘图次数 / 裂缝高度范围 / 透明度范围非法。

    Created by DeepSeek, 2026-11-26: 原入口 ``test()`` 无参数；改为 ``main``，
        把重复次数、裂缝高度范围、透明度范围与随机种子提成带默认值的参数。
        默认值与改前逐项一致（100 次 / 高度 5~25 m / 透明度 0.3~1.0；种子为负
        时不播种；二维网络由内核生成，Python 侧种子只控制高度 / 颜色等抽样）；
        绘制调用（含颜色条与标题）完全未改。
    """
    if n_loop < 1:
        raise ValueError(f'绘图次数必须 >= 1，实际 {n_loop}')
    if height_min <= 0:
        raise ValueError(f'裂缝高度下限必须为正，实际 {height_min}')
    if height_max <= height_min:
        raise ValueError(
            f'裂缝高度上限必须大于下限，实际 {height_min}, {height_max}')
    if not 0.0 <= alpha_min <= alpha_max <= 1.0:
        raise ValueError(
            f'透明度必须满足 0 <= alpha_min <= alpha_max <= 1，'
            f'实际 {alpha_min}, {alpha_max}')

    import random

    seed = -1 if seed is None else int(seed)
    if seed >= 0:
        random.seed(seed)  # 只影响后续的随机抽样，不改任何物理设置

    heights = linspace(height_min, height_max, 100)
    for i in range(int(n_loop)):
        if logger is not None:
            logger(f'i = {i}')
        # 创建DFN示例数据并转换为RC3几何格式
        rc3 = dfn_v3.to_rc3(dfn_v3.create_demo(heights=heights))
        color = []
        alpha = []
        # 为每个裂缝面生成随机颜色和透明度
        for _ in rc3:
            color.append(random.uniform(0, 1))       # 随机灰度颜色
            alpha.append(random.uniform(alpha_min, alpha_max))  # 随机透明度
        show_rc3(
            rc3, face_color=color, face_alpha=alpha, caption='dfn_v3',
            cbar=dict(label='Random Value', shrink=.7),  # 添加颜色条
            title='dfn_v3, Index = %d' % i,
        )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
