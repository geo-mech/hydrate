"""c3d8 单元的应变。

Modified by Codex, 2026-12-21: 修正非对称雅可比矩阵下的形函数梯度变换。

Modified by DeepSeek, 2026-12-22: 将高斯点应变按实际自然坐标做张量积线性外推，
不再把高斯点值当作角节点值重排。
"""

try:
    import numpy as np
except ImportError:
    np = None

from zmlx.fem.elements.c3d8._stiffness import _B_matrix, _shape_derivs


def calc_strain(nodes, displacement, xi=0.0, eta=0.0, zeta=0.0):
    """计算C3D8六面体单元在指定自然坐标处的应变。

    Args:
        nodes (list): 8个节点的坐标 [[x0,y0,z0],...,[x7,y7,z7]]
        displacement (np.ndarray): 节点位移向量 (24,)
        xi (float): 自然坐标 xi
        eta (float): 自然坐标 eta
        zeta (float): 自然坐标 zeta

    Returns:
        np.ndarray: 应变向量 [eps_xx,eps_yy,eps_zz,gamma_xy,gamma_yz,gamma_zx] (6,)

    Modified by Codex, 2026-12-21: 按自然坐标分行定义的雅可比矩阵，用逆转置将形函数行梯度变换到物理坐标。
    """
    assert np is not None, "numpy没有安装"
    coords = np.array(nodes, dtype=float)
    u = np.asarray(displacement, dtype=float).reshape(-1)

    dN = _shape_derivs(xi, eta, zeta)
    J = dN.T @ coords
    dNdx = dN @ np.linalg.inv(J).T
    B = _B_matrix(dNdx)

    return B @ u


def calc_strain_at_gauss_points(nodes, displacement):
    """计算C3D8单元在8个高斯积分点处的应变。

    Args:
        nodes (list): 8个节点的坐标
        displacement (np.ndarray): 节点位移向量 (24,)

    Returns:
        list of (np.ndarray, float, float, float): 每个元素为 (strain_6v, xi, eta, zeta)
    """
    assert np is not None, "numpy没有安装"
    gp = 1.0 / np.sqrt(3.0)
    gp_1d = [-gp, gp]

    results = []
    for i in range(2):
        for j in range(2):
            for k in range(2):
                xi = gp_1d[i]
                eta = gp_1d[j]
                zeta = gp_1d[k]
                strain = calc_strain(nodes, displacement, xi, eta, zeta)
                results.append((strain, xi, eta, zeta))
    return results


def calc_strain_extrapolated(nodes, displacement):
    """将高斯点应变外推到8个节点。

    对每个坐标方向，用两个高斯点处的数值做线性拉格朗日外推，再取三个
    方向的外推权重之积。这样线性应变场在角节点能被精确恢复。

    Args:
        nodes (list): 8个节点的坐标
        displacement (np.ndarray): 节点位移向量 (24,)

    Returns:
        np.ndarray: (8, 6) 每个节点的应变向量

    Modified by DeepSeek, 2026-12-22: 改用按高斯点坐标计算的三线性外推权重，
        与 calc_strain_at_gauss_points 的高斯点枚举顺序解耦。
    """
    assert np is not None, "numpy没有安装"

    gp_results = calc_strain_at_gauss_points(nodes, displacement)

    node_coords = [
        (-1.0, -1.0, -1.0), (1.0, -1.0, -1.0), (1.0, 1.0, -1.0), (-1.0, 1.0, -1.0),
        (-1.0, -1.0, 1.0), (1.0, -1.0, 1.0), (1.0, 1.0, 1.0), (-1.0, 1.0, 1.0)
    ]

    # 一维两高斯点 x=±g 到目标点 t 的线性外推权重为
    # (1 + 3*x*t)/2（g^2=1/3）。三个方向张量积后即为三线性外推。
    node_strains = np.zeros((8, 6))
    for i_node, target in enumerate(node_coords):
        strain = np.zeros(6)
        for gp_strain, xi, eta, zeta in gp_results:
            weight = 1.0
            for gp_x, node_x in zip((xi, eta, zeta), target):
                weight *= 0.5 * (1.0 + 3.0 * gp_x * node_x)
            strain += weight * gp_strain
        node_strains[i_node] = strain

    return node_strains
