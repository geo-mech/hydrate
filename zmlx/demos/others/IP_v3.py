# ** desc = '【测试】侵入逾渗(IP)模型计算油气运移成藏(测试更多的批量接口，包括创建过程)'
# ** highlight = '#999999'
# ** legacy = "批量 API 正确性测试；物理见 others/IP.py"

# 本案例是IP.py和IP_v2.py的进一步扩展，重点测试IP模型节点和键的批量创建接口。
# 物理问题同前：油气在浮力驱动下从底部向顶部运移，穿过随机孔隙-喉道网络。
# 建模方法：与前两版最大的不同在于节点和喉道的创建方式。本案例使用ip.set_nodes
# 和ip.set_batches批量接口一次性创建所有节点和喉道，而非逐个添加。
# 这种方法在处理大规模模型时具有显著的性能优势。同时，注入点和出口的设置
# 仍使用批量接口（与IP_v2.py相同）。求解过程依旧复用IP.py中的solve函数，
# 以验证批量创建API的正确性和兼容性。

from zmlx import InvasionPercolation, const_f64_ptr, create_cube, gui, ip, np


def create(jx=100, jy=300, seed=1000000, logger=print):
    """创建侵入逾渗（IP）模型，使用批量接口创建节点和喉道。

    与 IP.py 和 IP_v2.py 的最主要区别：

    - 节点创建：使用 ``ip.set_nodes`` 批量接口，一次性传入所有节点的坐标、相位和半径；
    - 喉道创建：使用 ``ip.set_bonds`` 批量接口，一次性传入所有连接信息和喉道半径；
    - 注入点和出口使用批量接口设置（同 IP_v2.py）。

    批量创建方式在大规模模型中能大幅提高创建效率，避免逐个添加的开销。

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
    # 创建100x300的二维网格
    mesh = create_cube(
        x=np.linspace(0, 100, jx + 1),
        y=np.linspace(0, 300, jy + 1),
        z=(0, 1))

    # 预先提取所有节点的坐标和所有面的连接关系
    node_pos = np.asarray([c.pos for c in mesh.cells])  # 节点位置数组
    links = np.asarray([f.link for f in mesh.faces])    # 连接关系数组（每行两个节点索引）

    model = InvasionPercolation()
    random.seed(seed)  # 固定随机种子

    # 使用批量接口一次性创建所有节点
    ip.set_nodes(
        model, mesh.cell_number,
        x=node_pos[:, 0], y=node_pos[:, 1], z=node_pos[:, 2],
        phase=0,  # 所有节点初始相位为0
        radi=[random.uniform(1.0, 2.0) for _ in range(mesh.cell_number)])  # 随机半径
    node_n = model.node_n
    if logger is not None:
        logger(f'Load nodes. Count = {node_n}')

    # 使用批量接口一次性创建所有喉道
    ip.set_bonds(
        model, mesh.face_number, node0=links[:, 0], node1=links[:, 1],
        radi=[random.uniform(0.5, 1.0) for _ in range(mesh.face_number)])  # 随机喉道半径
    bond_n = model.bond_n
    if logger is not None:
        logger(f'Load bonds. Count = {bond_n}')

    # 设置重力和流体密度
    model.gravity = (0, -0.001, 0)
    model.set_density(0, 1.0)  # 背景流体密度
    model.set_density(1, 0.1)  # 入侵流体（油气）密度

    # 使用批量接口设置出口和注入点
    model.outlet_n = 1
    model.read_outlet(
        const_f64_ptr([model.get_nearest_node(pos=(50, 300, 0)).index]))

    i0 = model.get_nearest_node(pos=(30, 0, 0)).index
    i1 = model.get_nearest_node(pos=(70, 0, 0)).index

    model.inj_n = 2
    model.read_inj_node_id(
        const_f64_ptr([i0, i1]))
    model.read_inj_phase(
        const_f64_ptr([1, 1]))
    model.read_inj_q(
        const_f64_ptr([1, 0.5]))
    return model


def main(jx=100, jy=300, step_max=4000, show_every=50, tilt=0.3,
         seed=1000000, logger=print):
    """主函数：用批量创建接口建模型，加构造倾斜后复用 IP.py 的 solve 求解。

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

    from zmlx.demos.others.IP import solve  # 复用IP.py中的求解函数

    jx, jy = int(jx), int(jy)
    model = create(jx, jy, seed=seed, logger=logger)
    ip.set_x(model, ip.get_x(model) + ip.get_y(model) * tilt)  # 构造倾斜
    if logger is not None:
        logger(f'{jx} × {jy} 网格（{jx * jy} 个节点），倾斜系数 {tilt:g}，'
               f'迭代 {int(step_max)} 步。')
    solve(model, jx, jy, step_max=step_max, show_every=show_every, logger=logger)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
