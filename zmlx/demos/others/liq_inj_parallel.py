# ** desc = '在liq_inj基础上创建5个不同随机参数的驱替模型，用线程池并行推进时间步迭代，演示多模型参数敏感性分析'
# ** highlight = '#999999'
#
# 本示例在两相流驱替的基础上演示并行计算功能。
# 创建5个具有不同随机参数的两相流模型（网格尺寸、流体粘度、注入井位置各异），
# 使用线程池（ThreadPool）对多个模型同时进行时间步进迭代，大幅提升计算效率。
# 每个时间点迭代完成后，分别显示各模型的压力场和饱和度场。
# 该示例展示了zmlx在多模型蒙特卡洛模拟或参数敏感性分析中的应用。

from zmlx import ThreadPool, gui, np, tfc, time2str
from zmlx.demos.others.liq_inj import create, show_model  # 复用liq_inj.py中的模型创建和可视化函数


def main(n_model=5, n=50, q_inj=1.0e-5, dt_max=3600 * 24.0,
         n_time=5, time_days=365.0, logger=print):
    """
    主函数：并行求解多个随机两相流模型。

    创建 ``n_model`` 个具有不同随机参数的模型（网格尺寸、流体粘度、注入井位置
    不同），使用线程池进行并行时间步进迭代。在 0 到 ``time_days`` 之间等间隔
    选取 ``n_time`` 个时间点，在每个时间点先并行推进所有模型，然后逐个显示各
    模型的当前状态。

    并行计算原理：将多个模型提交到线程池，每个线程负责一个模型的
    时间步进计算，利用多核CPU加速批处理模拟。

    Args:
        n_model: 并行模型个数（每个模型使用不同的随机参数）。
        n: 每个方向的网格数（透传给 liq_inj.create）。
        q_inj: 单井注入速率，m³/s（透传给 liq_inj.create）。
        dt_max: 最大时间步长，s（透传给 liq_inj.create）。
        n_time: 时间点个数（含 t = 0 的起点）。
        time_days: 总模拟时长，天。
        logger: 打印函数，传 None 则不打印。

    Returns:
        无返回值。各模型的求解结果保存在各自的迭代过程中。

    Raises:
        ValueError: 任一参数越界。

    Modified by DeepSeek, 2026-11-26: 把模型个数、网格数、注入速率、最大步长、
        时间点个数与总时长提成带默认值的参数；默认值与改前逐项一致（5 个模型 /
        50×50 网格 / q = 1e-5 m³/s / dt = 1 天 / 5 个时间点 / 365 天）。
        线程池（ThreadPool）与 iterate_until 的并行推进逻辑保留不变，打印统一
        走 logger（界面调用时传 None）。
    """
    if int(n_model) < 1:
        raise ValueError(f'模型个数必须 >= 1，实际 {n_model}')
    if int(n) < 3:
        raise ValueError(f'网格数必须 >= 3，实际 {n}')
    if q_inj <= 0:
        raise ValueError(f'注入速率必须为正，实际 {q_inj}')
    if dt_max <= 0:
        raise ValueError(f'最大步长必须为正，实际 {dt_max}')
    if int(n_time) < 2:
        raise ValueError(f'时间点个数必须 >= 2，实际 {n_time}')
    if time_days <= 0:
        raise ValueError(f'总时长必须为正，实际 {time_days}')

    n_model = int(n_model)
    n = int(n)
    n_time = int(n_time)

    models = [create(n=n, q_inj=q_inj, dt_max=dt_max)
              for _ in range(n_model)]  # 创建多个具有不同随机参数的模型

    pool = ThreadPool()  # 创建线程池，用于并行计算

    # 在 0~time_days 之间等间隔选取 n_time 个时间点进行迭代
    for time in np.linspace(0, 3600 * 24 * time_days, n_time):
        if logger is not None:
            logger(f'target time = {time2str(time)}')
        tfc.iterate_until(*models, target_time=time, pool=pool)  # 使用线程池并行推进所有模型
        for model in models:
            show_model(model)  # 每个时间点显示各模型的当前状态


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
