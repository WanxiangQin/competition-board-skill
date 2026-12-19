# 竞赛展板设计 · Competition Board

一个面向 Codex 的中文 Skill。给出题目、专业和数量，让 Codex 负责构思、分镜、生图、矢量制图及 A1 排版，也可以直接从已有设计图开始。

**[安装](#安装到-codex) · [用样例试跑](#用样例试跑) · [查看工作流程](skills/competition-board/SKILL.md) · [查看全部示例输入](skills/competition-board/assets/example)**

<p align="center"><img src="docs/boathouse.jpg" width="620" alt="泊岸展板。湖上舟艇中心的三跨木构屋顶、1 比 100 矢量平面、构造分解、沿湖剖视和日落时的艇库。"></p>

《泊岸》是本仓库的可复现示例。四张图由内置 ImageGen 生成，文字、首层平面和尺寸线在本地排版。上图来自实际导出的 PDF。

## 安装到 Codex

在 Codex 中输入以下指令。

```text
使用 $skill-installer 安装 https://github.com/WanxiangQin/competition-board-skill/tree/main/skills/competition-board
```

也可以下载本仓库，把 [skills/competition-board](skills/competition-board) 整个目录复制到 `~/.codex/skills/competition-board`。若已设置 CODEX_HOME，请使用其下的 skills 目录。在下一轮会话里尝试以下请求。

```text
用 $competition-board 全自动做一张湖边公共图书馆的建筑学竞赛展板。
自行确定概念和主视觉，画一张可核对比例的平面，做 A1 印刷稿和小红书竖图。
```

```text
用 $competition-board 把现有的茶室效果图和家具平面做成一张室内展板。
保留柱网和入口，不新增设计。交付可编辑的 SVG。
```

```text
用 $competition-board 做三张不同的工业设计展板，各自展示结构、装配与操作。
最后做成可以离线浏览、缩放和下载的画廊。
```

## 用样例试跑

下面的命令在仓库根目录运行。也可以让 Codex 安装依赖并执行。建议使用 Python 3.11 或更高版本、独立虚拟环境及桌面浏览器。首次下载字体需要网络，无需图像 API 密钥。如果没有可用的 Chrome 或 Edge，先运行 `python -m playwright install chromium`。

```sh
python -m pip install -r skills/competition-board/requirements.txt
python skills/competition-board/scripts/board.py fonts
python skills/competition-board/scripts/board.py demo demo-project
python skills/competition-board/scripts/board.py proof demo-project proof-01
python skills/competition-board/scripts/board.py render demo-project print-01
python skills/competition-board/scripts/board.py collect demo-gallery print-01
```

打开 `demo-gallery/index.html` 浏览成品。首次只想验证流程，可在 render 命令末尾指定 `--dpi 96`。更换目录名即可保留多次试稿。

|文件|用途|
|---|---|
|`board.svg`|内嵌本次使用的矢量线稿、图片和字体子集，可编辑图元与文字|
|`board.pdf`|单页 594 × 841 mm，按实际大小打印|
|`board.png`|默认 300 DPI，7016 × 9934 像素|
|`share.jpg`|2160 × 2880，sRGB，3∶4 等比补边|
|`proof.png`、`preview.png`|浏览器校样与 PDF 反向渲染预览|
|`checks.json`|文字越界、潜在碰撞、有效 PPI、纸面尺寸与线段抽检|
|`overview.jpg`、`print.zip`、`share.zip`|collect 生成的总览和两种打包文件|

## 使用边界

- **创作**由智能体完成，包括生成总控提示词、调用可用的图像工具、绘制符合本方案的 SVG、逐张看图和修正。Python 命令负责可重复的本地制作。单独运行 init 会生成项目结构，不能自动从一句话生成四张新图片。
- **复现**可用内置项目，无需连接生图服务。制作新板时，使用宿主可用的生图能力或自行提供图片。图像生成存在随机性，同一提示词再次生成可能不同。
- **印刷**默认支持竖版 A1。整板 DPI 与主图实际分辨率分别记录。印前建议按实际尺寸局部打样。示例的场地和工程参数为概念设定，未做工程验算。
- **数据**保留在用户工作区。字体准备命令从固定版本下载 Noto 字体和许可，校验通过后缓存。排版、导出与浏览画廊可以离线完成。外部图像服务仅在用户使用相应功能时参与。
- **文档**可查阅 [制作手册](skills/competition-board/references/production.md)、[艺术指导](skills/competition-board/references/direction.md)、[SVG 接口](skills/competition-board/references/layout.md) 和 [字体来源](skills/competition-board/references/fonts.md)。

## 开发与测试

安装上面的运行依赖并准备浏览器，运行 `python -m unittest discover -s tests -v`。要验证完整的中文出片流程，请再按上文跑一次示例，查看 `checks.json` 并与预览图比对。
