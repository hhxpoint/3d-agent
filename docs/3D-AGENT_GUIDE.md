# 3d-agent 场景构建手册（接口 / MCP / 流程）

> 本仓库 `hhxpoint/3d-agent` 是 [wrong-nebula/sculta](https://github.com/wrong-nebula/sculta) 的 GPL-3.0-or-later 下游副本。
> 仓库名是 `3d-agent`；内部命令仍是 `sculta` / `sculta-mcp`（npm 包 `sculta-3d`），以便持续合并上游更新。
> 上游基线：`bdf8553`（2026-12-15）。来源与署名见 [ATTRIBUTION.md](../ATTRIBUTION.md)，改动见 [FORK_CHANGES.md](FORK_CHANGES.md)，上游同步见 [UPSTREAM.md](../UPSTREAM.md)。

本文是**给 AI Agent 和人共用的"建场景画面"操作手册**：目标是你只说一句"建一个 XX 场景/画面"，就能按这里的接口直接建模、校验、渲染、导出、迭代。

---

## 1. 最快上手

```bash
# 已经构建好的本机二进制（Windows）
./target/release/sculta.exe --version
./target/release/sculta-mcp.exe --version

# 包装命令（等价于 sculta）
bash scripts/3d-agent.sh --version

# 重新构建
cargo build --locked --release
```

| 资产 | 位置 |
|---|---|
| 原生 CLI | `target/release/sculta`（Windows: `sculta.exe`） |
| 原生 MCP | `target/release/sculta-mcp`（Windows: `sculta-mcp.exe`） |
| npm WASM（免安装） | `npx -y sculta-3d ...`（包内 `wasm/sculta.wasm`） |
| 语言与格式参考 | [docs/reference/language-and-formats.md](reference/language-and-formats.md)、`sculta spec`（约 485 token） |
| CLI 参考 | [docs/reference/cli.md](reference/cli.md) |
| MCP / HTTP / JS API | [docs/reference/apis.md](reference/apis.md) |
| Agent 接入说明 | [AGENTS.md](../AGENTS.md)、[SKILL.md](../SKILL.md)、[llms.txt](../llms.txt) |
| 教程/示例 | [docs/tutorials/first-part.md](tutorials/first-part.md)、[examples/scenes/desk_workspace.sculta](../examples/scenes/desk_workspace.sculta) |

---

## 2. CLI 接口速查

```bash
# 查看精简语言规范（~485 tokens）与 GBNF 约束解码语法
sculta spec
sculta spec --topic deform     # 还有 curves / uv / remesh / scene
sculta spec --gbnf

# 事务式求值：strict 默认开启；失败/非流形会回滚且不写输出
sculta eval --strict script.sculta
cat script.sculta | sculta eval --strict --json

# 多部件场景：一定要加 --scene，否则只导出/渲染最后一个部件
sculta eval --strict --scene \
  --out scene.glb --render preview.png --draw blueprint.svg scene.sculta

# 指定渲染视角（默认 quad 四视图）
sculta eval --strict --scene --render preview.png --view iso scene.sculta

# 独立渲染 / 蓝图 / 检查 / lint
sculta render --out preview.png script.sculta
sculta draw --out blueprint.svg script.sculta
sculta inspect part.stl
sculta lint --json script.sculta
```

要点：
- **`--strict`**：拒绝非流形、开放边界、法线翻转、NaN、零体积；还会拒绝"布尔需要移动刀具才近似成功"的情况（`SCULTA_BOOLEAN_APPROXIMATE`，退出码 3），并回滚。
- **`--scene`**：把脚本里所有命名部件（`name = ...`，不含 `_` 开头的局部临时网格）一起导出/渲染；支持 `.glb/.obj/.3mf/.stl/.step/.png/.svg`。
- **单位**：默认米；脚本开头写 `units("mm")`（或 `--unit mm`）建模更符合 3D 打印/CAD 习惯。
- **导出格式**：`.glb`（glTF 2.0，PBR 材质+UV）、`.step`（解析 B-Rep AP214）、`.3mf`、`.stl`、`.obj`、`.svg`（带尺寸蓝图）、`.png`（内置零 GPU 工作室渲染，约 3ms）、`.blend`（需要本机 Blender 桥）。

---

## 3. MCP 接口（4 个工具）

### 配置（推荐带 `--root`）

```json
{
  "mcpServers": {
    "sculta": {
      "command": "D:/qoder/2026-12-15/2822742b/3d-agent/target/release/sculta-mcp.exe",
      "args": ["--root", "<你的项目目录>"]
    }
  }
}
```

- 免安装版：`"command": "npx", "args": ["-y", "-p", "sculta-3d", "sculta-mcp", "--root", "<project dir>"]`
- `--root DIR` 可重复，或设环境变量 `SCULTA_MCP_ROOT=DIR1:DIR2`（Windows 用 `;` 分隔）；目录必须存在；`load()`/`import()`、`eval(out=[])`、`export` 都只能读写 root 内路径。**不传 `--root` 时可读写任意用户路径**（上游 #355）。
- 传输：stdin/stdout 换行分隔 JSON-RPC 2.0；协议版本 `2024-11-05`；支持 `initialize` / `ping` / `tools/list` / `tools/call`。

### 4 个工具

| 工具 | 参数 | 说明 |
|---|---|---|
| `eval` | `{ code, strict?=true, out?: string[], part?, scene?, size?, view? }` | 事务式执行 Sculta-Pipe；标量变量跨调用保留；`_` 开头的网格变量只在脚本内有效；`out` 可在同一次调用里导出/渲染（`.png` 会内联返回图像）；`scene: true` 包含全部命名部件 |
| `inspect` | `{ topic?, part?, lint? }` | 不带参数：场景摘要 + 不变量 + tags；`part: "name"`：单部件几何特征（平面/孔/凸台/壁厚/对称等）；`lint: true`：手工感 lint + 接触图（INTERSECTING / CONTACT / NEAR_GAP / DISJOINT）；`topic`：`deform/curves/uv/normals/remesh/scene` 的渐进规范（省 token） |
| `tx` | `{ action: "checkpoint"\|"rollback"\|"undo"\|"reset", tag? }` | O(1) 快照（几何 + 标量 + 单位）；探索性改动前才需要 checkpoint |
| `export` | `{ path?, paths?, part?, scene?, size?, view? }` | 导出 `.glb/.step/.3mf/.stl/.obj/.svg/.png/.blend`；`paths` 批量；`scene: true` 导出全部部件；`size` 默认 512，`view` 默认 `quad` |

### 推荐调用循环（省 token）

1. 一次 `eval({ code, strict: true, out: ["preview.png", "scene.glb"], scene: true, view: "iso" })` 完成 **建模 + 校验 + 渲染 + 导出**（融合 1 轮）。
2. 看返回的 `diff`：每个部件必须 `WT=ok NM=0 B=0`；检查 `bbox/size/vol/g`。
3. 需要细节时 `inspect({ part: "mug" })`；要查问题用 `inspect({ lint: true })`（干净的模型 0 额外 token）。
4. 探索性改动前 `tx({ action: "checkpoint", tag: "v1" })`；不满意 `rollback` / `undo`。
5. 若返回 `sync:` 提示 render/export 过期，重新 `export` 后再交付。

快速自检（不经 IDE）：

```bash
printf '%s\n%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  | ./target/release/sculta-mcp.exe --root .
```

---

## 4. 一键场景管线（推荐入口：`scripts/scene.sh`）

设计原则：**CPU 负责快（毫秒级建模/校验/预览），GPU 只在定稿时做质感精修**——快速迭代不占显卡，最终成品用 4060 OptiX/CUDA 出高质感图。

```bash
# 迭代：纯 CPU，~0.2s 出 preview / blueprint / glb / step
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset fast

# 定稿（默认 standard）：CPU 校验 + GPU（OptiX/CUDA）终图
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset standard
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset hero        # 128 spp / 1600x900 / bloom / 影棚光
bash scripts/scene.sh scenes/<slug>/scene.sculta --preset hero --samples 256 --width 1920 --height 1080
```

| preset | GPU | samples | 分辨率 | 渲染质量 | 实测（本机 RTX 4060 Laptop） |
|---|---|---|---|---|---|
| `fast` | 关 | - | - | - | 整管线 ~0.2 s（eval ~10–40 ms） |
| `standard` | auto | 96 | 1280×720 | standard（bloom + AgX M-H contrast） | 约 40–70 s |
| `hero` | auto | 128 | 1600×900 | hero（AgX Punchy/氛围光/bloom/更深反弹） | **约 12 s**（107 部件实测 11.9 s；需真 OptiX） |
| `hero --animate` | auto | hero + 24 帧 896×504 | 定稿 + 循环 GIF | **约 115 s**（hero 12 s + GIF 87 s） |

- GPU 模式：`--gpu auto`（默认，找到 Blender 就用 OptiX→CUDA→CPU 回退）/ `off` / `optix` / `cuda` / `cpu`；`--samples / --width / --height / --azimuth / --elevation / --lens / --zoom / --target / --exposure / --no-bloom / --transparent / --no-ground / --dof / --mood` 可覆盖 preset。
- **氛围光**：`--mood studio|morning|golden`（影棚 / 夏日晨光太阳 / 黄金时刻暖阳；后两者为太阳 + 天空渐变 + 柔光补光，户外场景必须使用，见 [scenes/DEMO_SPEC.md](../scenes/DEMO_SPEC.md)）。
- **动图（Demo 必选）**：`--animate` 在 `<scene 目录>/anim.json` 驱动下渲染无缝循环帧并合成 `out/demo.gif`（`--anim-frames/--anim-fps/--anim-width/--anim-height/--anim-samples/--anim-quality/--anim-mood`）。`anim.json` 支持 `camera.{sway_deg,orbit_deg,speed}`、`sway`（植被绕自身中心轻摆）、`rotate`（蝴蝶振翅等绕 pivot 旋转）、`float`（漂浮）。规范与质量门槛见 [scenes/DEMO_SPEC.md](../scenes/DEMO_SPEC.md)。
- 输出（默认 `<scene 目录>/out/<name>/`，可用 `--out-dir` 指定）：
  - `demo.gif`（无缝循环动图，`--animate` 时生成；README 主展示）
  - `hero.png`（GPU 终图；无 GPU 时回退为 preview）
  - `preview.png`（CPU 四视图预览）
  - `blueprint.svg`（带尺寸三视图蓝图）
  - `scene.glb` + `--formats glb,step` 等（同一次 eval 导出）
  - `manifest.json`（机器可读：状态/部件/lint/耗时/GPU 设备/动画信息/所有输出路径）
  - `summary.md`（人读摘要）、`eval.log`、`eval.json`、`gpu.log`、`anim.log`、`anim_frames/`
- 退出码：eval 失败透传 sculta（1/2/3）；`--strict-lint` 有警告则退出 1 且跳过 GPU；显式 `--gpu` 失败退出 1。
- 场景目录约定：`scenes/<slug>/` 放 `brief.md`（优化后的提示词 + 依据）+ `scene.sculta` + `anim.json`，输出在 `out/`（`scenes/<slug>/out/` 已 gitignore，成片精选到 `assets/readme/`）。
- Agent 工作流（**写进规范**）：收到"生成一个 XX 场景"→ 先按 [scenes/DEMO_SPEC.md](../scenes/DEMO_SPEC.md) 自行细化提示词（时间/光向/色彩/环境层次/角色细节/动效）写入 `brief.md` → 建模 `scene.sculta` → `scene.sh <slug> --preset fast` 秒级清到 0 lint → draft 目视检查 → `scene.sh <slug> --preset hero --mood ... --animate` 同时产出 `hero.png` + `demo.gif` → README 画廊以 **GIF 动图**呈现（禁止只放单张静图）。

---

## 5. "建一个场景画面"的标准流程

1. **拆部件**：列出场景里独立的固体（每个固体 = 一个命名部件，如 `desk_top`、`mug`、`lamp`）。不要为了渲染把不同物体 `add()` 合并。
2. **定单位与坐标**：Z 轴向上；默认米，写 `units("mm")` 则全场景 mm。先定"地面 z=0 / 桌面 z=0.76"这类基准面。
3. **参数化建模**：用标量 + `def` 宏 + 列表推导式；用语义选择器（`vertical`、`top_rim`、`top`、`sides`、`outer_rim`、`sharp`、`all`），**不要用顶点/边整数索引**。
4. **摆放**：`at=(x,y,z)`、`z0=Z`、`move/rot/scale`、`on(base)`、`align(axis, min|center|max, val)`；旋转先 `rot` 再 `move`。
5. **布尔**：多孔用批量 `cut(cyl(r,h), at=[(...), ...])`；刀具要穿过目标（如切 0.4 厚板用 1.0 高圆柱）；`add()` 拼接时让两实体略微重叠（0.02 单位），不要零厚度相切。
6. **材质**：`mat("name", color=(r,g,b[,a]), metallic=, roughness=, emissive=(r,g,b), emissive_strength=, alpha=, transmission=, ior=, double_sided=)`；颜色是显示 sRGB。
7. **一次求值 + 预览 + 导出**：

   ```bash
   sculta eval --strict --scene --critique \
     --out out/scene.glb --render out/preview.png --draw out/blueprint.svg scene.sculta
   ```

   MCP 等价：`eval({ code, strict: true, scene: true, out: ["out/preview.png", "out/scene.glb"] })`。
8. **清 lint**：`--critique` / `inspect({lint:true})` 尽量做到 0 warning（常见：`THIN_WALL` 太薄、`EXTREME_ASPECT` 太扁长、`PART_INTERSECTION` 部件穿插、`FLOATING_SHELL` 单部件多个分离壳、`NEAR_GAP` 缝隙过小）。
9. **只把 `_` 临时体留在局部**（`_cutter = ...`），最终场景只导出命名部件；不需要的用 `del("name")`。

### 完整范例（仓库内已跑通）

`examples/scenes/desk_workspace.sculta`：18 个部件（桌面 + 4 桌腿 + 显示器 4 件 + 键盘/鼠标 + 马克杯 + 3 本书 + 台灯 + 花盆/植物），含 bevel、shell、arc_tube、icosphere、cone、批量材质、发光材质。渲染预览：`examples/scenes/desk_workspace.png`。

```bash
./target/release/sculta.exe eval --strict --scene --critique \
  --out examples/scenes/out/desk_workspace.glb \
  --render examples/scenes/out/desk_workspace.png \
  --draw examples/scenes/out/desk_workspace.svg \
  examples/scenes/desk_workspace.sculta
# 输出: OK [~33ms] parts=18，critique 无警告
```

---

## 6. Sculta-Pipe 速查

- **语法**：`name = expr | op | op`（支持多行 `|`）；改名要写回：`plate = plate | cut(tool)`；`#` 注释；`//` 整除。
- **参数化**：标量（跨 MCP eval 保留）、`def f(a, b=1) = expr`、`[expr for i in range(n)]`、列表即并集（`union([a,b])` / `plate | cut(_holes)`）、`_tmp` 局部、`del("name")`。
- **数学**：`+ - * / % sqrt sin cos tan asin acos atan atan2 abs pi floor ceil round min max clamp pow rand(i, seed)`。
- **图元**：`box(sx,sy,sz)`、`cyl(r,h,segs=32,axis=z)`、`cone(r0,r1,h)`、`sphere(r,segs=32,rings=)`、`icosphere(r,subdiv=1)`、`torus(R,r,segs=32,rings=)`、`pipe(ro,ri,h)`、`gear(teeth,module,h,bore)`、`extrude2d(points,z0,z1,holes=)`、`revolve(profile,segs)`、`loft(sections,segs)`、`thread(r0,r1,pitch,turns)`、`arc_tube(center,rx,rz,start,end,r)`、`tube(points,r)`、`sheet(grid,t)`、`text3d("TEXT",height,depth)`、`load("file.glb|obj|stl")`。
- **常用 kwarg**：`at=(x,y,z)` 或 `at=[...]`（批量）、`z0=Z`、`rot=(rx,ry,rz)`。
- **布尔**：`add(b, at=)`、`cut(b, at=)`、`intersect(b)`；单 tuple `at=(x,y,z)` 与 `at=[(x,y,z)]` 等价（已有回归测试）。
- **特征操作**：`bevel(edges, w, segs=1)`、`shell(t, open_top=true)`、`subsurf(levels, crease=false)`、`extrude(faces, d)`、`inset(faces, amt, depth)`、`mirror(x|y|z)`、`pattern_linear(n, step=)` / `array`、`pattern_radial(n, r=)` / `radial`、`decimate(ratio=)`。
- **变换/关系**：`move(x,y,z)`、`rot(rx,ry,rz)`、`scale(sx,sy,sz)`、`on(base)`、`align(axis,min|center|max,val)`、`align_z0(z)`。
- **查询**：`section(part, z)`（2D 截面 loops/area/perimeter）、`clearance(a, b)`（精确最小 3D 距离）。
- **高级主题**（`sculta spec --topic <name>` 或 MCP `inspect({topic})`）：`deform`（solidify/bend/twist/taper/curve/lattice）、`curves`（bezier/nurbs/sweep）、`uv`（smooth/flat/unwrap/tangents/vcolor）、`remesh`（remesh/bisect）、`scene`（group/pivot/inst 共享网格）。
- 完整内容见 [SKILL.md](../SKILL.md) 与 [docs/reference/language-and-formats.md](reference/language-and-formats.md)。

---

## 7. 常见坑（实测）

| 症状 | 原因/处理 |
|---|---|
| 导出的只有最后一个部件 | 多部件脚本忘加 `--scene` / `scene: true` |
| 布尔后模型悄悄不对（无报错） | 孔位/布尔尽量用**位置敏感**验证（bbox、体积、`section`、渲染），不要只看 `g` 和体积（单通孔在任何位置体积都相同） |
| 严格模式报 `SCULTA_BOOLEAN_APPROXIMATE` | 布尔依赖移动刀具才成功；改刀具尺寸/位置让布尔精确，或非严格模式检查后回滚重做 |
| `THIN_WALL` / `EXTREME_ASPECT` lint | 屏幕/面板等别做成 0.004 薄片：改成 0.02 厚并留 1–2mm 间隙（示例场景就是这样修干净的） |
| `PART_INTERSECTION` | 两部件体积穿插：拉开间隙或改为布尔合并 |
| `FLOATING_SHELL` | 一个部件里放了多个不相连的壳（如 4 条桌腿）：拆成多个命名部件 `leg_fl/...` |
| 切孔出现破面/退化 | 切割体要明显高于/宽于目标（0.4 厚板用 1.0 高圆柱）；`add` 拼接略微重叠 |
| 斜放物体位置跑偏 | 先 `rot` 后 `move`（`rot` 绕原点旋转） |
| 材质重名 | 同一 `mat("name", ...)` 多次不同参数会报警；每种颜色用独立名称（`mat("book_" + i, ...)`） |
| Windows 下 `npm test` 中途失败 | 测试末尾符号链接用例需要管理员权限（`EPERM`），Linux CI 上正常 |

---

## 8. GPU 加速渲染通道（RTX 4060 等）

- **内置预览是纯 CPU**：`sculta` / `sculta-mcp` 的二进制只依赖 `KERNEL32 / ntdll / VCRUNTIME` 等系统 DLL，没有任何 CUDA/Vulkan/OpenGL 依赖；零 GPU 工作室渲染器（SSAO-lite + PNG）约 3ms 出图，专为 Agent 快速迭代设计。实测 18 部件桌面场景 `eval --strict --scene` 含 GLB+PNG+SVG 导出整进程约 0.2s、峰值内存 ~11 MB（简单模型 ~6 MB），对电脑基本没有负担。建模/布尔也走 CPU（仅大网格 ≥8000 三角形时布尔会开 2 个线程）。
- **最终质量走 GPU（OptiX/CUDA）**：把 3d-agent 导出的 `.glb` 交给本机 Blender Cycles，用显卡渲染：

  ```bash
  # 1) 3d-agent 建模 + 严格校验 + 导出（默认米；GLB 保留 PBR/发光/透明材质）
  ./target/release/sculta.exe eval --strict --scene --out out/desk.glb examples/scenes/desk_workspace.sculta

  # 2) 4060 显卡渲染（Blender Cycles，默认优先 OPTIX，其次 CUDA，再回退 CPU）
  bash scripts/render-gpu.sh --input out/desk.glb --output out/desk_gpu.png \
    --device OPTIX --samples 128 --width 1280 --height 720
  ```

  - `scripts/render_gpu_blender.py` 会自动导入 GLB、按模型包围盒摆相机和三盏面光、加地面、开启降噪，并打印实际使用的 GPU 设备（实测本机 RTX 4060 Laptop：`Cycles device(s): NVIDIA GeForce RTX 4060 Laptop GPU (OPTIX)`）。默认相机方位角 145°（与内置 `iso` 视角同侧，+X/+Y）。
  - **质感档 `--quality draft|standard|hero`**：控制反弹深度、自适应采样（hero: threshold 0.02 / min 24）、灯光柔和度、地面粗糙度与色彩管理（studio 用 `AgX - Medium High Contrast`；morning/golden 用 `AgX - Punchy`）。standard/hero 默认开启 **Bloom 辉光**（Blender 5.x 合成器 node group；4.2 LTS 自动回退 legacy Glare BLOOM）、**背景渐变 + 环境光分离**（相机看到天空渐变，照明用柔和环境色，阴影更立体）。`--no-bloom` 可关，`--dof --fstop 2.8` 可开景深。真 OptiX 下 hero（128 spp、1600×900）约 10–15 s。
  - **Blender 版本/驱动**：Blender 5.x 要求 NVIDIA 驱动 ≥ 580，否则 Cycles 会静默退回 CPU（GPU 利用率 0%、耗时放大 50×）。驱动 < 580 请用 **Blender 4.2 LTS 便携版**（脚本自动优先 `../.tools/blender-4.*`）。验证真 GPU：`gpu.log` 出现 `Path tracing on: NVIDIA GeForce RTX 4060 Laptop GPU (OptiX)`。
  - Blender 查找顺序：`$BLENDER_BIN` → `PATH` 里的 `blender` → `../.tools/blender-*/blender[.exe]`（便携版解压目录）。没有 Blender 时只影响这步 GPU 渲染与 `.blend` 导出，不影响 3d-agent 的建模/内置预览。
  - 常用参数：`--device OPTIX|CUDA|CPU`、`--quality draft|standard|hero`、`--mood studio|morning|golden`、`--samples N`、`--width/--height`、`--azimuth/--elevation`（相机方位/俯仰角）、`--lens`、`--zoom`（<1 拉近）、`--target x,y,z`（改看向点）、`--transparent`、`--no-ground`、`--no-bloom`、`--dof/--fstop`、`--no-denoise`、`--exposure EV`、`--anim FILE --seq-dir DIR [--frames/--fps]`（循环动画模式）。
  - **氛围预设 `--mood`**：`studio`（影棚三点面光）、`morning`（暖晨光太阳 + 蓝天渐变背景 + 冷色补光）、`golden`（低角度金色太阳 + 橙色天空渐变 + 冷色填充）；太阳光投出方向性阴影，是“自然氛围”的关键。户外场景机位建议 `--elevation 8 --lens 45`（低俯角才能看到天空与地平线；默认 26° 俯视只有地面）。
  - **动画模式 `--anim`**：一个 Blender 进程内循环渲染 N 帧（相机按 `camera.sway_deg` 正弦摆动或 `orbit_deg` 环绕；`sway` 植被绕自身中心轻摆；`rotate` 绕显式 pivot 旋转如蝴蝶双翅；`float` 整体漂浮），全部整周期函数 → 首尾无缝循环；管线 `--animate` 会把帧合成 `out/demo.gif`。
  - 安装 Blender 后，`sculta eval ... --out scene.blend`（`BLENDER_BIN` 或 `PATH` 里的 `blender`）的 `.blend` 导出桥也会自动可用。
  - 说明：GPU 只加速最终渲染；网格布尔等建模步骤仍然是 CPU（且不是性能瓶颈，除非超大网格）。

---

## 9. 上游跟踪与维护

```bash
# 检查上游是否有新提交（有更新退出码 1）
GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --check

# 合并上游并推送（冲突会停下）
GIT_PROXY=http://127.0.0.1:7897 bash scripts/sync-upstream.sh --merge --push
```

- 每周一自动运行 `.github/workflows/upstream-watch.yml`，上游前进时创建/更新 `upstream-sync` issue。
- 同步后跑一遍校验：`cargo clippy --locked --workspace --all-targets --all-features -- -D warnings` 与 `cargo test --locked --release -p sculta-lang --test bool_at_single_tuple`（完整命令见 [UPSTREAM.md](../UPSTREAM.md)）。
- 上游仅接受 issue（不接受 PR）；上游 #362 在讨论重新许可，本仓库在此之前保持 **GPL-3.0-or-later**，并保留全部署名与历史。
