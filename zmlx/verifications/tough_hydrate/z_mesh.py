"""从 TOUGH+HYDRATE 输入文件解析 ELEME / CONNE，构造几何完全一致的 SeepageMesh。

TOUGH+ 的 ELEME 记录（5 字符名）：name[0:5], 体积[20:30], X[50:60], Y[60:70], Z[70:80]；
`ina` 关键字（单独一行）之后的元素为 inactive（Dirichlet 边界单元）。
CONNE 记录：name1[0:5], name2[5:10], Ki[29], D1[30:40], D2[40:50], Area[50:60]。
"""
from pathlib import Path
from zmlx.exts import SeepageMesh


def read_geometry(path):
    lines = Path(path).read_text(encoding='latin1').splitlines()
    # --- ELEME ---
    i = next(k for k, l in enumerate(lines) if l.startswith('ELEME'))
    cells = {}
    order = []
    inactive = False
    j = i + 1
    while j < len(lines):
        l = lines[j]
        if l.strip() == '':
            break
        if l.strip().lower() == 'ina':
            inactive = True
            j += 1
            continue
        if len(l) < 80:
            break
        name = l[0:5]
        vol = float(l[20:30])
        x = float(l[50:60]) if l[50:60].strip() else 0.0
        y = float(l[60:70]) if l[60:70].strip() else 0.0
        z = float(l[70:80]) if l[70:80].strip() else 0.0
        cells[name] = dict(name=name, vol=vol, x=x, y=y, z=z,
                           inactive=inactive)
        order.append(name)
        j += 1
    # --- CONNE ---
    j = next(k for k, l in enumerate(lines) if l.startswith('CONNE')) + 1
    faces = []
    while j < len(lines):
        l = lines[j]
        if len(l) < 60 or l.strip() == '':
            break
        if l[:10].strip() == '' or l.lstrip().startswith('RPCAP'):
            break
        n1, n2 = l[0:5], l[5:10]
        if n1 not in cells or n2 not in cells:
            break
        try:
            d1, d2, area = float(l[30:40]), float(l[40:50]), float(l[50:60])
        except ValueError:
            break
        faces.append(dict(n1=n1, n2=n2, d1=d1, d2=d2, area=area,
                          length=d1 + d2))
        j += 1
    return dict(cells=cells, order=order, faces=faces)


def build_mesh(geom):
    cells = geom['cells']
    order = geom['order']
    idx = {n: k for k, n in enumerate(order)}
    mesh = SeepageMesh()
    for n in order:
        c = cells[n]
        cell = mesh.add_cell()
        cell.pos = (c['x'], c['y'], c['z'])
        cell.vol = c['vol']
    for f in geom['faces']:
        face = mesh.add_face(idx[f['n1']], idx[f['n2']])
        face.area = f['area']
        face.length = f['length']
    return mesh, idx


if __name__ == '__main__':
    import sys
    g = read_geometry(sys.argv[1])
    print('cells', len(g['order']), 'faces', len(g['faces']))
    print('inactive', [n for n in g['order'] if g['cells'][n]['inactive']])
    print('first cells', [(n, g['cells'][n]) for n in g['order'][:2]])
    print('first faces', g['faces'][:2])
