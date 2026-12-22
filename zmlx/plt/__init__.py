"""
提供基于 Matplotlib 的绘图工具。

本包将逐步转为按需维护，优先处理绘图错误和兼容性问题。
项目将把更多精力投入储层物理模型、多场耦合算法和数值验证。

主要包括以下函数：

基础函数:
    plot_on_figure: 接收一个针对figure的回调函数，在figure上绘图，并自动显示在 zmlx.ui中. 此函数是其他操作的基础.
    plot_on_axes: 接收一个针对Axes的回调函数，在Axes上绘图，并自动显示在 zmlx.ui中

针对Axes的函数.  将对象添加到Axes上, 函数名称为 add_xxx的形式，主要包括：
    add_curve: 添加曲线
    add_contourf: 添加等值线
    add_tricontourf: 添加三角等值线
    add_trisurf: 添加三角表面
    add_fn2: 添加函数2
    add_surf: 添加表面
    add_legend: 添加图例

绘制单个图。直接在zmlx.ui的界面上，在一个标签页面绘制单个图. 函数名称为 show_xxx的形式，比如：
    show_dfn2: 显示离散裂缝网络
    show_fn2: 显示裂缝网络
    show_field2: 显示场

其它辅助函数，比如：
    calc_best_layout/calculate_subplot_layout: 计算最佳子图布局
    get_cm: 获取颜色映射表
    get_color: 获取颜色
    ...
    此类辅助函数比较有限。

除了以上几类函数之外，plt包中的其它内容，将逐渐废弃.

⚠️ **已过期的弃用项（未删除，仍可导入，只声明）**：
    根目录下的 ``cbar`` / ``cells`` / ``contourf`` / ``curve2`` / ``dfn2`` /
    ``field2`` / ``fn2`` / ``legend`` / ``plotxy`` / ``plot_trisurf`` /
    ``rc3`` / ``subplot_layout`` / ``surf`` / ``trimesh`` / ``trisurf`` /
    ``seepage_mesh``，以及内层的 ``item`` / ``plot2d`` / ``plot3d``。
    它们是早期拆分出 ``on_axes`` / ``on_figure`` / ``on_ui`` 之前的老路径，
    早已到期但**按此前的决定保留**（留着没有害处）。
    新代码请直接用 ``from zmlx import add_xxx / show_xxx``；详见 ``ReadMe.md``。

Modified by Claude, 2026-08-12
Modified by DeepSeek, 2026-10-21: 修正各垫片的告警文案，修复若干垫片本身的 bug（期限未动）
Modified by Codex, 2026-12-20: 说明按需维护的范围和项目后续投入方向。
"""


from zmlx.exts import SelfPath
from zmlx.plt._font import ensure_chinese_font, list_chinese_fonts, set_chinese_font
from zmlx.plt._save import get_plt_save_path, set_plt_save_path
from zmlx.plt.cmap import get_cm, get_color

# 添加对象到Axes上, add_xxx形式的函数
from zmlx.plt.on_axes import (
    add_cbar,
    add_contourf,
    add_curve,
    add_dfn2,
    add_fn2,
    add_legend,
    add_scatter,
    add_seepage_mesh,
    add_surf,
    add_tricontourf,
    add_trisurf,
)
from zmlx.plt.on_axes import (
    add_curve as add_curve2,
)
from zmlx.plt.on_axes import (
    add_curve as curve,
)

# 在figure上添加子图. add_axes 形式的函数
from zmlx.plt.on_figure import (
    AutoLayout,
    add_axes2,
    add_axes3,
    add_axes_img,
    add_subplot,
    calc_best_layout,
    calculate_subplot_layout,
    plot_on_axes,
    plot_on_figure,
)

# 绘制单个图. show_xxx形式的函数
from zmlx.plt.on_ui import (
    show_contourf,
    show_dfn2,
    show_field2,
    show_flu_def,
    show_fn2,
    show_rc3,
    show_scatter,
    show_tricontourf,
    show_trimesh,
    show_trisurf,
    show_xy,
)
from zmlx.plt.on_ui import (
    show_contourf as contourf,
)
from zmlx.plt.on_ui import (
    show_tricontourf as tricontourf,
)
from zmlx.plt.on_ui import (
    show_trimesh as trimesh,
)
from zmlx.plt.on_ui import (
    show_trisurf as plot_trisurf,
)
from zmlx.plt.on_ui import (
    show_xy as plot_xy,
)
from zmlx.plt.on_ui import (
    show_xy as plotxy,
)
from zmlx.system import deprecated

# ``item`` / ``plot2d`` / ``plot3d`` 已迁往 ``zmlx.fig``，这里只留转发垫片。
# 2026-10-21：原先 ``zmlx.plt.on_axes`` 里也有一份完全相同的定义（两份独立对象、
# 各发一条告警），已删掉那一份 —— 它还会在下面 ``plot_on_axes`` 的导入里被遮蔽。
# 期限沿用各自原有的声明（本次不改动任何期限）。


@deprecated(remove_after="2027-6-1", alternative="zmlx.fig.item")
def item(*args, **kwargs):
    from zmlx.fig import item as impl

    return impl(*args, **kwargs)


@deprecated(remove_after="2027-6-1", alternative="zmlx.fig.plot3d")
def plot3d(*args, **kwargs):
    from zmlx.fig import plot3d as impl

    return impl(*args, **kwargs)


@deprecated(remove_after="2027-6-1", alternative="zmlx.fig.plot2d")
def plot2d(*args, **kwargs):
    from zmlx.fig import plot2d as impl

    return impl(*args, **kwargs)


get_path = SelfPath(__file__)

if __name__ == "__main__":
    print(get_path())
