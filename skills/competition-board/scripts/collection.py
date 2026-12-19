"""Package complete local exports into a portable, offline gallery."""

import json
import math
import re
import shutil
import unicodedata
from html import escape
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageOps

FILES = ("board.pdf", "board.png", "board.svg", "preview.png", "share.jpg", "meta.json")
LINKS = (("board.pdf", "PDF"), ("board.png", "PNG"), ("board.svg", "SVG"), ("share.jpg", "分享图"))
FIELDS = ("title", "english", "topic", "discipline", "accent")


def _read(folder: Path) -> dict:
    for name in FILES:
        path = folder / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"缺少成品文件或文件无效，请先完整导出。{path}")
    data = json.loads((folder / "meta.json").read_text("utf-8-sig"))
    if not isinstance(data, dict) or not all(isinstance(data.get(k, ""), str) for k in FIELDS):
        raise ValueError(f"作品信息应为包含文本字段的 JSON 对象。{folder / 'meta.json'}")
    meta = {k: data.get(k, "").strip() for k in FIELDS}
    if not meta["title"]:
        raise ValueError(f"作品标题不能为空。{folder / 'meta.json'}")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", meta["accent"]):
        meta["accent"] = "#116456"
    return meta


def _filename(number, title):
    # Archive paths remain flat, including on Windows and Unicode-normalizing systems.
    text = unicodedata.normalize("NFKC", title)
    clean = "".join(c for c in text if c.isalnum() or c in " _-").strip()[:48]
    return f"{number}-{clean or '作品'}"


def _card(number, meta):
    stem = _filename(number, meta["title"])
    links = "".join(
        f'<a href="{number}/{file}" download="{stem}{Path(file).suffix}">{label} ↓</a>'
        for file, label in LINKS
    )
    title = escape(meta["title"])
    detail = escape(" · ".join(t for t in (meta["discipline"], meta["topic"]) if t))
    return f"""<article>
<button class="sheet" aria-label="放大 {title}"><img src="{number}/preview.png" alt="{title}" loading="lazy"></button>
<h2><i style="background:{meta["accent"]}"></i><small>{number}</small> {title} <span>{escape(meta["english"])}</span></h2>
<p>{detail}</p><nav>{links}</nav></article>"""


def collect(dest: Path, inputs: list[Path]) -> None:
    """Collect finished exports in input order. Never merge into an existing folder."""
    if not inputs:
        raise ValueError("请至少提供一张已正式导出的展板。")
    dest = Path(dest)
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"输出位置已存在，请另选新目录。{dest}")
    rows = [(Path(src), _read(Path(src))) for src in inputs]
    count = len(rows)
    digits = max(2, len(str(count)))
    cols = math.ceil(math.sqrt(count))
    lines = math.ceil(count / cols)
    width = min(720, 4620 // cols)
    height = round(width * 841 / 594)
    gap = max(1, width // 40)
    if width < 1:
        raise ValueError("请将作品分成较小的批次。")
    overview = Image.new(
        "RGB", ((width + gap) * cols + gap, (height + gap) * lines + gap), "#e6e5de"
    )
    cards = []
    for index, (src, meta) in enumerate(rows):
        number = str(index + 1).zfill(digits)
        cards.append(_card(number, meta))
        with Image.open(src / "preview.png") as im:
            preview = ImageOps.contain(im.convert("RGB"), (width, height), Image.Resampling.LANCZOS)
        y, x = divmod(index, cols)
        # Center a partial final row.
        shift = (cols * lines - count) * (width + gap) // 2 if y == lines - 1 else 0
        left = gap + x * (width + gap) + (width - preview.width) // 2 + shift
        top = gap + y * (height + gap) + (height - preview.height) // 2
        overview.paste(preview, (left, top))

    dest.mkdir(parents=True, exist_ok=False)
    with ZipFile(dest / "print.zip", "x") as pdfs, ZipFile(dest / "share.zip", "x") as photos:
        for index, (src, meta) in enumerate(rows, 1):
            number = str(index).zfill(digits)
            folder = dest / number
            folder.mkdir()
            for name in FILES:
                shutil.copyfile(src / name, folder / name)
            stem = _filename(number, meta["title"])
            pdfs.write(folder / "board.pdf", f"{stem}.pdf")
            photos.write(folder / "share.jpg", f"{stem}.jpg")
    overview.save(dest / "overview.jpg", quality=94, subsampling=0)
    page = _HTML.replace("@count@", str(count)).replace("@cards@", "\n".join(cards))
    (dest / "index.html").write_text(page, encoding="utf-8")


_HTML = """<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>竞赛展板 · 作品集</title>
<style>
*{box-sizing:border-box}
:root{font:15px/1.5 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;color:#191e1d;background:#f6f5f0;--pad:clamp(16px,4vw,84px)}
body,h1,h2,p{margin:0}
body{max-width:1840px;padding:0 var(--pad) 40px;margin:auto}
button,a{font:inherit;color:inherit;cursor:pointer;border:0;padding:0;text-decoration:none;background:transparent}
button:focus-visible,a:focus-visible{outline:3px solid #f06631;outline-offset:3px}
header,aside,nav,h2{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header{justify-content:space-between;padding:32px 0 18px;border-bottom:2px solid;margin-bottom:30px}
h1{font-size:clamp(22px,3vw,36px);letter-spacing:.04em}
small,span{font:500 13px/1.5 ui-monospace,monospace;letter-spacing:.06em}
header small{display:block;color:#53635c}
nav{font-size:13px;gap:20px}
nav a:hover{color:#cf4610;text-decoration:underline;text-underline-offset:4px}
main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:42px 26px}
article{min-width:0;max-width:620px;overflow-wrap:anywhere}
article:only-child{justify-self:center;width:100%}
.sheet{display:block;width:100%;cursor:zoom-in}
.sheet img{display:block;width:100%;aspect-ratio:594/841;object-fit:contain;box-shadow:0 3px 10px #10161916;transition:box-shadow .2s}
.sheet:hover img{box-shadow:0 6px 18px #10161932}
h2{margin-top:15px;font-weight:680;font-size:20px;gap:9px}
i{width:10px;height:10px;border-radius:50%}
h2 small,span,p{color:#595e5b}
h2 span{margin-left:auto}
p{margin:4px 0 12px;font-size:14px}
article nav{border-top:1px solid #c9cbc6;padding-top:10px}
dialog{background:#131615;color:#fbfbf8;max-width:none;max-height:none;width:100%;height:100%;border:none;padding:0}
dialog[open]{display:flex;flex-direction:column}
body:has(dialog[open]){overflow:hidden}
aside{padding:12px var(--pad);gap:8px}
aside button{padding:5px 11px;border:1px solid #58605c;border-radius:4px}
aside button:hover{background:#3d4540}
aside b{margin-right:auto;max-width:50vw;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#stage{flex:1;position:relative;overflow:hidden;touch-action:none;cursor:grab}
#stage:active{cursor:grabbing}
#stage img{position:absolute;left:0;top:0;transform-origin:0 0;pointer-events:none;user-select:none}
@media(max-width:700px){header{padding-top:22px;margin-bottom:18px}aside{gap:6px}aside b{max-width:none;width:100%}aside button{font-size:14px;padding:6px 9px}nav{gap:14px}}
</style></head>
<body><header><div><small>DESIGN PORTFOLIO　/　A1</small><h1>竞赛展板</h1></div>
<nav><a href="overview.jpg" download>总览图 ↓</a><a href="print.zip" download>印刷文件 × @count@ ↓</a><a href="share.zip" download>分享图 × @count@ ↓</a></nav>
</header><main>@cards@</main>
<dialog aria-labelledby="caption">
<aside><b id="caption" aria-live="polite"></b>
<button id="prev" aria-label="上一张">←</button><button id="next" aria-label="下一张">→</button>
<button id="minus" aria-label="缩小">−</button><button id="fit">适合窗口</button>
<button id="plus" aria-label="放大">＋</button><button id="close" autofocus>关闭</button></aside>
<div id="stage"><img alt=""></div></dialog>
<script>
const get=id=>document.getElementById(id), dialog=document.querySelector('dialog')
const cards=[...document.querySelectorAll('article')], stage=get('stage'), image=stage.querySelector('img')
const w=2376, h=3364
let current=0, base, scale, x, y, drag
image.width=w;image.height=h
function paint(){
  const clamp=(v,n,area)=>n<area?(area-n)/2:Math.max(area-n,Math.min(0,v))
  x=clamp(x,w*scale,stage.clientWidth)
  y=clamp(y,h*scale,stage.clientHeight)
  image.style.transform='translate('+x+'px,'+y+'px) scale('+scale+')'
}
function fit(){
  if(!dialog.open)return
  base=scale=Math.min((stage.clientWidth-16)/w,(stage.clientHeight-16)/h)
  x=y=0;paint()
}
function show(i){
  current=(i+cards.length)%cards.length
  const card=cards[current]
  get('caption').textContent=card.querySelector('h2').textContent
  image.alt=card.querySelector('img').alt
  image.src=card.querySelector('a[href$=".svg"]').href
  if(!dialog.open)dialog.showModal()
  drag=null;fit()
}
function zoom(f,a=stage.clientWidth/2,b=stage.clientHeight/2){
  const old=scale
  scale=Math.max(base,Math.min(scale*f,Math.max(4,base*8)))
  x=a-(a-x)*scale/old;y=b-(b-y)*scale/old;paint()
}
cards.forEach((card,i)=>card.querySelector('button').onclick=()=>show(i))
get('minus').onclick=()=>zoom(.8)
get('plus').onclick=()=>zoom(1.25)
get('fit').onclick=fit
get('close').onclick=()=>dialog.close()
get('prev').onclick=()=>show(current-1)
get('next').onclick=()=>show(current+1)
if(cards.length===1)get('next').hidden=get('prev').hidden=true
dialog.onkeydown=e=>{
  if(e.key==='ArrowRight')show(current+1)
  if(e.key==='ArrowLeft')show(current-1)
  if(e.key==='0')fit()
  if(e.key==='+'||e.key==='=')zoom(1.25)
  if(e.key==='-')zoom(.8)
}
stage.onwheel=e=>{
  e.preventDefault()
  const r=stage.getBoundingClientRect()
  zoom(e.deltaY<0?1.2:1/1.2,e.clientX-r.left,e.clientY-r.top)
}
stage.onpointerdown=e=>{
  stage.setPointerCapture(e.pointerId)
  drag=[e.clientX-x,e.clientY-y]
}
stage.onpointermove=e=>{if(drag){x=e.clientX-drag[0];y=e.clientY-drag[1];paint()}}
stage.onlostpointercapture=()=>drag=null
stage.ondblclick=()=>scale>base?fit():zoom(2)
window.onresize=fit
</script></body></html>"""
