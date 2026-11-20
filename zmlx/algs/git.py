"""基于 pygit2 的 Git 操作（clone、update）。

⚠️ 本模块**只用 pygit2**，没有 git CLI 后备：``pygit2`` 未安装时 ``clone`` /
``update`` 会因为 ``pygit2 is None`` 而抛 ``AttributeError``。需要「CLI 优先 +
pygit2 后备」的完整实现请用 :func:`zmlx.algs.update_by_git`（在
``zmlx/algs/_update_by_git.py``）。

Modified by Claude, 2026-08-12

Modified by DeepSeek, 2026-11-20: 修正模块说明（原写「优先 CLI，否则 pygit2」，实际
只有 pygit2），并给 clone / update 补 Args/Returns/Notes。
"""

try:
    import pygit2
except ImportError:
    pygit2 = None


def clone(repo_url, local_path):
    """把远程仓库克隆到本地路径。

    Args:
        repo_url: 远程仓库地址。
        local_path: 本地目标目录。

    Returns:
        pygit2.Repository | None: 克隆成功返回仓库对象；``pygit2.GitError``（地址
        不可达、目标已存在等）时打印错误并返回 None。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns。
    """
    try:
        repo = pygit2.clone_repository(repo_url, local_path)
        print(f"成功克隆仓库到 {local_path}")
        return repo
    except pygit2.GitError as e:
        print(f"克隆仓库失败：{str(e)}")
        return None


def update(local_path):
    """拉取 ``origin`` 的更新并合并到本地的 ``master`` 分支。

    分支名**硬编码为 ``master``**（本地 ``master``，远程 ``origin/master``）。

    Args:
        local_path: 本地仓库路径。

    Returns:
        None

    Notes:
        - 能快进就直接移动分支指针并 checkout；
        - 否则尝试一次普通合并，并生成一条 ``"Merge remote updates"`` 提交；
        - 有冲突时只打印「需手动解决」，不自动处理；
        - 只在少数分支里捕获异常：``pygit2.Repository(local_path)`` 等处的错误会
          直接抛给调用方。

    Modified by DeepSeek, 2026-11-20: 补 Args/Returns/Notes（master 硬编码、合并策略）。
    """
    repo = pygit2.Repository(local_path)

    # 获取远程仓库
    remote = repo.remotes["origin"]
    remote.fetch()  # 拉取远程更新

    # 获取本地分支和远程跟踪分支的 HEAD
    local_branch_name = "master"
    remote_branch_name = f"origin/{local_branch_name}"

    # 本地分支的 HEAD
    local_branch = repo.lookup_branch(local_branch_name)
    local_commit = repo.get(local_branch.target)

    # 远程跟踪分支的 HEAD
    remote_branch = repo.lookup_branch(remote_branch_name,
                                       pygit2.GIT_BRANCH_REMOTE)
    remote_commit = repo.get(remote_branch.target)

    # 检查是否有更新
    if local_commit.id == remote_commit.id:
        print("无更新，无需操作")
    else:
        # 分析合并类型
        analysis, *_ = repo.merge_analysis(remote_commit.id)

        # 处理快进合并
        if analysis & pygit2.GIT_MERGE_ANALYSIS_FASTFORWARD:
            # 移动分支指针到远程提交
            local_branch.set_target(remote_commit.id)
            # 更新工作区文件
            repo.checkout_tree(repo.get(remote_commit.id))
            # 更新 HEAD 引用
            repo.head.set_target(remote_commit.id)
            print("已快进合并到最新版本")

        # 处理普通合并（需生成合并提交）
        elif analysis & pygit2.GIT_MERGE_ANALYSIS_NORMAL:
            try:
                # 执行合并操作
                repo.merge(remote_commit.id)

                # 检查冲突
                if repo.index.conflicts:
                    print("发现冲突，需手动解决")
                    # 冲突处理逻辑（需手动实现）
                else:
                    # 写入合并后的树对象
                    tree = repo.index.write_tree()
                    # 创建合并提交（两个父提交：本地和远程）
                    parents = [local_commit.id, remote_commit.id]
                    repo.create_commit(
                        local_branch.name,
                        repo.default_signature,
                        repo.default_signature,
                        "Merge remote updates",
                        tree,
                        parents
                    )
                    # 清理合并状态
                    repo.state_cleanup()
                    print("已合并更新并生成提交")
            except Exception as e:
                print(f"合并失败：{str(e)}")
        else:
            print("合并类型不支持")
