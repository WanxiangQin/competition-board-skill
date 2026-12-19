"""Pinned CJK sources and self-contained CSS for print, proof and SVG."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import xml.etree.ElementTree as ET
from http.client import HTTPException
from pathlib import Path
from time import sleep
from urllib.request import urlopen

REVISION = "ba5b6e57f9ba58c967fbe54dafb5eaa12fcc77c9"
BASE = f"https://raw.githubusercontent.com/google/fonts/{REVISION}/ofl/"
# Cache name, upstream path, byte count, SHA-256.
SOURCES = (
    (
        "NotoSansSC-OFL.txt",
        "notosanssc/OFL.txt",
        4388,
        "1c05c68c34f9708415aada51f17e1b0092d2cea709bf4a94cd38114f9e73d7d9",
    ),
    (
        "NotoSansSC-VF.ttf",
        "notosanssc/NotoSansSC%5Bwght%5D.ttf",
        17772300,
        "a3041811a78c361b1de50f953c805e0244951c21c5bd412f7232ef0d899af0da",
    ),
    (
        "NotoSerifSC-OFL.txt",
        "notoserifsc/OFL.txt",
        4350,
        "5e0da210fb04058a8c0087985d2d456b931c2579811a49655721d3cf0c36b6d6",
    ),
    (
        "NotoSerifSC-VF.ttf",
        "notoserifsc/NotoSerifSC%5Bwght%5D.ttf",
        25125512,
        "050080d9255a86808f2945bffac582b31ef32bc36411ce29563b4961670c66f9",
    ),
)


def _check(path: Path, size: int, digest: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"缺少 {path}，请先运行字体下载命令或离线准备字体。")
    if path.stat().st_size != size or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"字体文件校验失败，已保留原文件 {path}。请检查来源或改用空缓存。")


def check_fonts(cache: Path) -> None:
    """Validate the font and license files offline. Raise on failure."""
    for name, _, size, digest in SOURCES:
        _check(Path(cache) / name, size, digest)


def fetch_fonts(cache: Path) -> None:
    """Explicit network operation. Download only missing, byte-verified files."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    for name, remote, size, digest in SOURCES:
        dest = cache / name
        if dest.exists():
            _check(dest, size, digest)
            continue
        for attempt in range(3):
            try:
                with urlopen(BASE + remote, timeout=90) as response:
                    data = response.read(size + 1)
                if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                    raise OSError(f"{name} 下载校验失败")
                break
            except (OSError, HTTPException) as exc:
                if attempt == 2:
                    raise OSError(f"未能下载 {name}，请按 references/fonts.md 离线准备。") from exc
                sleep(2**attempt)
        try:
            with dest.open("xb") as stream:
                stream.write(data)
        except FileExistsError:
            _check(dest, size, digest)
    check_fonts(cache)


def _alphabets(svg: str) -> dict[str, set[int]]:
    # Read text nodes and nested spans, excluding title, CSS, paths and image URIs.
    if "<!DOCTYPE" in svg:
        raise ValueError("请使用不含 DOCTYPE 的 SVG。")
    result = {"Sans": set(), "Serif": set()}

    def visit(node, kind, active):
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in {"title", "desc", "metadata", "style", "script"}:
            return
        classes = set(node.get("class", "").split())
        if "song" in classes:
            kind = "Serif"
        elif classes.intersection({"cn", "ar", "mo"}):
            kind = "Sans"
        active = active or tag == "text"

        def collect(value):
            if active and value:
                result[kind].update(ord(c) for c in value if c not in "\n\r\t")

        collect(node.text)
        for child in node:
            visit(child, kind, active)
            collect(child.tail)

    visit(ET.fromstring(svg), "Sans", False)
    return result


def _faces(cache: Path, kind: str, codes: set[int]):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    family = "Board " + kind + " SC"
    source = cache / f"Noto{kind}SC-VF.ttf"
    license_text = (cache / f"Noto{kind}SC-OFL.txt").read_text(encoding="utf-8")
    with TTFont(source, recalcTimestamp=False) as font:
        missing = sorted(codes.difference(font.getBestCmap()))
        if missing:
            sample = ", ".join(f"{chr(i)!r} U+{i:04X}" for i in missing[:10])
            raise ValueError(f"{source.name} 不含这些字符 {sample}，请替换符号或绘制矢量图形。")
        options = subset.Options()
        options.hinting = False
        options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 16, 17]
        subsetter = subset.Subsetter(options=options)
        subsetter.populate(unicodes=codes)
        subsetter.subset(font)
        weights = (700,) if kind == "Serif" else (400, 500, 600, 700, 800)
        for weight in weights:
            instance = instantiateVariableFont(font, {"wght": weight}, inplace=False)
            # Give each derived face its own names and retain upstream notices.
            face = f"{family} {weight}"
            psname = family.replace(" ", "") + "-" + str(weight)
            names = instance["name"]
            for key, value in {
                1: face,
                2: "Regular",
                3: psname,
                4: face,
                6: psname,
                13: license_text,
                16: family,
                17: str(weight),
            }.items():
                names.removeNames(nameID=key)
                names.setName(value, key, 3, 1, 0x409)
            data = io.BytesIO()
            instance.save(data)
            encoded = base64.b64encode(data.getvalue()).decode("ascii")
            yield (
                f'@font-face{{font-family:"{family}";font-weight:{weight};'
                f'src:url("data:font/ttf;base64,{encoded}") format("truetype")}}'
            )


def font_css(svg: str, cache: Path) -> str:
    """Build CSS from SVG source before adding its style element. Never fetch."""
    alphabets = _alphabets(svg)
    cache = Path(cache)
    check_fonts(cache)
    rules = [
        rule for kind, codes in alphabets.items() if codes for rule in _faces(cache, kind, codes)
    ]
    rules.extend(
        (
            'svg,.cn,.ar,.mo{font-family:"Board Sans SC",sans-serif;font-kerning:none}',
            '.song{font-family:"Board Serif SC",serif;font-weight:700}',
            "text{font-synthesis:none}",
        )
    )
    return "\n".join(rules)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="准备或校验展板字体")
    parser.add_argument("action", choices=("fetch", "check"))
    parser.add_argument("cache", type=Path, help="独立字体缓存目录")
    args = parser.parse_args()
    try:
        (fetch_fonts if args.action == "fetch" else check_fonts)(args.cache)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(f"字体与许可文件校验通过 {args.cache}")
