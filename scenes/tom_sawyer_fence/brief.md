# Demo 01 · 汤姆·索亚周末刷栅栏（Saturday Whitewashing）

**Demo 规格**：遵循 [../DEMO_SPEC.md](../DEMO_SPEC.md) —— 必须含循环动图 GIF、氛围光、自然细节、人物细节。

## 优化后的提示词（Prompt Brief）

> 1870 年代美国密西西比河畔小镇的**夏日周六清晨**，温暖的晨光从左上方斜照下来。波莉姨妈的木栅栏又长又高，**左半边已刷得雪白、右半边还是暖棕色木板**，新刷的一块白灰在阳光下泛着微光。汤姆·索亚——约十二岁，草帽（红帽带）、米白衬衫、蓝色背带裤（带口袋与黄铜纽扣）、蓝眼睛、浅棕卷发从帽檐下探出、光脚——**惬意地坐在木箱上啃红苹果**（苹果带绿叶）；本·罗杰斯（红衬衫、旧平顶帽、棕色长裤、棕靴、后脑卷发）**正举着长柄刷把白灰刷上新木板**，刷毛贴着木板，脚边是一只盛着白灰的铁桶。栅栏右侧靠着一只**红黄拼色风筝**（拖着细线尾巴）；人行道上散落着“交易”来的**宝贝**：六颗彩色弹珠、半透明蓝玻璃片、黄铜把手、铁皮小兵、一只小木箱；旁边有大气光斑与细碎石子。左侧是一棵**枝叶繁茂的大树**，树冠由多层叶团组成，洒下斑驳树影；草坪上有**草丛、野花（粉/白/黄/紫/红）、灌木、落叶**；两只小蝴蝶（橙、黄）在花丛与树影间**振翅飞舞**。画面明亮、色彩丰富、有夏日生机与童年趣味，柔光胶片感。

## 原著依据（Mark Twain, *The Adventures of Tom Sawyer*, Ch. 2）

- “Saturday morning was come, and all the summer world was bright and fresh, and brimming with life... Tom appeared on the sidewalk with a bucket of whitewash and a long-handled brush.”
- 篱笆：“Thirty yards of board fence nine feet high.”
- Ben Rogers：“Ben was eating an apple as he walked along the street... making noises like the sound of a riverboat.”
- 交易：Ben gave Tom his apple；Tom traded for “a kite, ... twelve marbles, a piece of blue bottle-glass..., a tin soldier...”；fence got three coats of whitewash；Tom sat in the shade eating the apple while other boys worked.
- 人物造型：圆脸、蓝眼睛、浅色/偏红卷发、雀斑、光脚、宽松旧衣、草帽（据原著与经典插画意象综合提炼）。

## 场景设计（v2，107 个命名部件）

| 类别 | 细节 |
|---|---|
| 环境与光 | 晨光（`--mood morning`，太阳 + 天空渐变 + 软阴影）、草坪、混凝土人行道、14 块独立木板栅栏（轻微高低差/双色白灰/三色木色）、木桩 + 柱帽、新刷白灰两块、白灰桶（空心管 + 液面）、大树（树干 + 14 个叶团）+ 2 块受光叶团 |
| 自然细节 | 15 个草丛（双色）、13 个野花/花球、灌木（3 球并集）、4 片落叶（模板 + 随机旋转）、3 颗卵石、蝴蝶 ×2（身体 + 左右翅，供动画驱动） |
| 汤姆 | 草帽 + **红帽带**、米白衬衫（躯干 + 双臂 + 卷袖）、蓝背带裤（含**前袋**）、**黄铜纽扣 ×2**、**额前卷发 ×3**、蓝眼睛、微笑、红苹果 + **绿叶**、光脚（坐姿悬空） |
| 本·罗杰斯 | 旧平顶帽（带帽檐）、**后脑褐色短发**、红衬衫（含左臂叉腰 + 右臂握刷）、棕裤、棕靴、环形握刷手（torus 套住刷柄不穿插）、长柄刷（木柄 + 白刷毛贴木板） |
| 宝贝与道具 | 红黄拼色风筝 + 细线尾巴、6 色弹珠、透射蓝玻璃片、黄铜把手、铁皮小兵、卵石 |

## 动效设计（`anim.json`，24 帧 / 12 fps 无缝循环）

- 相机：缓慢左右摆动 `sway_deg 4°`（`sin` 整周期）
- 植被：`grass_*`、`mf_*`、`flower_*` 绕自身中心轻摆；`bush_a`、`tree_canopy` 微动
- 道具：`kite_tail` 轻摆
- 生物：两只蝴蝶绕身体中心轴振翅（左右翅反相 ±55°，6 次/循环）+ 小幅漂浮

## 复现命令

```bash
bash scripts/scene.sh tom_sawyer_fence --preset fast
bash scripts/scene.sh tom_sawyer_fence --preset hero --mood morning --animate \
  --zoom 0.58 --lens 45 --elevation 8 --exposure 0.25 \
  --anim-frames 24 --anim-fps 12 --anim-samples 24 --anim-width 896 --anim-height 504
```
