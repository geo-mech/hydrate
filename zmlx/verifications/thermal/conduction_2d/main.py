"""二维瞬态导热模态解析验证。

Created by WorkBuddy, 2026-12-21
"""

import math

import numpy as np

from zmlx import Seepage
from zmlx.verifications._checks import verify_step

TEMP, CAPACITY, CONDUCTANCE = 0, 1, 2
LENGTH = 10.0
K, CAP = 2.0, 2.0e6
DT, STEPS = 1.0e5, 50
MEAN, AMPLITUDE = 300.0, 40.0
COUNTS = [8, 16, 32]


def _run(n):
    """在 n×n 绝热方板上推进二维余弦模态并返回全域最大误差。"""
    h = LENGTH / n
    model = Seepage()
    index = lambda i, j: i * n + j
    x = (np.arange(n) + 0.5) * h

    def exact(xx, yy, factor=1.0):
        return MEAN + AMPLITUDE * factor * np.cos(math.pi * xx / LENGTH) * np.cos(
            math.pi * yy / LENGTH)

    for j in range(n):
        for i in range(n):
            cell = model.add_cell()
            cell.pos = [x[i], x[j], 0.0]
            cell.set_attr(TEMP, exact(x[i], x[j]))
            cell.set_attr(CAPACITY, CAP * h * h)
    for j in range(n):
        for i in range(n):
            if i:
                model.add_face(index(i - 1, j), index(i, j)).set_attr(CONDUCTANCE, K)
            if j:
                model.add_face(index(i, j - 1), index(i, j)).set_attr(CONDUCTANCE, K)
    for _ in range(STEPS):
        verify_step(model.iterate_thermal(dt=DT, ca_t=TEMP, ca_mc=CAPACITY, fa_g=CONDUCTANCE), DT)
    rate = K / CAP * (math.pi / LENGTH) ** 2 * 2.0
    factor = (1.0 + rate * DT) ** (-STEPS)
    values = np.array([model.get_cell(index(i, j)).get_attr(TEMP)
                       for j in range(n) for i in range(n)])
    xx, yy = np.meshgrid(x, x)
    expected = exact(xx, yy, factor)
    err = float(np.abs(values - expected.ravel()).max())
    return err, values, expected, x, factor


def solve(case):
    """统一时间离散下比较三种网格的二维空间误差与观测阶。"""
    case.inputs.update(length_m=LENGTH, cells=COUNTS, conductivity_W_mK=K,
                       capacity_J_m3K=CAP, dt_s=DT, steps=STEPS,
                       mean_K=MEAN, amplitude_K=AMPLITUDE)
    errors = []
    rows = []
    for n in COUNTS:
        err, values, expected, x, factor = _run(n)
        errors.append(err)
        rows.append(dict(n=n, error=err))
        # 经验验收：与一维绝热杆相同量级的二阶误差上限。
        case.check(f"{n}×{n} 网格 · 温度最大误差", err, 0, 0.6 * (COUNTS[0] / n) ** 2, "K")
    case.orders(errors, 2, 0.15)
    err, values, expected, x, factor = _run(COUNTS[-1])
    mid = COUNTS[-1] // 2
    case.check("最细网格 · 中心线最大误差",
               float(np.abs(values.reshape(COUNTS[-1], COUNTS[-1])[mid] - expected[mid]).max()),
               0, 0.02, "K")
    case.samples.update(cells=COUNTS, errors=errors, x_m=x.tolist(),
                        line_K=values.reshape(COUNTS[-1], COUNTS[-1])[mid].tolist(),
                        exact_K=expected[mid].tolist(), decay_factor=factor,
                        h_m=[LENGTH / n for n in COUNTS])
