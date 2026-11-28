# ** desc = '裂缝性储层水驱油：60×60网格加入两组离散裂缝（裂缝面面积放大100倍模拟高渗通道），观察裂缝对驱替前缘的影响'
# ** highlight = '#d73027'
#
# 物理问题描述：
#   本模型在 wat_disp_oil.py（水驱油）的基础上添加离散裂缝网络（DFN），
#   模拟裂缝性储层中的水驱油过程。
#   模型采用二维平面网格，区域范围0~30m x 0~30m。
#   初始时模型内部充满油（Oil饱和度=1），
#   在左下角以恒定流量注入水，水驱替油向右上角运移。
#   离散裂缝网络由两组方向（近水平和近垂直）的裂缝组成，
#   裂缝通过面的面积放大来模拟高渗透通道效应。
#
# 建模技术要点：
#   1. 使用 dfn2 生成二维离散裂缝网络（两组裂缝角度）
#   2. 沿裂缝路径查找经过的网格面，将面积放大（等效模拟高渗透率）
#   3. 使用 add_dfn2 在压力/饱和度云图上叠加裂缝网络显示
#   4. 保证每个面只放大一次（避免重复放大）
#   5. 网格精度默认60x60（比 wat_disp_oil.py 的30x30更精细，以捕捉裂缝细节）

import math

from zmlx import (
    AutoLayout,
    FluDef,
    Seepage,
    SeepageMesh,
    add_contourf,
    add_dfn2,
    create_cube,
    gui,
    linspace,
    np,
    plot,
    tfc,
)


def create(jx: int, jy: int, s=None, fid_inj=None,
           length=30.0, porosity=0.2, pore_modulus=100e6,
           p_init=1e6, temperature=280.0, perm=1.0e-14,
           q_inj=1.0e-5, dt_max=3600 * 24 * 7.0, v_out=1.0e8,
           dfn_p21=0.5, frac_l_min=3.0, frac_l_max=8.0,
           dfn_l_min=0.5, frac_area_ratio=100.0):
    """
    创建含离散裂缝网络（DFN）的水驱油模型。

    Args:
        jx: x方向的网格单元数量
        jy: y方向的网格单元数量
        s: 初始饱和度。默认值为 (1, 0)，即油饱和度为1，水饱和度为0
        fid_inj: 注入流体的ID。默认值为1（水）
        length: 区域边长，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注入流量，m³/s。
        dt_max: 最大时间步长，s。
        v_out: 右上角定压出口单元体积，m³。
        dfn_p21: 裂缝密度 P21，m/m²。
        frac_l_min: 裂缝长度下限，m。
        frac_l_max: 裂缝长度上限，m。
        dfn_l_min: dfn2 的最小裂缝长度，m。
        frac_area_ratio: 裂缝所在面的面积放大倍数。

    Returns:
        tuple: (model, fractures) 包含渗流模型对象和裂缝线段列表
    """
    from zmlx.geometries.dfn2 import dfn2
    from zmlx.plt import show_dfn2

    # 生成离散裂缝网络：区域 0~length，两组角度（近水平 + 近垂直）
    fractures = dfn2(
        xr=[0, length], yr=[0, length],
        lr=[frac_l_min, frac_l_max],
        angles=np.linspace(-0.2, 0.2, 10).tolist() + np.linspace(math.pi / 2 - 0.2, math.pi / 2 + 0.2, 10).tolist(),
        p21=dfn_p21,
        l_min=dfn_l_min)

    # 若GUI存在，则先显示DFN结构
    if gui.exists():
        show_dfn2(fractures, caption='Discrete Fracture Network')

    # 生成二维平面网格，厚度1m
    mesh: SeepageMesh = create_cube(
        linspace(0, length, jx + 1),
        linspace(0, length, jy + 1), (-0.5, 0.5)
    )

    # 对于DFN经过的单元面，将面积放大（等效提高渗透率）
    face_number_backup = mesh.face_number  # 备份原始面数量
    faces_has_been_set = set()  # 记录已处理的面，避免重复放大
    for x0, y0, x1, y1 in fractures:
        p0 = [x0, y0, None]
        p1 = [x1, y1, None]
        # 查找裂缝线段经过的所有单元
        cells = tfc.get_cells_along_seg(p0, p1, model=mesh)
        if len(cells) >= 2:
            for i in range(1, len(cells)):
                i0 = cells[i - 1]
                i1 = cells[i]
                face = mesh.get_face(cell_0=mesh.get_cell(i0), cell_1=mesh.get_cell(i1))
                if face is not None:
                    if face.index not in faces_has_been_set:  # 确保area只增加一次
                        face.area *= frac_area_ratio
                        faces_has_been_set.add(face.index)
    print(f'DFN added ({len(faces_has_been_set)} faces set). face number: {face_number_backup} -> {mesh.face_number}')

    x0, x1 = mesh.get_pos_range(0)
    y0, y1 = mesh.get_pos_range(1)

    # 右上角设为大体积单元作为定压出口边界
    for cell in mesh.cells:
        x, y, z = cell.pos
        if abs(y - y1) < 0.1 and abs(x - x1) < 0.1:
            cell.vol = v_out

    # 定义流体
    fluid_defs = [
        FluDef(den=50, vis=1.0e-2, name='oil'),
        FluDef(den=1000, vis=1.0e-3, name='water')
    ]

    if s is None:
        s = (1, 0)

    # 创建渗流模型
    model: Seepage = tfc.create(
        mesh, porosity=porosity, pore_modulus=pore_modulus,
        p=p_init, temperature=temperature,
        s=s,
        perm=perm,
        disable_update_den=True,
        disable_update_vis=True,
        disable_ther=True,
        disable_heat_exchange=True,
        fludefs=fluid_defs
    )

    if fid_inj is None:
        fid_inj = 1

    # 在左下角设置注入井
    cell = model.get_nearest_cell((x0, y0, 0))
    if cell is None:
        raise ValueError('找不到左下角的注入单元，请检查网格参数')
    model.add_injector(
        fluid_id=fid_inj,
        flu=cell.get_fluid(1),
        pos=cell.pos,
        radi=0.1,
        opers=[(0, q_inj)]
    )
    # 设置最大时间步长
    tfc.set_dt_max(model, dt_max)
    return model, fractures


def show(model: Seepage, jx: int, jy: int, fractures=None):
    """
    在界面上显示模型的状态（压力和饱和度云图），
    并叠加离散裂缝网络显示。

    Args:
        model: 渗流模型对象
        jx: x方向的网格单元数量
        jy: y方向的网格单元数量
        fractures: 离散裂缝网络线段列表。若不为None，则在图上叠加绘制裂缝
    """
    x = tfc.get_x(model, shape=(jx, jy))
    y = tfc.get_y(model, shape=(jx, jy))
    p = tfc.get_p(model, shape=(jx, jy))
    s = tfc.get_v(model, 1, shape=(jx, jy)) / tfc.get_v(model, None, shape=(jx, jy))

    def f(figure):
        # 两列并排显示：压力云图和饱和度云图，均叠加DFN
        layout = AutoLayout(figure, num_plots=2, subplot_aspect_ratio=1, aspect='equal', xlabel='x/m', ylabel='y/m')
        ax = layout.add_axes2(title='Pressure')
        add_contourf(ax, x, y, p, cbar=dict(label='Pressure', shrink=0.7))
        if fractures is not None:
            add_dfn2(ax, fractures, linewidth=1)  # 绘制DFN裂缝线
        ax = layout.add_axes2(title='Saturation')
        add_contourf(ax, x, y, s, cbar=dict(label='Saturation', shrink=0.7), cmap='coolwarm')
        if fractures is not None:
            add_dfn2(ax, fractures, linewidth=1)
        figure.tight_layout()

    plot(f, caption='模型状态')


def main(jx=60, jy=60,
         length=30.0, porosity=0.2, pore_modulus=100e6,
         p_init=1e6, temperature=280.0, perm=1.0e-14,
         q_inj=1.0e-5, dt_max=3600 * 24 * 7.0, v_out=1.0e8,
         dfn_p21=0.5, frac_l_min=3.0, frac_l_max=8.0,
         dfn_l_min=0.5, frac_area_ratio=100.0,
         time_days=100.0, logger=print):
    """
    主函数：创建含DFN水驱油模型（初始纯油），模拟指定天数的驱替过程。
    网格精度比无DFN版本更高以捕捉裂缝细节。

    Args:
        jx: x 方向网格数。
        jy: y 方向网格数。
        length: 区域边长，m。
        porosity: 孔隙度。
        pore_modulus: 孔隙模量，Pa。
        p_init: 初始压力，Pa。
        temperature: 温度，K。
        perm: 渗透率，m²。
        q_inj: 注入流量，m³/s。
        dt_max: 最大时间步长，s。
        v_out: 右上角定压出口单元体积，m³。
        dfn_p21: 裂缝密度 P21，m/m²。
        frac_l_min: 裂缝长度下限，m。
        frac_l_max: 裂缝长度上限，m。
        dfn_l_min: dfn2 的最小裂缝长度，m。
        frac_area_ratio: 裂缝所在面的面积放大倍数。
        time_days: 模拟时长，天。
        logger: 打印函数，传 None 则不打印。

    Raises:
        ValueError: 任一参数越界。
    """
    # ── 参数校验（不靠 assert：-O 会把它去掉）──────────────────────
    if jx < 2 or jy < 2:
        raise ValueError(f'网格数必须 >= 2，实际 jx={jx}, jy={jy}')
    if length <= 0:
        raise ValueError(f'区域边长必须为正，实际 {length}')
    if not 0.0 < porosity < 1.0:
        raise ValueError(f'孔隙度必须在 (0, 1)，实际 {porosity}')
    if pore_modulus <= 0 or perm <= 0 or p_init <= 0 or temperature <= 0:
        raise ValueError('孔隙模量 / 渗透率 / 压力 / 温度必须为正')
    if q_inj <= 0:
        raise ValueError(f'注入流量必须为正，实际 {q_inj}')
    if dfn_p21 < 0:
        raise ValueError(f'裂缝密度不能为负，实际 {dfn_p21}')
    if frac_l_min <= 0 or frac_l_max <= 0 or frac_l_min > frac_l_max:
        raise ValueError(f'裂缝长度范围不合法，实际 {frac_l_min}, {frac_l_max}')
    if frac_area_ratio < 1:
        raise ValueError(f'裂缝面面积放大倍数必须 >= 1，实际 {frac_area_ratio}')
    if time_days <= 0:
        raise ValueError(f'模拟时长必须为正，实际 {time_days}')
    if dt_max <= 0 or v_out <= 0:
        raise ValueError(f'最大步长 / 出口体积必须为正，实际 {dt_max}, {v_out}')

    jx, jy = int(jx), int(jy)
    model, fractures = create(
        jx, jy, s=(1, 0), fid_inj=1, length=length,
        porosity=porosity, pore_modulus=pore_modulus,
        p_init=p_init, temperature=temperature, perm=perm,
        q_inj=q_inj, dt_max=dt_max, v_out=v_out,
        dfn_p21=dfn_p21, frac_l_min=frac_l_min, frac_l_max=frac_l_max,
        dfn_l_min=dfn_l_min, frac_area_ratio=frac_area_ratio)

    if logger is not None:
        logger(f'{jx} × {jy} 网格（{length:g} m 见方），P21 = {dfn_p21:g} m/m²，'
               f'注入 {q_inj:g} m³/s，模拟 {time_days:g} 天。')

    tfc.solve(model, extra_plot=lambda: show(model, jx, jy, fractures),
              time_forward=time_days * 24 * 3600)


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
