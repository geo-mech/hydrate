# ** desc = '【测试】IP模型油气运移成藏（IP.py变体）：改用批量接口设置注入点与出口，验证批量API的正确性与效率'
# ** highlight = '#999999'
# ** legacy = "批量 API 正确性测试；物理见 others/IP.py"

# 本案例是IP.py的变体，主要目的为测试IP模型的批量接口（批量设置属性），
# 以验证大批量节点/键的属性设置效率和正确性。
# 物理问题同IP.py：油气在浮力驱动下从底部注入点向上运移，
# 在孔隙-喉道网络中寻找阻力最小路径，穿过随机介质向顶部出口运移。
# 建模方法：与IP.py相同，使用侵入逾渗模型模拟油气二次运移，但注入点和
# 出口的设置改用批量接口（read_outlet, read_inj_node_id, read_inj_phase,
# read_inj_q），以验证批量API的正确调用方式。
# 求解过程复用IP.py中的solve函数。

from zmlx import InvasionPercolation, const_f64_ptr, create_cube, gui, ip, np


def create(jx=100, jy=300, seed=1000000, logger=print):
    """创建侵入逾渗（IP）模型，使用批量接口设置注入点和出口。

    与 IP.py 中的 create 函数功能相同，但出口和注入点的设置方式不同：
    使用 read_outlet、read_inj_node_id 等批量接口替代逐个添加的方式，
    以测试批量 API 的可用性。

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
    model = InvasionPercolation()  # 创建IP模型实例
    random.seed(seed)  # 固定随机种子

    # 逐个添加节点（每个网格单元对应一个孔隙节点）
    for cell in mesh.cells:
        node = model.add_node()
        node.pos = cell.pos
        node.phase = 0  # 初始相位0（背景流体）
        node.radi = random.uniform(1.0, 2.0)  # 随机孔隙半径
    node_n = model.node_n
    if logger is not None:
        logger(f'Load nodes. Count = {node_n}')

    # 逐个添加喉道（连接相邻节点）
    for face in mesh.faces:
        i0 = face.get_cell(0).index
        i1 = face.get_cell(1).index
        assert node_n > i0 != i1 < node_n
        bond = model.add_bond(i0, i1)
        bond.radi = random.uniform(0.5, 1.0)  # 随机喉道半径
    bond_n = model.bond_n
    if logger is not None:
        logger(f'Load bonds. Count = {bond_n}')

    # 设置重力和流体密度
    model.gravity = (0, -0.001, 0)
    model.set_density(0, 1.0)  # 背景流体密度
    model.set_density(1, 0.1)  # 入侵流体密度

    # 使用批量接口设置出口（相比IP.py的逐个添加方式）
    model.outlet_n = 1
    model.read_outlet(const_f64_ptr([model.get_nearest_node(pos=(50, 300, 0)).index]))

    # 使用批量接口设置两个注入点（相比IP.py的逐个添加方式）
    i0 = model.get_nearest_node(pos=(30, 0, 0)).index
    i1 = model.get_nearest_node(pos=(70, 0, 0)).index

    model.inj_n = 2
    model.read_inj_node_id(
        const_f64_ptr([i0, i1])  # 批量设置注入点节点ID
    )
    model.read_inj_phase(
        const_f64_ptr([1, 1])  # 批量设置注入流体相位
    )
    model.read_inj_q(
        const_f64_ptr([1, 0.5])  # 批量设置注入速率
    )
    return model


def main(jx=100, jy=300, step_max=4000, show_every=50, tilt=0.3,
         seed=1000000, logger=print):
    """主函数：用批量接口创建模型，加构造倾斜后复用 IP.py 的 solve 求解。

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
