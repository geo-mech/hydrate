# ** desc = '侵入逾渗模型模拟油气二次运移成藏：100m×300m随机孔隙-喉道网络，底部两个注入点，油气在浮力下沿阻力最小路径向上运移聚集'
# ** highlight = '#999999'

# 本案例使用侵入逾渗（Invasion Percolation, IP）模型模拟油气在
# 多孔介质中的二次运移和聚集成藏过程。
# 物理问题：油气在浮力驱动下从深部（注入点）向上运移，穿过孔隙-喉道网络，
# 在遇到合适的圈闭条件时聚集成藏。模型中每个节点代表一个孔隙（具有随机半径），
# 每条边代表连接孔隙的喉道（也具有随机半径），流体优先通过阻力最小的通道运移。
# 建模方法：在一个100m x 300m的二维网格上构建IP模型，节点和喉道的半径随机赋值
# 以模拟孔隙介质的非均质性。设置两个注入点（底部），一个出口（顶部），
# 在浮力作用下模拟油气从底部向顶部的运移过程。使用GuiIterator进行迭代，
# 步进式展示逾渗过程的演化。

from zmlx import InvasionPercolation, create_cube, get_gui_iter, gui, ip, np


def create(jx=100, jy=300, seed=1000000, logger=print):
    """创建侵入逾渗（IP）模型。

    在 100m x 300m 的二维区域上建立孔隙-喉道网络：

    - 每个网格单元对应一个孔隙节点，节点位置由网格中心确定；
    - 节点半径在 1.0~2.0 范围内随机分布，模拟孔隙大小的非均质性；
    - 相邻节点之间的连接（喉道）半径在 0.5~1.0 范围内随机分布；
    - 设置重力方向为负 y 方向（浮力向上），两种流体的密度差产生驱动力；
    - 设置顶部出口和底部两个注入点。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        seed: 随机种子（节点 / 喉道半径由它决定，固定后可复现）。
        logger: 打印函数，传 None 则不打印。

    Returns:
        InvasionPercolation: 创建好的 IP 模型对象。

    Raises:
        ValueError: 网格数小于 2。

    Modified by DeepSeek, 2026-11-26: 把随机种子（原为写死的 1000000）提到签名里，
        默认值与改前一致；打印改走 ``logger``；补 ``Args`` / ``Returns`` / ``Raises``。
    """
    assert np is not None
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    import random
    # 创建 100x300 的二维网格，每个网格单元对应一个孔隙节点
    mesh = create_cube(
        x=np.linspace(0, 100, jx + 1),
        y=np.linspace(0, 300, jy + 1),
        z=(0, 1))
    model = InvasionPercolation()  # 创建IP模型实例
    random.seed(seed)  # 固定随机种子，确保结果可重复

    # 遍历所有网格单元，为每个单元创建一个孔隙节点
    for cell in mesh.cells:
        node = model.add_node()  # 添加节点
        node.pos = cell.pos  # 设置节点位置为网格单元中心
        node.phase = 0  # 初始相位为0（背景流体）
        node.radi = random.uniform(1.0, 2.0)  # 随机节点半径（1~2）
    node_n = model.node_n
    if logger is not None:
        logger(f'Load nodes. Count = {node_n}')

    # 遍历所有面（相邻单元之间的连接），为每对相邻节点创建喉道（键）
    for face in mesh.faces:
        i0 = face.get_cell(0).index
        i1 = face.get_cell(1).index
        assert node_n > i0 != i1 < node_n
        bond = model.add_bond(i0, i1)  # 添加连接两个节点的键
        bond.radi = random.uniform(0.5, 1.0)  # 随机喉道半径（0.5~1）
    bond_n = model.bond_n
    if logger is not None:
        logger(f'Load bonds. Count = {bond_n}')

    # 设置重力方向和流体密度（用于计算浮力）
    model.gravity = (0, -0.001, 0)  # 重力方向为负y方向
    model.set_density(0, 1.0)  # 背景流体密度
    model.set_density(1, 0.1)  # 入侵流体（油气）密度 —— 密度差产生浮力

    # 设置出口：在顶部中央位置作为流体排出的出口
    model.outlet_n = 1
    model.set_outlet(
        0, model.get_nearest_node(pos=(50, 300, 0)).index)

    # 设置第一个注入点（底部偏左位置）
    inj = model.add_inj()
    inj.node_id = model.get_nearest_node(pos=(30, 0, 0)).index
    inj.phase = 1  # 注入流体相位为1（油气）
    inj.qinj = 1  # 注入速率

    # 设置第二个注入点（底部偏右位置），注入速率较低
    inj = model.add_inj()
    inj.node_id = model.get_nearest_node(pos=(70, 0, 0)).index
    inj.phase = 1
    inj.qinj = 0.5

    return model


def solve(model, jx, jy, step_max=4000, show_every=50, logger=print):
    """求解侵入逾渗模型并实时显示逾渗过程。

    使用 GuiIterator 驱动模型迭代，每次迭代后更新图形显示；共进行 ``step_max``
    步迭代，每 ``show_every`` 步输出当前状态并强制更新图形。通过记录每次入侵
    操作的路径（节点对），追踪流体的运移轨迹。

    Args:
        model: 要求解的 IP 模型对象。
        jx: x 方向网格数（绘图按它重塑）。
        jy: y 方向网格数（绘图按它重塑）。
        step_max: 总迭代步数。
        show_every: 每隔多少步强制刷新一次图形并打印一次状态。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: ``step_max`` 或 ``show_every`` 不是正整数。

    Modified by DeepSeek, 2026-11-26: 把原写死的 4000 步 / 50 步输出提到签名里
        （默认值与改前一致），打印改走 ``logger``。原签名前 3 个参数不变，仍可
        被 ``IP_v2.py`` / ``IP_v3.py`` 以 ``solve(model, jx, jy)`` 复用。
    """
    step_max = int(step_max)
    show_every = int(show_every)
    if step_max < 0:
        raise ValueError(f'总步数不能为负，实际 {step_max}')
    if show_every < 1:
        raise ValueError(f'输出间隔必须 >= 1，实际 {show_every}')
    # 创建GUI迭代器，每次迭代后更新xy平面显示
    it = get_gui_iter(iterate=model.iterate, plot=lambda: ip.show_xy(model, jx=jx, jy=jy), ratio=0.2)
    for step in range(step_max):
        gui.break_point()  # 检查GUI中断请求
        it(forced_plot=step % show_every == 0)  # 执行迭代，按间隔强制更新图形
        if step % show_every == 0 and logger is not None:
            # 输出本次操作的入侵路径
            text = f'step = {step}, time = {model.time}, Invade operations: '
            for idx in range(model.oper_n):
                oper = model.get_oper(idx)
                text += f'({oper.get_node(0).index} -> {oper.get_node(1).index}), '
            logger(text)


def main(jx=100, jy=300, step_max=4000, show_every=50, tilt=0.3,
         seed=1000000, logger=print):
    """主函数：创建侵入逾渗模型、给模型加构造倾斜，然后迭代求解。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        step_max: 总迭代步数。
        show_every: 每隔多少步刷新图形 / 打印状态。
        tilt: 构造倾斜系数（x 坐标加上 tilt × y 坐标，模拟地层倾角）。
        seed: 随机种子（节点 / 喉道半径由此决定）。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。

    Created by DeepSeek, 2026-11-26（由原 ``execute`` 改名并参数化）:
        入口改为可直接无参调用的 ``main``，网格 / 步数 / 输出间隔 / 倾斜系数 /
        随机种子提到签名里，默认值与改前逐项一致。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if int(jx) < 2 or int(jy) < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if int(step_max) < 1:
        raise ValueError(f'总步数必须 >= 1，实际 {step_max}')
    if int(show_every) < 1:
        raise ValueError(f'输出间隔必须 >= 1，实际 {show_every}')
    if tilt < 0:
        raise ValueError(f'倾斜系数不能为负，实际 {tilt}')

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, seed=seed, logger=logger)
    # 对模型添加x方向偏移（模拟构造倾斜，使油气向构造高部位运移）
    ip.set_x(model, ip.get_x(model) + ip.get_y(model) * tilt)
    if logger is not None:
        logger(f'{jx} × {jy} 网格（{jx * jy} 个节点），倾斜系数 {tilt:g}，'
               f'迭代 {int(step_max)} 步。')
    solve(model, jx, jy, step_max=step_max, show_every=show_every, logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
