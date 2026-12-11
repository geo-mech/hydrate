# CHANGELOG — 1.8.x 存档

本文件保存 **v1.8.1 – v1.8.44** 的逐版修改记录（原 CHANGELOG 的标题只到
`v1.8.38`，`v1.8.39` – `v1.8.44` 的改动当时并入该条目），作为
[`CHANGELOG.md`](https://gitee.com/geomech/hydrate/blob/master/zmlx/data/CHANGELOG.md)
的补充存档：这些条目在 1.9 周期的 CHANGELOG 整理中被汇总 / 移出（`v1.8.38` 在旧
v1.9.0 发布时并入该版，其余在 v1.9.21 的文档精简中移出），后来只存在于 git 历史，
现从旧根 `projects/zml/CHANGELOG.md` 原样恢复。

- 内容来自 v1.8.44 时点的版本（git `3a20fc0af`），从 `## v1.8.38` 截到
  `## v1.8.0` 之前，**逐字保留**。
- 原 1.8.x 段本身有合并 / 跳号：`v1.8.2` – `v1.8.4`、`v1.8.36`、`v1.8.39` –
  `v1.8.44` 没有独立标题（改动写在相邻条目 / `v1.8.38` 里）；本档不补写、不重排。
- `v1.8.0` 及更早的发布版本仍在主 [`CHANGELOG.md`](https://gitee.com/geomech/hydrate/blob/master/zmlx/data/CHANGELOG.md) 中。
- 上一代 1.7 系列的逐版记录见
  [`CHANGELOG-1.7.x.md`](https://gitee.com/geomech/hydrate/blob/master/zmlx/data/CHANGELOG-1.7.x.md)。
- 1.9 系列的逐版记录在主 [`CHANGELOG.md`](https://gitee.com/geomech/hydrate/blob/master/zmlx/data/CHANGELOG.md) 中。

## v1.8.38 (2026-10-02)

综合概述：① `zmlx/exts/_lic.py` 按「本机 / 联网」拆成 `License` 与新的 `WebLicense`
两个类，后者以单例 `web_license` 导出，联网方法同时改名为
`machine_id` / `check` / `version`；② `app_data.getenv()` 改为**系统环境变量优先**，
环境变量编辑器同步标明「被环境变量覆盖」的键；③ `WebLicense` 新增 `check_once()`
（**按 feature** 每个功能每天检查一次，并接到 `FlowSol` / `ThermalSol` / `Thermal`
的 `iterate` 上），`machine_id` 由属性改为**函数**。

### 变更
- **新增 `WebLicense` 类与单例 `web_license`**：把联网的七个方法
  `fingerprint_sha` / `check_web` / `feedback` / `mail` / `send_code` / `submit` /
  `reg_version` 从 `License` 迁出
  - 分工：`License`（单例 `lic`）只管**本机**授权信息（授权码、序列号、硬件指纹、
    有效性），一律不联网；`WebLicense` 只管**与服务器交互**
  - 理由：这些方法**会阻塞**（底层 C++ 单次请求最长 60 秒），与「读一下本机
    授权码」那类本地查询混在一个类里容易误用
  - 对应 DLL 符号的 `core.use(...)` 注册随方法一起搬进 `WebLicense.__init__`：
    两个单例共用同一个 `core`，只能注册一次，否则触发 `use()` 的
    「already exists」警告
  - `web_license` 从 `zmlx.exts` 导出（与 `lic` 同级），故 `zmlx.web_license` 同样可用
- **`WebLicense` 成员改名**：`fingerprint_sha` → `machine_id`、
  `check_web` → `check`、`reg_version` → `version`
  - `version` 仍是**方法**（`web_license.version()`），保持原调用形态：它是一次
    服务器查询、失败以文本返回，不适合做成 property
  - ⚠️ 改名不影响 DLL 符号（`lic_check_web` / `lic_hw_fingerprint_sha` /
    `lic_reg_version` 原样保留）
- **调用方同步改造，一律改走公开路径 `from zmlx.exts import web_license`**
  （不再从 `_lic` 这个私有模块导入）
  - `zmlx.exts.feedback()` → `web_license.feedback`：该函数就在 `zmlx.exts` 内，
    直接用模块全局量，删掉那行重复导入
  - `zmlx.system.sendmail()` → `web_license.mail`（**保持函数内惰性导入**：
    模块顶层导入会与 `zmlx.exts._utils` → `zmlx.system` 形成循环导入）
  - `license_register` 控件：`machine_id` / `check` / `send_code` / `submit`，
    并删掉 `check_web()` 内那行与模块顶层重复的导入
  - `feedback_tool` 控件：`web_license.feedback`
  - `about` 控件：`web_license.check`（`lic.is_admin` 不变）
  - `system_state_label`：仅文档串
  - ⚠️ 控件层自己的两个包装壳 `fingerprint_sha()` / `check_web(feature, read_cache)`
    **名字未动** —— 它们是该模块自己的计时 / 异常兜底层，不是 `WebLicense` 成员；
    只改了它们内部调用的名字（`check_web` 仍被 `system_state_label` 的函数内
    import 使用）
- 模块文档串补充两个类的分工说明与各方法的成功记号表
- **`app_data.getenv()` 改为系统环境变量优先**：查找顺序变为
  `os.environ[key]` → 持久化文件 `env/<key>`
  - 于是可以从命令行 / CI / 容器临时覆盖任意配置，**不必去改磁盘上的持久化文件**
  - `ignore_empty` 对**两个来源同时生效**：空字符串视为「没有定义」，继续往下找；
    两处都没有时返回 `default`
  - 新增 `use_environ: bool = True` 开关（纯增量，不破坏既有调用）；`path` 键
    显式关掉 —— Windows 查环境变量**不区分大小写**，`path` 会撞上系统的 `PATH`
    （本机 992 字符），不排除的话整条 PATH 会被当成自定义搜索路径
    （`_AppData.__init__` 与 `alg/search_paths.get_paths()` 两处）
  - ⚠️ `setenv()` 仍**只写文件**：外部已定义同名变量时，界面 / 代码里的写入不会
    立刻生效（这正是不去覆盖外部配置的用意），已在 docstring 里写明
- **`EnvEdit` 标明被系统环境变量覆盖的键**：显示**实际生效的值**、置灰禁止编辑、
  tooltip 说明原委、行内备注常驻标出「⚠️ 已被系统环境变量覆盖（当前值: …）」
  - 判据与后端一致：空的环境变量不算覆盖（对应 `getenv` 的 `ignore_empty=True`）
- **`WebLicense` 新增 `check_once()`**（仿 `License.check_once`）：两道闸门 ——
  「本次运行已查过」（`license_info_has_checked`）+「今天已查过」（标签
  `web_lic_checked`，与 `License` 用的 `lic_checked` **分开**）
  - 于是可以放在 `Seepage.iterate()` 这类热路径里：一天至多真正联网一次，
    其余调用在第一道闸门处直接返回
  - 默认读缓存（`read_cache=True`）：C++ 侧按 feature 名长期保留**成功**结果，
    本机已有成功缓存时不发任何网络请求
  - 不抛异常、不返回值：一切失败只把服务端原话打印出来；未授权时提示
    「用邮箱注册（Register 页），或把 `<机器码>` 发给作者」+ 服务端原话
  - ⚠️ 它**仍会联网**（单次最长 60 秒），不是零代价；类文档串已写明热路径要调
    `check_once` 而不是 `check`
- **`WebLicense.machine_id` 由 property 改为函数**（调用一律写 `machine_id()`）
  - 与 `check` / `version` / `feedback` 那几个方法保持一致；property 容易被误当成
    普通取值
  - 调用点同步：`license_register.fingerprint_sha()` 与 `check_once()` 内部那处
    （⚠️ 旧写法**不会报错** —— 函数对象恒为真，会把 `<built-in method …>` 打进
    提示信息，且绕过 `or ''` 兜底）
  - 文档串里的 `:attr:`machine_id`` 改为 `:meth:`machine_id``，示例一律带括号
- **`check_once` 的闸门改为按 feature 分开**（在线授权是**按 feature 授予**的）：
  进程内闸门由一个布尔改成**集合** `checked_features`，每日标签由
  `web_lic_checked` 改成 `web_lic_checked.<feature>`
  - ⚠️ 原来的全局闸门会**漏检**：同一台机器可能只买了 `flow`，「先查 flow」之后
    同一轮里的 `thermal` 就被静默跳过 —— 那是漏检，不是省事
  - 于是「**每个 feature** 每天最多真正联网一次」；未授权提示里也带上 feature 名
    （`not licensed for feature <flow> ...`），两个功能各自一条、可区分
  - **接线到迭代路径**：`FlowSol.iterate` → `feature='flow'`；
    `ThermalSol.iterate` / `Thermal.iterate` → `feature='thermal'`
    （同一个功能名共用一套闸门）；三处原来的 `lic.check_once()`（本机授权）随之移除
  - `_seepage.py` 的导入改为 `from zmlx.exts import web_license`（`lic` 在该文件
    已无其它用处）
  - ⚠️ `License.check_once` **保留但已无调用者**（按规矩不删公开 API）
  - ⚠️ 代价：每个 feature 每天第一次调用仍可能联网阻塞（C++ 侧单次请求超时 30 秒；
    连不上不进缓存，离线机器每天会再试一次）
  - **提示消息里写清注册入口**：`菜单 -> 帮助 -> 注册 (Menu -> Help -> Register)`
    （即 `zmlx/ui/main.py` 的 `menu="帮助", text="注册"` → 注册控件 `LicenseRegister`），
    中英并列，便于终端 / 日志里也读得懂
  - 该消息含中文，故打印包了一层：控制台编码装不下中文时（如重定向到 cp437）
    降级成纯 ASCII 再打一次 —— 否则 `UnicodeEncodeError` 会穿进 `iterate()`，
    破坏「不抛异常」这条契约
  - **未授权时顺手弹注册窗口**：处于 GUI 模式（`gui.exists()`）就调一次
    `gui.show_reg_tool()` —— 等于替用户点了「菜单 → 帮助 → 注册」。打印出来的
    入口提示，用户在界面上往往看不到
    - 惰性导入（函数内 `from zmlx.ui.gui_buffer import gui`，与 `gui.*` 家族一致，
      避免顶层导入 `zmlx.ui`）+ 整段 try 住：本方法在迭代热路径上，界面 / 导入
      问题绝不能把异常带进去（命令是经 `gui.command(...)` 异步投递的）
    - 不做额外频率限制：弹窗与打印严格对称，而打印已被「每个 feature 每天一次」
      的闸门挡住；无 GUI 时什么也不做

### 修复
- **`EnvEdit` 载入取值时会把读到的值又写回文件**：`_load()` 在信号连接**之后**执行，
  于是 `toggled` / `currentTextChanged` / `valueChanged` 会把刚设进去的值引到
  `_save()`。典型症状：打开配置页就凭空写入 `env/plt_export_dpi=300`
  - 加上环境变量优先后更严重：会把**系统环境变量的值写进持久化文件**，等于污染
    用户自己的配置
  - 现在所有载入统一走 `_BaseWidget._set_silently()`（`blockSignals` 包住 set），
    只显示、不回写
- **「修改记录 / 未来工作」标签页重启后打不开**（报
  `gui function <_show_md> not found`）：`_show_md` 把恢复命令写成了
  `gui._show_md(**{...})`，而它是**私有**方法、不在 `gui_api` 白名单里
  （以 `_` 开头的方法一律被排除），重放时自然找不到这个命令
  - 现在 `_show_md` 只负责显示，恢复命令由**公开入口**传入：
    `_show_md(filename, caption, restore=None)`，
    `show_changelog()` → `gui.show_changelog()`、`show_roadmap()` → `gui.show_roadmap()`
  - ⚠️ 旧的标签状态文件（`app_data.temp('tab_start_code.json')`）里可能还存着老命令；
    但该文件每次关闭 GUI 都会整体重写，重新打开一次这两个标签即自愈

### 文档
- CHANGELOG 并入 v1.8.38 条目（同日七次提交）；pyproject 1.8.37 -> 1.8.44
- `zmlx/ui/ReadMe.md` 的 `EnvEdit` 一行补注「系统环境变量优先：被覆盖的键显示生效值并置灰」
- `zmlx/exts/ReadMe.md` 的「授权与许可」补一段在线授权（按 feature、每日一次闸门）

## v1.8.37 (2026-09-29)

综合概述：修复自动日志反馈的两处缺陷 —— 非 UTF-8 环境下读取日志失败，以及 `feedback()` 返回值语义错误。

### 修复
- **`__feedback()` 读取日志文件时显式指定 `encoding='utf-8'`**：原先用
  `open(..., 'r')` 依赖系统默认编码，在非 UTF-8 locale（如 Windows 中文环境为 GBK）
  下会 `UnicodeDecodeError`，被外层 `except` 静默吞掉，导致**日志反馈整体失效**
  - 日志本就以 UTF-8 写入（见 `zmlx/system/_app_data.py` 的 `app_data.log`），
    读取端补上同一编码即可，与系统 locale 解耦
- **`feedback()` 在 `disable_feedback='Yes'` 时返回 `False`（原为 `True`）**：
  语义应是「这次没有发送」。返回 `True` 会让调用方 `__feedback()` 把日志
  标记成「已反馈」，用户重新开启反馈后这些日志永远不会再被发送
  - 同步修正 docstring：原写「发送成功或禁用反馈时返回True」，与实现矛盾
- **补回被误删的「限流不算失败」分支**：服务端答
  `The feedback was already sent recently...` 时仍返回 `True`
  - 该内容确实已经发出去了，返回 `False` 会让 `__feedback()` 不写标记文件，
    于是**每次启动都对同一份日志反复撞击限流**
  - 原代码在注释里已写明这条返回 `True` 是**有意**的，删除属于回归

### 变更
- `feedback()` 代码风格统一（引号、换行），**无逻辑改动**（除上述两条修复）

### 文档
- CHANGELOG 新增 v1.8.37；pyproject 1.8.36 -> 1.8.37

## v1.8.35 (2026-09-29)

综合概述：`zmlx/exts/_lic.py` 只保留 `License` 类与 `lic` 单例；邮件发送统一改走服务端接口 `lic.mail`。

### 变更
- **`zmlx.system.sendmail` 改用服务端接口 `lic.mail` 代发**（不再直连 SMTP）
  - 移除旧的直连实现（`smtp.126.com` + 硬编码账号与**明文口令**），以及 `email.mime` / `smtplib` 依赖
  - 成功记号按 `'Mail sent'`（**前 9 字符含中间空格**）判定；⚠️ 不能拿判 `Sent` 的那段（前 4 字符）来判，否则会把成功读成失败
  - 新增两道前置守卫：无 DLL、或旧 DLL 没有 `lic_mail` 导出时直接返回 `False`（`DllCore.use()` 找不到符号时是静默不登记的，直接调用会抛 `AttributeError`）
  - 失败时新增一条日志（含限流那句带精确剩余秒数的答复），旧版是静默返回 `False`
  - ⚠️ **必须是惰性导入**：`zmlx/system` 按架构约定不依赖 zmlx 的其它部分，而 `zmlx.exts._utils` 反过来 import 了 `zmlx.system`，模块顶层导入会形成循环
  - 兼容旧签名：`name_from` / `name_to` 仍可传，但不再起作用（发件人由服务端按许可记录决定）
- **`zmlx.exts.feedback()` 移除直连 SMTP 的兜底路径**：接口不可用（无 DLL / 无该导出）时直接返回 `False`
  - 理由：兜底改用服务端代发同样发不出去 —— 它依赖同一个 DLL，门槛还更高（要求已注册且授权有效），而反馈的典型场景恰恰是「用户没授权、来报问题」
  - `subject` 参数保留但已忽略（服务端接口没有「主题」字段）
- **`_lic.py` 模块级只留 `License` 与 `lic`**：删除 `is_yes` / `is_succeed` / `is_mail_sent`
  三个判定函数，以及 `SUCCESS_YES` / `SUCCESS_SUCCEED` / `SUCCESS_MAIL_SENT` 三个常量
  （判定函数中仅 `is_succeed` 有真实调用者，三个常量在全仓库零引用）
  - 这是继「删除 `_lic.py` 的模块级尾巴」之后对同一个尾巴的**第二次**清理，本次彻底清空
  - 顺带修正模块头注释里「外加三个判定」的表述，以及 `check_web` / `feedback` / `mail` /
    `send_code` 各 docstring 中指向被删函数的交叉引用
  - ⚠️ 沿用既有纪律「**谁用谁实现**」：判定下沉到调用方，避免两处各留一份同样的判据
- **`feedback_tool.py` 新增本地 `is_succeed`**：`is_succeed` 原有两个真实调用者，直接删除
  会导致 `ImportError`，故把判据（前 7 字符忽略大小写等于 `succeed`）下沉到该模块，
  并完整保留「成功记号是 `Succeed` 而非 `Yes`、不能整串比较」的警示注释
- **`exts/__init__.py` 的 `feedback()` 内联等价判定**：该文件没有本地辅助函数，
  为一处使用新增函数反而更重，故直接内联

### 文档
- CHANGELOG 新增 v1.8.35；pyproject 1.8.34 -> 1.8.36（同日二次提交）

## v1.8.34 (2026-09-28)

综合概述：状态栏的版本号会在有新版本时提示「（有更新）」。

### 新增
- **状态栏版本号显示「有更新」**：授权查询的答复里带着最新版本号时，若它大于本机版本，左侧版本号后面补上 `（有更新）`
  - 例如：`Version: Sep 28 2026（有更新）`，悬停提示同步说明「有新版本可用」
  - 新增 `_get_local_version()`（取 `zmlx.version`，6 位 `yymmdd`）、`_parse_latest_version()`（从答复里取最新版本号）、`has_update()`（两端比较，纯函数）
  - `LicenseStateThread` 新增 `sig_update` 信号；`SystemStateLabel` 新增 `set_has_update()` / `has_update()`
- ⚠️ **判不出来时不提示**：本机版本取不到、答复里没有该字段、值不是数字、空响应或连不上 —— 一律当作「没有更新」。宁可漏报，也不能把「查不到」显示成「有更新」（点开「关于」发现没有新版，这个提示就再也没人信）
- ⚠️ **后缀只加在显示文本里**：`setText()` / `text()` 仍只面对正文，外部拿它比较或拼接不会拿到变了样的字符串
- ⚠️ `sig_update` 是**独立信号**，没有塞进 `sig_state` 的第 4 个参数：更新与否与授权状态无关（没授权时也可能报出新版本），分开传也不必改既有槽函数的签名

### 文档
- CHANGELOG 新增 v1.8.34；pyproject 1.8.33 -> 1.8.34

## v1.8.33 (2026-09-28)

综合概述：收敛 Python 侧注释与文档里关于在线授权的实现细节（不涉及任何逻辑改动）。

### 变更
- **授权相关的注释与文档不再描述服务端实现**：去掉服务端地址、存储路径与文件名、
  内部判据与匹配规则、字段清单、限流窗口、截断阈值，以及 C++ 侧的模块名与函数名
  - 涉及的模块：`license_register.py`、`exts/_lic.py`、`exts/__init__.py`、
    `feedback_tool.py`、`system_state_label.py`，以及两份 `CHANGELOG.md`
  - 授权流程在注释里统一表述为「调用服务端接口，按返回正文判定」
- ⚠️ **保留正确调用接口所必需的约定**（这些是使用须知，不是实现原理）：成功记号
  与查询不同（用错判据会把成功读成失败）、失败以正文返回而非抛异常、判定只看开头
  而非整串相等、限流答复里的秒数要原样显示、本地不做截断、自检要强制重新查询
- **无任何逻辑改动**：只改注释、docstring 与文档；常量、函数签名与行为全部不变

### 文档
- CHANGELOG 新增 v1.8.33；pyproject 1.8.32 -> 1.8.33

## v1.8.32 (2026-09-28)

综合概述：关闭标签页之前先问一句「有东西要存吗」——`TabWidget` 支持控件的 `need_save` 接口。

### 变更
- **`TabWidget.close_tab` 在调 `save_file` 之前先检查 `need_save`**（原来是无条件调用）
  - 抽成 `TabWidget.__try_save(widget)`：控件定义了 `save_file` 就调；若还定义了 `need_save` 且为假，则整体跳过
  - 关闭标签页是用户想「关掉」，不是想「保存」：没有未保存内容的控件（如刚提交完、输入框已清空的反馈页）若照样被调 `save_file`，就会弹出「保存到哪个文件」的对话框或写下空文件
  - ⚠️ **没定义 `need_save` 的控件行为不变**（仍直接调 `save_file`）—— 那是历史行为，不少控件靠它「关闭时落盘」，不能一刀切改成默认不存
  - ⚠️ `need_save()` **自己抛异常时按「有内容」处理**：宁可多问一次，也不能悄悄丢掉用户没保存的东西
  - 目前只有 `FeedbackTool` 定义了 `need_save`，故实际影响面就是它

### 文档
- `feedback_tool.py`：`save_file` 与模块注释同步为「关标签页那条路已先问 need_save；本方法自己也判空，因为菜单/别处仍可能直接调」
- CHANGELOG 新增 v1.8.32；pyproject 1.8.31 -> 1.8.32

## v1.8.31 (2026-09-28)

综合概述：修复反馈控件两处「菜单/关闭标签页」的交互问题。

### 修复
- **「文件 → 保存」一直是灰的**：菜单的灰/亮由 `need_save()` 决定，而该回调只在主窗口调 `refresh_action()` 时才重新求值（切标签页、执行完菜单命令时才会调），**在输入框里敲字不触发它** —— 于是从打开页面到写完，菜单始终灰着。现在 `_on_text_changed`（以及 `set_text`）会通知主窗口重算
- **提交成功后关闭标签页仍弹「保存」对话框**：`TabWidget.close_tab` 关闭标签页时会**无条件**调 `save_file()`（不看 `need_save`），而提交成功已把输入框清空 —— 路径未定过就弹框、定过就写下空文件。现在 `save_file()` 自己判空：没有内容直接返回、什么都不做（有内容时关闭仍照常保存）

### 文档
- `feedback_tool.py` 模块注释补充 `close_tab` 无条件调 `save_file` 这条约定（想让标签页关得干脆，正文为空即可）
- CHANGELOG 新增 v1.8.31；pyproject 1.8.30 -> 1.8.31

## v1.8.30 (2026-09-28)

综合概述：反馈控件（`FeedbackTool`）删除自动保存草稿，改为显式的「文件 → 导入 / 保存 / 导出」；多份反馈按内容哈希各占一个标签页。

### 变更
- **彻底删除自动保存草稿**：不再把输入逐键写进 `app_data.temp()` 下的文件，也不在重开时恢复
  - 原因是草稿只有**一个槽位**，而反馈来源可能有多个（用户手写的 + `gui.show_feedback(text=...)` 塞进来的现场信息），后者一落盘就把前者顶掉
  - 单槽位草稿与「多来源文本」语义上冲突，加判重/合并只是把问题藏起来；本控件现在**不持久化任何输入**
  - 顺带删除 `temp_file`、`save_autosave` / `load_autosave` / `_drop_autosave`，以及 `os` / `app_data` 两个 import
- **`MainWindow.show_feedback`：标签名由 text 的哈希派生**（`反馈<hash>`），于是同一来源复用同一标签页、不同来源各开各的
  - 与上式配套：多份反馈互不干扰，不再需要草稿来「记住」内容

### 新增
- **`FeedbackTool` 的四个文件命令**（供主窗口菜单按名字鸭子类型调用）：
  - `import_data()`：从 `.txt` 读入正文，并记住路径（菜单「文件 → 导入」）
  - `need_save()`：正文非空返回 True（菜单据此点亮/置灰「保存」）
  - `save_file()`：优先写回上次记住的路径，没有才弹框询问（菜单「文件 → 保存」）
  - `export_data()`：总是弹框另存为，且**不改**保存目标路径（菜单「文件 → 导出」）
  - 新增 `self.filename` 记录保存目标；未继承 `TextFileEdit`（那会连带继承基于 `filename` 的自动保存，与上式相冲）

### 文档
- `feedback_tool.py` 模块注释新增「为什么没有自动保存草稿」与文件命令对照表
- CHANGELOG 新增 v1.8.30；pyproject 1.8.29 -> 1.8.30

## v1.8.29 (2026-09-28)

综合概述：`zmlx.exts.feedback()` 默认改走服务端接口 `lic.feedback`，直连 SMTP 的 `sendmail` 降为兜底。

### 变更
- **`zmlx.exts.feedback(text, subject=None)` 默认走服务端接口**：机器码由 C++ 侧自己算；`sendmail` 仅在接口**不可用**时才走
  - 判据是「DLL 已加载 **且** 这一版注册了对应导出」—— 老 DLL 没有这个导出，那时退邮件兜底
  - ⚠️ **只有「接口不可用」才退兜底**：服务端已答复但拒绝（限流 / 文本为空）时**不**换路重发，否则等于绕过限流
  - ⚠️ **限流返回 `True`**：这段内容确实已经发出去过了；调用方 `__feedback`（自动上传历史日志）靠 `True` 标记「该文件不用再发」，返回 `False` 会让它反复撞限流
  - `subject` 参数只有兜底路径用得上（服务端接口没有「主题」字段）
- 逻辑全部内联在 `feedback` 函数体内，不在 `zmlx/exts/__init__.py` 里新增模块级函数

## v1.8.28 (2026-09-28)

综合概述：反馈控件（`FeedbackTool`）改走服务端接口，不再直连 SMTP 发邮件；界面简化为「一个输入框 + 一个提交按钮」，耗时提交在后台线程完成。

### 变更
- **`FeedbackTool` 改走 `lic.feedback(text)`**，弃用 `zmlx.exts.sendmail` 直连 SMTP 的老路
  - 机器码由 C++ 侧自己算，不必再问一遍身份 —— **因此删掉了「姓名」「联系方式」两个输入框**，界面只剩输入框 + 提交按钮
- **提交走后台线程 `FeedbackWorker`（QThread）**：一次提交是真实网络往返（最长 60 秒超时），期间按钮禁用，结果经信号回到主线程显示；界面绝不被卡住
- 按服务端答复分三种收尾：成功（清空输入）、限流 / 失败（**原样显示服务端原话**、内容保留可直接重试）、空响应（提示可能网络中断）
- 保留并沿用自动保存草稿（`app_data.temp()`），版式对齐 `license_register.py` 的约定（不写死颜色、无框表单、主按钮通栏加高、次级动作扁平化）

### 新增
- `FeedbackTool.get_text()` / `FeedbackTool.set_text(text)`：读取 / 预填反馈正文（`set_text` 会同步字数提示、草稿与状态条）
- `MainWindow.show_feedback(text=None)`：可带一段预填文本打开反馈页（例如把出错现场信息先塞进去）
  - ⚠️ **只在 `init` 里预填**：控件已存在时 `get_widget` 返回缓存实例、`init` 不跑，那次 `text` 被忽略 —— 这是刻意的，输入框里可能是**用户正在写的内容**，不该被覆盖

### 修复
- 反馈成功判定用 `is_succeed`（成功记号与查询不同）：拿 `is_yes` 判会把成功读成失败
- **本地绝不截断反馈文本**：服务端要按原文算「被截掉多少」并回报，本地先截一刀会让那个数字撒谎；界面字数提示只是提示

## v1.8.27 (2026-09-27)

综合概述：状态栏（`SystemStateLabel`）改造成「版本 + 授权」两段式 —— 左侧点一下进「关于」，右侧固定一个按钮显示本机授权状态并直达注册页；耗时的联网查询全部在后台线程完成。

### 新增
- **状态栏右侧显示本机授权状态**，三种结论：`已注册：<姓名>`（悬停可看姓名 / 单位 / 邮箱 / 有效期）、`尚未注册`、`授权状态未知`
  - 判据来自服务端答复，只看开头：表示有效 → 授权有效（再看有无来源段决定是否已绑定邮箱）；表示文件不存在 → **确定**没授权；其余（连不上 / 超时 / 空响应）→ 没查到
  - ⚠️ 「没查到」与「没授权」刻意分开显示：把连不上说成「尚未注册」会让离线用户白跑注册流程
  - 右侧**固定就是一个按钮**，任何状态下点击都执行 `gui.show_reg_tool()`
  - 新增 `_classify()` 纯函数（不联网、不碰界面），把答复归类成状态，便于离线测试
  - 新增 `LicenseStateThread`（QThread）承担联网查询，结果经信号回到主线程填表
  - 姓名过长自动省略号，完整信息放进悬停提示，状态栏宽度不随名字长短跳动
- **`MainWindow.update_system_state()`**：重新查一次本机授权状态并刷新状态栏（转发到 `SystemStateLabel.update_license_state()`）
  - 已随成员函数自动注册进 gui API，别处可直接写 `gui.update_system_state()`
  - 始终在 GUI 线程执行；**不等待联网结果**（最长 60 秒的查询在后台线程跑）

### 变更
- **状态栏版本号由 `Label` 改为扁平 `QPushButton`**：从「双击」改为「单击」即弹出「关于」（状态栏这一格很小，双击不好点）
  - 保留 `setText` / `text` / `set_status` 与 `sig_double_clicked`（别名），旧调用不受影响
- `license_register.LicenseRegister._after_bound`：绑定成功后除自检外，再调 `gui.update_system_state()` 刷新状态栏，免得那里一直挂着「尚未注册」的旧结论

### 修复
- 状态栏授权查询**从未启动**：`showEvent` 用 `_license_state is not None` 做守卫，而构造时就已把它设成 `'pending'`，导致守卫必然 return、状态永远停在「授权查询中...」。改用独立的 `_license_started` 标志
- 右侧按钮**始终不可见**：`__init__` 里残留的 `hide()`（上一版「标签/按钮二选一」设计的遗留）在改成固定按钮后再没人把它显示回来

### 文档
- `system_state_label.py` 模块注释重写：状态表、答复判据表、为什么耗时的活必须在线程里、以及「为什么是投递到主线程再起线程」（QThread 对象属于创建它的线程）

## v1.8.26 (2026-09-27)

综合概述：状态栏控件改名 —— `ConsoleStateLabel` 更名为 `SystemStateLabel`（文件同步改名）。

### 变更
- **`ConsoleStateLabel` 重命名为 `SystemStateLabel`**，文件 `console_state_label.py` → `system_state_label.py`（用 `git mv` 移动，保留历史）
  - 该类只显示内核编译时间/系统状态，旧名里的「Console」容易与输出控制台混淆
  - 同步更新引用：`zmlx/ui/widget/__init__.py`、`zmlx/ui/widget/base.py`（导入 + `_keep`）、`zmlx/ui/main.py`（导入、状态栏成员 `self.console_state_label` → `self.system_state_label`、两处 `setText` 调用）
  - ⚠️ **未保留旧名别名**，外部脚本若直接引用 `ConsoleStateLabel` 需改名

### 文档
- `zmlx/ui/ReadMe.md` 控件表条目同步为 `SystemStateLabel`

## v1.8.25 (2026-09-27)

综合概述：关于页面改为「先显示、后填充」—— 耗时的授权查询挪到后台线程，打开页面不再被网络超时卡住。

### 变更
- **`About` 控件的耗时项改到后台线程**：新增 `AboutThread`（QThread），管理员权限 / License / 已绑定邮箱（需读 DLL、联网查询）在线程里取，结果经信号回到主线程填表
  - 表格装配只做本地读取（约 20 ms），窗口立即显示；这三行先占位「查询中...」
  - 查询期间「注册」按钮禁用，结果返回后自动恢复
  - 线程内异常一律转成结果，避免线程静默死掉导致永远停在「查询中...」
  - 慢信息每个控件实例只在首次显示时查一次（`showEvent` + `QTimer.singleShot(0, ...)`）
  - 授权查询在内核留下的日志改为在后台线程里 `pop_log()` 打印

## v1.8.24 (2026-09-27)

综合概述：注册控件的界面重做 —— 去掉硬件码显示、改成清爽表单、显示连接耗时，并放进滚动区。

### 新增
- 控件首次显示时**自动在后台线程查一次在线状态**；若本机已绑定邮箱，就把姓名 / 单位 / 邮箱**预填进输入框**（只填空的，不覆盖用户已输入的内容；未绑定时不填）
- 「服务器原始答复」区显示**往返耗时**（1 秒内给毫秒），用于判断与服务器的连接速度

### 变更
- `LicenseRegister` 删除「本机身份」整块：不再显示硬件码，也不再提供复制按钮
  - 硬件码只用于内部判断 zml.dll 是否加载（空值 = 请求发不出去，按钮禁用）
  - 顺带删掉 `copy_machine_code()` 与启动时的「硬件码 = …」日志
- **界面重做为无框表单**：去掉 QGroupBox 的边框，改用留白 + 细分隔线；统一间距、标签右对齐；主按钮通栏加高，「刷新授权状态」降级为次级按钮
- **授权结论提到顶部横幅**，原始答复收进默认展开的独立区域；该区域只保留「原始字符串 + 往返耗时」两行，逐字段的中文解释已删除（与预填的输入框重复）
- **整块内容放进纵向滚动区**，避免内容变高时撑住上一级标签页

### 修复
- 查询回调原先在 `check` 分支被提前 `return` 掉，`on_ok` 永不触发

### 文档
- 模块注释同步：示意图与实现取舍；新增「版式：为什么不写颜色」「连接耗时」两节，说明控件刻意不写死色值（跟随 `zml_window_style.qss` 与暗色模式）

## v1.8.23 (2026-09-27)

综合概述：统一许可查询与注册的错误契约，并清理冗余。

### 变更
- 许可查询改为**不抛异常**：失败返回一句文本
- `zml/lic/get_license.h` 的联网授权分支加固：连不上时不再可能被误判为已授权

### 移除
- `LicenseReg.h` 删除四个零调用点的字符串常量

### 修复
- `lic.h` 修复 `lic_check_web` 中 `"c++ api not defined"` 分支缺分号的既有缺陷

## v1.8.22 (2026-09-27)

综合概述：注册 / 绑定整条链路从 Python 挪到 C++ 客户端，并清掉随之而来的冗余。

### 新增
- C++ 许可注册客户端与对应的三个 DLL 导出、三个 `lic.*` 方法
  - 机器码由 C++ 内部计算，不作为参数

### 变更
- 注册控件改走 C++ 接口，**删除自带的 HTTP 层**；「姓名」「单位」改为必填且校验提前到发码之前

### 移除
- 删除子包 `zmlx/server/`（从未被调用）与 `_lic.py` 的模块级尾巴

## v1.8.21 (2026-09-24)

综合概述：把「与授权服务器通信」的代码从界面控件抽成新子包 `zmlx/server/`（`reg` + `check`），共用一份标准库 HTTP 传输；界面控件暂未切换。

## v1.8.20 (2026-09-24)

综合概述：围绕「在线授权」把整条链路补齐。

### 新增
- 许可查询客户端与两个 DLL 导出、对应的 `lic.*` 入口
- 软件注册控件 `LicenseRegister`；「关于」页面新增 `License` 与「已绑定邮箱」两行
- 判断本机是否已绑定邮箱的入口

### 变更
- 许可查询缓存完整响应文本；失败满 10 次后冻结，锁不再包住网络请求

## v1.8.19 (2026-09-23)

综合概述：重做许可查询的缓存与成功判定。

### 变更
- 缓存完整响应文本；只有成功长期缓存，失败可重试但有上限
- 放宽成功判定（允许响应带附加说明）

### 修复
- 修正成功判定的说明文字

## v1.8.18 (2026-09-23)

综合概述：新增许可查询客户端并打通 DLL 导出。

### 新增
- 许可查询客户端与两个导出
- Python 侧对应的两个入口

### 变更
- 许可查询增加进程内结果缓存（仅缓存成功）；构建脚本补入新源文件
- 查询增加失败兜底，离线环境可安全调用

### 修复
- 修复错误信息的编码问题（MSVC 下用 `#pragma execution_character_set("utf-8")`）
- 修正硬件指纹接口的 docstring

## v1.8.17 (2026-09-14)

### 变更
- `MainWindow` 移除左侧标签页列：主分割器由三列改为「顶部 + 右侧」两列，拉伸因子同步调整为顶部拉伸、右侧不拉伸。该列此前从未被写入任何内容，因此默认一直处于隐藏状态
- `MainWindow.get_tab_widgets()` 由返回 `[顶部, 左侧, 右侧]` 改为返回 `[顶部, 右侧]`（调用方 `TabDetailView` 与标签状态存取均只做遍历，不受影响）
- 公开函数的 `position='left'` 保留向后兼容：给出 `UserWarning` 后回退到右侧标签页，调用方式与返回值均不变（涉及 `get_tab_widget` / `get_widget` / `plot` / `get_figure_widget` / `open_code` / `open_text` 等）
- `at_side` 参数（`get_tab_widget` / `find_widget` / `find_widgets` / `get_widget`）标记为废弃：传入真值时给出 `UserWarning`，提示改用 `position`；仅在 `position` 为 `None` 时生效
- 内部不再使用 `at_side`：`get_tabs()` 与 `show_tab_details()` 改为直接传递 `position`
- 位置解析收敛为单一入口，并且保证只有 `'top'` / `'right'` 两种取值：`'left'` 警告后归一为 `'right'`，未给定（`None`）或非字符串取值归一为 `'top'`，其余非法取值抛出 `ValueError`
- `zmlx/ui/main.py` 与 `zmlx/ui/widget/tab_widget.py` 统一代码风格：导入语句排序、字符串引号统一为双引号、长行折行与尾逗号（仅格式，行为不变）
- 可选钩子的获取统一改为海象写法 `if callable(x := ...):`，把「取属性/取值 + 判可调用 + 调用」收敛为一行。涉及 `Action.update_view` 的 `get_text`、`MainWindow.closeEvent` 的 `on_close`、`MainWindow.parse_value` 的 `on_window` 与 `func`、`refresh_action` 的 `update_view`、文件动作的 `import_data` / `save_file` / `export_data`、`TabWidget.close_tab` 的 `tab_closeable` / `save_file`，共 11 处

### 修复
- 修复 `at_side=True` 时 `find_widget()` / `find_widgets()` / `get_widget()` 未能把侧边意图传递给 `get_tab_widget()`，导致实际在顶部标签页中查找的问题
- 修复私有方法被误暴露到 GUI API 的问题：`MainWindow.list_member_functions()` 原先只排除了 `__xxx__`，导致以下划线开头的私有方法（含名字改写后的 `_MainWindow__init_actions` / `_MainWindow__init_gui_api`，以及 `_show_md` / `_parse_position` / `_warn_deprecated`）被注册进 `gui_api`，并会被 `gui.list_all()` 与「测试 → 命令列表」列出；现统一排除所有以 `_` 开头的方法（与该方法自身 docstring 的既有描述一致）

### 文档
- 上述公开方法的 `docstring` 补充 `position` / `at_side` 的说明与废弃标注；公开函数签名保持不变
- 新增私有辅助方法 `_parse_position()`：把 `at_side` / `position` 的解析、默认值与两处废弃警告都收敛到一处（原先在 4 个方法中重复判断，警告消息亦分散），调用方只需一行即可拿到已归一化的位置
- `zmlx/ui/widget/tab_widget.py` 的署名补充 `Modified by DeepSeek, 2026-09-14`

## v1.8.16 (2026-09-14)

### 修复
- 修复 pip 安装环境下「帮助 → ReadMe」「关于 → 日志 / 路线图」无法显示的问题：仓库根目录的 `README.md` / `CHANGELOG.md` / `ROADMAP.md` 不会随 wheel 发布，包内也没有副本
- 修复无头模式（`--no-gui` / `--headless`）下直接导入 `zmlx/ui/pyqt.py` 抛 `NameError: name 'QtGui' is not defined` 的问题：未加载任何 Qt 绑定时，模块级的 `QtCore` / `QtGui` / `QtWidgets` 从未定义，而文件末尾的 `_keep` 列表却引用了它们；现统一置为 `None`，与该文件中 `QAction` / `QtMultimedia` 的既有处理方式一致

### 变更
- 新增 `zmlx/ui/data/md_sync.py`：统一的 Markdown 同步模块，`sync_md()` / `read_md()` 接收文件名参数，先把包外部的文件同步到 `zmlx.ui.data` 目录，再从该目录加载显示；按文件大小与修改时间（1 秒容差）判断是否需要复制，使用 `copy2` 保留时间戳，异常不影响已有副本的显示；路径复用 `zmlx.ui.data.get_path` 与 `zmlx.get_path`
- `ReadMeBrowser` 与 `MainWindow._show_md` 改为「先同步、再从包内副本加载」，读取失败时增加编码兜底（UTF-8 失败后改用系统默认编码重试）
- `about.py` 删除与 `main.py` 重复的 `_show_changelog()` / `_show_roadmap()` 实现（约 40 行），改为直接调用 `gui.show_changelog()` / `gui.show_roadmap()`
- `ReadMeBrowser` 右键菜单「重新导入并显示ReadMe」改为「重新同步并显示ReadMe」，该动作会在重新加载前先执行一次同步
- 随包内置 `zmlx/ui/data/` 下的 `README.md` / `CHANGELOG.md` / `ROADMAP.md` 快照，pip 用户无法访问仓库根目录时仍有可显示内容
- `zmlx/ui/pyqt.py` 在选定绑定后设置 `QT_API` 与 `FORCE_QT_API`，强制 `qtpy` 及所有依赖它的库（`pyvistaqt`、`pyqtribbon` 等）跟随同一 Qt 绑定。`qtpy` 的规则是「默认 PyQt5」且「已导入者获胜」、而 PyQt5 又排在 PyQt6 之前，一旦与 zmlx 实际使用的绑定分裂，混用两套绑定会导致原生崩溃（`0xC0000409`，Python 层无法捕获）。只设 `QT_API` 会被静默忽略，必须配合 `FORCE_QT_API` 关闭「已导入优先」规则；无头模式不设置这两个变量
- `zmlx/ui/pyqt.py` 增加防护：若 `qtpy` 在绑定钉死之前已被导入，打印警告（此时环境变量设置不生效，绑定仍由 `qtpy` 自身决定）

### 文档
- 本次改动文件的署名更新为 `Modified by DeepSeek, 2026-09-14`

## v1.8.15 (2026-09-13)

### 新增
- `Coord2.get_copy()` / `Coord3.get_copy()`，返回坐标系对象的深拷贝
- `Array2.get_copy()` / `Array3.get_copy()`，返回数组对象的深拷贝

### 变更
- `Coord2.set()` / `Coord3.set()` 支持部分参数：未传入（`None`）的分量保持当前值不变，不再要求一次性传入全部轴向参数
- `Coord2` / `Coord3` 构造函数中轴向参数判断由 `and` 改为 `or`，只要有一个分量非 `None` 即调用 `set()`
- `_coord.py` 统一代码风格：引号统一为双引号、导入排序与类型标注补充（`Optional[Union[Array2, list, tuple]]`）

### 文档
- 新增 `AGENTS.md`：并入原 `CLAUDE.md` 的项目概述/架构/关键目录/GUI 模式/API 稳定性/反模式/编码风格，并收录原 `.claude/commands/` 的四个工作流（commit / squash / release / test），作为 `projects/zml/` 的单一说明入口
- `CLAUDE.md` 精简为指向 `AGENTS.md` 的引用页，避免两处重复维护

## v1.8.14 (2026-09-05)

### 文档
- 更新 CLAUDE.md：弱化 C++ 内核描述（移除 Layer 0 / C++ kernel / C++ bindings 等字样），使其面向 zmlx 作为独立 Python 库的定位
- 优化 LICENSE 并明确授权策略：合并 C++/Python 分层授权，统一为整体授权；学术使用免费（发表文章需声明使用了本软件），商业使用须事先联系作者获得书面许可

## v1.8.13 (2026-09-02)

### 文档
- 更新 README「授权」章节：移除版本检查限速与 C++ 动态库说明，新增「基于 IGG-Hydrate 发表文章需在 gitee.com/geomech 开放原始脚本并在文中声明」的要求
- 新增 README「作为 Python 库使用」小节，说明 `import zmlx` 导入方式及常用入口（建模、流体、求解、绘图等）

## v1.8.12 (2026-09-01)

### 修复
- `tfc.solve` 中 `matplotlib_autosave` 不再依赖 `gui.exists()`，只要 `folder` 非 None 即设置，使无界面（headless）模式下也能自动保存绘图

## v1.8.11 (2026-08-23)

### 文档
- 恢复 `fluid/conf` 下 29 个物性文件的原始模块 docstring（含文献引用、作者、温度范围），回退 v1.8.6 中被精简掉的科学出处

## v1.8.10 (2026-08-21)

### 变更
- 变量浏览器（MemView）编辑方法字典改用字符串 key（'int'/'float'/'str'），查找改为 `type(value).__name__`
- 双击函数/内置函数变量时给出"暂不支持编辑"提示（不再打开默认文本编辑器）

## v1.8.9 (2026-08-20)

### 修复
- 修复"杀死进程"二次校验失效：`kill_thread` 中漏改的 `self.thread` 改为 `self.console.thread`，消除线程恰好结束时点击"杀死"导致崩溃的隐患
- 修复"相渗"编辑界面闭包晚绑定：各相渗项现在正确读写各自的曲线（而非最后一条）
- 修复 git 更新后备路径（pygit2）中"检查工作区干净"因未导入 pygit2 而崩溃
- 修复线性求解器测试中 ICCG 类名错误（icConjugateGradientSolver → ICCGSolver）
- 87 处裸 `except:` 改为 `except Exception:`，避免吞掉 Ctrl+C / sys.exit() 等控制流信号

### 变更
- `rect_3d_intersection.py` 中 `== True/False` 比较改为惯用写法
- `seepage_mesh/__init__.py` 清理重复 import

## v1.8.8 (2026-08-19)

### 新增
- "关于"对话框"版本号"一栏附加显示 zmlx 包版本（如 `260819 (zmlx 1.8.8)`），从 pyproject.toml 读取

## v1.8.7 (2026-08-19)

### 文档
- README 示例由 darcy_1d.py 改为 wat_disp_oil.py
- 协作说明调整为 Fork+Pull 模式，保留"申请加入仓库"为备选
- 新增"两个月一次"更新频率说明与 C++ 开源进度说明

## v1.8.6 (2026-08-12)

### 文档
- 全面规范 22 个子包的 Google 风格文档字符串（568 个文件）
  - `utility/` (35): 模块/类/方法 docstring 升级为 Args/Returns/Raises 格式
  - `ui/` (42): MainWindow、核心 widget、垫片 docstring
  - `alg/` (~80): 补齐 64 个弃用垫片 + 模块 docstring，跳过已有完善文档
  - `exts/` (34): C++ 绑定核心层模块 docstring
  - `tfc/` (27): TFC 耦合引擎模块 docstring
  - `fluid/` (~50): conf/ 子包替换 Spyder 样板为中文 docstring
  - `geometry/` (20), `seepage_mesh/` (19), `react/` (26), `mesh/` (11)
  - `io/` (16), `kr/` (8), `system/` (13), `script/` (6), `data/` (11)
  - `fig/` (5), `filesys/` (23), `base/` (8), `config/` (28), `pg/` (10), `plt/` (66), `ptree/` (15)
- 弃用垫片统一添加模块 docstring 说明替代路径
- 签名格式统一移入模块 docstring 末尾

### 修复
- `CO_gas.py`/`O2_gas.py` 等 8 个文件 docstring 语法错误修复
- `_opts.py`/`val_range.py` 函数 docstring 被误改修复

## v1.8.5 (2026-08-11)

### 新增
- `scen/quick_look/`: 2D 单相流压力快速评估模块
  - `evaluate()`: 基于 SeepageMesh + tfc.create，支持控压点、加速因子
  - 裂缝支持：`frac_segs` 参数，`tfc.get_cells_along_seg` 追踪线段 → 放大 Face 面积
  - 多条裂缝同一 Face 取最大 factor，上限 10000 倍
  - 零外部依赖，控件点压力取自 p 场
- `scen/quick_look/_widget.py`: `QuickLookWidget` GUI 控件
  - PARAM_DEFS 元数据驱动参数表单 + 左右布局（参数输入 / 压力图）
  - p 参数使用 `CodeEdit` 语法高亮编辑器，支持完整函数定义
  - 参数自动序列化到 `quick_look.json`（500ms 防抖，再次打开自动恢复）
  - 后台计算使用 `gui.start_func` 管理线程
  - 结果叠加控压点与裂缝线段，汇总步数/网格/压力范围
- `scen/quick_look/zml_gui_setup.py`: GUI 集成入口，`帮助 > 加载 > Quick Look 快速评估`
- `scen/quick_look/_tests/`: test_widget + test_setup + test_frac 无头测试

### 变更
- GuiIterator: 属性私有化 + @property setter 类型检查
- `conda_install` / `pip_install`: 接口统一，返回 `bool`，新增 `name`/`show_exists` 参数
- `scen/quick_look/`: `dt` → `time_forward`，测试文件移至 `_tests/`

### 修复
- `conda_install`: `_find_conda_exe()` 自动查找 conda.exe 路径
- 修复 demo ReadMe 中 `wat_disp_oil.py` 被误改为 `example.py`

### C++ 内核
- `linear_eqs/c_solver.h`: `solve()` 添加 `ZML_TIME` 计时埋点

## v1.8.1 (2026-08-10)

### 新增
- `install_dep`：conda 环境优先 conda install，失败回退 pip
- About: 版本号行\"日志\"按钮 + 右键菜单 (超链接/文件/路线图) + 单位行按钮

### 修复
- DemoView HtmlDelegate 多行 HTML 换行

