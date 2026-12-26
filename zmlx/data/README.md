![IGG-Hydrate：储层多场耦合计算模块](docs/images/igg-hydrate-cover.jpg)

### 简介

[**IGG-Hydrate**](https://gitee.com/geomech/zmlx): 储层多场耦合计算模块。
用于：
1、天然气水合物[成藏](https://doi.org/10.3390/w16192822)/[开发](https://doi.org/10.1016/j.apenergy.2024.122963)/[碳封存](https://doi.org/10.1016/j.fuel.2025.137599);
2、页岩油[原位转化](https://doi.org/10.1016/j.petsci.2024.05.025)；
3、储层内的其他流动/传热/化学/变形(THMC)耦合问题.

### 发展目标

> **面向复杂储层多相、多组分、相变及反应过程，发展一个可编程、可组合、可验证的多物理场数值模拟平台，重点服务于天然气水合物、地质碳封存和非常规能源研究。**

我们希望研究者能用 Python 组合流动、传热和反应过程，检验新的物理假设，也能看清计算结果在什么条件下可信。
参见[研究方向与开发路线图](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/ROADMAP.md)和[数值验证报告](https://gitee.com/geomech/zmlx/blob/master/zmlx/verifications/REPORT.md)。

### 作者

[张召彬](https://igg.cas.cn/sourcedb_igg_cas/cn/zjrck/201703/t20170306_4755492.html)<sup>
1,2,x</sup>, [李守定](https://igg.cas.cn/sourcedb_igg_cas/cn/zjrck/201412/t20141218_4278784.html)<sup>
1,2</sup>, 李晓<sup>1,2</sup>, 徐涛<sup>
1,2</sup>, 李宇轩<sup>1,2</sup>, Maryelin Josefina Briceño Montilla<sup>1,2</sup>, 谢卓然<sup>1,2</sup>, 李晓旗<sup>1,2</sup>, 张韬<sup>1,2</sup>

<sup>1</sup>[中国科学院地质与地球物理研究所](https://igg.cas.cn/)(北京, 100029);

<sup>2</sup>[中国科学院大学](https://www.ucas.ac.cn/)(北京, 101408).

<sup>x</sup>
联系人: [张召彬](https://igg.cas.cn/sourcedb_igg_cas/cn/zjrck/201703/t20170306_4755492.html),
邮箱: [zhangzhaobin@mail.iggcas.ac.cn](mailto:zhangzhaobin@mail.iggcas.ac.cn);
或添加[微信](https://gitee.com/geomech/zmlx/issues/ID5HZX).

### 关键词

天然气水合物 / Gas Hydrate · 多场耦合 / THMC · 储层数值模拟 / Reservoir Simulation · 多相多组分流 / Multiphase Multicomponent Flow · 碳封存 / Carbon Sequestration · 页岩油原位转化 / Shale Oil In-situ Conversion · 热-流-力-化耦合

### 功能/特点

首先，[IGG-Hydrate](https://gitee.com/geomech/zmlx)是一个支持编程，进而实现复杂耦合功能的开放的计算模块：

1. 支持同时设置任意
   多种流体相态和组分。无论是单相流、两相流，还是复杂的多相多组分流动，均采用相同的配置方法，从而方便适配各种复杂的流动体系。支持:
   水/蒸气/水冰，CH<sub>4</sub>/CH<sub>4</sub>水合物，CO<sub>2</sub>/CO<sub>2</sub>水合物，盐度/砂，油/重油/干酪根，或其他
   自定义相态/组分;
2. 采用广义化学反应框架。假设任一化学反应的速率，都是温度、压力及相关组分浓度的函数；只需要给定相关函数或者插值数据，即可对化学反应进行建模。支持：水的蒸发/结冰/融化;
   CH<sub>4</sub>水合物形成/分解; CO<sub>2</sub>水合物形成/分解; 干酪根/重油裂解，或其他自定义反应;
3. 热传导/对流。自动计算岩土骨架的传热，以及依托多相多组分体系，自动计算所有加入流动体系的相态和组分的对流换热效应；
4. 采用动力学体系，计算储层力学问题，兼容应力/应变/振动等静力学和动力学过程（目前，此部分功能还在优化中）;
5. 基于指针(依托比如numpy等)，处理各个功能模块之间的数据交换，从而实现以上过程的高效耦合。
   外部求解器给出每个 Face 的总体积流量（m³/s）后，可用 `model.transport(dt=dt, q=q)` 直接输运流体，示例见 `zmlx/demos/operators/external_flow.py`。
   二维 Stokes 算子 `zmlx.operators.stokes2d.Stokes2DOperator` 支持逐单元指定动力黏度。运行 `python -m zmlx.demos.operators.stokes2d --no-gui` 可复算两相方腔中黏度、流场与输运的耦合过程。
   三维 Stokes 算子 `zmlx.operators.stokes3d.Stokes3DOperator` 从 `Mesh3` 读取体网格，按 `Seepage` 的面顺序输出流量。运行 `python -m zmlx.demos.operators.stokes3d --no-gui` 可复算三维顶盖驱动方腔。上面的规则二维模型仅用厚度换算面流量，三维模型还计算前后壁面的阻力。
   二维 `Mesh3` 算子 `zmlx.operators.stokes2d_mesh.Stokes2DMeshOperator` 按 XY 投影，用面表示单元、边表示通流截面，支持逐单元指定厚度。运行 `python -m zmlx.demos.operators.stokes2d_mesh --no-gui` 可复算变厚度两相输运，并对比等厚二维与单层三维 `depth=np.inf` 的流场。

其次，[IGG-Hydrate](https://gitee.com/geomech/zmlx)也是一个面向不同应用场景的计算软件：
在水合物、页岩油、碳封存等领域，多个不同的场景，都有案例可以直接运行，学习成本不高。
更多的应用场景在开发中，也欢迎（并感谢）[联系作者](https://gitee.com/geomech/zmlx/issues/ID5HZX)
或者[新建Issue](https://gitee.com/geomech/zmlx/issues/new)来提出软件应用场景需求。

### 反馈

技术问题（bug 反馈 / 建模咨询等）请[新建 Issue](https://gitee.com/geomech/zmlx/issues/new)，
其他问题请[联系作者](https://gitee.com/geomech/zmlx/issues/ID5HZX)。

> 注：新建 Issue 之前，建议先浏览[已有的 Issues](https://gitee.com/geomech/zmlx/issues)。

已核实、但尚无法安全修复的数据或环境问题记录在
[KNOWN_ISSUES.md](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/KNOWN_ISSUES.md)。

### 安装

1. 确保操作系统为Windows 10/11, x64<sup>①</sup>; Linux
   系统参考 [issues/IJWXWF](https://gitee.com/geomech/zmlx/issues/IJWXWF);
2. 安装[Python](https://www.python.org/) (64位, 3.9+, 推荐3.12+)<sup>②</sup> 并安装
   `PyQt6, pyqt6-qscintilla, PyQt6-WebEngine, numpy, scipy, matplotlib, markdown`等Python包<sup>③</sup>;
3. 安装[git](https://git-scm.com/)并确保`git`命令可用;
4. 使用[git](https://git-scm.com/)来拉取代码 (首次安装：`git clone https://gitee.com/geomech/zmlx.git`; 后续更新:
   `git pull`);
5. 让 Python 能找到 `zmlx`：在仓库根目录（克隆得到的 `zmlx` 文件夹）下执行 `pip install .`（包名是 `IggHydrate`，
   **导入名仍是 `zmlx`**；开发时用 `pip install -e .`），或把该 `zmlx` 文件夹添加到 Python
   搜索路径<sup>④</sup>；
6. 运行`python -m zmlx ui`打开界面;
7. 参考[`zmlx/demos`](https://gitee.com/geomech/zmlx/tree/master/zmlx/demos)建模<sup>⑤</sup>.

> 注：<sup>①</sup>
> Windows 上建议安装
> Visual Studio 运行库 [VC_redist.x64.exe](https://gitee.com/geomech/zmlx/attach_files);
> <sup>②</sup>
> 推荐[WinPython](https://gitee.com/geomech/zmlx/attach_files),
> [Miniconda](https://www.anaconda.com/docs/getting-started/miniconda/main)
> 等Python发行版; <sup>③</sup> 运行脚本`zmlx/scripts/install_dep.py`可自动安装所有依赖包(
> 基于[pip](https://pypi.org/project/pip/))；
> <sup>④</sup> 使得Python中`import zmlx`可用; <sup>⑤</sup>
> 建议在[demos](https://gitee.com/geomech/zmlx/tree/master/zmlx/demos)
> 的基础上，向前追溯函数的实现; 另外，[demos](https://gitee.com/geomech/zmlx/tree/master/zmlx/demos)中案例仅供测试，作者不保证其参数的合理性.

### 作为 Python 库使用

`zmlx` 除提供界面外，也可作为 Python 库导入到脚本中，实现建模、求解与后处理的自动化。安装完成后（见上文「安装」），即可：

```python
import zmlx                # 顶层 API：建模、流体、求解、绘图等常用函数
```

常用入口集中在 `zmlx` 顶层命名空间，例如：

```python
from zmlx import Seepage, create_ch4, create_h2o    # 模型与流体定义
from zmlx import tfc                                # 多场耦合：tfc.iterate / tfc.solve
from zmlx import plot_xy, show_xy                   # 绘图
```

完整可运行的建模流程见 [`zmlx/demos`](https://gitee.com/geomech/zmlx/tree/master/zmlx/demos)：
`flow_1ph/` 从最简单的单相流起步，`hydrate/` 是场景级的完整例子（`tfc.create()` 建模型、
`tfc.solve()` 推进，含传热、反应、水合物等）。

面向脚本与 AI 代理：`zmlx/AGENTS.md` 给出可直接照抄的最短建模模板、三条硬规则与
「建模 → 自检 → 小步运行」流程；不打开界面也能用的检索 / 自检命令：

```bash
python -m zmlx api --grep 关键词        # 查公开 API 的名字 / 签名 / 摘要
python -m zmlx api tfc.create           # 看某个函数的完整 docstring
python -m zmlx find_demo 水合物 降压     # 按关键词找可运行的 demo
python -m zmlx gui_api --grep widget    # 查 gui.* 命令表
```

`tfc.create` / `tfc.iterate` / `tfc.solve` / `tfc.set_solve` 均支持可选的 `strict=True`
（写错参数或选项名直接报 `TypeError`，默认行为不变）；建模后可用
`tfc.check_seepage(model)` 自检、用 `tfc.summary(model)` 看数值快照。

### 学习/快速入门

建议从 [`zmlx/demos`](https://gitee.com/geomech/zmlx/tree/master/zmlx/demos) 开始学习。Demo 目录包含 **100+ 个可运行示例**，覆盖了单相流、两相流、水合物开发、热传导、力学等各类问题。

> 参阅 [`zmlx/demos/ReadMe.md`](https://gitee.com/geomech/zmlx/tree/master/zmlx/demos/ReadMe.md) 获取完整的建模指南，包括：
> - 建模方法与空间分布函数
> - 边界条件设置（定压、恒温、井）
> - 时间步进策略
> - 多相流与流体定义
> - 可视化策略
> - 常见陷阱与最佳实践

运行方式：
```bash
python zmlx/demos/flow_2ph/wat_disp_oil.py              # GUI 模式
python zmlx/demos/flow_2ph/wat_disp_oil.py --no-gui     # 命令行模式
```

### 数值验证

运行 `python -m zmlx.verifications` 可复算流动、传热、组分扩散与对流-弥散、层状介质串联、水合物与冰-水相变、反应动力学与溶解、物性、孔隙储量、动力系统与有限元的 49 个基础算例，检查可压缩气体稳态质量流量、按实际注入量计算的示踪剂前缘、重力分异、毛管平衡、界面调和平均、导热收敛性、纯弯梁应力梯度，以及相变、溶解、一维降压开采、组分与能量守恒。
[数值验证总览](https://gitee.com/geomech/zmlx/blob/master/zmlx/verifications/ReadMe.md) 提供各算例的物理条件、理论解、对比图与参考数据。
物性算例单独报告经验模型与参考数据的偏差。通过数值检查不代表模型在全部温压范围内都适用。

### 兼容性承诺

- **接口**：只新增（新函数、带默认值的新参数），不删除、不改名、不改已有签名的含义。
- **结果**：同样的输入，算出来的数不变。唯一例外是**明确的错误** —— 这类修复会在
  [CHANGELOG](https://gitee.com/geomech/zmlx/blob/master/zmlx/data/CHANGELOG.md) 里标 `[行为变更]`，并说明影响面。
- 需要更准的物理模型或更快的算法时，我们**新增函数**并保留旧函数（标记弃用，一年后移除），
  不会原地改掉它。完整规则见 [CONTRIBUTING.md](https://gitee.com/geomech/zmlx/blob/master/CONTRIBUTING.md)。

### 协作/开发

欢迎并感谢您成为[IGG-Hydrate](https://gitee.com/geomech/zmlx)的开发者。
完整的协作约定（改动边界、兼容性要求、提交与 PR、评审标准）见 [CONTRIBUTING.md](https://gitee.com/geomech/zmlx/blob/master/CONTRIBUTING.md)；
下面 5 条是最常用的速查：

1. 请只修改自己创建的文件(以避免冲突);
2. 请只推送代码，*不要推送比较大的数据* (Gitee仓库有500Mb的总量限制);
3. 请务必熟悉[git](https://git-scm.com/)<sup>①</sup>;
4. 如果直接向[IGG-Hydrate](https://gitee.com/geomech/zmlx)
   推送代码，可能会报错（因为没有权限）。**建议**使用[Fork + Pull 模式](https://help.gitee.com/base/pullrequest/Fork+Pull)<sup>
   ②</sup>参与开发;
5. 在push代码前，先确保本地代码与主仓库同步。

> 注：<sup>①</sup> 在[Gitee帮助中心](https://gitee.com/help#article-header0)
> 有不少git的入门资料；新手建议安装[TortoiseGit](https://tortoisegit.org/)，它会在文件管理器添加右键菜单，可以满足大部分操作;
> 另外，如果是Pycharm用户，可以参考 https://gitee.com/geomech/zmlx/issues/IJT65R;
> <sup>②</sup>[Fork + Pull 模式](https://help.gitee.com/base/pullrequest/Fork+Pull)是Gitee建议的方式. 如果不想使用Fork + Pull 模式，也可以点击[申请加入仓库
> ](https://gitee.com/geomech/zmlx)成为开发者. 

### 镜像

仓库主网址为: [gitee.com/geomech/zmlx](https://gitee.com/geomech/zmlx),
镜像仓库: [github.com/geo-mech/hydrate](https://github.com/geo-mech/hydrate).

> 注：反馈或推送给代码，务必在[主仓库](https://gitee.com/geomech/zmlx)
> 进行，作者不会关注[镜像仓库](https://github.com/geo-mech/hydrate)的变化.

### 登录与使用

使用前须先完成一次登录。授权与引用条款见下文「许可证与引用」一节。

#### 需要登录：把「本机」关联到你的邮箱

安装完成后必须先用邮箱完成一次登录，把本机与你的邮箱关联起来，软件才能正常使用
（未登录时，计算过程会提示登录）：

1. 打开界面（`python -m zmlx ui`；源码树也可直接运行 `zml_ui.pyw`）；
2. 打开[登录页面](https://gitee.com/geomech/zmlx#登录与使用 "在本机界面里直接打开登录窗口")，
   入口是**菜单：帮助 → 用户 → 登录**（或界面状态栏右下角「未登录」的按钮）；
3. 按页面提示依次填写姓名、单位、邮箱，点「发送验证码」；
4. 到邮箱里收取 6 位数字验证码，填进「验证码」框，点「登录」；
5. 页面会显示登录结果与服务器原始答复；成功后状态栏右侧变为「已登录：<姓名>」。

要把这台电脑交还给别人（或不再使用）时，在登录页面点「**在这台电脑上退出**」即可：
只影响这一台电脑，登录邮箱与其它电脑都不受影响，需要时用同一个邮箱重新登录就能恢复。

> 注：① 邮箱是标识本机的唯一凭据 —— 换机器时用同一个邮箱再走一遍上面的流程即可；
> ② 当前的登录体系依赖网络，如果需要离线使用，请联系作者。

### 隐私声明

本软件有两类网络访问。

一、自动反馈运行日志（可关闭）。启动时会把上次运行的日志自动发送给开发者，用于定位崩溃
与报错、改进软件质量；内容只是程序自身的日志，不含你的模型数据或计算结果。

不希望发送，就在[菜单：设置 → 系统](zmlx://gui/show_env_edit)里把「不向开发者反馈」设为 `Yes`；也可以先在
[反馈记录](zmlx://gui/show_feedbacks_view)里看看自己究竟反馈了什么，再决定要不要关。

> 但强烈不建议关闭：这是开发者发现真实问题的主要途径 —— 你遇到的那个崩溃、那次卡顿，
> 很可能正是靠它才被定位并修好的。

二、联网查询（无法关闭）。本软件采用邮箱登录（见上文「登录与使用」），登录状态校验
需要访问服务器。这是软件正常运行所必需的，关掉将无法使用。

### 许可证与引用

本软件可免费用于学术研究，发表文章时请声明使用了本软件；商业使用须联系作者获得许可。
完整条款见 [LICENSE](https://gitee.com/geomech/zmlx/blob/master/LICENSE)。

引用时建议注明软件名称与版本号（`python -c "import zmlx; print(zmlx.__version__)"`）；
建模方法本身的引用，见上文「简介」中列出的对应论文。

### 关于软件名

之所以采用[IGG-Hydrate](https://gitee.com/geomech/zmlx)
，其中IGG是作者单位([中国科学院地质与地球物理研究所](http://www.igg.cas.cn/))的简称;
此软件模块，是作者在地球所重点部署项目“水合物开发的基础理论与技术”(IGGCAS-201903)
水合物试采系统温压场演化与流动保障机制”(U2244223)的支持下完成的初步版本。
