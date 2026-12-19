"""Competition Board | portable A1 production commands."""

from __future__ import annotations

import argparse
import base64
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

from layouts import LAYOUTS, PALETTE, PROFILES, make_layout

SKILL = Path(__file__).resolve().parents[1]
CACHE = Path.home() / ".cache" / "competition-board" / "fonts"
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
KEY = re.compile(r"[a-z][a-z0-9_-]*")
COLOR = re.compile(r"#[a-fA-F0-9]{6}")


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_spec(root):
    spec = json.loads((root / "board.json").read_text(encoding="utf-8-sig"))
    if not isinstance(spec, dict) or spec.get("layout") not in LAYOUTS:
        raise ValueError(f"board.json 需要 layout，可选 {', '.join(LAYOUTS)}")
    fields = spec.get("fields")
    if not isinstance(fields, dict) or not all(isinstance(v, str) for v in fields.values()):
        raise ValueError("fields 应当是文本字段对象")
    for key in ["discipline", "topic", "title", "english"]:
        if not fields.get(key, "").strip():
            raise ValueError(f"请补齐 fields.{key}")
    for key in ["edge", "accent"]:
        if not COLOR.fullmatch(str(spec.get(key, ""))):
            raise ValueError(f"{key} 需要 #RRGGBB 颜色")
    checks = spec.get("check", [])
    if not isinstance(checks, list) or any(not isinstance(s, str) or not s.strip() for s in checks):
        raise ValueError("check 应为 PDF 检索词列表")
    measures = spec.get("measure", [])
    if not isinstance(measures, list):
        raise ValueError("measure 应为尺寸线列表")
    names = set()
    for row in measures:
        if (
            not isinstance(row, list)
            or len(row) != 4
            or not isinstance(row[0], str)
            or not row[0]
            or row[0] in names
            or any(type(n) not in (int, float) or not math.isfinite(n) for n in row[1:])
            or row[1] < 0
            or not 0 <= row[2] <= 841
            or not 0 < row[3] <= 594 - row[1]
        ):
            raise ValueError(f"检查尺寸线，格式为 [唯一标签, x, y, 纸面宽度]，单位 mm。{row}")
        names.add(row[0])
    return spec


def new_project(args):
    discipline, drawing, assembly, section, scene = PROFILES[args.profile]
    fields = dict(
        discipline=discipline,
        title=args.title,
        english=args.english,
        topic=args.topic,
        thesis="",
        line1="",
        line2="",
        scale="NTS",
        drawing=drawing,
        assembly=assembly,
        section=section,
        scene=scene,
        footer="概念设计",
        folio="A1   /   594 × 841 mm",
        nts="NTS",
    )
    bg, _, accent = PALETTE[args.layout]
    spec = dict(
        layout=args.layout, accent=accent, edge=bg, fields=fields, check=[args.title], measure=[]
    )
    root = args.path
    root.mkdir(parents=True, exist_ok=False)
    for d in ("assets", "prompts"):
        (root / d).mkdir()
    dump(root / "board.json", spec)
    print(f"已创建 {root}。补充说明文字、assets 配图与 detail.svg。")


def safe_file(root, path):
    target = path.resolve(strict=True)
    if not target.is_relative_to(root.resolve()) or not target.is_file():
        raise ValueError(f"素材必须是项目内的文件。{path.name}")
    return target


def parse_svg(xml):
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet", xml, re.I):
        raise ValueError("请移除 SVG 外部声明")
    node = ET.fromstring(xml)
    if node.tag != f"{{{NS}}}svg":
        raise ValueError(f'需要含 xmlns="{NS}" 的 SVG')
    allowed = set(
        "svg g title desc defs linearGradient radialGradient stop clipPath mask "
        "pattern path line rect circle ellipse polygon polyline text tspan image".split()
    )
    for el in node.iter():
        if not el.tag.startswith("{" + NS + "}") or el.tag.split("}")[-1] not in allowed:
            raise ValueError(f"仅可使用静态矢量图元。{el.tag}")
        for attr, value in el.attrib.items():
            key = attr.split("}")[-1].lower()
            if key in ("href", "src", "base") or key.startswith("on"):
                raise ValueError("源图禁止外链、事件或原生 href。图片请用 data-asset")
            if key == "style" and not re.fullmatch(
                r"mix-blend-mode:\s*(normal|multiply|screen);?", value
            ):
                raise ValueError("请用 SVG 属性设置样式。style 仅支持 mix-blend-mode")
            if re.search(r"url\s*\(", value, re.I) and not re.fullmatch(
                r"url\(#[a-zA-Z0-9_.-]+\)", value
            ):
                raise ValueError("只支持 url(#id) 内部引用")
            if "\\" in value or "/*" in value:
                raise ValueError("不支持样式转义或注释")
    return node


def source(root, spec):
    user = root / "layout.svg"
    if user.exists():
        return safe_file(root, user).read_text(encoding="utf-8-sig")
    for key in ("line1", "line2", "thesis", "footer"):
        if not spec["fields"].get(key, "").strip():
            raise ValueError(f"请在 board.json 填写 fields.{key}")
    return make_layout(spec)


def compose(root, spec, fonts):
    from board_fonts import font_css
    from PIL import Image

    doc = parse_svg(source(root, spec))
    metrics = []
    for group in list(doc.iter(f"{{{NS}}}g")):
        name = group.attrib.pop("data-detail", None)
        if name is None:
            continue
        if not KEY.fullmatch(name):
            raise ValueError("无效的 data-detail 名称")
        drawing = safe_file(root, root / (name + ".svg"))
        fragment = parse_svg(drawing.read_text(encoding="utf-8-sig"))
        group.extend(list(fragment))
    for el in doc.iter():
        k = el.attrib.pop("data-field", None)
        if k is not None:
            if not el.tag.endswith("}text") or len(el):
                raise ValueError("data-field 用于不含子元素的 text")
            el.text = spec["fields"][k]
    # Subset before adding the larger raster data URLs.
    css = font_css(ET.tostring(doc, encoding="unicode"), fonts)
    style = ET.Element(f"{{{NS}}}style")
    style.text = css
    doc.insert(0, style)
    for el in doc.iter(f"{{{NS}}}image"):
        key = el.attrib.pop("data-asset", "")
        if not KEY.fullmatch(key):
            raise ValueError("image 请填写 data-asset，例如 hero")
        candidates = [root / "assets" / f"{key}.{ext}" for ext in ("png", "jpg", "jpeg", "webp")]
        found = [p for p in candidates if p.is_file()]
        if len(found) != 1:
            raise ValueError(
                f"assets/{key} 需恰好一张 png、jpg、jpeg 或 webp 配图，找到 {len(found)} 张"
            )
        file = safe_file(root, found[0])
        with Image.open(file) as im:
            w, h = im.size
            kind = im.format
            if kind not in ("PNG", "JPEG", "WEBP"):
                raise ValueError(f"不支持图片格式 {kind}")
            im.verify()
        width, height = float(el.get("width", "0")), float(el.get("height", "0"))
        if min(width, height) <= 0 or not math.isfinite(width + height):
            raise ValueError("image width、height 必须是正数，单位为毫米")
        fitting = min if "slice" in el.get("preserveAspectRatio", "") else max
        metrics.append(
            dict(
                id=key,
                pixels=[w, h],
                box_mm=[width, height],
                ppi_estimate=round(fitting(w / width, h / height) * 25.4, 1),
            )
        )
        b64 = base64.b64encode(file.read_bytes()).decode("ascii")
        el.set("href", f"data:image/{kind.lower()};base64,{b64}")
    return ET.tostring(doc, encoding="unicode"), metrics


def build(args):
    from press import press

    target = args.out.resolve()
    if target.exists():
        raise FileExistsError(f"输出路径已存在，请使用新的版本名。{target}")
    project = args.project.resolve()
    safe_file(project, project / "board.json")
    spec = read_spec(project)
    svg, metrics = compose(project, spec, args.fonts)
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent, prefix=".proof-") as td:
        pending = Path(td) / "build"
        pending.mkdir()
        (pending / "board.svg").write_text(svg, encoding="utf-8")
        report = press(
            svg, pending, spec, proof=args.command == "proof", dpi=args.dpi, browser=args.browser
        )
        report["images"] = metrics
        dump(pending / "checks.json", report)
        data = {k: spec["fields"][k] for k in ("title", "english", "topic", "discipline")}
        dump(pending / "meta.json", dict(data, accent=spec["accent"]))
        if target.exists():
            raise FileExistsError(target)
        pending.rename(target)
    print(f"已生成 {target}")
    for item in metrics:
        print(item["id"], item["ppi_estimate"], "PPI")
    for warning in report["warnings"]:
        print(f"请复核 {warning}")


def main():
    parser = argparse.ArgumentParser(description="A1 竞赛展板排版与核验")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="建立空白项目")
    p.add_argument("path", type=Path)
    for key in ["title", "english", "topic"]:
        p.add_argument("--" + key, required=True)
    p.add_argument("--layout", choices=LAYOUTS, default="current")
    p.add_argument("--profile", choices=list(PROFILES), default="architecture")
    sub.add_parser("demo", help="复制可直接出片的示例").add_argument("path", type=Path)
    p = sub.add_parser("fonts", help="下载并校验字体")
    p.add_argument("--fonts", type=Path, default=CACHE)
    p = sub.add_parser("layout", help="将内置构图保存为可编辑的 layout.svg")
    p.add_argument("project", type=Path)
    for name in ("proof", "render"):
        p = sub.add_parser(name, help="生成校样" if name == "proof" else "生成最终文件")
        p.add_argument("project", type=Path)
        p.add_argument("out", type=Path)
        p.add_argument("--fonts", type=Path, default=CACHE)
        p.add_argument("--browser", help="Chromium 系浏览器可执行文件的路径")
        if name == "render":
            p.add_argument("--dpi", type=int, default=300)
        else:
            p.set_defaults(dpi=300)
    p = sub.add_parser("collect", help="画廊、联系表和 ZIP")
    p.add_argument("dest", type=Path)
    p.add_argument("inputs", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        if args.command == "init":
            new_project(args)
        elif args.command == "fonts":
            from board_fonts import fetch_fonts

            fetch_fonts(args.fonts)
            print("字体已就绪", args.fonts)
        elif args.command == "demo":
            shutil.copytree(SKILL / "assets" / "example", args.path)
            print(args.path)
        elif args.command == "layout":
            spec = read_spec(args.project)
            content = make_layout(spec)
            with (args.project / "layout.svg").open("x", encoding="utf-8") as f:
                f.write(content)
        elif args.command == "collect":
            from collection import collect

            collect(args.dest, args.inputs)
            print(args.dest / "index.html")
        else:
            build(args)
    except (
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        ET.ParseError,
        ImportError,
    ) as exc:
        parser.exit(1, f"处理未完成。{exc}\n")


if __name__ == "__main__":
    main()
