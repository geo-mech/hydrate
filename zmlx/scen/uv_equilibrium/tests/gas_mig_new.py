# ** desc = '浮力作用下气体运移成藏过程模拟(考虑氦气等多组分气体)'

import csv

from zmlx import (
    FluDef,
    Seepage,
    add_contourf,
    as_numpy,
    ch4,
    create_cube,
    get_distance,
    gui,
    h2o,
    linspace,
    np,
    plot,
    step_iteration,
    tfc,
)
from zmlx.scen.uv_equilibrium.uv_equilibrium_new import GasWaterUVEquilibrium

eq = GasWaterUVEquilibrium()
csv_header_written = False


def create(jx, jz):
    mesh = create_cube(
        x=linspace(0, 300, jx + 1),
        y=(-0.5, 0.5),
        z=linspace(-500, 0, jz + 1)
    )

    # todo: 修改流体定义
    gas = ch4.create()
    wat = h2o.create()
    fludefs = [
        FluDef.create(defs=[gas.get_copy("N2"), gas.get_copy("He"), gas.get_copy("CH4")], name="gas"),
        FluDef.create(
            defs=[wat.get_copy("H2O"), wat.get_copy("N2(aq)"), wat.get_copy("He(aq)"), wat.get_copy("CH4(aq)")],
            name="aqueous"),
    ]

    def get_t(x, y, z):
        return 278 + 22.15 - 0.0443 * z

    def get_p(x, y, z):
        return 10e6 + 5e6 - 1e4 * z

    def is_gas_region(x, y, z):
        return get_distance([x, y, z], [150, 0, -500]) < 50

    def get_s(x, y, z):
        if is_gas_region(x, y, z):
            return {'N2': 1}
        else:
            return {'H2O': 1, 'He(aq)': 0.001}

    z0, z1 = mesh.get_pos_range(2)

    def get_denc(x, y, z):
        if abs(z - z0) < 0.1 or abs(z - z1) < 0.1:
            return 1.0e20
        else:
            return 1.0e6

    def get_k(x, y, z):
        return 1.0e-14

    def get_porosity(x, y, z):
        if is_gas_region(x, y, z):
            return 1.0  # 使得有更多的气体
        else:
            return 0.1

    model = tfc.create(
        mesh, porosity=get_porosity, pore_modulus=100e6,
        denc=get_denc, dist=0.1,
        temperature=get_t, p=get_p, s=get_s,
        perm=get_k, heat_cond=2.0,
        fludefs=fludefs,
        dt_max=3600 * 24 * 30.0, gravity=(0, 0, -10)
    )

    # 用于求解的选项
    model.set_text(
        key='solve',
        text={'time_max': 3600 * 24 * 365 * 6, }
    )
    step_iteration.add_setting(model, name='balance', step=1, args=['@model'])
    return model


def balance(model: Seepage):
    """
    计算溶解/脱溶的平衡
    """
    global csv_header_written
    ada = as_numpy(model)

    # step 1. 获取各个cell的压力、温度, 获取各个主要组分的质量
    p = ada.cells.pre
    t = ada.fluids('aqueous').get_attr('temperature')
    names = tfc.list_comp(model, keep_structure=False)
    mass = {name: ada.fluids(name).mass for name in names}

    # step 2.
    # todo: 调用化学库来更新各个组分的质量（更新mass）
    #       请宇轩实现
    #       注意：1、不要使用cell的volume属性，因为model中流体的密度可能和Reaktoro不同
    #            2、这里给的质量都是numpy数组，看Reaktoro能否向量化计算以提升效率
    failed = []
    for i in range(len(p)):
        data = {
            'H2O(aq)': mass['H2O'][i], 'H2O(g)': 0.0,
            'CH4(aq)': mass['CH4(aq)'][i], 'N2(aq)': mass['N2(aq)'][i], 'He(aq)': mass['He(aq)'][i],
            'CH4(g)': mass['CH4'][i], 'N2(g)': mass['N2'][i], 'He(g)': mass['He'][i],
        }
        r = eq.get_next_state(float(t[i]), float(p[i]), data)
        if r is None:
            failed.append({'time': tfc.get_time(model), 'cell': i, 'temperature': float(t[i]),
                           'pressure': float(p[i]), **{k: float(v) for k, v in data.items()}})
            continue
        t[i] = eq.last_temperature
        mass['H2O'][i] = r['H2O(aq)'] + r['H2O(g)']
        mass['CH4(aq)'][i], mass['N2(aq)'][i], mass['He(aq)'][i] = r['CH4(aq)'], r['N2(aq)'], r['He(aq)']
        mass['CH4'][i], mass['N2'][i], mass['He'][i] = r['CH4(g)'], r['N2(g)'], r['He(g)']
    if failed:
        with open('reaktoro_warning_cells.csv', 'a', newline='') as f:
            w = csv.DictWriter(f, fieldnames=failed[0].keys())
            if not csv_header_written:
                w.writeheader()
                csv_header_written = True
            w.writerows(failed)
        print(f'Reaktoro warning cells: {len(failed)}/{len(p)} = {len(failed) / len(p):.2%}')

    # step 3.
    # 将更新之后的mass重新应用到模型中
    ada.fluids('aqueous').set_attr('temperature', t)
    for name in names:
        ada.fluids(name).mass = mass[name]


def show(model, jx, jz):
    def on_figure(fig):
        from zmlx.plt import AutoLayout
        layout = AutoLayout(fig, num_plots=6, subplot_aspect_ratio=0.6, aspect='equal', xlabel='x/m', ylabel='z/m')

        x = tfc.get_x(model, shape=(jx, jz))
        z = tfc.get_z(model, shape=(jx, jz))
        p = tfc.get_p(model, shape=(jx, jz))
        angles = np.linspace(0, np.pi, 100)

        ax = layout.add_axes2(add_contourf, x, z, p, cbar=dict(label='p', shrink=0.6), title='pressure',
                              cmap='coolwarm')
        ax.plot(150 + 50 * np.cos(angles), -500 + 50 * np.sin(angles), 'k--')

        v_gas = tfc.get_v(model, fid='gas', shape=(jx, jz))
        v_aqueous = tfc.get_v(model, fid='aqueous', shape=(jx, jz))
        v_all = v_gas + v_aqueous
        ax = layout.add_axes2(add_contourf, x, z, v_gas / v_all, cbar=dict(label='s', shrink=0.6),
                              title='gas saturation')
        ax.plot(150 + 50 * np.cos(angles), -500 + 50 * np.sin(angles), 'r--')

        m_gas = tfc.get_m(model, fid='gas', shape=(jx, jz))
        m_aq = tfc.get_m(model, fid='aqueous', shape=(jx, jz))
        m_gas[m_gas < 1.0e-10] = 1.0e-10
        m_aq[m_aq < 1.0e-10] = 1.0e-10
        for name in ['N2', 'He']:
            m = tfc.get_m(model, fid=name, shape=(jx, jz))
            m = np.log10(1.0 + m / max(np.max(m) * 1.0e-6, 1.0e-30))
            layout.add_axes2(add_contourf, x, z, m, cbar=dict(label='log mass', shrink=0.6),
                             title=f'{name} mass')
            m = tfc.get_m(model, fid=f'{name}(aq)', shape=(jx, jz))
            m = np.log10(1.0 + m / max(np.max(m) * 1.0e-6, 1.0e-30))
            layout.add_axes2(add_contourf, x, z, m, cbar=dict(label='log mass', shrink=0.6),
                             title=f'{name}(aq) mass')

    return plot(
        on_figure,
        caption=f'Seepage({model.handle_str})',
        suptitle=f'时间: {tfc.get_time(model, as_str=True)}',
        tight_layout=True,
        clear=True,
        gui_mode=True)


def main():
    jx, jz = 60, 100
    model = create(jx, jz)
    tfc.solve(model, close_after_done=False, extra_plot=lambda: show(model, jx, jz),
              slots={'balance': balance}
              )


if __name__ == '__main__':
    gui.execute(main, close_after_done=False)
