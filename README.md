<p align="center">
  <a href="https://github.com/hhxpoint/3d-agent"><img src="assets/readme/banner.svg" alt="3d-agent — Prompt → parametric 3D scene → polished hero image" width="100%"></a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-6ee7b7?style=flat-square" alt="License GPL-3.0-or-later"></a>
  <img src="https://img.shields.io/badge/Rust-1.100%2B-f97316?style=flat-square&logo=rust&logoColor=white" alt="Rust 1.100+">
  <img src="https://img.shields.io/badge/CPU%20lane-eval%20~10--40%20ms%20%C2%B7%20zero%20GPU-38bdf8?style=flat-square" alt="CPU fast lane">
  <img src="https://img.shields.io/badge/GPU%20hero%20lane-Cycles%20OptiX%20%2F%20CUDA%20%C2%B7%20RTX%204060-76b900?style=flat-square&logo=nvidia&logoColor=white" alt="GPU hero lane">
  <a href="https://github.com/wrong-nebula/sculta"><img src="https://img.shields.io/badge/upstream-wrong--nebula%2Fsculta-94a3b8?style=flat-square" alt="Upstream Sculta"></a>
</p>

<p align="center">
  <b>提示词 → 参数化 3D 场景 → 严格校验的模型 → 显卡精修的成品图。</b><br/>
  <sub>Prompt → parametric 3D scene → verified model → polished GPU hero image.<br/>
  CPU fast lane for millisecond iteration · GPU (OptiX / CUDA) hero lane for the final look.</sub>
</p>

---

> **关于本仓库**：`hhxpoint/3d-agent` 是 [wrong-nebula/sculta](https://github.com/wrong-nebula/sculta) 的完整下游项目（保留全部 Git 历史与署名，GPL-3.0-or-later）。上游提供了纯 Rust、Agent-first 的无头 3D 建模内核；**本仓库在此之上整合出「CPU 快迭代 + GPU 质感定稿」的一键场景管线与整套工作流**——这也是它区别于“又一个 3D 工具”的地方。
> 来源与修改声明见 [ATTRIBUTION.md](ATTRIBUTION.md)，上游原始 README 存档于 [docs/upstream-README.md](docs/upstream-README.md)。

---

## 独特思考：两条通道，而不是一个渲染器

大多数“AI 3D”只有两种极端：黑盒 mesh 生成（不可控、不可复现、拓扑脏），或者把整套 Blender 塞给 Agent（重、慢、按 token 付费却把时间烧在启动和踩坑上）。**3d-agent 的做法是把渲染拆成两条通道，各自只做自己最擅长的事：**

| | **CPU 快速通道**（迭代） | **GPU 质感通道**（定稿） |
|---|---|---|
| **职责** | 建模 / 严格校验 / lint / 预览 / 导出 | 只做最终成品的“精修” |
| **引擎** | 纯 Rust 内核 `sculta`（单二进制，零 GPU 依赖） | Blender Cycles · **OptiX / CUDA**（RTX 4060 实测） |
| **速度** | `eval ~10–40 ms`，整管线 **~0.2 s** | hero：128 spp · 1600×900 · **~138 s** |
| **内存** | 峰值 **~11 MB**（简单模型 ~6 MB） | 由 Blender 管理 |
| **质感** | 4 视图工作预览、SVG 蓝图、Flat 材质预览 | **Bloom 辉光** · AgX Medium High Contrast · 渐变影棚环境 · 柔光三点照明 · 接触阴影 · OptiX 降噪 · 可选景深 |
| **何时用** | 每一轮迭代、清 lint、调结构 | **只在“效果真正体现”的最后一步** |

**核心创新 = 在正确的地方用正确的算力。**  
拒绝为毫秒级迭代支付 GPU 启动成本，也拒绝让 CPU 硬扛最终画面；显卡只在定稿时被叫醒，而且输出可复现、可追溯（`manifest.json` 记录真实 GPU 设备与耗时）。

<p align="center">
  <img src="assets/readme/pipeline.svg" alt="3d-agent pipeline: CPU fast lane → GPU hero lane" width="100%">
</p>

---

## 实拍对比：同一个场景的两次“呼吸”

同一份 `scene.sculta`，一条命令，两条通道：

<p align="center">
  <img src="assets/readme/showcase_compare.png" alt="Same scene, two lanes: CPU 4-view preview vs GPU Cycles OptiX hero" width="100%">
</p>

- 左：**CPU 快通道** —— 768px 四视图、全场景几何/水密性检查、`eval ≈ 33 ms`、零 GPU、只占几十 KB；
- 右：**GPU 质感通道** —— 4060 Laptop · Cycles OptiX · 128 spp · 1600×900 · Bloom + AgX + 渐变影棚光，约 138 s，屏幕与台灯真正发光、软阴影落地。

---

## Demo 画廊：从提示词到成品（动图为 24 帧无缝循环 GIF）

<table>
<tr>
<td width="50%" align="center" valign="top">
  <img src="assets/readme/tom_sawyer_fence.gif" width="100%" alt="Tom Sawyer whitewashing the fence — animated loop">
  <br><b>Demo 01 · 汤姆·索亚周末刷栅栏</b><br>
  <sub>107 个命名部件 · strict 全水密 · lint clean · 晨光树影 · 草丛野花 / 落叶 / 蝴蝶 · 24 帧循环 GIF（RTX 4060 OptiX）</sub><br>
  <sub><a href="scenes/tom_sawyer_fence/brief.md">brief</a> · <a href="scenes/tom_sawyer_fence/scene.sculta">scene.sculta</a> · <a href="scenes/tom_sawyer_fence/anim.json">anim.json</a> · <a href="assets/readme/demo_tom_sawyer.png">静帧 hero</a></sub>
</td>
<td width="50%" align="center" valign="top">
  <img src="assets/readme/boston_ivy_wall.gif" width="100%" alt="The feet of Boston ivy — animated loop">
  <br><b>Demo 02 · 爬山虎的脚（叶圣陶）· 夏日小院墙</b><br>
  <sub>93 个命名部件 · strict 全水密 · lint clean · 黄金时刻阳光 · 窗台花箱 · 叶片随风轻颤 + 蝴蝶 · 24 帧循环 GIF</sub><br>
  <sub><a href="scenes/boston_ivy_wall/brief.md">brief</a> · <a href="scenes/boston_ivy_wall/scene.sculta">scene.sculta</a> · <a href="scenes/boston_ivy_wall/anim.json">anim.json</a> · <a href="assets/readme/demo_boston_ivy.png">静帧 hero</a></sub>
</td>
</tr>
</table>

<p align="center"><img src="assets/readme/showcase_demos.png" alt="Demo gallery overview (still heroes)" width="100%"></p>

- **01 · 汤姆·索亚**：独立木板栅栏（白灰 / 木色 / 双色白灰）+ 两块新刷白灰、晨光方向阴影、14 叶团大树、15 草丛、13 野花/花球、灌木、落叶、卵石；汤姆（草帽红帽带 + 蓝背带裤 + 口袋 + 黄铜纽扣 + 额前卷发 + 光脚）坐木箱吃红苹果（带绿叶），本·罗杰斯（红衬衫 + 旧平底帽 + 后脑短发 + 棕靴）举长柄刷把白灰刷上新木板；红黄拼色风筝、6 色弹珠、透射蓝玻璃片、铜把手、铁皮小兵；2 只蝴蝶在花丛边振翅（动效：相机轻摆 + 草花摇曳 + 风筝尾巴摆动 + 蝴蝶振翅漂浮）。
- **02 · 爬山虎的脚**：米白灰泥墙 + 赤陶瓦帽 + 木窗蓝玻璃 + 木门 + **窗台花箱 5 色花**；28 片心形叶尖朝下（嫩红 → 嫩绿 → 深绿），两处“脚”特写（6 根嫩红细丝 + 小圆片 / 灰色老脚）；石板路、15 草丛、花球、灌木、4 片心形落叶、2 只蝴蝶（动效：叶片绕墙面法线轻颤“漾起波纹” + 花箱/花草摇曳 + 蝴蝶振翅漂浮 + 相机轻摆）。
- 所有 Demo 遵循 [scenes/DEMO_SPEC.md](scenes/DEMO_SPEC.md)：**必须交付循环动图**（≥ 20 帧 / 800–960px / 10–12 fps）、户外场景必须使用 `--mood morning|golden` 氛围光 + 低俯角机位（`--elevation 8 --lens 45`）、自然细节 ≥ 10 件、人物有服化道细节、提示词由 Agent 自行细化；单张静态图只作补充。
- **实测（真 OptiX，RTX 4060 Laptop，Blender 4.2 LTS）**：107 部件 Tom hero 128 spp / 1600×900 **11.9 s**；24 帧 896×504 循环 GIF **87.4 s**；93 部件 Ivy hero **12.5 s** + GIF **82.0 s**。

```bash
# 一键复现（fast = CPU 秒级校验；hero + --animate = GPU 静帧 + 循环动图）
bash scripts/scene.sh tom_sawyer_fence --preset fast
bash scripts/scene.sh tom_sawyer_fence --preset hero --mood morning --animate --zoom 0.58 --lens 45 --elevation 8 --exposure 0.25
bash scripts/scene.sh boston_ivy_wall --preset fast
bash scripts/scene.sh boston_ivy_wall --preset hero --mood golden --animate --zoom 0.72 --lens 45 --elevation 8 --target 0.0,0.5,1.15 --exposure 0.20
```

---

## 一键管线：`scripts/scene.sh`

```bash
# ① 迭代：纯 CPU，~0.2 s 出 preview / blueprint / glb / step
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset fast

# ② 定稿：CPU 校验 + GPU 质感终图（默认 standard；hero 为精修档）
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset standard
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset hero
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset hero --samples 256 --width 1920 --height 1080
```

| preset | GPU | 采样 / 分辨率 | 用途 | 本机 RTX 4060 Laptop 实测 |
|---|---|---|---|---|
| `fast` | 关 | CPU | 秒级迭代、清 lint | 整管线 **~0.2 s**（eval 10–40 ms） |
| `standard` | auto | 96 spp / 1280×720 | 默认交付 | 约 5–8 s（真 OptiX） |
| `hero` | auto | 128 spp / 1600×900 | 定稿精修（Bloom / AgX Punchy / 氛围光 / 更深反弹） | **约 12 s**（107 部件实测 11.9 s） |
| `hero --animate` | auto | hero + 24 帧 896×504 循环 GIF | 定稿 + 动图 | hero 12 s + GIF 约 85 s（共 ~115 s） |

每次运行都在 `<scene 目录>/out/<name>/` 留下完整交付物：

```text
out/<name>/
├── demo.gif          # 24 帧无缝循环动图（--animate + anim.json）
├── hero.png          # GPU 终图（无 GPU/Blender 时回退 preview.png）
├── preview.png       # CPU 四视图预览（毫秒级，迭代用）
├── blueprint.svg     # 带尺寸三视图蓝图
├── scene.glb         # glTF 2.0（可加 --formats glb,step 同时导出 STEP）
├── manifest.json     # 状态 / 部件 / lint / 各阶段耗时 / 真实 GPU 设备 / 输出路径
├── summary.md        # 人读摘要
└── eval.log / eval.json / gpu.log
```

- **GPU 选择**：`--gpu auto`（默认，找到 Blender 即 OptiX → CUDA → CPU 自动回退）/ `off` / `optix` / `cuda` / `cpu`；日志会明确打印 `Cycles device(s): NVIDIA GeForce RTX 4060 Laptop GPU (OPTIX)`。
- **可覆盖项**：`--samples / --width / --height / --azimuth / --elevation / --lens / --zoom / --target / --exposure / --mood studio|morning|golden / --animate / --anim-* / --no-bloom / --dof / --fstop / --transparent / --no-ground`。
- **GPU 真伪自检**：Blender 5.x 要求 NVIDIA 驱动 ≥ 580；驱动较旧（如 572.70）时 Cycles 会静默退回 CPU。管线会自动优先选用 `.tools/blender-4.*`（4.2 LTS 兼容旧驱动），日志确认 `Cycles device(s): NVIDIA GeForce RTX 4060 Laptop GPU (OPTIX)` 且 `gpu.log` 里出现 `Path tracing on: ... (OptiX)` 才是真 GPU。
- **质量闸门**：`--strict-lint` 有任何 lint 警告就退出 1 并跳过 GPU；`eval --strict` 失败自动回滚且不写任何产物。
- **不臃肿**：Blender 只是可选的外部渲染后端（便携版解压即用，`BLENDER_BIN` / `PATH` / `../.tools/blender-*` 自动发现），不写系统 PATH；核心 `sculta` 始终是单文件、零 GPU 依赖的 Rust 二进制。

---

## 快速开始

```bash
git clone https://github.com/hhxpoint/3d-agent.git
cd 3d-agent

# 1) 构建核心（Rust 1.100+；纯 Rust 依赖极少）
cargo build --locked --release            # -> target/release/sculta(.exe) + sculta-mcp(.exe)

# 2) CPU 快通道：几秒钟复现示例桌面场景（零 GPU）
bash scripts/scene.sh examples/scenes/desk_workspace.sculta --preset fast

# 3) 有 NVIDIA 显卡 + 兼容的 Blender（驱动 <580 用 4.2 LTS；≥580 用 5.3+）：出 GPU 终图（OptiX 优先）
#    没有 Blender 时：设 BLENDER_BIN=...，或放便携版到 ../.tools/blender-*/
bash scripts/scene.sh examples/scenes/desk_workspace.sculta --preset hero
```

**MCP 接入（4 个工具：`eval` / `inspect` / `tx` / `export`，带 `--root` 限制读写范围）**：

```json
{
  "mcpServers": {
    "sculta": {
      "command": "D:/path/to/3d-agent/target/release/sculta-mcp.exe",
      "args": ["--root", "<your project dir>"]
    }
  }
}
```

免安装 WASM 版也可用：`npx -y -p sculta-3d sculta-mcp --root <dir>`。

---

## 引擎能力（来自 Sculta 内核，本仓库保持同步）

- **声明式 `Sculta-Pipe`**：`box | bevel | shell | cut`、语义选择器（`vertical` / `top_rim` / `outer_rim` / `sharp` …），不用脆弱的顶点索引。
- **严格几何内核**：水密流形校验、非流形/法线/退化检查、确定性 craftsmanship lint 与装配接触图、事务式快照/回滚。
- **建模操作**：布尔、倒角、抽壳、细分、放样、螺旋、扫掠、齿轮、3D 文字、阵列、QEM 减面、体素重网格等。
- **导出**：`.glb`（glTF 2.0 / PBR / 发光 / 透射 / UV）、解析 B-Rep `.step`、`.3mf`、`.stl`、`.obj`、`.svg` 蓝图、`.png`、`.blend`（需 Blender）。
- **Agent 接口**：CLI、MCP（4 工具）、WASM/npm、HTTP worker（可选 crate）、Agent Skill / GBNF 约束解码。

---

## 文档地图

| 文档 | 内容 |
|---|---|
| [docs/3D-AGENT_GUIDE.md](docs/3D-AGENT_GUIDE.md) | 中文场景构建手册：CLI / MCP / 语法速查 / 一键管线 / GPU 质感档 / 常见坑 |
| [scenes/README.md](scenes/README.md) | 场景目录约定（`brief.md` + `scene.sculta` + `out/`） |
| [GPU 渲染脚本](scripts/render_gpu_blender.py) · [scene_pipeline.py](scripts/scene_pipeline.py) | 管线与 GPU 精修实现（Blender 4.2/5.x 兼容 Bloom / AgX Punchy / morning·golden 氛围光 / 循环动画引擎） |
| [examples/scenes/desk_workspace.sculta](examples/scenes/desk_workspace.sculta) | 18 部件实测示例（`examples/scenes/desk_workspace_gpu.png` 为 GPU 成片） |
| [SKILL.md](SKILL.md) · [AGENTS.md](AGENTS.md) · [llms.txt](llms.txt) | Agent 接入与语言速查 |
| [docs/reference/apis.md](docs/reference/apis.md) · [cli.md](docs/reference/cli.md) · [language-and-formats.md](docs/reference/language-and-formats.md) | MCP / JS / HTTP / CLI / 格式契约 |
| [UPSTREAM.md](UPSTREAM.md) · [docs/FORK_CHANGES.md](docs/FORK_CHANGES.md) · [ATTRIBUTION.md](ATTRIBUTION.md) | 上游跟踪、改动记录、来源与署名 |

---

## 上游、署名与许可

- **上游**：[wrong-nebula/sculta](https://github.com/wrong-nebula/sculta)（GPL-3.0-or-later），基线提交 `bdf8553`（2026-12-15）；本仓库保留完整 Git 历史、上游标签 `v0.4.1`–`v0.4.7` 与全部版权/许可声明。
- **本仓库新增**（详见 [docs/FORK_CHANGES.md](docs/FORK_CHANGES.md)）：一键场景管线与 GPU 质感档、场景构建手册与示例、上游自动巡检（[.github/workflows/upstream-watch.yml](.github/workflows/upstream-watch.yml)）、以及若干社区 issue 驱动的安全与测试修复（serde_json 安全升级、`--root` 文档、actions SHA 固定、WASM rings 回归等）。所有修改同样以 **GPL-3.0-or-later** 发布。
- **同步上游**：`GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --check|--merge|--push`；上游仅接受 issue（PR 关闭）。上游 #362 正讨论重新许可，在此之前本仓库保持 GPL-3.0-or-later。
- **License**：[GPL-3.0-or-later](LICENSE)。

<p align="center"><sub>Built for agents that model. Powered by Sculta (GPL-3.0-or-later). • <a href="https://github.com/hhxpoint/3d-agent">hhxpoint/3d-agent</a></sub></p>
