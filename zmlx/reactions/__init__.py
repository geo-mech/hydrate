"""化学反应模块（水合物、相变、燃烧、溶解等反应定义）.

Modified by Claude, 2026-08-12

本包导出的公开符号（都来自 :mod:`zmlx.reactions.alg` / :mod:`zmlx.reactions.inh`）：

* :func:`zmlx.reactions.alg.add_reaction` —— 把反应 dict（或 ``Reaction``）加进模型；
  这也是 ``tfc.create(reactions=[...])`` / ``tfc.get_inited(reactions=[...])``
  接受的那种 dict；
* :func:`zmlx.reactions.alg.load_reactions` —— 从 JSON 文件/文件夹读入反应定义；
* :func:`zmlx.reactions.inh.create_inh` / :func:`zmlx.reactions.inh.add_inh`
  —— 构造/追加抑制剂（``c2t`` / ``c2q`` / ``exp`` 等）；
* ``create_reaction`` —— 也导出，但**已弃用**，见
  :func:`zmlx.reactions.alg.create_reaction`。

具体的反应定义在子模块里（``ch4_hydrate`` / ``co2_hydrate`` / ``melt`` /
``freeze`` / ``dissolution`` / ``vapor`` / ``combustion`` / ``CaOH2_deshydra`` ……），
它们的 ``create`` 返回 dict，直接交给 ``add_reaction`` 即可。

⚠️ **本目录 2026-10-16 由 ``zmlx.react`` 改名为 ``zmlx.reactions``**
（与 ``algs`` / ``utils`` / ``fluids`` / ``geometries`` / ``demos`` / ``meshes`` / ``seepage_meshes`` / ``scripts`` / ``krs`` 等一批包统一用**复数**目录名 ——
``各种反应定义（水合物、相变、燃烧、溶解……）``，复数才是它实际的形态）。

⚠️ **旧名 ``zmlx.react`` 保留为兼容垫片**（导入即发 :class:`DeprecationWarning`，
**2027-10-16 删除**）—— 那只是过渡，**将来一定会删**，所以来历记在这里（新家）。

**C++ 对应**：反应的通用数据结构与求解在内核里（``zml/seepage/reaction.h`` 的
``reaction_ty``，DLL 导出 ``zml/dll/exports/reaction.h``）；本包只负责生成 dict
（dict 键到 C++ 字段的映射见 :mod:`zmlx.reactions.alg` 的模块文档，算法见
``add_reaction`` 的 Notes）。除这套通用算法外，**具体反应（水合物、溶解、蒸发、
燃烧、相变、Tough React 系列）都是 Python 侧定义的曲线/常数，C++ 没有对应实现**；
内核只按 ``reaction_ty`` 的字段消费它们。

Modified by DeepSeek, 2026-10-16: 包名由 ``zmlx.react`` 改为 ``zmlx.reactions``.

Modified by DeepSeek, 2026-11-20: 补公开符号清单与「create 返回 dict → add_reaction」
    的用法说明。

Modified by DeepSeek, 2026-11-20: 补 C++ 对应 —— 通用 ``reaction_ty`` 在内核里，
    具体反应定义是 Python 侧数据。
"""
from zmlx.exts import SelfPath
from zmlx.reactions.alg import load_reactions, add_reaction, create_reaction
from zmlx.reactions.inh import create_inh, add_inh

get_path = SelfPath(__file__)

if __name__ == "__main__":
    print(get_path())
