"""import 安全回归测试：``zmlx/demos`` 下所有模块都必须能安全 import.

**import 安全** 的定义（与 ``zmlx/demos/AGENTS.md`` 一致）：

1. 顶层只做 ``import`` / 常量 / 函数（类）定义，入口在 ``if __name__ == '__main__'`` 下；
2. import **不阻塞**（例如顶层调 ``gui.execute`` 会永久卡住）；
3. import **不建窗口、不画图**；
4. import **不写文件**、不改 ``cwd`` / ``sys.path`` / 环境变量；
5. 单个模块的 import 耗时可控（默认 ≤ 5s；大头应该只有一次性的 ``import zmlx``）。

三种模式::

    python zmlx/demos/test_import_all_demos.py               # 默认：分批子进程（能发现阻塞，约 2s）
    python zmlx/demos/test_import_all_demos.py --isolate     # 每模块一个子进程（最严格，约 10s）
    python zmlx/demos/test_import_all_demos.py --in-process  # 单进程（<1s；发现不了阻塞）

只测某几个文件（排障用）::

    python zmlx/demos/test_import_all_demos.py --module flow_2ph/oil_disp_wat.py

退出码：0 = 全部通过；1 = 有失败。

⚠️ 本文件没有 ``# ** desc``，所以不会进 demo 列表（同 ``test_all_demos.py``）。

Created by DeepSeek, 2026-11-16.
"""

import argparse
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

_HERE = Path(__file__).resolve()
_DEMO_ROOT = _HERE.parent
_ROOT = _HERE.parents[2]  # 包含 zmlx 包的目录（projects/zml）

#: 子进程把结果 JSON 打在 stdout 的这一行（前面可能有 demo 自己 print 的内容）.
_MARK = '__ZMLX_IMPORT_TEST_RESULT__'

if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def find_modules():
    """找出 ``zmlx/demos`` 下所有需要保证 import 安全的模块.

    排除规则与 ``zmlx.demos.list_demo_files`` 一致：跳过 ``__Trash`` / ``debugging``
    目录；另外跳过本文件自己。

    Returns:
        list[tuple[str, str]]: ``[(相对路径, 模块名), ...]``，按相对路径排序。

    Created by DeepSeek, 2026-11-16.
    """
    modules = []
    for dirpath, dirnames, filenames in os.walk(_DEMO_ROOT):
        dirnames[:] = sorted(d for d in dirnames if d != '__pycache__')
        for name in sorted(filenames):
            if not name.endswith('.py'):
                continue
            path = Path(dirpath) / name
            if path.resolve() == _HERE:
                continue
            rel = path.relative_to(_DEMO_ROOT).as_posix()
            parts = rel.split('/')
            if '__Trash' in parts or 'debugging' in parts:
                continue
            modules.append((rel, _module_of(rel)))
    return sorted(modules)


def _module_of(rel):
    """相对路径 → 模块名（``flow_1ph/darcy_1d.py`` → ``zmlx.demos.flow_1ph.darcy_1d``）.

    Created by DeepSeek, 2026-11-16.
    """
    return 'zmlx.demos.' + rel[:-3].replace('/', '.')


def _rel_of(module):
    """模块名 → 相对路径（用于显示）.

    Created by DeepSeek, 2026-11-16.
    """
    return module[len('zmlx.demos.'):].replace('.', '/') + '.py'


def _listed_paths():
    """读一次 demo 列表（用于报告“其中多少个是示例”）.

    Created by DeepSeek, 2026-11-16.
    """
    from zmlx.demos import list_demo_files

    return {os.path.normcase(os.path.abspath(path)) for path, _ in list_demo_files()}


def _child_env():
    """子进程环境：保证 ``zmlx`` 可导入、Qt 用 offscreen、绘图用 Agg.

    Created by DeepSeek, 2026-11-16.
    """
    env = dict(os.environ)
    root = str(_ROOT)
    old = env.get('PYTHONPATH', '')
    env['PYTHONPATH'] = root + (os.pathsep + old if old else '')
    env['QT_QPA_PLATFORM'] = 'offscreen'
    env['MPLBACKEND'] = 'Agg'
    env['PYTHONIOENCODING'] = 'utf-8'
    return env


def _figures():
    """当前 matplotlib 图窗编号集合（没装 matplotlib 时返回空集）.

    Created by DeepSeek, 2026-11-16.
    """
    try:
        import matplotlib.pyplot as plt

        return {int(number) for number in plt.get_fignums()}
    except Exception:
        return set()


def _qt_state():
    """Qt 状态 ``(有没有 QApplication, 顶层窗口数)``（没装 Qt 时返回 ``(False, 0)``）.

    Created by DeepSeek, 2026-11-16.
    """
    try:
        from zmlx.ui.pyqt import QtWidgets

        app = QtWidgets.QApplication.instance()
        if app is None:
            return False, 0
        return True, len(app.topLevelWidgets())
    except Exception:
        return False, 0


def _snapshot():
    """记录一次进程状态（cwd / sys.path / 环境变量 / 文件 / 图窗 / Qt）.

    Created by DeepSeek, 2026-11-16.
    """
    # 先做可能触发 import 的探测（matplotlib / Qt），再记录 cwd / path / env ——
    # 否则这些「测试自己」的 import 引起的环境变化会被算到第一个 demo 头上。
    figures = _figures()
    qt = _qt_state()
    return {
        'cwd': os.getcwd(),
        'path': list(sys.path),
        'env': dict(os.environ),
        'files': set(os.listdir('.')),
        'figures': figures,
        'qt': qt,
    }


def _deltas(before, after):
    """比较两次快照，返回“副作用”描述列表（空列表 = 干净）.

    Created by DeepSeek, 2026-11-16.
    """
    deltas = []
    if after['cwd'] != before['cwd']:
        deltas.append('cwd: %s -> %s' % (before['cwd'], after['cwd']))

    added = [item for item in after['path'] if item not in before['path']]
    if added:
        deltas.append('sys.path +%d: %s' % (len(added), ', '.join(added[:3])))
    removed = [item for item in before['path'] if item not in after['path']]
    if removed:
        deltas.append('sys.path -%d: %s' % (len(removed), ', '.join(removed[:3])))

    files = sorted(after['files'] - before['files'])
    if files:
        deltas.append('新建文件: %s' % ', '.join(files[:5]))

    figures = sorted(after['figures'] - before['figures'])
    if figures:
        deltas.append('新建图窗: %s' % figures)

    if not before['qt'][0] and after['qt'][0]:
        deltas.append('创建了 QApplication')
    elif after['qt'][1] > before['qt'][1]:
        deltas.append('新建 Qt 窗口: %d -> %d' % (before['qt'][1], after['qt'][1]))

    env_added = sorted(set(after['env']) - set(before['env']))
    env_removed = sorted(set(before['env']) - set(after['env']))
    env_changed = sorted(
        key for key in before['env']
        if key in after['env'] and after['env'][key] != before['env'][key]
    )
    if env_added:
        deltas.append('环境变量 +%s' % env_added[:5])
    if env_removed:
        deltas.append('环境变量 -%s' % env_removed[:5])
    if env_changed:
        deltas.append('环境变量改值: %s' % env_changed[:5])
    return deltas


def _import_one(module):
    """import 一个模块并记录结果（异常 / 耗时 / 警告 / 副作用）.

    Created by DeepSeek, 2026-11-16.
    """
    before = _snapshot()
    start = time.perf_counter()
    error = ''
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        try:
            importlib.import_module(module)
        except SystemExit as err:
            error = 'SystemExit(%r)' % (err.code,)
        except Exception as err:  # noqa: BLE001 —— 测试就是要收集所有异常
            error = '%s: %s' % (type(err).__name__, err)
        caught = ['%s: %s' % (item.category.__name__, item.message)
                  for item in caught]
    seconds = round(time.perf_counter() - start, 3)
    after = _snapshot()
    return {
        'module': module,
        'seconds': seconds,
        'error': error,
        'warnings': caught,
        'side_effects': _deltas(before, after),
    }


def _child_main(batch_path):
    """子进程入口：import 一批模块，把结果 JSON 打到 stdout.

    Created by DeepSeek, 2026-11-16.
    """
    with open(batch_path, encoding='utf-8') as file:
        modules = json.load(file)
    import zmlx  # noqa: F401 —— 先付掉固定开销，单模块耗时从这之后算

    results = [_import_one(module) for module in modules]
    print(_MARK + json.dumps(results, ensure_ascii=False))


def _run_batch(modules, timeout, cwd):
    """起一个子进程 import 这一批模块.

    Returns:
        dict: 成功时含 ``results``；超时含 ``timeout=True``；子进程异常退出含 ``error``。

    Created by DeepSeek, 2026-11-16.
    """
    os.makedirs(cwd, exist_ok=True)
    batch_path = os.path.join(cwd, 'batch.json')
    with open(batch_path, 'w', encoding='utf-8') as file:
        json.dump(modules, file)

    start = time.perf_counter()
    try:
        proc = subprocess.run(
            [sys.executable, str(_HERE), '--child', batch_path],
            cwd=cwd,
            env=_child_env(),
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {'timeout': True, 'wall': round(time.perf_counter() - start, 2)}

    wall = round(time.perf_counter() - start, 2)
    output = proc.stdout or ''
    position = output.rfind(_MARK)
    if position < 0:
        detail = (output + (proc.stderr or ''))[-1200:]
        return {
            'error': '子进程异常退出（exit=%s）\n%s' % (proc.returncode, detail),
            'wall': wall,
        }
    try:
        return {
            'results': json.loads(output[position + len(_MARK):].strip()),
            'wall': wall,
        }
    except json.JSONDecodeError as err:
        return {'error': '结果解析失败：%s' % err, 'wall': wall}


def _judge(record, max_seconds, strict_warnings):
    """判断一条 import 记录是否通过，返回问题列表（空 = 通过）.

    Created by DeepSeek, 2026-11-16.
    """
    problems = []
    if record.get('timeout'):
        problems.append('import 阻塞（超过 %.0fs）' % record.get('timeout_limit', 0))
    if record.get('error'):
        problems.append(record['error'])
    seconds = record.get('seconds')
    if seconds is not None and seconds > max_seconds:
        problems.append('耗时 %.3fs > %.1fs' % (seconds, max_seconds))
    for effect in record.get('side_effects') or []:
        problems.append('副作用: ' + effect)
    if strict_warnings and record.get('warnings'):
        problems.append('import 期警告 %d 条' % len(record['warnings']))
    return problems


def _diagnose(modules, timeout, base_dir):
    """把一批可疑模块拆成单个子进程，定位具体是哪一个（超时 / 崩溃）.

    Created by DeepSeek, 2026-11-16.
    """
    records = []
    for module in modules:
        cwd = tempfile.mkdtemp(prefix='diag_', dir=base_dir)
        result = _run_batch([module], timeout, cwd)
        if result.get('timeout'):
            records.append({'module': module, 'timeout': True,
                            'timeout_limit': timeout})
        elif 'results' in result:
            records.extend(result['results'])
        else:
            records.append({'module': module, 'error': result.get('error', '未知错误')})
    return records


def run_isolated(modules, jobs, timeout, one_by_one, verbose):
    """在子进程里 import；``one_by_one=True`` 时每个模块一个进程，否则分批.

    Args:
        modules: ``[(相对路径, 模块名), ...]``。
        jobs: 并行进程数。
        timeout: 每个子进程的超时（秒）。
        one_by_one: True = 每个模块单独一个子进程（最严格）；False = 分批。
        verbose: 是否打印每一批的进度。

    Returns:
        tuple[list[dict], float]: 每个模块的记录、墙钟耗时（秒）。

    Created by DeepSeek, 2026-11-16.
    """
    names = [module for _, module in modules]
    if one_by_one:
        tasks = [[module] for module in names]
    else:
        count = max(1, min(jobs, len(names)))
        tasks = [[] for _ in range(count)]
        for index, module in enumerate(names):
            tasks[index % count].append(module)

    base_dir = tempfile.mkdtemp(prefix='zmlx_demo_import_')
    records = []
    start = time.perf_counter()
    try:
        with ThreadPoolExecutor(max_workers=max(1, min(jobs, len(tasks)))) as pool:
            futures = {
                pool.submit(_run_batch, task, timeout,
                            os.path.join(base_dir, 'batch_%03d' % index)): index
                for index, task in enumerate(tasks) if task
            }
            done = 0
            for future in as_completed(futures):
                index = futures[future]
                task = tasks[index]
                result = future.result()
                done += 1
                if 'results' in result:
                    records.extend(result['results'])
                    if verbose:
                        print('  [批 %d/%d] OK %d 个 (%.2fs)'
                              % (done, len(futures), len(task), result['wall']))
                    continue

                # 这一批超时 / 崩溃：逐个重跑，定位到具体模块
                if verbose:
                    print('  [批 %d/%d] 可疑（%d 个），逐个定位…'
                          % (done, len(futures), len(task)))
                if len(task) == 1:
                    module = task[0]
                    if result.get('timeout'):
                        records.append({'module': module, 'timeout': True,
                                        'timeout_limit': timeout})
                    else:
                        records.append({'module': module,
                                        'error': result.get('error', '未知错误')})
                else:
                    records.extend(_diagnose(task, timeout, base_dir))
    finally:
        shutil.rmtree(base_dir, ignore_errors=True)
    return records, round(time.perf_counter() - start, 2)


def run_in_process(modules, verbose):
    """在**当前进程**里 import 全部模块（最快，但发现不了阻塞）.

    ⚠️ 如果某个 demo 顶层阻塞（例如调 ``gui.execute``），本函数会一直卡住 ——
    日常回归请用默认的分批子进程模式。

    Args:
        modules: ``[(相对路径, 模块名), ...]``。
        verbose: 是否逐个打印。

    Returns:
        tuple[list[dict], float]: 每个模块的记录、墙钟耗时（秒）。

    Created by DeepSeek, 2026-11-16.
    """
    import zmlx  # noqa: F401 —— 固定开销不计入单模块耗时

    records = []
    start = time.perf_counter()
    for index, (_, module) in enumerate(modules, 1):
        record = _import_one(module)
        records.append(record)
        if verbose:
            status = 'FAIL' if record['error'] else 'OK'
            print('  [%d/%d] %-4s %-6.3fs %s'
                  % (index, len(modules), status, record['seconds'], _rel_of(module)))
    return records, round(time.perf_counter() - start, 2)


def _select(modules, requested):
    """按 ``--module`` 的写法筛选模块（相对路径或 ``zmlx.demos`` 点号名）.

    Created by DeepSeek, 2026-11-16.
    """
    picked = []
    for name in requested:
        text = name.strip().replace('\\', '/')
        found = None
        if text.startswith('zmlx.demos.'):
            for item in modules:
                if item[1] == text:
                    found = item
                    break
        else:
            key = text[:-3] if text.endswith('.py') else text
            for rel, module in modules:
                stem = rel[:-3] if rel.endswith('.py') else rel
                if stem == key:
                    found = (rel, module)
                    break
            if found is None:
                matches = [item for item in modules
                           if os.path.basename(item[0][:-3]) == key]
                if len(matches) == 1:
                    found = matches[0]
        if found is None:
            raise ValueError(
                '找不到模块：%r（写法：相对 zmlx/demos 的路径，或 zmlx.demos 点号名）' % name)
        if found not in picked:
            picked.append(found)
    return picked


def _report(records, wall, listed, max_seconds, strict_warnings):
    """打印报告并返回退出码（0 = 全部通过）.

    Created by DeepSeek, 2026-11-16.
    """
    failures = []
    warnings_seen = []
    for record in records:
        problems = _judge(record, max_seconds, strict_warnings)
        if problems:
            failures.append((record, problems))
        elif record.get('warnings'):
            warnings_seen.append(record)

    if failures:
        print()
        print('失败 %d 个：' % len(failures))
        for record, problems in failures:
            print('  [FAIL] %s' % _rel_of(record['module']))
            for problem in problems:
                print('         - %s' % problem)
        print()
        print('通过：%d / %d（墙钟 %.2fs）'
              % (len(records) - len(failures), len(records), wall))
        return 1

    print('通过：%d / %d（墙钟 %.2fs）' % (len(records), len(records), wall))
    slowest = sorted(records, key=lambda item: -item.get('seconds', 0))[:5]
    print('最慢：%s' % '；'.join(
        '%s %.3fs' % (_rel_of(item['module']), item['seconds'])
        for item in slowest if item.get('seconds', 0) > 0))
    if warnings_seen:
        print('警告（不计失败；加 --strict-warnings 可升级为失败）：')
        for record in warnings_seen:
            print('  %s: %d 条，例如 %s'
                  % (_rel_of(record['module']), len(record['warnings']),
                     record['warnings'][0]))
    demo_count = sum(1 for record in records
                     if _is_listed(record['module'], listed))
    print('其中示例 demo：%d 个' % demo_count)
    return 0


def _is_listed(module, listed):
    """这个模块是否在 demo 列表里（按路径判断）.

    Created by DeepSeek, 2026-11-16.
    """
    path = os.path.normcase(os.path.abspath(
        os.path.join(str(_DEMO_ROOT), _rel_of(module))))
    return path in listed


def main(argv=None):
    """命令行入口.

    Created by DeepSeek, 2026-11-16.
    """
    parser = argparse.ArgumentParser(
        description='zmlx/demos 下所有模块的 import 安全回归测试')
    parser.add_argument('--in-process', action='store_true',
                        help='单进程 import（最快，但发现不了 import 阻塞）')
    parser.add_argument('--isolate', action='store_true',
                        help='每个模块一个子进程（最严格，较慢）')
    parser.add_argument('--jobs', type=int,
                        default=min(8, os.cpu_count() or 4),
                        help='并行子进程数（默认 8）')
    parser.add_argument('--timeout', type=float, default=20.0,
                        help='每个子进程的超时，秒（默认 20）')
    parser.add_argument('--max-seconds', type=float, default=5.0,
                        help='单个模块 import 的耗时上限，秒（默认 5）')
    parser.add_argument('--module', action='append', default=[],
                        metavar='PATH', help='只测指定的模块（可重复）')
    parser.add_argument('--strict-warnings', action='store_true',
                        help='import 期出现任何警告都算失败')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='打印每个 / 每批的进度')
    parser.add_argument('--child', metavar='BATCH_JSON',
                        help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.child:
        _child_main(args.child)
        return 0

    modules = find_modules()
    if args.module:
        modules = _select(modules, args.module)
    if not modules:
        print('没有找到可测试的模块')
        return 1

    listed = _listed_paths()
    demo_count = sum(1 for rel, _ in modules
                     if os.path.normcase(os.path.abspath(
                         os.path.join(str(_DEMO_ROOT), rel))) in listed)

    if args.in_process:
        mode = '单进程'
    elif args.isolate:
        mode = '每模块独立进程'
    else:
        mode = '分批子进程'
    print('[import 安全] %d 个模块（其中示例 demo %d 个），模式：%s'
          % (len(modules), demo_count, mode))

    if args.in_process:
        records, wall = run_in_process(modules, args.verbose)
    else:
        records, wall = run_isolated(
            modules, max(1, args.jobs), args.timeout, args.isolate, args.verbose)

    missing = {module for _, module in modules} - {record['module'] for record in records}
    for module in sorted(missing):
        records.append({'module': module, 'error': '子进程没有返回结果'})

    return _report(records, wall, listed, args.max_seconds, args.strict_warnings)


if __name__ == '__main__':
    sys.exit(main())
