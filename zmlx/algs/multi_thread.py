"""
多线程计算相关的函数。

Modified by Claude, 2026-08-12
"""
import threading


def create_task(func, args=None, kwds=None):
    """创建一个任务字典（供 :func:`apply_threads` 使用）。

    Args:
        func: 要执行的函数（在线程里调用，可以是闭包或 lambda）。
        args: 位置参数列表；为 None 时不写该键（执行时按空列表处理）。
        kwds: 关键字参数字典；为 None 时不写该键（执行时按空字典处理）。

    Returns:
        dict: 含 ``func``（及可选的 ``args`` / ``kwds``）的任务描述。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns（线程版对闭包没有多进程那种限制）。
    """
    task = {'func': func}
    if args is not None:
        task['args'] = args
    if kwds is not None:
        task['kwds'] = kwds
    return task


def exec_task(task):
    """执行单个任务（从 dict 中读取 func/args/kwds 并调用）。"""
    # 读取函数和参数
    func = task.get('func')
    assert func is not None
    args = task.get('args', [])
    kwds = task.get('kwds', {})
    return func(*args, **kwds)


def exec_task_and_set_res(task, res, idx, errors=None):
    """执行任务并将结果存入 res[idx]；可把异常收集到 errors[idx]。"""
    try:
        res[idx] = exec_task(task)
    except BaseException as err:
        if errors is None:
            raise
        errors[idx] = err


def apply_threads(tasks):
    """
    利用多线程来并行地执行任务，返回执行的结果。
    需要注意的是，
        由于Python的全局解释器锁（GIL），即使使用多线程，Python的CPU密集型任务也不会实现真正的并行，
        只会交替执行。但对于I/O密集型任务或者进行外部系统调用（如调用C扩展函数释放GIL），
        多线程仍然可以提高性能

    Modified by core-audit, 2026-12-22: 线程内任务抛出的异常收集后在主线程重新
        抛出（原先被 threading.excepthook 吞掉，返回列表里对应位置为 None）。
    """
    if len(tasks) == 0:
        return []

    results = [None, ] * len(tasks)
    errors = [None, ] * len(tasks)
    threads = []

    for idx in range(len(tasks)):
        t = threading.Thread(target=exec_task_and_set_res,
                             args=(tasks[idx], results, idx, errors))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    # 线程里抛出的异常不能只由 threading.excepthook 打印到 stderr：
    # 调用方拿到的 results 会悄悄停在 None，看起来像任务没算/返回 None。
    # 全部 join 完以后再在主线程重新抛出（保留原异常对象及其 traceback）。
    for err in errors:
        if err is not None:
            raise err

    return results


def test():
    tasks = []
    for idx in range(20):
        tasks.append(create_task(func=lambda x: x ** 2, args=[idx]))
    res = apply_threads(tasks)
    print(res)


if __name__ == "__main__":
    test()
