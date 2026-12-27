"""在独立目录复跑 T+H 的 Test_1P_ice，分离早期步长和续算对冰分布的影响。

用法见 README.md。输入文件、程序和原始输出均不随验证脚本分发。

Created by Codex, 2026-12-26
"""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from z_common import ROOT, refs
from z_compare import history

CASE = 'Test_1P_ice'
SPLIT = 1200
END = 864000
LATE_DT = 1000
EARLY_LIMITS = (1000, 10, 1, 0.5, 0.25, 0.125, 0.0625)


def deck(source, limit, restart=None, *, end=SPLIT):
    """只改 PARAM 的输出频次、步数和时间控制，续算时用完整 SAVE 替换 INCON。

    Created by Codex, 2026-12-26
    """
    lines = source.splitlines()
    i = next(j for j, line in enumerate(lines) if line.startswith('PARAM')) + 1
    # T_Inputs.f90 的 2I2,3I4，负的步数与打印间隔以千步计。
    lines[i] = lines[i][:4] + '-100' + lines[i][8:12] + '-100' + lines[i][16:]
    lines[i + 1] = (lines[i + 1][:10] + f'{end:10.4E}{min(1, limit):10.4E}{limit:10.4E}'
                    + lines[i + 1][40:])
    if restart is not None:
        start = next(j for j, line in enumerate(lines) if line.startswith('INCON'))
        stop = next(j for j, line in enumerate(lines) if line.startswith('ENDCY'))
        lines[start:stop] = restart.splitlines() + ['', '']
    return '\n'.join(lines) + '\n'


def run(exe, folder, source, end):
    """每次在新建子目录运行，避免程序向旧时序文件追加数据。

    Created by Codex, 2026-12-26
    """
    folder.mkdir()
    out = folder / 'stdout.txt'
    with out.open('wb') as stream:
        subprocess.run([str(exe)], input=source.encode('latin1'), stdout=stream,
                       cwd=folder, timeout=240, check=True)
    text = out.read_text(encoding='latin1')
    if 'END OF TOUGH+ SIMULATION RUN' not in text:
        raise RuntimeError('T+H 未正常结束')
    status = np.loadtxt(folder / 'Hydrate_Status', skiprows=1, usecols=(0, 3))
    status[:, 0] *= 86400
    if (not np.isfinite(status).all() or not np.all(np.diff(status[:, 0]) > 0)
            or abs(status[-1, 0] - end) > 0.1):
        raise ValueError(f'T+H 时序异常，预期到 {end} s')
    status[-1, 0] = end
    return text, status


def ice_profile(text):
    """按五字符单元名核实终态表的全部活动单元并提取冰饱和度。

    Created by Codex, 2026-12-26
    """
    table = text.rsplit('ELEM   INDEX    Pressure', 1)[1].splitlines()[4:]
    rows = []
    for line in table:
        if not line.strip() or line[8] == '*':
            break
        rows.append((line[3:8], float(line[8:].split()[6])))
    if [r[0] for r in rows] != [r['name'] for r in refs()['cases'][CASE]['profile']]:
        raise ValueError('T+H 活动单元不一致')
    return [r[1] for r in rows]


def refine(exe, source, limit, times, folder):
    """前段单独采样累计释放量，后段只取终态冰分布，避免续算累计量清零的影响。

    Created by Codex, 2026-12-26
    """
    early = folder / 'early'
    _, ts = run(exe, early, deck(source, limit), SPLIT)
    if (ts[0, 0] > times[0] + 1e-5 or max(np.diff(ts[:, 0])) > limit + 0.001
            or ts[-1, 1] <= 0):
        raise ValueError('前段时间覆盖或实际步长与请求不符')
    save = (early / 'SAVE').read_text(encoding='latin1')
    text, late = run(exe, folder / 'late', deck(source, LATE_DT, save, end=END), END)
    if not SPLIT < late[0, 0] <= SPLIT + LATE_DT:
        raise ValueError('续算没有从 1200 s 开始')
    mass = np.interp(times, ts[:, 0], ts[:, 1])
    return dict(dt_max_s=limit, early_steps=len(ts), late_steps=len(late),
                early_ch4_kg=mass.round(8).tolist(), final_si=ice_profile(text))


def main():
    """从本机 T+H 可执行文件和原始输入生成独立的对照数据，原参考不写回。

    Created by Codex, 2026-12-26
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('input', type=Path)
    args = parser.parse_args()
    source = args.input.read_text(encoding='latin1')
    times, _ = history(CASE, END)
    times = times[times <= SPLIT]
    folder = ROOT / 'results'
    folder.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=folder) as work:
        text, _ = run(args.exe.resolve(strict=True), Path(work) / 'control',
                      deck(source, LATE_DT, end=END), END)
        uninterrupted = ice_profile(text)
    trials = []
    for limit in EARLY_LIMITS:
        with TemporaryDirectory(dir=folder) as work:
            trial = refine(args.exe.resolve(strict=True), source, limit, times, Path(work))
        trials.append(trial)
        print(limit, trial['early_steps'], trial['final_si'], flush=True)
    result = dict(case=CASE, end_s=END, split_s=SPLIT, late_dt_max_s=LATE_DT,
                  uninterrupted_si=uninterrupted, early_times_s=times.tolist(), trials=trials)
    (folder / 'ice_steps.json').write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')


if __name__ == '__main__':
    main()
