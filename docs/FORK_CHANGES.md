# Fork Changes / 本仓库相对上游的改动

上游基线：`wrong-nebula/sculta` @ `bdf85539a2b458ba50e2acd92ec8a15d3bbc048b`（2026-12-15，tag `v0.4.7` 之后、`0.4.8-dev`）。
所有改动同样以 **GPL-3.0-or-later** 发布。每条改动尽量对应一个上游 issue 或可复现问题。

## 2026-12-15

### 仓库建设与来源署名

- 从上游完整克隆（含全部历史与 tags `v0.4.1`…`v0.4.7`）并推送至 `hhxpoint/3d-agent`。
- 新增 [ATTRIBUTION.md](../ATTRIBUTION.md)：上游来源、初始提交、GPL-3.0-or-later、修改声明（GPL-3.0 §5(a)）。
- 在 [README.md](../README.md) 顶部增加下游仓库说明，保留上游原有内容。
- 新增 [UPSTREAM.md](../UPSTREAM.md)、[.github/upstream-state.json](../.github/upstream-state.json)、[scripts/sync-upstream.sh](../scripts/sync-upstream.sh)、[.github/workflows/upstream-watch.yml](../.github/workflows/upstream-watch.yml)：手动同步脚本 + 每周自动巡检上游并开 issue。
- 新增 `scripts/3d-agent.sh` / `scripts/3d-agent.cmd` 包装脚本（内部二进制名仍为 `sculta`，降低上游合并冲突）。

### 社区反馈驱动的修复

（见下方各条；未改动的上游行为保持原样。）
