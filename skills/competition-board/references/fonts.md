# 简体中文印刷字体

此技能从 [Google Fonts 的固定提交](https://github.com/google/fonts/tree/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl) 读取两款可变字体及各自的 SIL Open Font License 许可文本。仓库不附带字体。准备四个文件合计约 43 MB，每台机器下载一次即可，多个项目可共用同一缓存。缓存放在技能目录外，更新技能时可继续使用。

## 联网准备

在包含 `SKILL.md` 的目录运行以下命令，将最后一个参数换成实际缓存路径。

```sh
python scripts/board_fonts.py fetch ../board-fonts
python scripts/board_fonts.py check ../board-fonts
```

只有 `fetch` 会联网。它为每个缺失文件最多尝试三次，校验字节数与 SHA-256 后才写入。若同名文件已存在且校验失败，命令会停止并保留原件。可改用空缓存或检查该文件后重新准备。排版与 `check` 都可离线执行。

## 离线准备

在可联网的机器上运行 `fetch`，复制整个缓存目录。也可以直接通过下表下载并按右栏命名。保持许可文件原始字节和换行符，再在目标机器上用 `check` 校验。完整的 SHA-256 清单在 [board_fonts.py](../scripts/board_fonts.py) 的 `SOURCES` 中。

| 固定版本下载 | 缓存文件名 |
| --- | --- |
| [Noto Sans SC](https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf) | `NotoSansSC-VF.ttf` |
| [Noto Sans SC 许可](https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notosanssc/OFL.txt) | `NotoSansSC-OFL.txt` |
| [Noto Serif SC](https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf) | `NotoSerifSC-VF.ttf` |
| [Noto Serif SC 许可](https://raw.githubusercontent.com/google/fonts/ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9/ofl/notoserifsc/OFL.txt) | `NotoSerifSC-OFL.txt` |

## 制图约定

- 默认文字和 `.cn`、`.ar`、`.mo` 使用无衬线体，支持 400、500、600、700 和 800 字重。`.mo` 与其他无衬线标签采用同一字体，数字列对齐请使用坐标和 `text-anchor`。
- `.song` 使用衬线体 700 字重，适用于标题。字体子集使用独立名称，保留版权记录，并在字体名称表中附上相应 OFL 文本。
- 先确定 SVG 的 `text` 和 `tspan` 文字，再调用 `font_css(svg, cache)`，把返回的 CSS 放入 `style` 元素。改字后重新生成子集。图片和路径里的形状不参与取字。
- 若遇到缺字，错误会列出字符及 Unicode 编号。先核对输入，再考虑改用支持的符号，或将图标绘制成矢量路径。
