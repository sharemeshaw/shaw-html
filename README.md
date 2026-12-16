# shaw-html

给它一段口语演讲文案，它会顺着原话提炼左侧标题，并在右侧自动绘制观点示意插画，输出**一个独立的 16:9 单屏 HTML 演讲页**——不滚动、无动效、断网也能直接打开演讲。

![什么是 Skills 单屏演讲页：左侧为一级标题与 5 条长短错落的二级标题，右侧为手册与工作流示意插画](docs/preview/skills.jpg)

*实际输出 · 由 [`examples/skills/content.json`](examples/skills/content.json) 与 [`art.svg`](examples/skills/art.svg) 经 `scripts/build.py` 生成的 16:9 单屏页面（默认 `underline` 样式 + 珊瑚红点缀）。*

## 你提供什么，它交付什么

| 你提供 | 它交付 |
|---|---|
| 一段演讲稿、视频口播稿或分享提纲 | 顺着原文顺序提炼的 1 条一级标题（≤10 字）+ 3–5 条长短错落的二级标题，不改写观点 |
| 可选的样式、点缀色或三级标题要求 | 默认 `underline` + 珊瑚红；支持切换 `serif` / `marker` / `dot` 与深海军蓝、雾蓝 |
| 默认不需额外给图；或指定「右边用 shaw-ip」 | 默认自动生成匹配点缀色的 SVG 观点示意图；指定时联动 `shaw-ip-illustrations` 出图或交付提示词 |
| — | 单个独立 HTML 文件（可选嵌入思源字体子集），并附带字数、折行、加粗与节奏自检提示 |

![爸爸把一长卷密密麻麻的长文案提炼到左标题、右示意图的 16:9 单屏画板上，小儿在旁递上珊瑚红记号笔，大儿指着画板一眼看懂重点](assets/readme/01-shaw-html-concept.jpg)

*概念插画 · 由 `shaw-ip-illustrations` 绘制。左栏负责「记住重点」，右栏负责「看懂关系」，避免把演讲页做成密密麻麻的提词稿。*

## 试一次

### 1. 安装

把本仓库放进你所用 Agent 工具的 `skills/` 目录：

```bash
# Claude Code 示例（Codex / Antigravity 等请替换为对应 skills 目录）
git clone https://github.com/sharemeshaw/shaw-html.git ~/.claude/skills/shaw-html
```

生成脚本仅依赖 Python 3 标准库即可运行；若希望把思源字体子集直接嵌入 HTML 并生成预览截图，可按需安装可选依赖：

```bash
pip install -r requirements.txt
playwright install chromium   # 仅在需要 --png 预览截图时安装
```

### 2. 发送一句请求

把你的口播文案发给 Agent，直接带出 Skill 名称：

> 用 shaw-html 把下面这段文案做成一页演讲展示：
> 所以接下来第三个词：Skills，技能，也可以理解为岗位说明书。新同事什么都懂一点，但不知道规章制度，每次口头交代很麻烦还容易漏。这本手册就是一个 Skill，Agent 不知道做法，就去翻说明书。

也可以直接在本地运行示例，验证打包脚本与输出效果：

```bash
python3 scripts/build.py examples/skills/content.json -o 什么是Skills.html --png 预览.png
```

## 更多实际输出示例

下面两页同样由仓库内置示例直接生成，可点击对应的 JSON 与 SVG 查看输入结构：

| 示例：收集学习材料 | 示例：强化学习 |
|---|---|
| ![收集学习材料单屏演讲页](docs/preview/training-data.jpg) | ![强化学习单屏演讲页](docs/preview/rlhf.jpg) |
| *实际输出 · 源文件见 [`examples/training-data/`](examples/training-data/)* | *实际输出 · 源文件见 [`examples/rlhf/`](examples/rlhf/)* |

## 样式、配色与扩展

- **4 种标题样式（`style`）**：`underline`（默认黑体粗下划线）、`serif`（思源宋体 + 细下划线）、`marker`（荧光笔高亮）、`dot`（细下划线 + 末尾点缀小方块）。
- **3 种点缀色（`accent`）**：`coral` 珊瑚红 `#E86D5C`（默认）、`navy` 深海军蓝 `#28486E`、`mist` 雾蓝 `#BBD8E8`。右侧 SVG 使用语义类名，切换点缀色时插画会自动同步变色。
- **可选联动 `shaw-ip-illustrations`**：同时安装该 Skill 后，说「右边用 shaw-ip」即可改用三父子 IP 插画；在无生图能力的环境中，会先用 SVG 占位并附带一份 `插画提示词.txt`。未安装时本 Skill 照常独立工作。

## 边界与技术细节

- **单屏克制设计**：按 `1920×1080` 等比缩放铺满窗口，暖白底 `#FAFAF7` + 淡方格，不加 Logo、页脚、渐变阴影或动画。
- **字体嵌入条件**：嵌入思源字体子集需要安装 `fonttools`（及 `brotli`），且本机已有思源黑体/宋体，或将字体文件放入 [`assets/fonts/`](assets/fonts/)；缺少时会自动退回在线字体或系统字体并在终端给出提示。
- **完整规则与目录**：提炼细则、SVG 绘制规范与交付自检清单见 [`SKILL.md`](SKILL.md)、[`references/copywriting.md`](references/copywriting.md) 与 [`references/illustration.md`](references/illustration.md)；脚本源码在 [`scripts/build.py`](scripts/build.py)，页面模板在 [`assets/template.html`](assets/template.html)。

## 许可证

本项目采用 [MIT License](LICENSE)。
