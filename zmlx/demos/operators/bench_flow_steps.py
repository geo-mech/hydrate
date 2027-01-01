"""流动步骤算子的性能基准：Python 侧组合 vs 内核整包路径。

比较一步渗流的墙钟时间：
    A. FlowOperator                     —— 内核整包路径（FlowSol.iterate -> flow_sol_ty::iterate_all）
    B. FlowStepOperator                 —— Python 侧用无状态原语组合（默认路径）
    C. ImplicitUpwindFlowStepOperator   —— Python 侧组合（implicit_upwind 路径）
       （对照 FlowOperator 在带 implicit_upwind 标签的模型上）

固定 cfl=None（无缩步，路径确定），单线程（OMP_NUM_THREADS=1），每步前预热，取
N_STEPS 步的中位数与最小值。模型是 n 个 Cell 的两相柱（带重力，相渗 kr ~ s^2）。

运行 python zmlx/demos/operators/bench_flow_steps.py [--sizes 100,1000,10000] [--steps 20]

Created by ZCode, 2026-12-30
Modified by Codex, 2027-01-01: Keep benchmark environment defaults local to script execution.
"""

import argparse
import os
import statistics
import time

if __name__ == '__main__':
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    os.environ.setdefault('MPLBACKEND', 'Agg')

import numpy as np

from zmlx.exts import Seepage
from zmlx.exts._sol import ConjugateGradientSolver
from zmlx.operators.flow import FlowOperator
from zmlx.operators.flow_steps import FlowStepOperator, ImplicitUpwindFlowStepOperator


def column_model(n, *, implicit=False, gravity=-9.81):
    """n 个 Cell 的两相水油柱（饱和度交替），带重力；implicit 时加 implicit_upwind 标签。

    与 verifications.multiphase._column.column 相同的建模方式，但直接构造以支持任意 n。

    Modified by Codex, 2027-01-01: Avoid unused allocations and the verification helper dependency.
    """
    rng = np.random.default_rng(0)
    sw = 0.3 + 0.4 * rng.random(n)
    model = Seepage()
    model.gravity = (0.0, 0.0, gravity)
    mu = (1e-3, 2e-3)
    knots = np.linspace(0.0, 1.0, 1001)
    model.set_kr(0, knots.tolist(), knots.tolist())
    model.set_kr(1, knots.tolist(), knots.tolist())
    for i in range(n):
        c = model.add_cell()
        c.pos = [0.0, 0.0, float(i)]
        c.set_pore(p=1.0e6, v=1.0, dp=1.0e6, dv=1.0e-8)
        c.fluid_number = 2
        for k, part in enumerate((sw[i], 1.0 - sw[i])):
            f = c.get_fluid(k)
            f.den, f.vis, f.vol = (1000.0, 800.0)[k], mu[k], c.p2v(1.0e6) * part
    for i in range(1, n):
        model.add_face(i - 1, i).cond = 1.0e-12
    if implicit:
        model.add_tag('implicit_upwind')
    return model


def time_steps(op, model, dt, steps):
    """跑 steps 步，返回每步墙钟时间（秒）。"""
    costs = []
    for _ in range(steps):
        t0 = time.perf_counter()
        op(model, dt)
        costs.append(time.perf_counter() - t0)
    return costs


def bench(n, *, implicit, steps, solver):
    """在 n 个 Cell 的模型上比较内核整包与 Python 组合，返回 (ms_a, ms_b, ratio)。"""
    a = column_model(n, implicit=implicit)
    b = column_model(n, implicit=implicit)
    op_a = FlowOperator(solver=solver)
    op_b = (ImplicitUpwindFlowStepOperator if implicit else FlowStepOperator)(solver=solver)
    dt = 1000.0
    # 预热：触发相数补齐、求解器与拓扑缓存的建立
    op_a(a, dt)
    op_b(b, dt)
    ca = time_steps(op_a, a, dt, steps)
    cb = time_steps(op_b, b, dt, steps)
    ms_a = statistics.median(ca) * 1e3
    ms_b = statistics.median(cb) * 1e3
    return ms_a, ms_b, ms_b / ms_a


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--sizes', default='100,1000,10000')
    parser.add_argument('--steps', type=int, default=20)
    args = parser.parse_args()
    sizes = [int(s) for s in args.sizes.split(',')]
    solver = ConjugateGradientSolver(tolerance=1e-12)
    print(f'{"path":12} {"n":>7} {"kernel ms":>11} {"python ms":>11} {"ratio":>7}')
    for implicit in (False, True):
        for n in sizes:
            ms_a, ms_b, ratio = bench(n, implicit=implicit, steps=args.steps, solver=solver)
            print(f'{"implicit" if implicit else "default":12} {n:7d} {ms_a:11.3f} {ms_b:11.3f} {ratio:7.2f}')


if __name__ == '__main__':
    main()
