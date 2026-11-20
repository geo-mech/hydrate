"""用每个 demo 自己的 ``draw_sketch(options)`` 生成 64×64 图标，写回 ``# ** icon`` 元数据.

只处理**同时**满足两个条件的 demo（其余一概不动）：

1. 文件头有 ``# ** icon = ...``；
2. 文件里**自己定义**了 ``def draw_sketch(options)``（不是从别处 import 的）。

⚠️ **2026-11-19 起优先处理 spec**：demo 的界面配置在
``zmlx/scen/demo_center/specs/<相对路径>.py`` 时，``# ** icon`` 与 ``draw_sketch`` 都在
spec 里，图标写回 spec；没有 spec 的 demo 仍按旧路径处理（demo 文件自己带 icon 与
``draw_sketch``）。

生成流程：``load_demo``（示例中心同一套参数表）→ 取 ``main`` 签名的默认值 →
``draw_sketch(options)`` 返回的 ``on_figure`` 画到白底 Figure 上 → **隐藏所有文字**
（标题 / 标注缩到 16～32 px 只是噪点，去掉后几何形状更清楚、PNG 也更小）→ 缩到
**64×64**（32 逻辑像素 @2x）→ 轻微提高对比度 / 锐度（细线在缩小后会被白底冲淡）→
量化成 16 色 PNG（无抖动，base64 长度约 260～1200 字符）→ 前面加 ``base64:`` 标记后
写回 ``# ** icon``。

运行方式（在项目的 ``projects/zml/`` 目录下）::

    python zmlx/demos/_gen_icons.py                  # 只预览：渲染 + 打印长度，写临时 PNG
    python zmlx/demos/_gen_icons.py --apply          # 真正改写 spec / demo 文件
    python zmlx/demos/_gen_icons.py --only flow_1ph/two_cells.py
    python zmlx/demos/_gen_icons.py --out D:/tmp/icons

⚠️ 图标是 ``draw_sketch`` 的**缩略图**：改了某个 demo 的 sketch 之后要重跑一次
（否则元数据里的图还是旧的）。⚠️ 本文件没有 ``# ** desc``，``list_demo_files`` 不会
把它当成 demo；但它是**包内模块**，``test_import_all_demos`` 会 import 它，所以顶层
只能放标准库 import 与函数定义。

Created by DeepSeek, 2026-11-16.

Modified by DeepSeek, 2026-11-19: 候选扫描改为「spec 优先、demo 旧路径兜底」；
    ``_candidates`` 只扫 ``zmlx/demos``（不再扫整个项目根），返回
    ``(demo 相对路径, icon 所在文件)``；写回位置随之为 spec 或 demo。
"""

import argparse
import ast
import base64
import io
import os
import re
import sys

#: 候选 demo 里必须出现的元数据行（只替换这一行）。
_ICON_LINE = re.compile(r'^(\s*#\s*\*\*\s*icon\s*=\s*).*$')

#: 缩略图边长（像素）；base64 后每张约 260～1200 字符。
#:
#: ⚠️ 64 而不是 32：说明区按 32 显示、高分屏要 2×，64 是「32 逻辑像素 @2x」的原生尺寸；
#: 再大（128）只多占内存（每张位图 4 倍），对 16/32 的显示没有可感知收益。
_ICON_SIZE = 64

#: 缩略图里保留的颜色数（16 色足够区分线条 / 填充，且 PNG 明显更小）。
_ICON_COLORS = 16

#: 渲染时的画布边长（英寸）。缩略图不直接按 64px 画 —— 那样文字会占满画面，
#: 先按正常比例画再缩小，才像一张「缩略图」。
_FIG_INCH = 2.4


def _project_root():
    """项目根目录（本文件在 ``<root>/zmlx/demos/`` 下）."""
    return os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))


def _prepare_imports(root):
    """把项目根目录放进 ``sys.path``，并返回渲染要用的模块（延迟 import）."""
    if root not in sys.path:
        sys.path.insert(0, root)
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.figure import Figure
    from PIL import Image, ImageEnhance

    from zmlx.plt import set_chinese_font
    set_chinese_font()
    return Figure, Image, ImageEnhance


def _defines_draw_sketch(path):
    """文件里**自己定义**了 ``draw_sketch``（而不是从别处 import）时返回 True."""
    try:
        with open(path, encoding='utf-8') as file:
            tree = ast.parse(file.read())
    except Exception as err:  # noqa: BLE001
        print(f'[skip] 语法解析失败 {path}: {err}')
        return False
    names = {node.name for node in tree.body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    return 'draw_sketch' in names


def _candidates(root):
    """扫出「有 icon 元数据 + 自己定义 draw_sketch」的 demo.

    Returns:
        list[tuple[str, str]]: ``(相对 ``zmlx/demos`` 的路径, ``# ** icon`` 所在文件)``。
        有 spec 的 demo 指向 spec 文件，没有 spec 的指向 demo 文件本身。

    Modified by DeepSeek, 2026-11-19: 先扫 ``specs/``（spec 优先），再扫 demo 目录
        的旧路径；返回值从「只有 demo 路径」改为 ``(demo 路径, icon 所在文件)``，
        写回时不再假定 icon 一定在 demo 里。
    """
    from zmlx.algs import code_config
    from zmlx.scen.demo_center import spec as demo_spec

    demo_root = os.path.join(root, 'zmlx', 'demos')
    result = {}

    # 1) spec 优先：icon + draw_sketch 都在 spec 里。
    for spec_path in demo_spec.spec_paths():
        rel = demo_spec.demo_rel_of(spec_path)
        if rel is None or not os.path.isfile(os.path.join(demo_root, rel)):
            continue
        cfg = code_config(path=spec_path, encoding='utf-8')
        if not cfg.get('icon'):
            continue
        if not _defines_draw_sketch(spec_path):
            continue
        result[rel] = spec_path

    # 2) 旧路径：没有 spec 的 demo，icon + draw_sketch 仍在 demo 文件里。
    for dirpath, dirnames, filenames in os.walk(demo_root):
        dirnames[:] = sorted(d for d in dirnames if d != '__pycache__')
        if '__Trash' in dirpath or 'debugging' in dirpath:
            continue
        for filename in sorted(filenames):
            if not filename.endswith('.py'):
                continue
            path = os.path.join(dirpath, filename)
            rel = os.path.relpath(path, demo_root).replace('\\', '/')
            if rel in result:
                continue
            try:
                cfg = code_config(path=path, encoding='utf-8')
            except Exception as err:  # noqa: BLE001 —— 坏文件不该让整批停下
                print(f'[skip] 元数据读取失败 {path}: {err}')
                continue
            if not cfg.get('icon'):
                continue
            if not _defines_draw_sketch(path):
                continue
            result[rel] = path

    return sorted(result.items())


def _render(rel, Figure, Image, ImageEnhance):
    """渲染一个 demo 的 sketch → 64×64 PNG 字节（失败抛异常，由调用方记录）."""
    from matplotlib.text import Text

    from zmlx.scen.demo_center.demo_opts import load_demo

    case = load_demo(rel)
    if case is None or case.sketch is None:
        raise RuntimeError('load_demo 没给出 sketch（缺 spec / has_option，或 sketch 被关闭）')

    # 参数只能来自 main 的签名默认值 —— 与示例中心打开界面时看到的初始状态一致。
    options = {name: item['default'] for name, item in case.options.items()}
    on_figure = case.sketch(options)

    figure = Figure(figsize=(_FIG_INCH, _FIG_INCH), dpi=100)
    on_figure(figure)

    # ⚠️ 隐藏所有文字（标题 + 标注 + 坐标标签）：图标只有 16/32 px，文字缩下去就是
    # 一条灰带 / 一团噪点，反而糊住几何形状；去掉之后图标更干净，PNG 也更小（实测
    # 55 张的 base64 总量从 ~23 KB 降到 ~17 KB，64px 时也与原来持平）。
    for artist in list(figure.findobj(Text)):
        artist.set_visible(False)

    buffer = io.BytesIO()
    figure.savefig(buffer, format='png', bbox_inches='tight',
                   pad_inches=0.02, facecolor='white')

    image = Image.open(io.BytesIO(buffer.getvalue())).convert('RGB')
    image.thumbnail((_ICON_SIZE - 2, _ICON_SIZE - 2), Image.LANCZOS)
    canvas = Image.new('RGB', (_ICON_SIZE, _ICON_SIZE), 'white')
    canvas.paste(image, ((_ICON_SIZE - image.width) // 2,
                         (_ICON_SIZE - image.height) // 2))

    # 缩小会把细线和白底平均成浅灰：提一点对比度 / 锐度，图标才看得出结构。
    canvas = ImageEnhance.Contrast(canvas).enhance(1.6)
    canvas = ImageEnhance.Sharpness(canvas).enhance(1.8)
    canvas = canvas.quantize(colors=_ICON_COLORS,
                             method=Image.Quantize.MEDIANCUT,
                             dither=Image.Dither.NONE)

    output = io.BytesIO()
    canvas.save(output, format='png', optimize=True)
    return output.getvalue()


def _rewrite_icon(path, data_b64):
    """把 ``path`` 里的 ``# ** icon`` 行替换成 ``base64:<data_b64>``（保持换行风格）."""
    with open(path, encoding='utf-8', newline='') as file:
        lines = file.readlines()

    replaced = 0
    for index, line in enumerate(lines):
        matched = _ICON_LINE.match(line.rstrip('\r\n'))
        if matched is None:
            continue
        ending = line[len(line.rstrip('\r\n')):]
        lines[index] = f"{matched.group(1)}'base64:{data_b64}'{ending or chr(10)}"
        replaced += 1
        break

    if replaced != 1:
        raise RuntimeError('没找到 # ** icon 行（或找到了多行？）')

    with open(path, 'w', encoding='utf-8', newline='') as file:
        file.writelines(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='用 draw_sketch(options) 生成 64×64 图标并写回 # ** icon 元数据')
    parser.add_argument('--apply', action='store_true',
                        help='真正改写 spec / demo 文件（默认只预览）')
    parser.add_argument('--only', action='append', default=None,
                        help='只处理指定 demo（相对 zmlx/demos，可重复）')
    parser.add_argument('--out', default=None,
                        help='把渲染出的 PNG 另存到这个目录（方便肉眼检查）')
    args = parser.parse_args(argv)

    root = _project_root()
    os.chdir(root)  # demo 里的文件路径都是相对项目根写的

    Figure, Image, ImageEnhance = _prepare_imports(root)

    targets = _candidates(root)
    if args.only:
        wanted = {item.replace('\\', '/').lstrip('./') for item in args.only}
        unknown = wanted - {rel for rel, _owner in targets}
        if unknown:
            print('[warn] 不在候选清单（缺 icon 或没定义 draw_sketch）：'
                  + ', '.join(sorted(unknown)))
        targets = [(rel, owner) for rel, owner in targets if rel in wanted]

    if not targets:
        print('没有要处理的 demo')
        return 0

    if args.out:
        os.makedirs(args.out, exist_ok=True)

    done, failed = [], []
    for rel, owner_path in targets:
        try:
            png = _render(rel, Figure, Image, ImageEnhance)
        except Exception as err:  # noqa: BLE001 —— 单个 demo 失败不影响其它 demo
            failed.append((rel, repr(err)))
            print(f'[fail] {rel}: {err}')
            continue
        data_b64 = base64.b64encode(png).decode('ascii')
        if args.out:
            with open(os.path.join(args.out, rel.replace('/', '__') + '.png'), 'wb') as file:
                file.write(png)
        if args.apply:
            _rewrite_icon(owner_path, data_b64)
            state = 'written'
        else:
            state = 'preview'
        done.append((rel, len(png), len(data_b64)))
        print(f'[{state}] {rel:55s} png = {len(png):4d} B, base64 = {len(data_b64):4d}')

    print(f'\n共 {len(done)} 个' + (f'，失败 {len(failed)} 个' if failed else ''))
    if failed:
        for rel, err in failed:
            print(f'  - {rel}: {err}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
