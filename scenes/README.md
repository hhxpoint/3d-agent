# scenes/ — 场景工程目录约定

每个场景一个目录，沉淀提示词、脚本、动效与产物，方便复现与迭代。**所有 Demo 必须遵守 [DEMO_SPEC.md](DEMO_SPEC.md)（含动图展示、氛围光、自然细节门槛）。**

```text
scenes/<slug>/
  brief.md        # 优化后的提示词 / 需求 + 原著依据 + 细节 & 动效设计
  scene.sculta    # Sculta-Pipe 场景脚本（命名部件 + 材质 + 可选查询）
  anim.json       # 动效配置（相机摆动 + 植被摇曳 + 蝴蝶振翅/漂浮）
  out/            # 管线产物（gitignored；精选成片复制到 assets/readme/）
    demo.gif        # 无缝循环动图（README 主展示）
    hero.png        # GPU 静态终图（1600×900）
    preview.png     # CPU 四视图预览（毫秒级，迭代用）
    blueprint.svg   # 带尺寸三视图蓝图
    scene.glb       # glTF 2.0（可交 Blender / Web / Three.js）
    scene.step ...  # 额外格式（--formats glb,step）
    manifest.json   # 状态 / 部件 / lint / 耗时 / GPU 设备 / 输出路径
    summary.md      # 人读摘要
    eval.log / eval.json / gpu.log / anim.log / anim_frames/
```

## 一键构建

```bash
# 快速迭代（纯 CPU，~0.2s）
bash scripts/scene.sh <slug> --preset fast

# 定稿：GPU hero + 动图 GIF（读取 anim.json）
bash scripts/scene.sh <slug> --preset hero --mood golden --animate \
  --zoom 0.72 --lens 45 --elevation 8 --target 0.0,0.5,1.15 --exposure 0.20 \
  --anim-frames 24 --anim-fps 12 --anim-samples 24 --anim-width 896 --anim-height 504
```

- 等价写法：`bash scripts/scene.sh scenes/<slug>/scene.sculta ...`
- 常用选项：`--preset fast|standard|hero`、`--mood studio|morning|golden`、`--animate`、`--anim-file/--anim-frames/--anim-fps/--anim-width/--anim-height/--anim-samples`、`--gpu off|auto|optix|cuda|cpu`、`--samples/--width/--height/--azimuth/--elevation/--lens/--zoom/--target/--exposure`、`--formats glb,step`、`--strict-lint`、`--out-dir`。
- 户外氛围机位建议：`--elevation 8 --lens 45`（低俯角才能把天空/地平线带进画面；默认 26° 俯视只看到地面）。
- 详细流程/语法/踩坑见 [docs/3D-AGENT_GUIDE.md](../docs/3D-AGENT_GUIDE.md)。

## 已有示例

- [tom_sawyer_fence/](tom_sawyer_fence/) — **Demo 01 · 汤姆·索亚周末刷栅栏**（Mark Twain 第 2 章）：107 个部件——独立木板栅栏 + 新刷白灰、晨光树影、草丛野花/落叶/卵石、汤姆（草帽红帽带/蓝背带裤/口袋/黄铜纽扣/额前卷发/光脚吃苹果）与本·罗杰斯（红衬衫/旧平底帽/后脑短发/举长柄刷）正刷栅栏、风筝/弹珠/蓝玻璃/铜把手/铁皮小兵、2 只蝴蝶。strict 全水密 · lint clean；`out/demo.gif` 24 帧循环。
- [boston_ivy_wall/](boston_ivy_wall/) — **Demo 02 · 爬山虎的脚（叶圣陶）夏日小院墙**：93 个部件——米白墙 + 赤陶瓦帽 + 木窗蓝玻璃 + 木门 + **窗台花箱 5 花**；28 片心形叶（嫩红→嫩绿→深绿，随风轻颤）、6 根嫩红细丝 + 小圆片（特写）、灰色老脚、攀爬嫩茎；草丛/花球/灌木/心形落叶/石板路/2 只蝴蝶；黄金时刻阳光。strict 全水密 · lint clean；`out/demo.gif` 24 帧循环。
- [desk_workspace.sculta](../examples/scenes/desk_workspace.sculta) — 18 部件桌面工作台（`examples/scenes/` 下，含 CPU 预览与 GPU 终图样例）。
