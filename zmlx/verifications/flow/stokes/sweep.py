"""按参考测试的组合逐项运行，需另装 psutil。默认只跑千单元，每行输出一条 JSON。

每条记录附 ``environment``（zmlx 与内核版本、内核 SHA-256、平台与 CPU、Python/NumPy/SciPy
版本、线程限制、开始时间）和 ``reference``（本次运行开始前同法测得的固定参考点耗时），
用于机器负载不同的时段之间折算：``t_等效 = t × 基线参考 / 本次参考``。基线参考取
ReadMe 规模表同格的值（``mac 100000 schur`` 0.108 s、``box2 100000 schur`` 0.152 s）。
此脚本以轮询方式监测子进程，不能代替操作系统的硬资源限制。
Created by Codex, 2026-12-26
Modified by WorkBuddy, 2026-12-26: 每条记录附运行环境与同段参考点耗时。
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from zmlx.verifications.flow.stokes.benchmark import SIZES

THREADS = dict(OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1', BLIS_NUM_THREADS='1', OMP_NUM_THREADS='1')

# 同段参考点：旧表（v1.10.9，快机时段）中这两个组合的 total_s 分别为 0.108 s 与 0.152 s
REFERENCE = (('mac', 100000, 'schur'), ('box2', 100000, 'schur'))


def jobs(count, *, mesh_variable=False):
    """返回网格、方法、变黏度标志及每个独立子进程的时间预算。

    Created by Codex, 2026-12-26
    Modified by Codex, 2026-12-26: 提供独立的变黏度 Mesh3 两种预条件器对照组。
    """
    if mesh_variable:
        for dim in ('2', '3'):
            for method in ('minres_dst', 'minres'):
                yield 'mesh' + dim, method, True, 150
        return
    for method in ('schur', 'uzawa', 'minres', 'direct'):
        yield 'mac', method, False, 100
    yield 'mac', 'minres', True, 100
    for dim in ('2', '3'):
        for method in ('schur', 'uzawa'):
            yield 'box' + dim, method, False, 150
        if count < 1000000:
            for method in ('direct', 'minres'):
                yield 'mesh' + dim, method, False, 65
        yield 'mesh' + dim, 'schur', False, 65 if count == 1000000 else 100


def measure(count, grid, method, variable, timeout):
    """在独立单线程子进程中运行一次，记录超时、内存中止或求解失败。

    Created by Codex, 2026-12-26
    """
    import psutil

    cmd = [sys.executable, '-m', 'zmlx.verifications.flow.stokes.benchmark', grid, str(count), method]
    if variable:
        cmd.append('--variable')
    env = dict(os.environ, **THREADS, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    data = dict(grid=grid, cells=count, solver=method, variable=variable, timeout_s=timeout)
    peak = 0
    with tempfile.TemporaryFile() as log:
        start = time.perf_counter()
        with subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT) as child:
            try:
                process = psutil.Process(child.pid)
                while child.poll() is None:
                    mem = process.memory_info()
                    peak = max(peak, getattr(mem, 'peak_wset', mem.rss))
                    if peak > 7 * 1024 ** 3 or psutil.virtual_memory().available < 5 * 1024 ** 3:
                        data['status'] = 'memory'
                        break
                    if time.perf_counter() - start > timeout:
                        data['status'] = 'timeout'
                        break
                    time.sleep(.04)
            except psutil.NoSuchProcess:
                pass
            finally:
                if child.poll() is None:
                    child.kill()
        data.update(peak_mib=round(peak / 2 ** 20, 2), wall_s=round(time.perf_counter() - start, 3))
        if 'status' not in data:
            log.seek(0)
            lines = log.read().decode('utf-8', errors='replace').splitlines()
            if child.returncode:
                data.update(status='error', reason=lines[-1] if lines else str(child.returncode))
            else:
                data.update(status='ok', **json.loads(lines[-1]))
    return data


def environment():
    """记录运行环境，供机器负载不同的时段之间归一比较。

    Created by WorkBuddy, 2026-12-26
    """
    import numpy
    import scipy

    import zmlx
    from zmlx.exts import core

    kernel = Path(core.dll._name)
    return dict(zmlx=zmlx.__version__, kernel_build=core.version,
                kernel_sha256=hashlib.sha256(kernel.read_bytes()).hexdigest() if kernel.is_absolute() else None,
                platform=platform.system(), machine=platform.machine(), cpu=platform.processor(),
                python=platform.python_version(), numpy=numpy.__version__, scipy=scipy.__version__,
                threads=dict(THREADS), started=time.strftime('%Y-%m-%d %H:%M:%S'))


def reference():
    """在当前时段用同一驱动、独立子进程测固定参考点，取 total_s（不含启动与导入）。

    Created by WorkBuddy, 2026-12-26
    """
    out = {}
    for grid, count, solver in REFERENCE:
        data = measure(count, grid, solver, False, 100)
        if data['status'] != 'ok':
            raise RuntimeError(f'参考点 {grid} {count} {solver} 未完成：{data["status"]}')
        out[f'{grid}/{count}/{solver}'] = data['total_s']
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cells', type=int, choices=SIZES, nargs='+', default=[1000])
    parser.add_argument('--grid', choices=['mac', 'box2', 'box3', 'mesh2', 'mesh3'])
    parser.add_argument('--mesh-variable', action='store_true', help='只比较变黏度 Mesh3 的两种 MINRES 预条件')
    args = parser.parse_args()
    if args.mesh_variable and args.grid not in (None, 'mesh2', 'mesh3'):
        parser.error('--mesh-variable 仅适用于 mesh2 或 mesh3')
    env, ref = environment(), reference()
    for n in args.cells:
        for job in jobs(n, mesh_variable=args.mesh_variable):
            if args.grid is None or job[0] == args.grid:
                row = measure(n, *job)
                row.update(environment=env, reference=ref)
                print(json.dumps(row, allow_nan=False), flush=True)
