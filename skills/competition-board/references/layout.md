# SVG 制图接口

参照 [示例定义](../assets/example/board.json) 和 [示例平面](../assets/example/detail.svg)。所有坐标都以纸面左上角为原点，x 向右、y 向下，数字单位为毫米。

## 默认版面

- `board.json` 的 fields 中，title、english、discipline、topic 构成题名。thesis 写 1 句能在画面中辨认的主张。line1、line2 各 1 行，建议每行 45 个汉字以内。footer 写明概念条件或来源。drawing、assembly、section、scene 是分图名，scale 仅适用于图纸，nts 供非比例示意用。accent 与 edge 都填六位十六进制颜色，分别控制强调色和分享图补边。
- 在 assets 下放 hero、axon、section、scene 四个不同视图。每个名称使用一个小写扩展名，接受 png、jpg、jpeg、webp。不要在不同扩展名下放同名文件。注意相机方向、隐私与 EXIF 信息，发布前另行核对。
- 在与 board.json 同层的 detail.svg 内绘制关键图纸。默认起点为 (21, 381)，可用区域 309 × 154 mm。使用 `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 309 154">` 作为根，脚本把根的子元素放进版面，没有自动缩放；根属性不继承，样式需放在子元素或 g 组。字号建议不小于 3 mm。
- 用实际毫米数除以比例尺分母得到纸面长度。比如 27 米在 1∶100 下为 270 mm。示例在 detail.svg 从 (18, 7) 画到 (288, 7)，加上版面偏移，纸面起点为 (39, 388)。将 `["27 m 1:100",39,388,270]` 放入 measure 列表，PDF 生成后会在实际矢量线中查找。长度误差要小于 0.01 mm，位置误差小于 0.02 mm。仅校验水平直线，避免使用渐变、滤镜或蒙版栅格化被测图纸。比例尺变化时同时修改文字、图纸和测量值。
- check 列表填写必须能从 PDF 取出的词。大标题若转成轮廓，另在脚注加可检索题名。可从多视图里各取一个不重复的图名。

## 自定义版面

可以手写 layout.svg，用任意数量的配图、图纸和原生文字。以下片段展示接口，完整构图请根据项目设计。

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="594mm" height="841mm" viewBox="0 0 594 841">
  <image data-asset="hero" x="0" y="0" width="594" height="330" preserveAspectRatio="xMidYMid slice"/>
  <text data-field="title" x="21" y="60" font-size="38" class="song" fill="#143b34"/>
  <g data-detail="detail" transform="translate(21 381)"/>
</svg>
```

- `data-field` 将纯文本字段写入无子元素的 text。直接写死的 text、tspan 也可用。不要依赖外部字体或特殊图标，见 [字体规则](fonts.md)。
- `data-asset="room"` 嵌入 assets/room.*。指定正数 width 和 height。meet 保留整图，slice 铺满并居中裁切。可以用 clipPath 和线性、径向渐变，以及 `style="mix-blend-mode:multiply"` 或 screen。
- `data-detail="plan"` 嵌入项目根下 plan.svg 的子元素。片段不再递归嵌入另一段。各文件的 id 保持唯一，片段名与配图名以小写字母开头，可含小写英文字母、数字、连字符和下划线。
- 只用静态 SVG 图元，着色用 fill、stroke 等属性。不要放脚本、外部 href、样式文件或 foreignObject。排版后将图片与字体子集写进成品 board.svg。重新制作时编辑源项目，成品不是 layout.svg 的输入。
