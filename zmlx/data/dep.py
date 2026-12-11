"""第三方包依赖信息。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-24: 删除 dulwich / pandas / openpyxl —— 全仓没有任何
import，留着只会让 install_dep 多装三个用不到的包。清单与 pyproject.toml 的
dependencies 对齐（pywin32 仍只在 Windows 上加）。

Modified by DeepSeek, 2026-12-07: 加入 markdown —— MarkdownView（ReadMe / 修改记录 /
架构页等）的 HTML 渲染后端；此前它只是「可选依赖」，用户没装就只能回退 Qt 自带的
setMarkdown（表格 / 代码块效果差一截）。清单仍与 pyproject.toml 对齐。
"""
# zmlx 计算模块运行所需要的第三方的包

import sys

package_names = [
    'numpy', 'scipy', 'matplotlib', 'markdown', 'pyqtgraph',
    'PyQt6', 'PyQt6-WebEngine', 'pyqt6-qscintilla',
    'PyOpenGL',
    'pillow', 'pyvista', 'pyvistaqt', 'vtk'
]

if sys.platform.startswith('win'):
    package_names.extend(['pypiwin32', 'pywin32'])

# zmlx 计算模块运行所需要的第三方的包的导入名(根据包名)
import_names = {
    'numpy': 'numpy', 'scipy': 'scipy', 'matplotlib': 'matplotlib', 'markdown': 'markdown',
    'pyqtgraph': 'pyqtgraph',
    'PyOpenGL': 'OpenGL',
    'pypiwin32': 'win32com',
    'pywin32': 'pywintypes',
    'pillow': 'PIL',
    'pyvista': 'pyvista',
    'pyvistaqt': 'pyvistaqt',
    'vtk': 'vtk',
    'PyQt6-WebEngine': 'PyQt6.QtWebEngineWidgets',
    'pyqt6-qscintilla': 'PyQt6.Qsci',
    'PyQt6': 'PyQt6',
}

# zmlx 计算模块运行所需要的第三方的包的一句话说明（根据包名）
#
# ⚠️ 这里是**唯一**的说明来源：「设置 → 运行环境」的「备注」列直接读它，
#    所以改这里就等于改界面上显示的说明。找不到说明的包退回默认文案
#    （「zmlx 的核心依赖」），不会报错。
package_notes = {
    'numpy': '数值数组与线性代数，几乎所有计算模块的基础',
    'scipy': '稀疏矩阵与线性求解，渗流求解器的默认后端',
    'matplotlib': '绘图后端，zmlx.plt 与 MatplotWidget 的底层',
    'markdown': '把 Markdown 转成 HTML：ReadMe / 修改记录 / 架构页等 MarkdownView 页面的渲染后端',
    'pyqtgraph': '交互式绘图，zmlx.pg 的高性能曲线 / 三维显示',
    'PyQt6': '图形界面框架，整个 GUI 的基础',
    'PyQt6-WebEngine': '内嵌网页浏览器，用于显示 PDF、网页与在线文档',
    'pyqt6-qscintilla': '代码编辑器控件（语法高亮、自动补全）',
    'PyOpenGL': '三维绘图的 OpenGL 绑定',
    'pillow': '读写图片（PNG / JPG），图片浏览与图标的基础',
    'pyvista': '三维网格可视化，VtkView 与三维显示',
    'pyvistaqt': '把 pyvista 的三维视图嵌进 Qt 界面',
    'vtk': '三维可视化的底层引擎（pyvista 依赖它）',
    'pywin32': '调用 Windows 系统接口（快捷方式、剪贴板等）',
    'pypiwin32': 'pywin32 的废弃别名（保留仅为兼容，不要单独安装）',
}
