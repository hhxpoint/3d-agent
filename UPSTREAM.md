# Upstream Tracking / 上游跟踪

本仓库（`hhxpoint/3d-agent`）是 [wrong-nebula/sculta](https://github.com/wrong-nebula/sculta) 的下游副本，采用 **“上游镜像 `main` + 少量、集中、可审阅的 fork 提交”** 的方式维护，并按 GPL-3.0-or-later 保留来源与署名（见 [ATTRIBUTION.md](ATTRIBUTION.md)）。

## 远端约定

| remote | 地址 | 用途 |
|---|---|---|
| `origin` | `https://github.com/hhxpoint/3d-agent.git` | 本仓库，日常 push |
| `upstream` | `https://github.com/wrong-nebula/sculta.git` | 只读上游，用于 fetch/对比 |

同步状态记录在 [`.github/upstream-state.json`](.github/upstream-state.json)：`last_synced_sha` 指向已经合并进本仓库 `main` 的上游提交。

## 手动同步（推荐）

```bash
# 1) 只检查：上游有更新时退出码为 1，并列出新提交
GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --check

# 2) 合并上游 main 并更新 state 文件（发生冲突会停下让你处理）
GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --merge

# 3) 合并后推送到 origin（main + 新标签）
GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --merge --push

# 可选：线性历史（会改写本仓库 fork 提交的哈希）
GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --rebase --push
```

> 网络说明：本机直连 GitHub 失败时，`GIT_PROXY` 指定本地代理（例如 Clash 的 `http://127.0.0.1:7897`）。不设置时脚本直接调用 `git`。

## 自动巡检（GitHub Actions）

`.github/workflows/upstream-watch.yml` 每周一 02:17 UTC 以及手动 `workflow_dispatch` 时运行：

1. 读取本仓库 `main` 上的 `.github/upstream-state.json` 的 `last_synced_sha`；
2. 查询上游 `wrong-nebula/sculta` 的 `main` HEAD；
3. 若不一致，列出新提交并创建/更新一个带 `upstream-sync` 标签的 issue，里面包含 compare 链接、新提交列表与同步 checklist。

> 说明：GitHub 的定时工作流在仓库连续 60 天无活动后会被自动停用，届时在 Actions 页面重新启用即可；也可以随时手动 `workflow_dispatch`。

## 同步流程（每次上游更新时）

1. 看 issue / `--check` 输出的新提交，特别关注：
   - 许可证或贡献政策变化（例如上游 #362 的重新许可讨论）；
   - 二进制/包/Cargo 版本号与 `Cargo.lock` 变更；
   - 改名、API 破坏性变更（影响本仓库 fork 补丁的适用性）。
2. `scripts/sync-upstream.sh --merge`，按需解决冲突。
3. 验证（与 CI 对齐）：

   ```bash
   cargo clippy --locked --workspace --all-targets --all-features -- -D warnings
   cargo test --locked --release \
     -p sculta-core -p sculta-lang -p sculta-cli -p sculta-mcp \
     -p sculta-server -p sculta-print -p sculta-cad \
     -- --skip test_10000_fuzzed_modeling_operations_zero_crashes_zero_nans
   ```

4. 检查 [`docs/FORK_CHANGES.md`](docs/FORK_CHANGES.md)：如果某个 fork 补丁已被上游修复，删除对应补丁并更新记录。
5. `git push origin main --tags`（或用 `--push`）。

## Fork 约定（为了长期好合并）

- 不重命名 workspace crate / 可执行文件 / npm 包；仓库名 `3d-agent` 只体现在仓库、文档与包装脚本上。
- fork 提交小而集中：一个提交解决一个问题，附测试与来源 issue 编号。
- 不重写已发布的上游标签与提交；不做无关格式化。
- 上游贡献路径：上游已改为 **仅接受 issue**（不接受 PR，见 `CONTRIBUTING.md`）；本仓库的修复若对上游有普遍价值，可在上游开 issue 说明（不强制）。
