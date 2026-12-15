# Fork Changes / 本仓库相对上游的改动

上游基线：`wrong-nebula/sculta` @ `bdf85539a2b458ba50e2acd92ec8a15d3bbc048b`（2026-12-15，`0.4.8-dev`，紧接 tag `v0.4.7`）。
所有改动同样以 **GPL-3.0-or-later** 发布。每条改动尽量对应一个上游 issue 或可复现问题。

## 2026-12-15

### 仓库建设与来源署名

- 从上游完整克隆（含全部历史与 tags `v0.4.1`…`v0.4.7`）并推送至 `hhxpoint/3d-agent`。
- 新增 [ATTRIBUTION.md](../ATTRIBUTION.md)：上游来源、初始提交、GPL-3.0-or-later、修改声明（GPL-3.0 §5(a)）。
- 在 [README.md](../README.md) 顶部增加下游仓库说明，保留上游原有内容。
- 新增 [UPSTREAM.md](../UPSTREAM.md)、[.github/upstream-state.json](../.github/upstream-state.json)、[scripts/sync-upstream.sh](../scripts/sync-upstream.sh)、[.github/workflows/upstream-watch.yml](../.github/workflows/upstream-watch.yml)：手动同步脚本 + 每周自动巡检上游并开 issue。
- 新增 `scripts/3d-agent.sh` / `scripts/3d-agent.cmd` 包装脚本（内部二进制名仍为 `sculta`，降低上游合并冲突）。
- 说明：从上游继承的 `npm-publish.yml` / `release-*.yml` 发布流在本仓库默认不会主动发布（需要 npm 所有权与相应 secrets）；若在本仓库创建 GitHub Release，请先确认是否真的要触发它们。

### 社区反馈驱动的修复与测试

| 上游 issue | 本仓库改动 | 提交 |
|---|---|---|
| **#355**（安全加固）item 1 | `Cargo.lock`：`serde_json` 1.0.154 → **1.0.157**，修复 RUSTSEC-2026-0649 / 0650（解析不可信 `Value` 栈溢出）/ 0659；`sculta-mcp`、`sculta-server` 都会解析请求体 | `6d45480` |
| **#355** item 2 | 在 README / AGENTS.md / SKILL.md / docs/agent-setup.md 的推荐 MCP 配置里加入 `--root <project dir>`，并说明 `SCULTA_MCP_ROOT`、可重复性与“不带 `--root` 时可读写任意路径” | `f53edb1` |
| **#762**（单 tuple `at=` 被忽略） | 跟帖确认在 `main` 已不重现；新增位置敏感的回归测试 `crates/sculta-lang/tests/bool_at_single_tuple.rs`：边缘缺口、6 个径向孔 + 中心孔（genus 7）、`add` 位移与 bbox（而原报告仅看体积/genus 无法区分） | `86c28e4` |
| **#758**（WASM 显式 rings 回归） | `tests/npm_smoke.mjs` 增加 `sphere(1, segs=6, rings=4)`（20 v / 24 f）与 `torus(2, 0.5, segs=6, rings=4)`（24 v / 24 f）的 watertight/流形断言 | `d22739d` |
| **#274**（npm provenance） | `.github/workflows/npm-publish.yml`：`npm publish "$TARBALL" --provenance --access public`（`id-token: write` 已具备） | `79f6050` |
| **#355** item 3 | 所有 workflow 的第三方 actions 钉到 commit SHA（`actions/checkout`、`setup-node`、`Swatinem/rust-cache`、`astral-sh/setup-uv`、`upload-artifact`、`download-artifact`、`dtolnay/rust-toolchain`、`softprops/action-gh-release`），保留 `# vN` 注释；SHA 通过 GitHub API 解析 tag 得到 | `62d8b9b` |

### 验证记录（2026-12-15，Windows x64，rustc 1.100.1 / cargo 1.100.1）

- `cargo clippy --locked --workspace --all-targets --all-features -- -D warnings`：通过（含新增测试文件与 serde_json 1.0.157）。
- `cargo test --locked --release -p sculta-lang --test bool_at_single_tuple`：3 passed（`cut` 单 tuple 与 list 形式等价、六径向孔 genus=7、`add` 位移 bbox 正确）。
- `cargo build --locked --release`：通过；Windows 实测 `sculta.exe` 4,644,864 B、`sculta-mcp.exe` 4,682,752 B。说明 README 的 `~1.7–1.8 MB` 是早期基线（与上游 #191 一致，本仓库暂不改口径，已在"已知未做"记录）。
- `./target/release/sculta-mcp.exe --root <dir>`：正常返回 initialize + 4 个工具；`--root` 指向不存在目录时报 `ERR: --root '...' is not a folder` 并退出（与文档一致）。
- `tests/npm_smoke.mjs`（Node 20，Windows，使用仓库内已提交的 `wasm/sculta.wasm`）：新增的 rings 断言（sphere 20 v/24 f、torus 24 v/24 f、watertight）通过；测试随后在末尾"符号链接逃逸"用例处因 Windows 非管理员 `EPERM` 中断（环境限制，非本次改动；Linux CI 的 `npm test` 覆盖）。
- `scripts/sync-upstream.sh --check`：通过（报告 `up to date: upstream/main is bdf85539...`）。
- GitHub Actions CI（`hhxpoint/3d-agent`，run 49466090686，commit `62d8b9b`）：**success** —— Clippy、Rust workspace test suite、WASM & npm smoke（含新增 rings 断言）、Local path guard、OpenCASCADE STEP 验证全部通过；pinned actions 全部正常执行。
- `Upstream Watch` 手动 `workflow_dispatch` 测试（run 49465915192）：**success**，日志确认 `Up to date.`。

### 文档与示例（场景建模工作流）

- 新增 [docs/3D-AGENT_GUIDE.md](3D-AGENT_GUIDE.md)：中文场景构建手册——CLI 速查、MCP 4 工具与参数、`--root` 配置、建模→校验→渲染→导出标准流程、Sculta-Pipe 速查、实测常见坑、上游同步命令。
- 新增 [examples/scenes/desk_workspace.sculta](../examples/scenes/desk_workspace.sculta)（18 部件桌面场景：bevel/shell/arc_tube/cone/icosphere/emissive 材质）+ 预览 `examples/scenes/desk_workspace.png`；`eval --strict --scene --critique` 输出 `OK parts=18` 且 critique 0 警告（约 33ms）。
- README 顶部链接该手册。

### 真 GPU 修复 + 氛围光 2.0 + 动画成片实测

- **发现并修复「GPU 假加速」**：本机（RTX 4060 Laptop 8GB，驱动 572.70）上 Blender 5.3.1 的 Cycles 日志提示 `CUDA driver version 580 or above is required` 并静默退回 CPU（GPU 利用率 0%，32 spp / 1600×900 需 163 s）。改用 **Blender 4.2.9 LTS 便携版**（兼容 572 驱动）后 `Path tracing on: NVIDIA GeForce RTX 4060 Laptop GPU (OptiX)`，同参数 **8.8 s**；hero 128 spp / 1600×900（107 部件）**11.9 s**。
  - `scripts/scene_pipeline.py` 新增 `_pick_blender()`：根据 `nvidia-smi` 驱动主版本选择（<580 优先 `blender-4.*`，否则取最新）；`scripts/render-gpu.sh` 同步。
  - `scripts/render_gpu_blender.py` 的 `setup_bloom` 兼容 Blender 4.2（legacy `scene.node_tree` Glare BLOOM）与 5.x（compositor node group）。
- **氛围光 2.0**（`--mood morning|golden`）：
  - 修正世界背景渐变：`Generated.Z` 经 Map Range 映射后再进 ColorRamp，并用 `Light Path → Is Camera Ray` 把「相机看到的天空渐变」与「环境照明色」分离（阴影更立体）。
  - `morning`：蓝天渐变背景 + 暖晨光太阳（`AgX - Punchy`）；`golden`：橙色黄昏天空渐变 + 低角度金色太阳。`studio` 保留冷灰蓝背景。
  - 地面色改为与草坪一致的线性色（0.10,0.34,0.07）；`--elevation 8 --lens 45` 低俯角机位才能把天空/地平线纳入画面（默认 26° 俯视只能看到地面）。
- **成片实测（真 OptiX，Blender 4.2.9，RTX 4060 Laptop）**：
  - `tom_sawyer_fence`（107 部件，morning）：hero 1600×900 / 128 spp **11.9 s**；24 帧 896×504 GIF **87.4 s**（含合成 3.3 MB）；整管线 **115.5 s**。`--zoom 0.58 --lens 45 --elevation 8 --exposure 0.25`。
  - `boston_ivy_wall`（93 部件，golden）：hero **12.5 s**；GIF **82.0 s**（3.5 MB）；整管线 **110.7 s**。`--zoom 0.72 --lens 45 --elevation 8 --target 0.0,0.5,1.15 --exposure 0.20`。
  - README 画廊、`assets/readme/{tom_sawyer_fence.gif,boston_ivy_wall.gif,demo_tom_sawyer.png,demo_boston_ivy.png,showcase_demos.png}`、`scenes/DEMO_SPEC.md`、`scenes/README.md`、两份 `brief.md`、`docs/3D-AGENT_GUIDE.md` 同步为最终机位与实测数据。

### Demo 升级 v2：氛围光 + 自然细节 + 循环动图 + 展示规范

- 渲染器 `scripts/render_gpu_blender.py`：
  - 新增 `--mood studio|morning|golden` 光照/天空/Bloom 预设（太阳光 + 渐变天空 + 冷色填充 + 方向性软阴影，`morning` 晨光 / `golden` 黄金时刻）；`studio` 保留原影棚三点光。
  - 新增动画模式 `--anim FILE --seq-dir DIR [--frames/--fps]`：`camera.{sway_deg,orbit_deg,speed}` 运镜；`sway`（植被绕自身 bbox 中心轻摆，轴可选）；`rotate`（绕显式 `pivot` 旋转，如蝴蝶双翅反向振翅）；`float`（整组部件正弦漂浮）。全部整周期 `sin/cos` → 首尾无缝循环；单进程连渲多帧。
- 管线 `scripts/scene_pipeline.py`：新增 `--mood`、`--animate`、`--anim-file/--anim-frames/--anim-fps/--anim-width/--anim-height/--anim-samples/--anim-quality/--anim-mood`、`--gif-width`；动画帧经 Pillow 合成 `out/demo.gif`，`manifest.json`/`summary.md`/`anim.log` 记录动图信息；`scenes/<slug>/scene.sculta` 默认输出 `scenes/<slug>/out/`、默认名取 slug（`scenes/*/out/` 已 gitignore）。
- 新增 **`scenes/DEMO_SPEC.md`（Demo 展示规范）**：必须交付 `out/demo.gif` 循环动图（≥20 帧 · 800–960px · 10–12 fps）；户外场景必须 `--mood morning|golden`；自然细节 ≥10 件、人物服化道细节、提示词自优化、README 必须用 GIF 展示（禁止单静图）；参考标杆 `hhxpoint/awesome-gpt-6.3astra`。
- 两个 Demo 重做升级：
  - `tom_sawyer_fence`：51 → **107 个部件**（14 块独立木板栅栏 + 2 块新刷白灰、14 叶团树冠、15 草丛、13 野花/花球、灌木、4 落叶、3 卵石、红帽带/口袋/黄铜纽扣/额前卷发/苹果绿叶、本后脑短发、蝴蝶 ×2）；`--mood morning`，新增 `anim.json`（相机轻摆 + 草花/树冠/风筝尾巴摇曳 + 蝴蝶振翅漂浮），重渲 hero + 24 帧 GIF。
  - `boston_ivy_wall`：56 → **93 个部件**（窗台花箱 + 5 色花、15 草丛、5 花球、灌木、4 片心形落叶、蝴蝶 ×2）；`--mood golden`，新增 `anim.json`（28 片叶绕墙面法线轻颤 + 花箱/花草摇曳 + 蝴蝶 + 相机轻摆），重渲 hero + 24 帧 GIF。
- README「Demo 画廊」改为 **GIF 动图卡片**（+ 静帧总览与 hero 链接），`assets/readme/{tom_sawyer_fence.gif,boston_ivy_wall.gif}`；`scenes/README.md`、`docs/3D-AGENT_GUIDE.md` 同步更新。

### Demo 场景（提示词 → 建模 → 校验 → GPU 终图）

- 新增 `scenes/tom_sawyer_fence/`（`brief.md` + `scene.sculta`）：Mark Twain《汤姆·索亚历险记》第 2 章“周末刷栅栏”——**51 个命名部件**：汤姆（草帽 + 蓝背带裤 + 米白衬衫 + 蓝眼睛 + 光脚）坐木箱吃红苹果、本·罗杰斯（红衬衫 + 旧平底帽 + 棕靴）举长柄刷把嫩白灰刷上新木板（半刷白篱笆 + 新刷白块）、红黄拼色风筝与尾巴、6 颗彩色弹珠、蓝玻璃片、铜把手、铁皮小兵、白灰桶、大树、草坪/人行道、花球。strict 全水密、lint clean，eval ≈ 0.15 s；hero：`--zoom 0.46 --target=-0.15,1.05,1.12 --exposure=-0.30`（RTX 4060 OptiX · 128 spp · 1600×900，约 3 分钟）。
- 新增 `scenes/boston_ivy_wall/`（`brief.md` + `scene.sculta`）：叶圣陶《爬山虎的脚》夏日小院墙——**56 个命名部件**：米白灰泥墙 + 赤陶瓦帽 + 木窗蓝玻璃 + 木门铜把手 + 石板小径 + 花盆花球；28 片心形叶尖朝下的爬山虎叶（嫩红 → 嫩绿 → 深绿分层）；两处“脚”特写：像蜗牛触角的 6 根嫩红细丝 + 小圆片巴墙，以及触墙后变灰的老脚；攀爬嫩茎、草坪花球。strict 全水密、lint clean，eval ≈ 0.1 s；hero：`--zoom 0.64 --target 0.0,0.5,1.30 --exposure=-0.35`（RTX 4060 OptiX · 128 spp · 1600×900，实测 177.5 s）。
- 管线新增相机微调：`render_gpu_blender.py` / `scene_pipeline.py` 支持 `--zoom`（距离倍率）、`--target x,y,z`（看向点）、`--exposure EV`（负值请写 `--target=-0.15,...`）；`scene.sculta` 默认输出目录改为 `scenes/<slug>/out/`（已加入 `.gitignore`），默认名用目录 slug。
- README 新增「Demo 画廊」板块 + `assets/readme/showcase_demos.png`（双 Demo 合成图）+ `demo_tom_sawyer.png` / `demo_boston_ivy.png` 成片；`scenes/README.md` 更新示例清单。

### 仓库主页升级（图文并茂）

- 重写根 `README.md` 为 3d-agent 专属门面：`banner.svg` 横幅 + 徽章、**独特思考（CPU 快通道 vs GPU 质感通道）**、`pipeline.svg` 管线图、`showcase_compare.png` 同场景实拍对比、preset 表、输出树、快速开始与 MCP 接入、文档地图、上游署名与许可。
- 新增 `assets/readme/`：`banner.svg`、`pipeline.svg`、`showcase_compare.png`、`cpu_preview.png`（768px）、`gpu_hero.png`（1600×900 hero 成片）。
- 上游原始 README 存档为 `docs/upstream-README.md`（来自 `upstream/main`），并在 README 中声明来源与链接。
- `examples/scenes/desk_workspace.png` 更新为 768px CPU 预览；仓库 About 描述与 topics 同步更新。

### 一键场景管线（CPU 快速迭代 + GPU 质感定稿）

- 新增 `scripts/scene_pipeline.py` + `scripts/scene.sh` / `scripts/scene.cmd`：一条命令完成 strict eval + critique → CPU 预览/蓝图/GLB（可加 STEP）→ 可选 Blender GPU 终图 → 输出 `manifest.json` + `summary.md` + 日志。
- 三档 preset：`fast`（纯 CPU，~0.2 s）、`standard`（GPU auto，96 spp，1280×720）、`hero`（GPU auto，128 spp，1600×900，Bloom + AgX Medium High Contrast + 渐变环境/柔光）；单项参数可覆盖；`--strict-lint` 可强制 0 lint 警告才出终图。
- 升级 `scripts/render_gpu_blender.py`：`--quality draft|standard|hero`、`--bloom/--no-bloom`（Blender 5.3 compositor node group）、世界渐变光、AgX look、自适应采样、`--dof/--fstop`；实测本机 RTX 4060 Laptop OptiX：hero（128 spp / 1600×900）**137.9 s**；示例更新 `examples/scenes/desk_workspace_gpu.png`。
- 新增 `scenes/README.md`：场景目录约定（`brief.md` + `scene.sculta` + `out/`）；`scripts/scene.sh <slug>` 支持直接写 slug。

### GPU 渲染通道与性能实测

- 新增 `scripts/render_gpu_blender.py` + `scripts/render-gpu.sh`：把 3d-agent 导出的 `.glb` 交给本机 Blender Cycles（**OPTIX → CUDA → CPU 回退**）做最终渲染；自动按包围盒摆相机、三点面光、地面、降噪；打印实际使用的 GPU 设备；支持 `--samples/--width/--height/--azimuth/--elevation/--lens/--transparent/--no-ground/--exposure`。
- 实测（RTX 4060 Laptop 8GB，驱动 572.70，Blender 5.3.1 便携版）：`desk_workspace.glb` 960×600、64 spp ≈ 30s，日志 `Cycles device(s): NVIDIA GeForce RTX 4060 Laptop GPU (OPTIX)`；示例输出 `examples/scenes/desk_workspace_gpu.png`。
- 性能实测（Windows x64，本机）：18 部件桌面场景 `eval --strict --scene`（GLB+PNG+SVG）整进程约 **196 ms / 峰值 RSS 10.7 MB**；单独 `render` 约 215 ms 冷启动 / 9.1 MB；简单法兰 `eval` 约 92 ms / 6.0 MB。`sculta.exe` 导入表只有 `KERNEL32 / ntdll / VCRUNTIME140 / api-ms-win-crt-* / bcryptprimitives`，**无 CUDA/Vulkan/OpenGL 依赖** → 建模与内置预览均为纯 CPU（布尔仅 ≥8000 三角形时多开 1 个线程）。
- 说明：Blender 是可选的外部渲染后端，不随仓库分发；GPU 只加速最终渲染，不加速网格布尔建模。

### 已知未做（保留给后续迭代，避免大改）

- 上游 **#191**：README `~1.7–1.8 MB`、`<800 tokens` 等预算与实际产物漂移，文档存在多个 token 数字；需要先决定新预算并在 CI 跑 `tests/e2e` 预算测试。
- 上游 **#357**：`Scene` 体积增长后可能触发 `clippy::large_enum_variant`（当前 main + rustc 1.100.1 未触发）；如触发可把 `LoadedCadInput::Scene` / `LoadedGeometry::Scene` 装箱（公开 API 变更）。
- 上游 **#362**：重新许可讨论；本仓库在结论前保持 GPL-3.0-or-later。
- 上游其它开放 issue（如 #146 bevel `segs>1` 静默降级、#196 大网格 MCP 限制、#682 STEP import 异常分配）尚未逐项处理；后续按“先复现 → 加测试 → 小补丁”的方式推进。
