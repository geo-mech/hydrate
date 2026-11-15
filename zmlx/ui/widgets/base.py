from zmlx.ui.setups.about import About
from zmlx.ui.plugins.viewers import AppPathEdit
from zmlx.ui.widgets.code_edit import CodeEdit
from zmlx.ui.setups.code_history_view import CodeHistoryView
from zmlx.ui.plugins.viewers import CwdView
# ⚠️ ``DemoView`` 2026-11-10 随「示例浏览」并入 ``scen/demo_center/demo_view.py``。
#    本文件是 ``ui`` 层的 anchor，**不能** import ``scen``（上层依赖），所以这里
#    不再把 ``DemoView`` 列进来；它由插件 ``scen/demo_center/zml_plugin.py`` 使用。
from zmlx.ui.setups.env_edit import EnvEdit
from zmlx.ui.setups.feedback_tool import FeedbackTool
from zmlx.ui.widgets.label import Label
from zmlx.ui.widgets.license_button import LicenseButton
from zmlx.ui.setups.license_register import LicenseRegister
from zmlx.ui.setups.output_history_view import OutputHistoryView
from zmlx.ui.widgets.output_widget import OutputWidget
from zmlx.ui.setups.readme_browser import ReadMeBrowser
from zmlx.ui.tabs.reg_tool import RegTool
from zmlx.ui.setups.plugin_list_edit import PluginListEdit
from zmlx.ui.plugins.viewers import TabDetailView
from zmlx.ui.widgets.tab_widget import TabWidget
from zmlx.ui.widgets.text_browser import TextBrowser
from zmlx.ui.tabs.text_file_edit import TextFileEdit
from zmlx.ui.plugins.viewers import TimerView
from zmlx.ui.widgets.version_button import VersionButton

_keep = [
    CodeEdit, TextFileEdit, PluginListEdit, AppPathEdit, EnvEdit, TextBrowser, ReadMeBrowser, TabDetailView,
    CodeHistoryView, OutputHistoryView, CwdView, TimerView, About, FeedbackTool, RegTool, Label,
    VersionButton, LicenseButton, TabWidget, OutputWidget, LicenseRegister
]
