# ** desc = '外部流量输运：指定两个 Face 的有符号流量，让两侧流体汇入中间单元'
"""三个等压单元，外部给定流量。运行 python -m zmlx.demos.operators.external_flow --no-gui。

Created by Codex, 2026-12-25
"""

import numpy as np

from zmlx import Seepage, gui


def create_model():
    """创建三个各含 1 L 水的 Cell，从左到右连接，流量由外部决定。

    Created by Codex, 2026-12-25
    """
    model = Seepage()
    model.set_kr(0, [0.0, 1.0], [0.0, 1.0])
    for i in range(3):
        cell = model.add_cell()
        cell.pos = (i, 0, 0)
        cell.set_pore(p=1e6, v=1e-3, dp=1e6, dv=1e-5)
        cell.fluid_number = 1
        water = cell.get_fluid(0)
        water.den, water.vis, water.mass = 1000.0, 1e-3, 1.0
    model.add_face(0, 1)
    model.add_face(1, 2)
    return model


def main():
    """输入体积流量 [m³/s]，核对输运体积和三个单元的质量 [kg]。

    Created by Codex, 2026-12-25
    """
    model = create_model()
    dt = 10.0
    q = np.array([1e-5, -2e-5])
    report = model.transport(dt=dt, q=q, fa_q=model.reg_face_key('rate'))
    dv = [face.get_dv(0) for face in model.faces]
    mass = [cell.get_fluid(0).mass for cell in model.cells]
    np.testing.assert_allclose(dv, q * dt, rtol=1e-12)
    np.testing.assert_allclose(mass, [0.9, 1.3, 0.8], rtol=1e-12)
    print(f"dt = {report['dt']} s, CFL = {report['cfl']:.3g}")
    print('Face 输运体积 [m³]', dv)
    print('Cell 水质量 [kg]', mass)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
