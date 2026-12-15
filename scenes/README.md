# scenes/ — 场景工程目录约定

每个场景一个目录，便于沉淀提示词、脚本与产物、方便复现与迭代：

```text
scenes/<slug>/
  brief.md        # 用户提示词 / 需求描述（原文 + 拆解要点）
  scene.sculta    # Sculta-Pipe 场景脚本（命名部件 + 材质 + 可选查询）
  out/            # 管线产物（默认生成；可被 .gitignore 忽略或按需提交）
    hero.png        # GPU 终图（无 GPU 时回退 preview.png）
    preview.png     # CPU 四视图预览（毫秒级，迭代用）
    blueprint.svg   # 带尺寸三视图蓝图
    scene.glb       # glTF 2.0（可交 Blender / Web / Three.js）
    scene.step ...  # 额外格式（--formats glb,step）
    manifest.json   # 状态 / 部件 / lint / 耗时 / GPU 设备 / 输出路径
    summary.md      # 人读摘要
    eval.log / eval.json / gpu.log
```

## 一键构建

```bash
# 快速迭代（纯 CPU，~0.2s）
bash scripts/scene.sh <slug> --preset fast

# 定稿：CPU 校验 + GPU 质感终图（RTX 4060 → OptiX）
bash scripts/scene.sh <slug> --preset hero
```

- 等价写法：`bash scripts/scene.sh scenes/<slug>/scene.sculta ...`
- 常用选项：`--preset fast|standard|hero`、`--gpu off|auto|optix|cuda|cpu`、`--samples`、`--width`、`--height`、`--formats glb,step`、`--strict-lint`、`--out-dir`。
- 详细流程/语法/踩坑见 [docs/3D-AGENT_GUIDE.md](../docs/3D-AGENT_GUIDE.md)。

## 已有示例

- [desk_workspace.sculta](desk_workspace.sculta) — 18 部件桌面工作台（`examples/scenes/` 下，含 CPU 预览与 GPU 终图样例）。
