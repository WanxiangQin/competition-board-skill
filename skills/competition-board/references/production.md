# 制作手册

从本技能目录执行示例命令。工作目录也可在其他位置，把 `scripts/board.py` 换成其绝对路径即可。项目、缓存、输出都放在安装目录外。所有命令接受带引号的空格或中文路径。

## 环境与排错

建议 Python 3.11–3.14，独立虚拟环境。可在一次性工作目录中创建虚拟环境并激活，使用该解释器完成安装与渲染。

```sh
python -m pip install -r requirements.txt
python scripts/board.py fonts
```

有可用 Edge 或 Chrome 时直接试校样，也可以运行 `python -m playwright install chromium` 准备 Chromium。自定义浏览器路径用 `--browser`。字体默认缓存到用户目录下的 `.cache/competition-board/fonts`。也可在 fonts、proof、render 命令后面分别加 `--fonts 路径`。字体来源与断网使用见 [字体说明](fonts.md)。

## 无需生图的完整演示

以下目录名称仅为示例，先选一个未使用的输出位置。demo、init、layout、proof、render 和 collect 都不会覆盖已存在的目标。

```sh
python scripts/board.py demo ../demo-board
python scripts/board.py proof ../demo-board ../proof-01
python scripts/board.py render ../demo-board ../print-01
python scripts/board.py collect ../demo-gallery ../print-01
```

## 制作新项目

```sh
python scripts/board.py init ../dock --title 舟渡 --english CROSSING --topic 河岸划艇俱乐部 --profile architecture --layout current
```

1. `init` 写入 `board.json`，创建空的 assets 与 prompts 目录。它不请求图像服务。profile 支持 architecture、interior、product。layout 支持 current（浅色波线）、orbit（深色圆形）、fold（斜切分界）。
2. 按 [分图指导](direction.md) 由智能体调用当前宿主可用的图像工具，或放入已有图片。填好文案、图纸、校验字段，见 [制图接口](layout.md)。
3. 若需改版，在填好字段后执行 `python scripts/board.py layout ../dock`，将内置版面输出为项目中的 layout.svg。编辑器可直接修改此文件。更自由的构图可以完全手写。此后自定义版面优先，改变 JSON 的 layout 或 accent 不会重建该文件。
4. 先 proof，再 render，参数同演示。校样目录含 board.svg、proof.png、checks.json 和 meta.json。正式版再加 board.pdf、board.png、preview.png、share.jpg。指定 `--dpi 96` 可快速试印，默认 300。渲染时会读取本地字体及图片，完整 A1 占用较多内存，批量导出宜逐张进行。
5. 多张时按需要的顺序传入成果目录。例如 `python scripts/board.py collect ../series ../print-01 ../print-02 ../print-03`。浏览器打开 series/index.html 即可离线查看，另有 overview.jpg、print.zip、share.zip。保留各自的源项目，画廊只收集成品。
6. 只需分享图时，如果已有相应 share.jpg 则复用。对于其他已完成展板，按原始比例等比缩放居中放入 2160 × 2880 画布，边缘选用接近原背景的颜色，输出 sRGB JPG，确保标题和落款完整。不得把用户现有成图重新生成。

## 校验边界

- 硬性失败包括无效 SVG、图像或字体缺失、检索词未找到、PDF 纸张或尺寸线不符。失败后先根据报错修改源文件，再重新输出。
- 自动提示包括文字进入 2 mm 边缘、可能碰撞、字号不足 7.5 pt。检查每条提示是否确实影响阅读。旋转文字和特殊字形可能产生误报。
- `checks.json` 的图片 PPI 按原图像素和放置框估算，若在外层缩放或使用复杂变换应另算。导出 DPI 只决定整板像素数量。纸面 594 × 841 mm 以实际大小打印，标注 NTS 的示意图不可量取。
- 浏览器显示内嵌字体；其他编辑器可能忽略 SVG 内嵌字体。修改文字后从项目重建。样图供概念表达，结构、性能和场地条件需要另行核实。
