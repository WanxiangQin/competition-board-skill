"""Render a self-contained portrait A1 SVG. No server or browser downloads."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import pymupdf as pdf
from PIL import Image, ImageCms, ImageColor
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import sync_playwright

MM = 72 / 25.4
PAPER = (594, 841)
SHELL = """<!doctype html><html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:">
<style>@page { size:594mm 841mm; margin:0 }
html,body{margin:0;padding:0;width:594mm;height:841mm;overflow:hidden}
svg{display:block} *{print-color-adjust:exact;-webkit-print-color-adjust:exact}
</style><body></body></html>"""


def _validate(svg: str) -> None:
    if re.search(r"<!DOCTYPE|<!ENTITY|<\?xml-stylesheet|@import\b", svg, re.I):
        raise ValueError("SVG 只支持内嵌样式和资源，请移除外部声明。")
    try:
        root = ET.fromstring(svg)
        view = tuple(map(float, root.get("viewBox", "").replace(",", " ").split()))
    except (ET.ParseError, ValueError) as error:
        raise ValueError(f"无法解析 SVG 或 viewBox。{error}") from error
    if root.tag != "{http://www.w3.org/2000/svg}svg" or view != (0, 0, *PAPER):
        raise ValueError('请提供 SVG 根元素并设置 viewBox="0 0 594 841"。')
    for el in root.iter():
        tag = el.tag.split("}")[-1].lower()
        if tag in {"script", "foreignobject", "iframe", "animate", "set", "object", "embed"}:
            raise ValueError(f"不支持动态元素 {tag}。")
        for key, value in el.attrib.items():
            attr = key.split("}")[-1].lower()
            if attr.startswith("on"):
                raise ValueError("不允许 SVG 事件处理程序。")
            if attr in {"src", "href"} and not (
                value.startswith("#")
                or re.match(r"data:image/(png|jpeg|webp);base64,", value, re.I)
            ):
                raise ValueError("图片必须内嵌为 PNG、JPEG 或 WebP，引用须为本地锚点。")
    if re.search(r"""url\(\s*["']?(?![#'"\s]|data:)""", svg, re.I):
        raise ValueError("SVG 中包含外部样式引用。")


# Parse XML separately. Never interpolate the input into HTML or JS.
_LOAD = """
async svg => {
  const doc = new DOMParser().parseFromString(svg, 'image/svg+xml');
  if (doc.querySelector('parsererror')) throw Error('SVG 解析失败');
  const board = document.importNode(doc.documentElement, true);
  document.body.appendChild(board);
  const bounds = board.getBoundingClientRect();
  if (Math.abs(bounds.width-594*96/25.4) > .1 || Math.abs(bounds.height-841*96/25.4) > .1)
    throw Error('SVG 必须为 594mm × 841mm');
  const images = Array.from(board.querySelectorAll('image'));
  await Promise.all(images.map(el => {
    const img = new Image();
    img.src = el.href.baseVal;
    return img.decode();
  }));
  await document.fonts.ready;
  if (Array.from(document.fonts).some(face => face.status === 'error'))
    throw Error('内嵌字体加载失败');
  const scale = 594 / bounds.width;
  const boxes = [];
  const canvas = document.createElement('canvas').getContext('2d');
  for (const text of board.querySelectorAll('text')) {
    const rect = text.getBoundingClientRect();
    if (!text.textContent.trim() || rect.width === 0 || rect.height === 0) continue;
    const m = text.getScreenCTM();
    const style = getComputedStyle(text);
    const size = parseFloat(style.fontSize) * Math.hypot(m.c,m.d)*scale;
    let y = (rect.top-bounds.top)*scale, h = rect.height*scale;
    // SVG boxes include the font's full line spacing. Measure actual ink for
    // horizontal labels with a single alphabetic baseline.
    if (!text.childElementCount && !m.b && !m.c && m.d>0 &&
        text.y.baseVal.numberOfItems===1 && !text.hasAttribute('dy') &&
        ['auto','alphabetic'].includes(style.dominantBaseline)) {
      canvas.font = style.fontWeight+' 128px '+style.fontFamily;
      const ink = canvas.measureText(text.textContent);
      const baseline = text.y.baseVal[0].value*m.d + m.f - bounds.top;
      y = baseline*scale-size*ink.actualBoundingBoxAscent/128;
      h = size*(ink.actualBoundingBoxAscent+ink.actualBoundingBoxDescent)/128;
    }
    boxes.push({text:text.textContent.slice(0,80), x:(rect.left-bounds.left)*scale,
                y, w:rect.width*scale, h, pt:size*72/25.4});
  }
  const primitives = board.querySelectorAll('path,rect,line,circle,ellipse,polyline,polygon');
  return {boxes,images:images.length,primitives:primitives.length};
}
"""


def _layout(result: dict) -> dict:
    boxes = sorted(result.pop("boxes"), key=lambda b: b["x"])
    overflow, collisions = [], []
    for i, a in enumerate(boxes):
        if a["x"] < 2 or a["y"] < 2 or a["x"] + a["w"] > 592 or a["y"] + a["h"] > 839:
            overflow.append(a)
        for j in range(i + 1, len(boxes)):
            b = boxes[j]
            w = min(a["x"] + a["w"], b["x"] + b["w"]) - b["x"]
            if b["x"] >= a["x"] + a["w"]:
                break
            h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
            if w > 1 and h > 0.32 * min(a["h"], b["h"]):
                collisions.append([a["text"], b["text"], round(w, 2), round(h, 2)])
    return dict(
        result,
        blocks=len(boxes),
        minpt=min((x["pt"] for x in boxes), default=None),
        overflow=overflow,
        collisions=collisions,
    )


def _render(svg, out, proof, browser):
    with sync_playwright() as p:
        choices = (
            [{"executable_path": str(browser)}]
            if browser
            else [{"channel": "msedge"}, {"channel": "chrome"}, {}]
        )
        for params in choices:
            try:
                driver = p.chromium.launch(headless=True, **params)
                break
            except BrowserError as error:
                last_error = error
        else:
            raise RuntimeError(
                "未能启动浏览器，请检查指定路径，或运行 python -m playwright install chromium。"
            ) from last_error
        try:
            context = driver.new_context(
                java_script_enabled=False,
                offline=True,
                service_workers="block",
                device_scale_factor=0.5,
                viewport={"width": 2246, "height": 3180},
            )
            context.route("**/*", lambda route: route.abort())
            page = context.new_page()
            page.set_content(SHELL)
            result = _layout(page.evaluate(_LOAD, svg))
            page.screenshot(path=out / "proof.png")
            if not proof:
                raw = page.pdf(print_background=True, prefer_css_page_size=True)
                with pdf.open(stream=raw, filetype="pdf") as doc:
                    if len(doc) != 1 or any(
                        abs(v / MM - n) > 0.4
                        for v, n in zip((doc[0].rect.width, doc[0].rect.height), PAPER)
                    ):
                        raise ValueError("打印结果超出单页 A1，请检查画布尺寸和边距。")
                    # Chromium rounds sheet edges to device units. Keep drawing coordinates intact.
                    doc[0].set_mediabox(pdf.Rect(0, 0, PAPER[0] * MM, PAPER[1] * MM))
                    doc.set_metadata({"title": "A1", "subject": "594 × 841 mm"})
                    doc.save(str(out / "board.pdf"), garbage=3, deflate=True)
            return result
        finally:
            driver.close()


def _inspect(doc, spec):
    page = doc[0]
    dims = [round(v / MM, 3) for v in (page.rect.width, page.rect.height)]
    if tuple(dims) != PAPER:
        raise ValueError(f"成品页面尺寸错误，实测 {dims} mm。")
    text = "".join(page.get_text().split())
    missing = [s for s in spec.get("check", []) if "".join(s.split()) not in text]
    if missing or "\ufffd" in text:
        raise ValueError(f"请检查字体和 PDF 文字层，未找到检索词或发现乱码。{missing}")
    fonts = page.get_fonts()
    for font in fonts:
        if not doc.extract_font(font[0])[3]:
            raise ValueError(f"PDF 字体未嵌入。{font[3]}")
    paths = page.get_drawings()
    lines = []
    for path in paths:
        for item in path["items"]:
            if item[0] == "l":
                p, q = item[1:3]
                if abs(p.y - q.y) < 0.01 * MM:
                    lines.append((min(p.x, q.x) / MM, p.y / MM, abs(p.x - q.x) / MM))
    measured = {}
    for name, x, y, width in spec.get("measure", []):
        actual = next(
            (
                w
                for u, v, w in lines
                if abs(u - x) < 0.02 and abs(v - y) < 0.02 and abs(w - width) < 0.01
            ),
            None,
        )
        if actual is None:
            raise ValueError(
                f"尺寸线 {name} 未通过校验。起点 ({x}, {y})，目标纸面长度 {width} mm。"
            )
        measured[name] = round(actual, 4)
    return dict(
        paper_mm=dims,
        fonts_embedded=len(fonts),
        pdf_paths=len(paths),
        measures_mm=measured,
        text_chars=len(text),
    )


def _exports(page, out, dpi, edge):
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    pixels = [pix.width, pix.height]
    expected = [math.ceil(mm * dpi / 25.4) for mm in PAPER]
    if pixels != expected:
        raise ValueError(f"位图尺寸有误，期望 {expected}，实测 {pixels}。")
    pix.save(str(out / "board.png"))
    del pix
    # Render again from the PDF so a low-DPI test still gets crisp web images.
    pix = page.get_pixmap(matrix=pdf.Matrix(3100 / page.rect.height, 3100 / page.rect.height))
    with Image.frombytes("RGB", (pix.width, pix.height), pix.samples) as image:
        image.resize((round(594 * 1580 / 841), 1580), Image.Resampling.LANCZOS).save(
            out / "preview.png"
        )
        image.thumbnail((2160, 2880), Image.Resampling.LANCZOS)
        canvas = Image.new("RGB", (2160, 2880), ImageColor.getrgb(edge))
        canvas.paste(image, ((2160 - image.width) // 2, (2880 - image.height) // 2))
        srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        canvas.save(
            out / "share.jpg", quality=95, subsampling=0, progressive=True, icc_profile=srgb
        )
    return pixels


def press(
    svg: str,
    out: Path,
    spec: dict,
    *,
    proof: bool = False,
    dpi: int = 300,
    browser: str | None = None,
) -> dict:
    """Write proof.png and checks.json. Final mode adds PDF, PNG, preview and JPG."""
    if not isinstance(dpi, int) or not 1 <= dpi <= 600:
        raise ValueError("DPI 应为 1 到 600 之间的整数。")
    _validate(svg)
    out = Path(out)
    out.mkdir(exist_ok=True, parents=True)
    try:
        layout = _render(svg, out, proof, browser)
    except BrowserError as error:
        raise RuntimeError(f"浏览器校样失败，请检查内嵌资源与画布。{str(error)[:240]}") from error
    warnings = []
    if layout["overflow"]:
        warnings.append("有文字进入 2 mm 安全边距或超出纸面，请复查。")
    if layout["collisions"]:
        warnings.append("有文字包围框相交，请核对校样。")
    if layout["minpt"] is not None and layout["minpt"] < 7.5:
        warnings.append("最小字号不足 7.5 pt，请检查印刷可读性。")
    report = {"proof": proof, "layout": layout, "warnings": warnings}
    if not proof:
        file = out / "board.pdf"
        with pdf.open(file) as doc:
            report.update(_inspect(doc, spec))
            report["print_png_pixels"] = _exports(doc[0], out, dpi, spec.get("edge", "#f4f4ef"))
        report.update(ppi_export=dpi, sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    (out / "checks.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report
