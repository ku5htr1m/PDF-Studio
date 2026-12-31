"""Change text on PDF pages. SPDX-License-Identifier: AGPL-3.0-or-later.

Every edit is made on a one-page copy that becomes a new page in the project, so
Undo works and the source file is never touched. Coordinates are those of the
page without rotation; to_page and to_view convert from and to what is shown.
"""
import inspect, os, zlib
from collections import Counter
from dataclasses import replace
from pathlib import Path
import fitz
from PIL import Image

SERIF, MONO, ITALIC, BOLD = 4, 8, 2, 16
FAMILIES = (("mono", ("mono", "courier", "consol", "typewriter")),
            ("sans", ("sans", "arial", "helvet", "calibri", "carlito", "verdana", "tahoma", "segoe", "trebuc", "roboto", "inter", "lato", "ubuntu", "aptos", "corbel", "candara", "gothic", "montserrat", "poppins")),
            ("serif", ("serif", "times", "georgia", "garamond", "cambria", "caladea", "roman", "palatino", "bookman")))
COLORS = {"Black": 0x000000, "Blue": 0x1546B0, "Red": 0xC62828}

class EditError(ValueError):
    pass

def copy_page(project, ref):
    """One-page copy without rotation. Returns (document, original rotation)."""
    doc = fitz.open()
    doc.insert_pdf(project.docs[ref.source], from_page=ref.index, to_page=ref.index, links=True)
    rotation = doc[0].rotation; doc[0].set_rotation(0)
    return doc, rotation

def letters(page):
    text = page.get_text("text").replace("\xad", "-")
    return Counter(c for c in text if not c.isspace())

def read_lines(page):
    """Horizontal or vertical pieces of text, split where there is a wide gap."""
    result = []
    for block in page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_LIGATURES)["blocks"]:
        for line in block.get("lines", ()):
            direction = tuple(round(v) for v in line["dir"])
            if abs(line["dir"][0]-direction[0])+abs(line["dir"][1]-direction[1]) > .02: continue
            group = []
            for span in line["spans"]:
                if not span["text"]: continue
                if group and not -.5*span["size"] < gap(group[-1], span, direction) < 1.6*span["size"]: result.append(make_line(group, direction)); group = []
                group.append(span)
            if group: result.append(make_line(group, direction))
    return [line for line in result if line["text"].strip()]

def gap(a, b, d):
    if d[0] > 0: return b["bbox"][0]-a["bbox"][2]
    if d[0] < 0: return a["bbox"][0]-b["bbox"][2]
    if d[1] > 0: return b["bbox"][1]-a["bbox"][3]
    return a["bbox"][1]-b["bbox"][3]

def make_line(spans, direction):
    main = max(spans, key=lambda s: len(s["text"].strip()))
    boxes = [s["bbox"] for s in spans]
    return dict(text="".join(s["text"] for s in spans).rstrip(), dir=direction, origin=tuple(spans[0]["origin"]), size=main["size"], flags=main["flags"], font=main["font"],
                color=main["color"], bbox=(min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)),
                spans=[(tuple(s["bbox"]), tuple(s["origin"]), s["size"]) for s in spans])

def strip_rect(bbox, origin, size, d):
    """A thin band through the letters: neighbouring lines stay outside it."""
    up = (d[1], -d[0]); low, high = .12*size, .42*size; x0, y0, x1, y1 = bbox
    if d[0]:
        a, b = origin[1]+up[1]*low, origin[1]+up[1]*high; return (x0+.15, min(a, b), x1-.15, max(a, b))
    a, b = origin[0]+up[0]*low, origin[0]+up[0]*high; return (min(a, b), y0+.15, max(a, b), y1-.15)

def redact(page, images):
    options = dict(images=images)
    if "graphics" in inspect.signature(page.apply_redactions).parameters: options["graphics"] = 0
    page.apply_redactions(**options)

def style_name(flags, font=""):
    name = font.lower(); bold = bool(flags & BOLD) or "bold" in name or "black" in name; italic = bool(flags & ITALIC) or "italic" in name or "oblique" in name
    # The name is more reliable than the flags, which often call embedded fonts serif
    kind = next((k for k, words in FAMILIES if any(w in name for w in words)), "mono" if flags & MONO else "serif" if flags & SERIF else "sans")
    return kind, bold, italic

def font_files(kind, bold, italic):
    if os.name == "nt":
        folder = Path(os.environ.get("WINDIR", r"C:\Windows"))/"Fonts"
        stem, ends = {"sans": ("arial", ("", "bd", "i", "bi")), "serif": ("times", ("", "bd", "i", "bi")), "mono": ("cour", ("", "bd", "i", "bi"))}[kind]
        yield folder/(stem+ends[bold+2*italic]+".ttf")
    else:
        family = {"sans": "LiberationSans", "serif": "LiberationSerif", "mono": "LiberationMono"}[kind]; style = ("Regular", "Bold", "Italic", "BoldItalic")[bold+2*italic]
        for folder in ("liberation", "liberation2"): yield Path("/usr/share/fonts/truetype")/folder/f"{family}-{style}.ttf"
        yield Path("/usr/share/fonts/truetype/dejavu")/("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    yield Path(__file__).with_name("fonts")/("Inter-Bold.otf" if bold else "Inter-Regular.otf")

def choose_font(text, flags, font=""):
    """Returns (arguments for insert_text, function giving the text length at a size)."""
    kind, bold, italic = style_name(flags, font)
    if all(32 <= ord(c) < 127 or 160 <= ord(c) < 256 for c in text):
        name = {"sans": ("helv", "hebo", "heit", "hebi"), "serif": ("tiro", "tibo", "tiit", "tibi"), "mono": ("cour", "cobo", "coit", "cobi")}[kind][bold+2*italic]
        return dict(fontname=name), lambda size: fitz.get_text_length(text, fontname=name, fontsize=size)
    for path in font_files(kind, bold, italic):
        if not path.is_file(): continue
        face = fitz.Font(fontfile=str(path))
        if all(face.has_glyph(ord(c)) for c in text): return dict(fontname="ps%08x" % zlib.crc32(str(path).encode()), fontfile=str(path)), lambda size: face.text_length(text, fontsize=size)
    raise EditError("Some of these characters cannot be written.")

def write(page, origin, text, size, color, flags=0, font="", d=(1, 0)):
    if not getattr(page, "is_wrapped", True): page.wrap_contents()
    options, length = choose_font(text, flags, font); x, y = origin; box = page.rect
    room = {(1, 0): box.width-x, (-1, 0): x, (0, 1): box.height-y, (0, -1): y}[d]-8; need = length(size)
    if need > room > 20: size = max(size*.5, size*room/need)
    rotate = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
    page.insert_text(fitz.Point(x, y), text, fontsize=size, color=tuple((color >> s & 255)/255 for s in (16, 8, 0)), rotate=rotate, **options)

def finish(project, ref, doc, rotation):
    """Store the edited page and return its reference."""
    doc[0].set_rotation(rotation); data = doc.tobytes(garbage=3, deflate=True); doc.close()
    project.docs.append(fitz.open(stream=data, filetype="pdf")); project.paths.append(project.paths[ref.source])
    return replace(ref, source=len(project.docs)-1, index=0)

def change_line(project, ref, line, text):
    """Replace one piece of text; an empty text removes it."""
    text = " ".join(text.replace("\t", " ").splitlines()).rstrip(); doc, rotation = copy_page(project, ref)
    try:
        page = doc[0]; before = letters(page); old = Counter(c for c in line["text"].replace("\xad", "-") if not c.isspace())
        for bbox, origin, size in line["spans"]:
            rect = fitz.Rect(strip_rect(bbox, origin, size, line["dir"]))
            if rect.width > .3 and rect.height > .3: page.add_redact_annot(rect, fill=False, cross_out=False)
        redact(page, 0); page = doc[0]; after = letters(page)
        if (before-old)-after: raise EditError("This text overlaps other text, so it cannot be changed safely.")
        if sum((before-after).values()) < .5*sum(old.values()): raise EditError("This text cannot be changed in this document.")
        if text.strip(): write(page, line["origin"], text, line["size"], line["color"], line["flags"], line["font"], line["dir"])
        return finish(project, ref, doc, rotation)
    except BaseException:
        if not doc.is_closed: doc.close()
        raise

def add_text(project, ref, point, text, size, color, d=(1, 0)):
    doc, rotation = copy_page(project, ref)
    try:
        write(doc[0], point, text, size, color, d=d); return finish(project, ref, doc, rotation)
    except BaseException:
        if not doc.is_closed: doc.close()
        raise

def erase(project, ref, rect):
    """Remove text and picture parts inside rect and leave it white."""
    doc, rotation = copy_page(project, ref)
    try:
        doc[0].add_redact_annot(fitz.Rect(rect), fill=(1, 1, 1), cross_out=False); redact(doc[0], 2); return finish(project, ref, doc, rotation)
    except BaseException:
        if not doc.is_closed: doc.close()
        raise

def add_blank(project, at):
    """Insert an empty page at this place, sized like the page before it."""
    near = project.pages[at-1]; width, height = project.page_size(near); doc = fitz.open(); doc.new_page(width=width, height=height)
    project.checkpoint(); project.docs.append(doc); project.paths.append(project.paths[near.source])
    project.pages.insert(at, replace(near, source=len(project.docs)-1, index=0, rotation=0, crop=type(near)(0, 0).crop))

def load(project, ref):
    """What the editor needs to show a page."""
    doc, rotation = copy_page(project, ref)
    try: return dict(lines=read_lines(doc[0]), size=(doc[0].rect.width, doc[0].rect.height), angle=(rotation+ref.rotation) % 360)
    finally: doc.close()

def picture(project, ref, scale, angle):
    doc, rotation = copy_page(project, ref)
    try:
        pm = doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False); im = Image.frombytes("RGB", (pm.width, pm.height), pm.samples)
    finally: doc.close()
    return im.rotate(-angle, expand=True) if angle else im

def to_page(point, size, angle):
    (u, v), (w, h) = point, size
    return {0: (u, v), 90: (v, h-u), 180: (w-u, h-v), 270: (w-v, u)}[angle]

def to_view(point, size, angle):
    (x, y), (w, h) = point, size
    return {0: (x, y), 90: (h-y, x), 180: (w-x, h-y), 270: (y, w-x)}[angle]

def view_rect(rect, size, angle, convert=to_view):
    a, b = convert(rect[:2], size, angle), convert(rect[2:], size, angle)
    return min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])

def reading_direction(angle):
    """Page direction that looks like normal left-to-right text on screen."""
    return {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}[angle]
