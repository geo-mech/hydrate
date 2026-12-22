"""渗流算子验证：两相水/油柱上的压力场与相质量输运。

运行::

    python zmlx/demos/operators/flow.py --no-gui

脚本做两件事：

1. 用两个相同的模型分别调用 ``FlowOperator`` 和 ``tfc.iterate_flow``，
   核对一次流动步的压力场与各相质量是否一致。
2. 另建一个模型，用 ``FlowOperator(cfl=0.05)`` 连续推进四步，展示内核
   按 CFL 缩步、返回实际步长和下一步建议，以及封闭系统的质量守恒。

Created by DeepSeek, 2026-12-22
"""

import numpy as np

from zmlx import FluDef, create_cube, gui, linspace, tfc
from zmlx.operators.flow import FlowOperator

LENGTH = 20.0
NX = 21


def create_model():
    """建立一维两相水/油模型，初始压力从左向右线性下降。

    Created by DeepSeek, 2026-12-22
    """
    mesh = create_cube(x=linspace(0.0, LENGTH, NX + 1), y=(-0.5, 0.5), z=(0.0, 1.0))
    water = FluDef(name='water', den=1000.0, vis=1.0e-3, specific_heat=4200.0)
    oil = FluDef(name='oil', den=800.0, vis=2.0e-3, specific_heat=2000.0)
    model = tfc.create(
        mesh,
        fludefs=[water, oil],
        porosity=0.3,
        perm=1.0e-12,
        p=lambda x, y, z: 12.0e6 - (2.0e6 / LENGTH) * x,
        s={'water': 0.6, 'oil': 0.4},
        pore_modulus=1.0e8,
        strict=True,
    )
    knots = np.linspace(0.0, 1.0, 101).tolist()
    model.set_kr(0, knots, [value ** 2 for value in knots])
    model.set_kr(1, knots, [value ** 2 for value in knots])
    return model


def get_pre(model):
    """读取流动算子写入的迭代压力属性（Pa）。

    Created by DeepSeek, 2026-12-22
    """
    key = model.reg_cell_key('pre')
    return np.array([cell.get_attr(key) for cell in model.cells])


def get_masses(model):
    """读取每个 Cell 各流体的质量（kg）。

    Created by DeepSeek, 2026-12-22
    """
    return np.array([[fluid.mass for fluid in cell.fluids] for cell in model.cells])


def check_equivalent_to_tfc():
    """单步对照：FlowOperator 与 tfc.iterate_flow 应得到同一状态。

    Created by DeepSeek, 2026-12-22
    """
    a, b = create_model(), create_model()
    result = FlowOperator()(a, 3600.0)
    tfc.iterate_flow(b, dt=3600.0)
    dp = float(np.max(np.abs(get_pre(a) - get_pre(b))))
    dm = float(np.max(np.abs(get_masses(a) - get_masses(b))))
    print('单步对照（dt=3600 s，两相水/油柱）：')
    print(f'  FlowOperator: {result}')
    print(f'  max|Δpre| = {dp:.3e} Pa，max|Δmass| = {dm:.3e} kg')
    if not result.accepted or dp != 0.0 or dm != 0.0:
        raise RuntimeError('FlowOperator 与 tfc.iterate_flow 的单步结果不一致')


def run_adaptive_block():
    """连续推进四步，展示 CFL 缩步、建议步长与质量守恒。

    Created by DeepSeek, 2026-12-22
    """
    model = create_model()
    operator = FlowOperator(cfl=0.05)
    mass0 = get_masses(model).sum(axis=0)

    dt = 12 * 3600.0
    time = 0.0
    print('\nCFL 受控推进（cfl=0.05；请求步长先给 43200 s，以后采用上一步建议）：')
    print('  步  请求dt/s    接受dt/s    CFL       缩步  建议dt/s    累计时间/s  p范围/MPa')
    for step in range(1, 5):
        result = operator(model, dt)
        if not result.accepted:
            raise RuntimeError('本演示的步长应被接受')
        time += result.dt
        pressure = get_pre(model) / 1.0e6
        print(
            f'  {step:>2}  {dt:10.1f}  {result.dt:10.2f}  {result.cfl:9.4g}  '
            f'{result.dt_modify_times:>4}  {result.suggested_dt:10.2f}  {time:10.1f}  '
            f'{pressure.min():.4f}..{pressure.max():.4f}'
        )
        dt = result.suggested_dt if result.suggested_dt is not None else dt

    mass = get_masses(model).sum(axis=0)
    drift = float(np.max(np.abs(mass - mass0) / mass0))
    print(f'各相总质量相对漂移：{drift:.3e}')
    print(f'算子调用后 model 的 time={tfc.get_time(model)}, step={tfc.get_step(model)}（由调用者记账）')
    if drift > 1.0e-12:
        raise RuntimeError('封闭两相系统的总质量不守恒')


def main():
    """运行演示。

    Created by DeepSeek, 2026-12-22
    """
    check_equivalent_to_tfc()
    run_adaptive_block()


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
