"""Optional starting layouts. Coordinates are millimetres on the printed page."""

import unicodedata
from html import escape
from math import pi, sin

PROFILES = {
    "architecture": ("建筑学", "首层平面", "构造分解", "空间剖视", "使用场景"),
    "interior": ("室内设计", "家具与动线", "空间分解", "室内剖视", "材料与光"),
    "product": ("工业设计", "尺寸与人机", "部件分解", "工作原理", "操作场景"),
}
LAYOUTS = ("current", "orbit", "fold")
PALETTE = {
    "current": ("#faf8f0", "#123e3d", "#ca4619"),
    "orbit": ("#07111e", "#e8f6fc", "#f9973e"),
    "fold": ("#fafafa", "#171717", "#b62c1b"),
}


def text_width(s):
    """Conservative estimate for Noto SC. The browser measures the final proof."""
    return sum(1 if unicodedata.east_asian_width(c) in "WFA" else 0.67 for c in s)


def make_layout(spec):
    style = spec["layout"]
    field = spec["fields"]
    accent = spec["accent"]
    bg, ink, _ = PALETTE[style]
    dark = style == "orbit"
    mix = "screen" if dark else "multiply"
    title_face = "song" if style == "current" else "cn"
    arr = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="594mm" height="841mm" '
        'viewBox="0 0 594 841">'
    ]
    add = arr.append

    def text(key, x, y, size, color, width, face="cn", weight=600, anchor="start"):
        size = min(size, width / max(0.5, text_width(field[key])))
        add(
            f'<text data-field="{key}" x="{x}" y="{y}" class="{face}" '
            f'font-size="{size:.3f}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(field[key])}</text>'
        )

    def photo(key, x, y, w, h, clip="", overlay=False, fit="slice"):
        extra = f' clip-path="url(#{clip})"' if clip else ""
        if overlay:
            extra += f' style="mix-blend-mode:{mix}"'
        add(
            f'<image data-asset="{key}" x="{x}" y="{y}" width="{w}" height="{h}" '
            f'preserveAspectRatio="xMidYMid {fit}"{extra}/>'
        )

    def line(x, y, u, v, color, thickness=0.3):
        add(
            f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" stroke-width="{thickness}"/>'
        )

    def section(n, key, x, y, length, mark):
        add(f'<text x="{x}" y="{y}" font-size="5" font-weight="800" fill="{accent}">{n:02d}</text>')
        text(key, x + 13, y, 6.2, ink, length - 57, title_face, 700)
        text(mark, x + length, y, 3.7, ink, 44, anchor="end")
        line(x, y + 4.4, x + length, y + 4.4, ink)
        line(x, y + 4.4, x + 9, y + 4.4, accent, 1.35)

    add(f'<rect width="594" height="841" fill="{bg}"/>')
    add(f'''<defs>
<linearGradient id="fog" x1="0" y1="0" x2="0" y2="1">
 <stop offset="0" stop-color="{bg}" stop-opacity="0"/><stop offset="1" stop-color="{bg}"/>
</linearGradient>
<radialGradient id="titlewash">
 <stop offset="0" stop-color="{bg}" stop-opacity="0.96"/>
 <stop offset="0.53" stop-color="{bg}" stop-opacity="0.79"/>
 <stop offset="1" stop-color="{bg}" stop-opacity="0"/>
</radialGradient>
<linearGradient id="bottom" x1="0" y1="0" x2="0" y2="1">
 <stop offset="0" stop-color="#030e14" stop-opacity="0"/><stop offset="1" stop-color="#030e14" stop-opacity=".9"/>
</linearGradient>
<clipPath id="wake"><path d="M0 694 Q154 740 352 723 T594 704 V841 H0 Z"/></clipPath>
<clipPath id="slant"><path d="M0 0 H594 V272 L0 347 Z"/></clipPath>
<clipPath id="foot"><path d="M0 745 L594 700 V841 H0Z"/></clipPath>
<clipPath id="dial"><circle cx="448" cy="438" r="109"/></clipPath>
</defs>''')
    if style == "fold":
        photo("hero", 0, 0, 594, 350, "slant")
        line(0, 347, 594, 272, accent, 4)
    else:
        photo("hero", 0, 0, 594, 339)
        add('<rect x="0" y="272" width="594" height="67" fill="url(#fog)"/>')
    add('<ellipse cx="21" cy="48" rx="255" ry="128" fill="url(#titlewash)"/>')
    text("discipline", 20, 19, 5, ink, 50)
    line(70, 17, 80, 17, accent, 0.75)
    text("topic", 86, 19, 5.4, ink, 130)
    text("title", 17, 67, 46, ink, 212, title_face, 800)
    text("english", 20, 91, 19.7, accent, 214, title_face, 800)
    text("thesis", 21, 109, 5.7, ink, 191)
    if style == "current":
        for i in range(20):
            pts = " ".join(
                f"{x},{342 + 0.7 * i + 6 * sin(x * pi / 200 + i * 0.074):.2f}"
                for x in range(0, 595, 3)
            )
            add(
                f'<polyline points="{pts}" fill="none" stroke="{ink}" opacity=".19" stroke-width=".2"/>'
            )
    elif dark:
        for i in range(5):
            add(
                f'<circle cx="448" cy="438" r="{111 + i * 2.7}" stroke="{accent}" stroke-width=".3" opacity=".8" fill="none"/>'
            )
    if dark:
        photo("axon", 339, 329, 218, 218, "dial")
        section(2, "assembly", 345, 311, 209, "nts")
    else:
        photo(
            "axon",
            349,
            350 if style == "current" else 323,
            232,
            224 if style == "current" else 251,
            overlay=True,
            fit="meet",
        )
        section(2, "assembly", 352, 330 if style == "current" else 307, 221, "nts")
    section(1, "drawing", 21, 369, 309, "scale")
    add('<g data-detail="detail" transform="translate(21 381)"/>')
    text("line1", 21, 544, 4.9, ink, 305)
    text("line2", 21, 553, 4.9, ink, 305)
    section(3, "section", 21, 578, 552, "nts")
    photo("section", 7, 585, 580, 133, overlay=True, fit="meet")
    photo("scene", 0, 675, 594, 166, "foot" if style == "fold" else "wake")
    add('<rect x="0" y="764" width="594" height="77" fill="url(#bottom)"/>')
    text("scene", 20, 806, 8.6, "#ffffff", 310, title_face, 700)
    text("footer", 20, 824, 4.5, "#ffffff", 360)
    text("folio", 573, 824, 4.3, "#ffffff", 150, anchor="end")
    add("</svg>")
    return "\n".join(arr)
