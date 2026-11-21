"""生成 ``den.txt`` / ``vis.txt``：CO₂ 全相态（稳定相）的密度与粘度插值表。

数据来源：NIST Chemistry WebBook 的流体物性服务（https://webbook.nist.gov/chemistry/fluid/）。
状态方程为 Span & Wagner (1996), J. Phys. Chem. Ref. Data 25(6) 1509-1596；
粘度为 Laesecke & Muzny (2017), J. Phys. Chem. Ref. Data 46(1) 013107。

网格（与 ``zmlx.fluids.co2.create`` 的 ``den`` / ``vis`` 一致）：
    压力 0.1~60 MPa，步长 0.1 MPa（600 个节点）；温度 250~380 K，步长 1 K（131 个节点）。
每个节点取该 (P, T) 下的**稳定相**：饱和压力以下为气相，以上为液相，超临界区为超临界流体。
所以在 T < 304.13 K 的饱和线处，表中的密度/粘度有真实的跳变；插值表在跳变两侧的两个节点之间
线性过渡（宽度 0.1 MPa 或 1 K）。

用法（需要联网，约 131 次请求，每次间隔 1.5 s）::

    python -m zmlx.fluids.co2.create_data <下载目录>

下载的原始等温线文本保存在 <下载目录>；已存在的文件不会重复下载。

Created by Claude, 2026-11-20
"""

import os
import sys
import time
import urllib.request

P_MIN, P_STEP, P_MAX = 0.1e6, 0.1e6, 60.0e6
T_MIN, T_STEP, T_MAX = 250.0, 1.0, 380.0

_URL = ('https://webbook.nist.gov/cgi/fluid.cgi?Action=Data&Wide=on&ID=C124389&Type=IsoTherm&Digits=6'
        '&PLow={plow}&PHigh={phigh}&PInc={pinc}&T={t}&RefState=DEF&TUnit=K&PUnit=MPa&DUnit=kg%2Fm3'
        '&HUnit=kJ%2Fkg&WUnit=m%2Fs&VisUnit=Pa*s&STUnit=N%2Fm')


def temperatures():
    """表格的温度节点 (K)。

    Returns:
        list[float]: 从 T_MIN 到 T_MAX、步长 T_STEP 的温度。

    Created by Claude, 2026-11-20
    """
    n = int(round((T_MAX - T_MIN) / T_STEP)) + 1
    return [T_MIN + i * T_STEP for i in range(n)]


def isotherm_path(folder, t):
    """温度 t 的原始等温线文件路径。

    Args:
        folder: 下载目录。
        t: 温度 (K)。

    Returns:
        str: ``<folder>/T<t>.txt``。

    Created by Claude, 2026-11-20
    """
    return os.path.join(folder, f'T{int(round(t))}.txt')


def download_isotherms(folder, delay=1.5, retries=3):
    """从 NIST WebBook 下载全部等温线（已存在且完整的文件跳过）。

    Args:
        folder: 下载目录（不存在时创建）。
        delay: 两次请求之间的间隔 (s)。
        retries: 每条等温线的最大尝试次数。

    Returns:
        list[float]: 下载失败的温度；空列表表示全部成功。

    Created by Claude, 2026-11-20
    """
    os.makedirs(folder, exist_ok=True)
    failed = []
    n_p = int(round((P_MAX - P_MIN) / P_STEP)) + 1
    for t in temperatures():
        path = isotherm_path(folder, t)
        if os.path.isfile(path) and len(read_isotherm(path)) >= n_p:
            continue
        url = _URL.format(plow=P_MIN / 1e6, phigh=P_MAX / 1e6, pinc=P_STEP / 1e6, t=int(round(t)))
        ok = False
        for _ in range(retries):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; zmlx-fluid-table)'})
                with urllib.request.urlopen(req, timeout=60) as resp:
                    text = resp.read().decode('utf-8', errors='replace')
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text)
                ok = len(read_isotherm(path)) >= n_p
            except OSError:
                ok = False
            if ok:
                break
            time.sleep(5.0)
        if not ok:
            failed.append(t)
        time.sleep(delay)
    return failed


def read_isotherm(path):
    """读取一条 NIST 等温线，返回网格压力节点上的稳定相数据。

    NIST 在饱和压力处额外插入两行（气相与液相），这两行的压力不在网格上，因此被略去；
    其余各行就是该压力下的稳定相。

    Args:
        path: 原始文本文件（制表符分隔，第一行为表头）。

    Returns:
        dict: ``{压力节点序号: (密度 kg/m³, 粘度 Pa·s, 相态)}``，序号 i 对应 P_MIN + i * P_STEP。

    Created by Claude, 2026-11-20
    """
    result = {}
    with open(path, encoding='utf-8', errors='replace') as f:
        lines = f.read().splitlines()
    if not lines:
        return result
    head = lines[0].split('\t')
    try:
        i_p = head.index('Pressure (MPa)')
        i_d = head.index('Density (kg/m3)')
        i_v = head.index('Viscosity (Pa*s)')
        i_phase = head.index('Phase')
    except ValueError:
        return result
    for line in lines[1:]:
        cols = line.split('\t')
        if len(cols) <= max(i_p, i_d, i_v, i_phase):
            continue
        try:
            p = float(cols[i_p]) * 1.0e6
            den, vis = float(cols[i_d]), float(cols[i_v])
        except ValueError:
            continue
        k = (p - P_MIN) / P_STEP
        idx = int(round(k))
        if abs(k - idx) > 1.0e-6 or den <= 0.0 or vis <= 0.0:
            continue  # 饱和点（压力不在网格上）或无效行
        if idx in result:
            continue  # 恰好落在网格上的饱和点：保留先出现的一行
        result[idx] = (den, vis, cols[i_phase].strip())
    return result


def load_grid(folder):
    """读取全部等温线，组装成网格数据。

    Args:
        folder: 下载目录。

    Returns:
        dict: ``{(压力节点序号, 温度节点序号): (密度, 粘度, 相态)}``。

    Raises:
        ValueError: 有等温线缺失或不完整。

    Created by Claude, 2026-11-20
    """
    n_p = int(round((P_MAX - P_MIN) / P_STEP)) + 1
    grid = {}
    for j, t in enumerate(temperatures()):
        data = read_isotherm(isotherm_path(folder, t))
        missing = [i for i in range(n_p) if i not in data]
        if missing:
            raise ValueError(f'isotherm T = {t} K is missing {len(missing)} pressure nodes')
        for i in range(n_p):
            grid[(i, j)] = data[i]
    return grid


def build_tables(folder):
    """由下载的等温线生成密度、粘度两个 Interp2（P 为 x、T 为 y）。

    Args:
        folder: 下载目录。

    Returns:
        tuple: ``(den, vis)``，两个 :class:`zmlx.exts.Interp2`。

    Created by Claude, 2026-11-20
    """
    from zmlx.exts import Interp2
    grid = load_grid(folder)

    def node(p, t):
        """网格节点上的数据；采样点必须正好落在节点上。Created by Claude, 2026-11-20"""
        ki, kj = (p - P_MIN) / P_STEP, (t - T_MIN) / T_STEP
        i, j = int(round(ki)), int(round(kj))
        if abs(ki - i) > 1.0e-6 or abs(kj - j) > 1.0e-6:
            raise ValueError(f'sample ({p}, {t}) is not on the grid')
        return grid[(i, j)]

    # 内核把 [min, max] 分成 int((max - min) / d) + 1 段（见 Interp2.create 的说明），
    # 所以传入 range / (段数 - 0.5)，使实际步长正好等于 P_STEP / T_STEP、采样点落在节点上
    n_p = int(round((P_MAX - P_MIN) / P_STEP))
    n_t = int(round((T_MAX - T_MIN) / T_STEP))
    dp = (P_MAX - P_MIN) / (n_p - 0.5)
    dt = (T_MAX - T_MIN) / (n_t - 0.5)
    den = Interp2()
    den.create(P_MIN, dp, P_MAX, T_MIN, dt, T_MAX, lambda p, t: node(p, t)[0])
    vis = Interp2()
    vis.create(P_MIN, dp, P_MAX, T_MIN, dt, T_MAX, lambda p, t: node(p, t)[1])
    return den, vis


def main(folder):
    """下载（如需要）并写出本目录下的 ``den.txt`` / ``vis.txt``。

    Args:
        folder: 原始等温线的下载目录。

    Created by Claude, 2026-11-20
    """
    failed = download_isotherms(folder)
    if failed:
        raise RuntimeError(f'download failed for T = {failed}')
    den, vis = build_tables(folder)
    here = os.path.dirname(os.path.abspath(__file__))
    den.save(os.path.join(here, 'den.txt'))
    vis.save(os.path.join(here, 'vis.txt'))
    print(f'den.txt / vis.txt written: P {den.xrange()} Pa, T {den.yrange()} K')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('usage: python -m zmlx.fluids.co2.create_data <download folder>')
        sys.exit(1)
    main(sys.argv[1])
