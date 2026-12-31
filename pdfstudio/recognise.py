"""Edit pages whose letters are pictures or drawn shapes. SPDX-License-Identifier: AGPL-3.0-or-later.

Tesseract finds the words. When a line is changed, only the changed words are
replaced: drawn letters are taken out of the page itself, so the background
stays exactly as it was; letters inside a picture are covered with the colour
around them. Word boxes are kept in the coordinates of the page as it was shown
when it was read (the line's angle).
"""
import re, tempfile
from pathlib import Path
from statistics import median
import fitz
from PIL import Image, ImageChops, ImageFilter, ImageStat
from . import engine, textedit as T

DPI = 300
LOW = set("gjpqy,;()[]{}|/Q_@$")          # letters that reach below the line
TALL = set("bdfhklti0123456789!?&%/|()[]{}£€")

# ---- reading ------------------------------------------------------------
def read_page(project, ref, lang):
    angle = T.load(project, ref)["angle"]; k = DPI/72; image = T.picture(project, ref, k, angle)
    lines = lines_from_tsv(tesseract(image, lang, "3"), image, k, angle)
    # Second look for small separate words the first pass left out
    rest = image.copy()
    for line in lines:
        for w in line["words"]: rest.paste(w["back"], tuple(round(v*k)+d for v, d in zip(w["box"], (-4, -4, 4, 4))))
    extra = lines_from_tsv(tesseract(rest, lang, "11"), image, k, angle)
    return lines+[line for line in extra if len(line["text"]) > 1 and line["size"] < 40 and all(w["conf"] >= 75 for w in line["words"])]

def tesseract(image, lang, mode):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"page.png"; image.save(path, dpi=(DPI, DPI))
        result = engine.tesseract_run([str(path), "stdout", "--dpi", str(DPI), "-l", lang, "--psm", mode, "tsv"], capture_output=True, timeout=300)
    if result.returncode: raise RuntimeError("The text could not be recognised. "+result.stderr.decode("utf-8", "replace").strip()[-160:])
    return result.stdout.decode("utf-8", "replace")

def combine(live, read):
    """Real text plus recognised lines, without showing the same words twice."""
    def middle_in(b, box): x, y = (b[0]+b[2])/2, (b[1]+b[3])/2; return box[0] <= x <= box[2] and box[1] <= y <= box[3]
    return [l for l in live if not any(middle_in(l["bbox"], r["bbox"]) for r in read)]+read

def without_live(read, live):
    """Drop recognised lines that are already real text."""
    def middle_in(b, box): x, y = (b[0]+b[2])/2, (b[1]+b[3])/2; return box[0] <= x <= box[2] and box[1] <= y <= box[3]
    return [r for r in read if not any(middle_in(r["bbox"], l["bbox"]) or middle_in(l["bbox"], r["bbox"]) for l in live)]

def after_erase(read, rect, page_size):
    """Forget words whose middle was erased."""
    result = []
    for line in read:
        def alive(w):
            x, y = T.to_page(((w["box"][0]+w["box"][2])/2, w["base"]-.3*w["size"]), page_size, line["angle"]); return not (rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3])
        words = [w for w in line["words"] if alive(w)]
        if len(words) == len(line["words"]): result.append(line)
        elif words: result.append(finish_line(build_line(words, line["angle"]), page_size))
    return result

def lines_from_tsv(tsv, image, k, angle):
    groups = {}
    for row in tsv.splitlines()[1:]:
        v = row.split("\t")
        if len(v) < 12 or v[0] != "5" or not v[11].strip(): continue
        x, y, w, h = (int(n) for n in v[6:10]); conf = float(v[10])
        dots = all(c in ".…-–—=·" for c in v[11].strip())
        if conf < (60 if dots else 25) or h < (3 if dots else 8) or w < 2: continue
        text = "I" if v[11].strip() == "|" else v[11].strip()
        groups.setdefault(tuple(v[1:5]), []).append(dict(text=text, box=(x/k, y/k, (x+w)/k, (y+h)/k), conf=conf, live=False))
    result = []
    for words in groups.values():
        part = []
        for word in sorted(words, key=lambda w: w["box"][0]):
            if part and word["box"][0]-part[-1]["box"][2] > 1.5*max(6, median(w["box"][3]-w["box"][1] for w in words)): result.append(part); part = []
            part.append(word)
        result.append(part)
    for words in result: measure(words)
    lines = []
    for words in joined(result):
        # A bullet is often read as a letter; it stays on the page untouched
        while len(words) > 1 and len(words[0]["text"]) == 1 and not words[0]["text"].isdigit() and words[0]["text"] not in "AIaiEeOoÇçYy£€" or len(words) > 1 and words[0]["text"] in ("e", "o", "°", "¢", "*") and words[1]["box"][0]-words[0]["box"][2] > .7*(words[1]["box"][3]-words[1]["box"][1]):
            words = words[1:]
        text = " ".join(w["text"] for w in words)
        if not any(c.isalnum() for c in text) or sum(w["conf"] for w in words) < 45*len(words): continue
        measure(words); lines.append(build_line(words, angle, image, k))
    # Bold means clearly thicker than the usual letter on this page
    usual = [w["stroke"] for line in lines for w in line["words"] if len(w["text"]) > 2 and w["stroke"]]; usual = median(usual) if usual else .08
    for line in lines:
        for w in line["words"]: w["bold"] = w["stroke"] > max(.075, 1.2*usual)
    return lines

def joined(groups):
    """Put pieces of one printed line back together when they were read separately."""
    result = []
    for words in sorted(groups, key=lambda g: g[0]["box"][0]):
        for other in result:
            a, b = other[-1], words[0]
            if abs(a["base"]-b["base"]) < .15*max(a["size"], b["size"]) and max(a["size"], b["size"]) < 1.3*min(a["size"], b["size"]) and -.1*a["size"] < b["box"][0]-a["box"][2] < .7*a["size"]: other += words; break
        else: result.append(list(words))
    return sorted(result, key=lambda g: (g[0]["base"], g[0]["box"][0]))

def measure(words):
    """Work out the base line and letter size from the word boxes."""
    known = [w for w in words if any(c.isalnum() for c in w["text"])] or words
    flat = [w["box"][3] for w in known if not set(w["text"]) & LOW]
    sizes = []
    base = median(flat) if flat else None
    if base is None:
        w = known[0]; h = w["box"][3]-w["box"][1]; tall = any(c.isupper() or c in TALL for c in w["text"]); base = w["box"][3]-h*(.21/.93 if tall else .21/.74)
    for w in known:
        up = base-w["box"][1]
        if up > 2: sizes.append(up/(.725 if any(c.isupper() or c in TALL for c in w["text"]) else .535))
    size = median(sizes) if sizes else 10
    for w in words: w["base"] = base; w["size"] = size

def build_line(words, angle, image=None, k=1):
    if image is not None:
        for w in words: w.update(look(image, w, k))
    x0 = min(w["box"][0] for w in words); x1 = max(w["box"][2] for w in words); size = words[0]["size"]; base = words[0]["base"]
    return dict(text=" ".join(w["text"] for w in words), words=words, angle=angle, size=size, view=(x0, base-.95*size, x1, base+.27*size))

def finish_line(line, page_size):
    line["bbox"] = T.view_rect(line["view"], page_size, line["angle"], T.to_page); return line

# ---- appearance -----------------------------------------------------------
def background(image, box):
    """Most common colour in a box."""
    crop = image.crop(tuple(round(v) for v in box)); crop.thumbnail((400, 400), Image.NEAREST)
    colors = crop.quantize(16, kmeans=0).convert("RGB").getcolors(100000); return max(colors)[1]

def ink_mask(crop, back):
    parts = ImageChops.difference(crop, Image.new("RGB", crop.size, back)).split()
    return ImageChops.lighter(ImageChops.lighter(parts[0], parts[1]), parts[2])

def look(image, word, k):
    """Colour, weight and slant of a word."""
    x0, y0, x1, y1 = (v*k for v in word["box"]); box = (max(0, int(x0)-3), max(0, int(y0)-3), min(image.width, int(x1)+4), min(image.height, int(y1)+4))
    crop = image.crop(box); back = background(image, box); ink = ink_mask(crop, back); top = ink.getextrema()[1]
    if top < 24: return dict(color=0x222222, stroke=0, italic=False, back=back)
    solid = ink.point([255 if v > top*.8 else 0 for v in range(256)]); half = ink.point([255 if v > top*.5 else 0 for v in range(256)])
    color = tuple(round(v) for v in ImageStat.Stat(crop, solid).median)
    area = half.histogram()[255]; core = half.filter(ImageFilter.MinFilter(3)).histogram()[255]
    stroke = 2*area/max(1, area-core)/(word["size"]*k)
    def upright(shear):
        """How sharp the columns get when the word is sheared; slanted letters sharpen on one side only."""
        h = half.height; w = half.width+int(h*.35); row = half.transform((w, h), Image.AFFINE, (1, shear, -shear*h if shear > 0 else 0, 0, 1, 0), Image.BILINEAR).resize((w, 1), Image.BOX).tobytes()
        return sum((a-b)**2 for a, b in zip(row, row[1:]))
    return dict(color=color[0] << 16 | color[1] << 8 | color[2], stroke=stroke, italic=sum(c.isalnum() for c in word["text"]) > 1 and upright(.2) < .68*upright(-.2), back=back)

# ---- taking drawn letters out of a page -----------------------------------
TOKEN = re.compile(rb"[\x00\t\n\f\r ]+|%[^\r\n]*|(?P<num>[+-]?(?:\d+\.?\d*|\.\d+))(?=[\x00\t\n\f\r \[\]<>(){}/%]|$)|(?P<name>/[^\x00\t\n\f\r \[\]<>(){}/%]*)|(?P<hex><[0-9A-Fa-f\x00\t\n\f\r ]*>)|(?P<mark><<|>>|\[|\]|\{|\})|(?P<string>\()|(?P<op>[^\x00\t\n\f\r \[\]<>(){}/%]+)")
FILL = {b"f", b"F", b"f*", b"B", b"B*", b"b", b"b*", b"S", b"s"}

def times(m, n):
    return (m[0]*n[0]+m[1]*n[2], m[0]*n[1]+m[1]*n[3], m[2]*n[0]+m[3]*n[2], m[2]*n[1]+m[3]*n[3], m[4]*n[0]+m[5]*n[2]+n[4], m[4]*n[1]+m[5]*n[3]+n[5])

def without_shapes(data, regions, to_page):
    """Page content without the shapes lying in regions (page coordinates).

    Returns (new content, number of shapes removed). Clipping paths and shapes
    that reach outside a region are never touched.
    """
    out = []; kept = 0; pos = 0; numbers = []; begin = None; ctm = tuple(to_page); stack = []; path = []; clip = False; removed = 0; size = len(data)
    def points(values):
        a, b, c, d, e, f = ctm; return [(x*a+y*c+e, x*b+y*d+f) for x, y in zip(values[::2], values[1::2])]
    def inside(pts):
        x0 = min(p[0] for p in pts); x1 = max(p[0] for p in pts); y0 = min(p[1] for p in pts); y1 = max(p[1] for p in pts)
        for X0, Y0, X1, Y1 in regions:
            if x1 < X0 or x0 > X1 or y1 < Y0 or y0 > Y1: continue
            w, h = max(x1-x0, .01), max(y1-y0, .01); part = max(0, min(x1, X1)-max(x0, X0)+.01)*max(0, min(y1, Y1)-max(y0, Y0)+.01)
            if part >= .72*w*h and w <= X1-X0+2 and h <= (Y1-Y0)*1.15: return True
        return False
    while pos < size:
        m = TOKEN.match(data, pos)
        if not m: raise ValueError("unreadable page content")
        kind = m.lastgroup; start = pos; pos = m.end()
        if kind is None: continue
        if begin is None: begin = start
        if kind == "num": numbers.append(float(m.group())); continue
        if kind == "string":
            depth = 1
            while depth and pos < size:
                c = data[pos]; pos += 2 if c == 92 else 1
                if c == 40: depth += 1
                elif c == 41: depth -= 1
            continue
        if kind != "op": continue
        op = m.group(); first, begin = begin, None; n, numbers = numbers, []
        if op == b"BI":
            end = re.compile(rb"[\x00\t\n\f\r ]EI(?=[\x00\t\n\f\r ]|$)").search(data, data.index(b"ID", pos)+3); pos = end.end()
        elif op == b"q": stack.append(ctm)
        elif op == b"Q": ctm = stack.pop() if stack else ctm
        elif op == b"cm" and len(n) >= 6: ctm = times(n[-6:], ctm)
        elif op == b"m": path.append([first, pos, points(n[-2:])])
        elif op == b"re" and len(n) >= 4:
            x, y, w, h = n[-4:]; path.append([first, pos, points((x, y, x+w, y, x+w, y+h, x, y+h))])
        elif op in (b"l", b"c", b"v", b"y", b"h") and path: path[-1][1] = pos; path[-1][2] += points(n)
        elif op in (b"W", b"W*"): clip = True
        elif op in FILL or op == b"n":
            if path and op in FILL and not clip:
                gone = [part for part in path if inside(part[2])]; removed += len(gone)
                for a, b, _ in gone: out.append(data[kept:a]); kept = b
                if len(gone) == len(path): out.append(data[kept:first]); kept = pos
            path = []; clip = False
    out.append(data[kept:]); return b" ".join(out), removed

# ---- changing ---------------------------------------------------------------
def plan(line, text, limit):
    """Decide which words change. Returns (kept before, old, new, kept after, text room)."""
    old = line["words"]; new = text.split(); names = [w["text"] for w in old]
    p = 0
    while p < min(len(names), len(new)) and names[p] == new[p]: p += 1
    s = 0
    while s < min(len(names), len(new))-p and names[-1-s] == new[-1-s]: s += 1
    return p, s, new

def run_style(words):
    main = max(words, key=lambda w: len(w["text"])); total = sum(len(w["text"]) for w in words)
    return main["color"], sum(len(w["text"]) for w in words if w["bold"])*2 > total, sum(len(w["text"]) for w in words if w["italic"])*2 > total

def change_line(project, ref, line, text, others=()):
    """Replace the changed words of a recognised line. Returns (page reference, new line or None)."""
    old = line["words"]; size, base = line["size"], old[0]["base"]; page_size = T.load(project, ref)["size"]
    view_w = page_size[0] if line["angle"] % 180 == 0 else page_size[1]
    right = min([o["view"][0]-4 for o in others if o is not line and o["view"][0] > line["view"][2]-2 and o["view"][1] < base-.2*size and o["view"][3] > base-.2*size]+[view_w-8])
    p, s, new = plan(line, text, right)
    def style(a, b): return run_style(old[a:b] or old[max(0, a-1):a] or old[:1])
    def fitted(words, look_, scale=1.0):
        color, bold, italic = look_; flags = (T.BOLD if bold else 0) | (T.ITALIC if italic else 0); options, length = T.choose_font(" ".join(words), flags); return options, length, flags
    n = len(old); space = .28*size
    if s:
        # Keep the words after the change when the new ones fit in their place
        middle = new[p:len(new)-s]; start = old[p]["box"][0] if p < n-s else None; room = old[n-s]["box"][0]-space-start if start is not None else 0
        need = fitted(middle, style(p, n-s))[1](size) if middle else 0
        if not middle or start is None or not .87*room <= need <= 1.08*room: s = 0
    end = n-s; middle = new[p:len(new)-s]; gone = old[p:end]
    if not gone and not middle: return ref, line
    start = gone[0]["box"][0] if gone else old[p-1]["box"][2]+space; look_ = style(p, end)
    room = (old[end]["box"][0]-space if s else right)-start; doc, rotation = T.copy_page(project, ref)
    try:
        page = doc[0]
        if gone: remove(doc, page, line, gone, old[p-1]["box"][2] if p else None, old[end]["box"][0] if s else None, page_size); page = doc[0]
        added = []
        if middle:
            options, length, flags = fitted(middle, look_); need = length(size); fs = size
            if need > room > 10: fs = max(.55*size, size*room/need)
            if not getattr(page, "is_wrapped", True): page.wrap_contents()
            x = start; at = T.to_page((x, base), page_size, line["angle"]); rotate = {0: 0, 90: 90, 180: 180, 270: 270}[line["angle"]]; color = look_[0]
            page.insert_text(fitz.Point(*at), " ".join(middle), fontsize=fs, color=tuple((color >> k & 255)/255 for k in (16, 8, 0)), rotate=rotate, **options)
            for i, word in enumerate(middle):
                a = 0 if not i else T_length(middle[:i], flags, fs, True); b = T_length(middle[:i+1], flags, fs, False)
                added.append(dict(text=word, box=(x+a, base-.75*size, x+b, base+.2*size), base=base, size=size, color=color, bold=look_[1], italic=look_[2], back=(gone or old)[0]["back"], stroke=0, live=True, conf=100))
        result = T.finish(project, ref, doc, rotation)
    except BaseException:
        if not doc.is_closed: doc.close()
        raise
    words = old[:p]+added+old[end:]
    return result, finish_line(build_line(words, line["angle"]), page_size) if words else None

def T_length(words, flags, size, trailing):
    return T.choose_font(" ".join(words)+(" " if trailing else ""), flags)[1](size)

def remove(doc, page, line, gone, left, right, page_size):
    """Take the words off the page: shapes and real text are removed, pictures are covered."""
    size, base, angle = line["size"], gone[0]["base"], line["angle"]; k = 150/72
    x0 = gone[0]["box"][0]-(min(1.5, (gone[0]["box"][0]-left)/2) if left is not None else 1.5); x1 = gone[-1]["box"][2]+(min(1.5, (right-gone[-1]["box"][2])/2) if right is not None else 1.5)
    view = (x0, min([base-.8*size]+[w["box"][1] for w in gone])-.6, x1, max([base+.24*size]+[w["box"][3] for w in gone])+.6); area = T.view_rect(view, page_size, angle, T.to_page)
    for w in gone:
        if w["live"]:
            box = T.view_rect((w["box"][0]+.2, base-.42*size, w["box"][2]-.2, base-.12*size), page_size, angle, T.to_page); page.add_redact_annot(fitz.Rect(box), fill=False, cross_out=False)
    if any(w["live"] for w in gone): T.redact(page, 0); page = doc[0]
    if all(w["live"] for w in gone): return
    before = shot(page, area, k)
    try:
        data, count = without_shapes(page.read_contents(), [area], tuple(page.transformation_matrix))
        if count:
            xref = page.get_contents()[0]; doc.update_stream(xref, data); page.set_contents(xref); page = doc[0]
    except (ValueError, IndexError): count = 0
    back = background(before, (0, 0, *before.size)); left_ink = ink_mask(shot(page, area, k), back); was = ink_mask(before, back)
    def amount(m): return sum(m.histogram()[48:])
    if not count or amount(left_ink) > .12*amount(was):
        page.draw_rect(fitz.Rect(area), color=None, fill=tuple(v/255 for v in back), overlay=True)

def shot(page, area, k):
    pm = page.get_pixmap(matrix=fitz.Matrix(k, k), clip=fitz.Rect(area), alpha=False); return Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
