# Demo 展示规范（3d-agent Demo Spec）

适用范围：`scenes/<slug>/` 下的所有 Demo 与 README「Demo 画廊」。  
参考标杆：`hhxpoint/awesome-gpt-6.3astra`（短动态预览 + 强氛围 + 细节丰富）。目标不是“能跑”，而是**自然、有氛围、有生命感、细节到位**。

## 1. 必须交付物（缺一不可）

| 文件 | 要求 |
|---|---|
| `brief.md` | 细化后的提示词/需求 + 原著/参考依据 + 画面设计（光氛围、色彩、细节清单、动效设计） |
| `scene.sculta` | 参数化、全命名部件；`--strict --critique` 必须全水密且 **0 lint 警告** |
| `anim.json` | 动效配置（运镜 + 植被摇曳 + 生物/道具动作） |
| `out/demo.gif` | **无缝循环动图**（≥ 20 帧，800–960px 宽，10–12 fps）；README 必须用 GIF 展示 |
| `out/hero.png` | 静态成片（1600×900，`--preset hero`，Cycles OptiX） |
| `out/preview.png` / `blueprint.svg` / `scene.glb` / `manifest.json` / `summary.md` | 管线自动产物 |
| `assets/readme/<slug>.gif`（可选 `hero.png`） | 精选后供 README 画廊引用的副本 |

> **禁止**只放一张静态图当 Demo。静态图只是补充，主页展示以**动图**为主。

## 2. 画面质量门槛（自检清单）

- **氛围**：户外/自然场景必须使用 `--mood morning|golden`（方向性阳光 + 天空渐变 + 软阴影）；禁止用默认影棚光直出；按场景调 `--exposure`，不得过曝发白或灰暗浑浊。
- **自然细节**：地面不能是一块光板——至少 ≥ 10 个自然细节部件（草丛/野花/落叶/灌木/石子/土路等）；树木/植物要有体积层次与颜色变化；画面要有近-中-远层次。
- **角色/主体**：人物必须有发型/五官/服装层次（帽带、口袋、纽扣、背带、袖口…）与手持道具，不能停留在“彩色几何体拼人”。
- **材质**：避免纯色塑料感；善用粗糙度/金属度/发光/透射/轻微色差；颜色要丰富而和谐。
- **构图**：主体占画面 1/3 以上；用 `--zoom`/`--target` 收紧取景；画面边缘不要切掉关键主体。
- **禁忌**：悬空/穿插（lint 必须 clean）、稀疏“摆件感”、巨大纯色平面、单色天空、纯白过曝。

## 3. 动效规范（`anim.json`）

- **相机**：`camera.sway_deg` 2–5° 缓慢摆动（无缝循环），或 `orbit_deg: 360` 环绕；所有运动都用整周期 `sin/cos`，保证首尾帧无缝衔接。
- **植被**：`sway` 让叶片/花/草/树冠微动（`amp_deg` 1–4°，不同 `phase`/`step` 错开）。
- **生物/道具**：蝴蝶等用 `rotate`（绕身体中心轴振翅，`amp_deg` 45–60°，`speed` 6–8）+ `float`（小幅漂浮 `amp` ~0.1–0.2m）；风筝尾巴/藤蔓等可 `sway`。
- 帧数 ≥ 20、`fps` 10–12；GIF 体积控制在 ~2–4 MB 内（`--gif-width 800`）。

示例：

```json
{
  "frames": 24,
  "fps": 12,
  "camera": { "sway_deg": 4.0, "speed": 1 },
  "sway": [
    { "prefix": "leaf_", "amp_deg": 2.4, "axis": "y", "speed": 2, "step": 0.7 },
    { "prefix": "grass", "amp_deg": 3.2, "axis": "y", "speed": 2, "step": 0.5 }
  ],
  "rotate": [
    { "prefix": "bfly1_wl", "pivot": [0.55, 0.42, 1.38], "axis": "z", "amp_deg": 55, "speed": 6, "sign": 1 },
    { "prefix": "bfly1_wr", "pivot": [0.55, 0.42, 1.38], "axis": "z", "amp_deg": 55, "speed": 6, "sign": -1 }
  ],
  "float": [
    { "prefix": "bfly1_", "amp": [0.15, 0.04, 0.08], "speed": 1, "phase": 0.3 }
  ]
}
```

- `sway`：绕部件自身包围盒中心旋转（`axis` 建议用墙面法线 `y`，叶片原地轻颤不穿墙）。
- `rotate`：绕显式 `pivot`（身体中心）旋转，`sign` 控制左右对称开合。
- `float`：整组部件按正弦轨迹漂浮。

## 4. 一键产出（推荐命令）

```bash
# 1) CPU 秒级迭代到 lint clean
bash scripts/scene.sh <slug> --preset fast

# 2) GPU：静态 hero + 动图 GIF 一次完成（会读取 scenes/<slug>/anim.json）
bash scripts/scene.sh <slug> --preset hero --mood golden --animate \
  --zoom 0.72 --lens 45 --elevation 8 --target 0.0,0.5,1.15 --exposure 0.20 \
  --anim-samples 24 --anim-width 896 --anim-height 504

# 快速草稿检查（便宜）
bash scripts/scene.sh <slug> --preset hero --quality draft --samples 12 --width 1200 --height 675 ...
```

输出：`scenes/<slug>/out/{hero.png, demo.gif, preview.png, blueprint.svg, scene.glb, manifest.json, summary.md, eval.log, gpu.log, anim.log, anim_frames/}`。

## 5. 提示词自优化要求（Agent 行为规范）

- 用户提示词不够精细时，**Agent 必须自行补全**：时间/天气/光向、材质与色彩方案、主体细节、环境层次、动效（镜头 + 哪些物体在动）。
- 先把优化后的完整提示词与依据写进 `brief.md`，再建模；不要等用户逐项指定。
- 画面未达到“自然、强氛围、细节到位”的标准不得交付；至少经过 1 轮 draft/fast 目视检查再出 hero/gif。
- 参考标杆：`hhxpoint/awesome-gpt-6.3astra` 的卡片风格——**动态预览优先、贴近自然、有情绪**。

## 6. README 画廊要求

- 每个 Demo 以 **GIF 动图卡片**展示（`<img src="assets/readme/<name>.gif">`），可附静态 hero 链接。
- 标注：部件数、校验结果（strict/lint clean）、动效类型（镜头/植被/蝴蝶…）、GPU 设备与耗时。
