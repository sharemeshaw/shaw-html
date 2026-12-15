#!/usr/bin/env python3
"""
shaw-html 生成脚本：把 content.json 渲染成一张 16:9 单屏 HTML。

用法：
  python3 scripts/build.py content.json -o 输出.html [--png 预览.png] [--no-embed-fonts]

content.json 格式（路径相对于 json 文件所在目录）：
{
  "kicker": "第三个词 · 岗位说明书",          # 一级标题上方的小标，可省略
  "h1": "什么是[[Skills]]？",                # [[ ]] 内为点缀部分（下划线/荧光笔）；需要强制换行时写 \n
  "items": [                                 # 二级标题 3–5 条，**加粗**
    "新同事什么都懂一点",
    "但不知道**规章制度**",
    {"text": "带三级标题的写法", "sub": ["三级 1", "三级 2"]}   # 仅在用户明确要求三级标题时使用
  ],
  "style": "underline",                      # underline(默认) | serif | marker | dot
  "accent": "coral",                         # coral(默认) | navy | mist | #RRGGBB
  "art": {"svg": "art.svg"}                  # 或 {"image": "shaw-ip.png"}
}

只依赖 Python 3 标准库；fontTools 与 Pillow 可选（有则嵌入字体子集、读取图片尺寸）。
"""
import argparse, base64, html, json, os, re, struct, subprocess, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEMPLATE = os.path.join(ROOT, "assets", "template.html")

ACCENTS = {"coral": "#E86D5C", "navy": "#28486E", "mist": "#BBD8E8"}
STYLES = {"underline": "", "serif": "s-serif", "marker": "s-marker", "dot": "s-dot"}
INK = "#16171a"

COL_W = 820            # 左栏宽度
TEXT_W = COL_W - 72    # 二级标题可用宽度（减去序号列）

warnings = []
def warn(msg): warnings.append(msg)

# ---------------- 颜色 ----------------
def hex2rgb(h):
    h = h.lstrip("#"); return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
def rgb2hex(c): return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)
def mix_white(h, a):  # a = 点缀色占比
    r = hex2rgb(h); return rgb2hex([255 + (v - 255) * a for v in r])
def luminance(h):
    def ch(v):
        v /= 255; return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex2rgb(h); return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)

# ---------------- 文字宽度估算 ----------------
def units(s):
    """以 1 个汉字宽为单位估算字符串宽度。全角标点按标点挤压后的半宽计。"""
    u = 0.0
    for ch in s:
        if ch in "，。、：；！？“”‘’（）《》【】「」…—":
            u += 0.5
        elif unicodedata.east_asian_width(ch) in ("W", "F"):
            u += 1.0
        elif ch == " ":
            u += 0.28
        elif ch.isupper():
            u += 0.66
        else:
            u += 0.55
    return u

def strip_marks(s): return re.sub(r"\*\*|\[\[|\]\]", "", s)

# ---------------- 一级标题 ----------------
LAT = re.compile(r"(?<![&#A-Za-z0-9])([A-Za-z0-9][A-Za-z0-9 .+\-]*[A-Za-z0-9]|[A-Za-z0-9])(?![A-Za-z0-9]*;)")
def wrap_latin(escaped):
    # 只在文本里包裹拉丁字母段，避免中英文贴在一起
    return LAT.sub(lambda m: '<span class="lat">%s</span>' % m.group(1), escaped)

def render_h1(raw):
    plain = strip_marks(raw).replace("\\n", "\n")
    lines = plain.split("\n")
    widest = max(units(l) for l in lines)
    if len(lines) > 1:
        size, wrap = 96, "normal"
    else:
        for size in (112, 104, 96):
            if widest * size <= COL_W: break
        else:
            size = 96
        wrap = "nowrap" if widest * size <= COL_W else "normal"
        if wrap == "normal":
            warn("一级标题过长（约 %.1f 字宽），已退为两行。建议压缩到一行：7 字以内最佳，最多 10 字。" % widest)
    if len(lines) == 1 and widest > 7.5:
        warn("一级标题约 %.1f 字宽，超过 7 字，已缩小字号到 %dpx。" % (widest, size))
    out = []
    for part in re.split(r"(\[\[.*?\]\])", raw.replace("\\n", "\n")):
        if part.startswith("[[") and part.endswith("]]"):
            out.append('<span class="u">%s</span>' % wrap_latin(html.escape(part[2:-2])))
        else:
            out.append(wrap_latin(html.escape(part)))
    h = "".join(out).replace("\n", "<br>")
    if "[[" not in raw:
        warn("一级标题没有 [[ ]] 点缀部分，建议选一个关键词加点缀。")
    return h, size, wrap

# ---------------- 二级 / 三级标题 ----------------
def inline(s):
    e = html.escape(s)
    e = re.sub(r"\*\*(.+?)\*\*", r"<em>\1</em>", e)
    return wrap_latin_in_text(e)

def wrap_latin_in_text(e):
    return e  # 正文中英文由字体自然处理，不额外加间距

def render_items(items):
    lis, has_h3, lens, bolds = [], False, [], 0
    for i, it in enumerate(items):
        if isinstance(it, str): it = {"text": it}
        t = it["text"]; sub = it.get("sub") or []
        u = units(strip_marks(t)); lens.append(u)
        bolds += t.count("**") // 2
        size = 38 if any((isinstance(x, dict) and x.get("sub")) for x in items) else 42
        if u * size > TEXT_W:
            warn("第 %02d 条约 %.1f 字宽，会折成两行，请缩短：%s" % (i + 1, u, strip_marks(t)))
        h3 = ""
        if sub:
            has_h3 = True
            if len(sub) > 3: warn("第 %02d 条的三级标题超过 3 条。" % (i + 1))
            h3 = '\n        <div class="h3">%s</div>' % "".join("<div>%s</div>" % inline(x) for x in sub)
        lis.append('      <li><b>%02d</b><span>%s</span>%s</li>' % (i + 1, inline(t), h3))
    n = len(items)
    if not 3 <= n <= 5: warn("二级标题有 %d 条，建议 3–5 条。" % n)
    if n >= 3 and max(lens) - min(lens) <= 3:
        warn("二级标题长度太接近（%s 字宽），节奏会显得机械。至少放一条短句和一条长句。" % "、".join("%.0f" % l for l in lens))
    if bolds > 4: warn("加粗有 %d 处，建议每页不超过 3–4 处。" % bolds)
    return "\n".join(lis), has_h3

# ---------------- 插画 ----------------
def img_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im: return im.size
    except Exception:
        pass
    with open(path, "rb") as f: head = f.read(32)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", head[16:24])
    with open(path, "rb") as f:  # JPEG
        f.read(2)
        while True:
            m, = struct.unpack(">H", f.read(2)); ln, = struct.unpack(">H", f.read(2))
            if 0xFFC0 <= m <= 0xFFC3:
                f.read(1); h, w = struct.unpack(">HH", f.read(4)); return w, h
            f.read(ln - 2)

def render_art(art, base):
    if not art:
        warn("没有插画（art）。默认应由你用 SVG 画一张核心观点的示意插画。")
        return "", {}
    if "svg" in art:
        svg = open(os.path.join(base, art["svg"]), encoding="utf-8").read()
        svg = re.sub(r"<\?xml.*?\?>", "", svg).strip()
        if 'viewBox="0 0 720 740"' not in svg:
            warn("SVG 的 viewBox 建议为 0 0 720 740，否则比例可能不对。")
        svg = re.sub(r'(<svg\b[^>]*?)\s(width|height)="[^"]*"', r"\1", svg)
        svg = re.sub(r'(<svg\b[^>]*?)\s(width|height)="[^"]*"', r"\1", svg)
        return svg, {}
    if "image" in art:
        p = os.path.join(base, art["image"])
        w, h = img_size(p)
        if max(w, h) < 1200: warn("插画分辨率偏低（%dx%d），放大后可能发虚，建议长边 ≥ 1600px。" % (w, h))
        ext = os.path.splitext(p)[1].lower().lstrip(".")
        mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}.get(ext, "png")
        data = base64.b64encode(open(p, "rb").read()).decode()
        r = h / w
        if r >= 1.35:   # 站立、竖向：高度与左侧文字块对齐
            H = 800; W = H / r; bottom = -32; left = "44%"
        else:           # 坐姿、横向、方形：按区域等比放入，避免显得过大
            k = min(680 / w, 640 / h); W, H = w * k, h * k; bottom = round((740 - H) / 2); left = "50%"
        geo = {"IMG_LEFT": left, "IMG_BOTTOM": str(bottom), "IMG_W": str(round(W)), "IMG_H": str(round(H))}
        return '<img src="data:image/%s;base64,%s" alt="插画">' % (mime, data), geo
    warn("art 字段格式不对，应为 {\"svg\": ...} 或 {\"image\": ...}。")
    return "", {}

# ---------------- 字体嵌入 ----------------
FONT_HINTS = ("notosanscjk", "notosanssc", "sourcehansans", "思源黑体", "notoserifcjk", "notoserifsc", "sourcehanserif", "思源宋体")
def font_dirs():
    d = [os.path.join(ROOT, "assets", "fonts"), "/usr/share/fonts", "/usr/local/share/fonts",
         os.path.expanduser("~/.fonts"), os.path.expanduser("~/.local/share/fonts"),
         os.path.expanduser("~/Library/Fonts"), "/Library/Fonts", "/System/Library/Fonts"]
    win = os.environ.get("WINDIR")
    if win: d.append(os.path.join(win, "Fonts"))
    if os.environ.get("LOCALAPPDATA"): d.append(os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Fonts"))
    return [x for x in d if os.path.isdir(x)]

def scan_fonts():
    from fontTools.ttLib import TTFont, TTCollection
    found = []  # (serif, weight, path, index)
    for d in font_dirs():
        for root, _, files in os.walk(d):
            for fn in files:
                low = fn.lower().replace(" ", "").replace("-", "").replace("_", "")
                if not low.endswith((".ttc", ".otc", ".otf", ".ttf")) or not any(h in low for h in FONT_HINTS):
                    continue
                path = os.path.join(root, fn)
                try:
                    fonts = TTCollection(path).fonts if low.endswith((".ttc", ".otc")) else [TTFont(path, lazy=True)]
                except Exception:
                    continue
                for idx, f in enumerate(fonts):
                    try:
                        name = (f["name"].getDebugName(16) or f["name"].getDebugName(1) or "")
                        wt = f["OS/2"].usWeightClass
                    except Exception:
                        continue
                    n = name.replace(" ", "").lower()
                    if not (n.endswith("sc") or "cjksc" in n or n.endswith("cn") or "sanssc" in n or "serifsc" in n):
                        continue
                    serif = "serif" in n
                    found.append((serif, wt, path, idx if low.endswith((".ttc", ".otc")) else None))
    return found

def pick(found, serif, weight):
    c = [f for f in found if f[0] == serif]
    if not c: return None
    return min(c, key=lambda f: abs(f[1] - weight))

def subset_face(entry, text, family, weight):
    from fontTools.ttLib import TTFont
    from fontTools import subset
    serif, wt, path, idx = entry
    font = TTFont(path, fontNumber=idx) if idx is not None else TTFont(path)
    opts = subset.Options(); opts.layout_features = ["*"]; opts.name_IDs = []; opts.notdef_outline = True
    try:
        import brotli  # noqa
        opts.flavor = "woff2"; fmt = "woff2"
    except Exception:
        opts.flavor = "woff"; fmt = "woff"
    sub = subset.Subsetter(opts); sub.populate(text=text); sub.subset(font)
    import io
    buf = io.BytesIO(); font.flavor = opts.flavor; font.save(buf)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return "@font-face{font-family:'%s';font-weight:%d;font-style:normal;src:url(data:font/%s;base64,%s) format('%s')}" % (family, weight, fmt, b64, fmt)

def embed_fonts(text, need_serif):
    try:
        import fontTools  # noqa
    except Exception:
        warn("未安装 fontTools，字体未嵌入（pip install fonttools 后重跑可嵌入）。页面会使用在线字体或系统字体。")
        return "", True
    found = scan_fonts()
    faces, missing = [], False
    text = "".join(sorted(set(text + "0123456789·—-–?？！!、，。：；“”‘’《》（）ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz ")))
    for w in (400, 500, 700, 900):
        e = pick(found, False, w)
        if e: faces.append(subset_face(e, text, "Shaw Sans", w))
        else: missing = True
    if need_serif:
        e = pick(found, True, 900)
        if e: faces.append(subset_face(e, text, "Shaw Serif", 900))
        else: missing = True
    if missing:
        warn("本机没找到思源黑体/思源宋体（Noto Sans/Serif CJK SC），部分字重未嵌入。可把字体文件放进 assets/fonts/ 后重跑。")
    return "\n".join(faces), missing

GOOGLE = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
          '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700;900&family=Noto+Serif+SC:wght@900&display=swap" rel="stylesheet">')

# ---------------- 主流程 ----------------
def visible_text(s):
    s = re.sub(r"<[^>]+>", " ", s); return html.unescape(s)

def build(cfg, base, out, embed=True):
    style = cfg.get("style", "underline")
    if style not in STYLES: warn("未知样式 %s，已用 underline。" % style); style = "underline"
    acc = cfg.get("accent", "coral"); acc = ACCENTS.get(acc, acc)
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", acc): warn("点缀色格式不对，已用珊瑚红。"); acc = ACCENTS["coral"]
    light = luminance(acc) > 0.45
    h1, size, wrap = render_h1(cfg["h1"])
    items, has_h3 = render_items(cfg["items"])
    art, geo = render_art(cfg.get("art"), base)
    kicker = html.escape(cfg.get("kicker", ""))
    title = html.escape(cfg.get("title") or strip_marks(cfg["h1"]).replace("\\n", " "))

    rep = {
        "TITLE": title, "KICKER": kicker, "H1": h1, "H1_SIZE": str(size), "H1_WRAP": wrap,
        "ITEMS": items, "ART": art, "ACCENT": acc, "ACCENT_INK": INK if light else acc,
        "TINT1": mix_white(acc, .14), "TINT2": mix_white(acc, .32), "TINT3": mix_white(acc, .55),
        "HL": acc if light else mix_white(acc, .32),
        "STAGE_CLASS": " ".join(x for x in (STYLES[style], "has-h3" if has_h3 else "") if x),
        "IMG_LEFT": "50%", "IMG_BOTTOM": "0", "IMG_W": "0", "IMG_H": "0",
    }
    rep.update(geo)
    tpl = open(TEMPLATE, encoding="utf-8").read()
    for k, v in rep.items(): tpl = tpl.replace("{{%s}}" % k, v)

    faces, link = "", GOOGLE
    if embed:
        txt = visible_text(h1 + items + kicker + title) + visible_text(art if art.startswith("<svg") else "")
        faces, missing = embed_fonts(txt, style == "serif")
        link = GOOGLE if (missing or not faces) else ""
    tpl = tpl.replace("{{FONT_FACE}}", faces).replace("{{FONT_LINK}}", link)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "w", encoding="utf-8").write(tpl)

def screenshot(html_path, png):
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        warn("未安装 playwright，跳过预览截图。"); return
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto("file://" + os.path.abspath(html_path), wait_until="load"); pg.wait_for_timeout(400)
        pg.screenshot(path=png); b.close()

def main():
    ap = argparse.ArgumentParser(description="shaw-html：生成 16:9 单屏演讲页")
    ap.add_argument("content"); ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--png", help="同时输出一张 1920x1080 预览截图（需要 playwright）")
    ap.add_argument("--no-embed-fonts", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(a.content, encoding="utf-8"))
    build(cfg, os.path.dirname(os.path.abspath(a.content)), a.out, embed=not a.no_embed_fonts)
    if a.png: screenshot(a.out, a.png)
    print("已生成：%s（%.0f KB）" % (a.out, os.path.getsize(a.out) / 1024))
    for w in warnings: print("提示：" + w)

if __name__ == "__main__":
    main()
