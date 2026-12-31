"""Drawing helpers for the modern interface. SPDX-License-Identifier: AGPL-3.0-or-later."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
FONTS = Path(__file__).with_name("fonts")
SS = 4

def rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i:i+2], 16) for i in range(0, len(value), 2))

def mix(a, b, t):
    return tuple(round(x+(y-x)*t) for x, y in zip(rgb(a) if isinstance(a, str) else a, rgb(b) if isinstance(b, str) else b))

@lru_cache(maxsize=64)
def font(weight, px):
    return ImageFont.truetype(str(FONTS/f"Inter-{weight}.otf"), px)

@lru_cache(maxsize=256)
def mask(w, h, r):
    """Antialiased rounded rectangle: only the corner is oversampled."""
    w, h = max(1, w), max(1, h); r = max(0, min(r, w//2, h//2))
    m = Image.new("L", (w, h), 255)
    if r:
        c = Image.new("L", (r*SS, r*SS), 0)
        ImageDraw.Draw(c).ellipse((0, 0, 2*r*SS-1, 2*r*SS-1), fill=255)
        c = c.resize((r, r), Image.BOX)
        flip, flop = Image.FLIP_LEFT_RIGHT, Image.FLIP_TOP_BOTTOM
        m.paste(c, (0, 0)); m.paste(c.transpose(flip), (w-r, 0))
        m.paste(c.transpose(flop), (0, h-r)); m.paste(c.transpose(flip).transpose(flop), (w-r, h-r))
    return m

@lru_cache(maxsize=48)
def gradient(w, h, a, b, r):
    g = Image.new("RGB", (2, 2)); g.putpixel((0, 0), a); g.putpixel((1, 1), b)
    middle = mix(a, b, .5); g.putpixel((1, 0), middle); g.putpixel((0, 1), middle)
    out = g.resize((w, h), Image.BICUBIC).convert("RGBA"); out.putalpha(mask(w, h, r)); return out

@lru_cache(maxsize=64)
def shadow(w, h, r, blur, alpha):
    pad = blur*2
    m = Image.new("L", (w+2*pad, h+2*pad), 0); m.paste(mask(w, h, r), (pad, pad))
    return m.filter(ImageFilter.GaussianBlur(blur*.7)).point([round(v*alpha) for v in range(256)])

# Icons on a 24 unit grid. l: line, r: rounded box, c: circle, a: arc, f: filled dot
ICONS = {
"open": [("l",3,19,3,5,9,5,11,8,21,8,21,19,3,19),("l",12,11,12,16),("l",9.5,13.5,14.5,13.5)],
"save": [("l",12,3,12,14),("l",7.5,10,12,14.5,16.5,10),("l",4,16,4,20,20,20,20,16)],
"undo": [("l",8,4,4,8,8,12),("l",4,8,14,8),("a",14,13.5,5.5,-90,90),("l",14,19,8,19)],
"redo": [("l",16,4,20,8,16,12),("l",20,8,10,8),("a",10,13.5,5.5,90,270),("l",10,19,16,19)],
"new": [("l",6,21,6,3,14,3,19,8,19,21,6,21),("l",14,3,14,8,19,8),("l",12.5,12,12.5,17),("l",10,14.5,15,14.5)],
"extract": [("l",11,3,5,3,5,21,17,21,17,15),("l",10,12,20,12),("l",16.5,8.5,20,12,16.5,15.5)],
"split": [("r",3,4,9,20,1.5),("r",15,4,21,20,1.5),("l",12,3,12,6),("l",12,10.5,12,13.5),("l",12,18,12,21)],
"left": [("l",19,12,5,12),("l",11,6,5,12,11,18)], "right": [("l",5,12,19,12),("l",13,6,19,12,13,18)],
"crop": [("l",7,2,7,17,22,17),("l",2,7,17,7,17,22)],
"uncrop": [("l",4,9,4,4,9,4),("l",15,4,20,4,20,9),("l",20,15,20,20,15,20),("l",9,20,4,20,4,15)],
"blank": [("r",5,3,19,21,2),("l",9.5,9.5,14.5,14.5),("l",14.5,9.5,9.5,14.5)],
"image": [("r",3,4,21,20,2.5),("c",8.5,9.5,1.6),("l",3.5,18,9.5,13,13,16,16.5,12,20.5,16)],
"compress": [("l",12,2.5,12,9),("l",8.5,6,12,9.5,15.5,6),("l",12,21.5,12,15),("l",8.5,18,12,14.5,15.5,18),("l",4,12,20,12)],
"deskew": [("l",7,3,20,6,17,21,4,18,7,3),("l",9.5,8.5,15.5,10),("l",8.7,12.5,14.7,14)],
"ocr": [("l",3,8,3,3,8,3),("l",16,3,21,3,21,8),("l",21,16,21,21,16,21),("l",8,21,3,21,3,16),("l",8,9,16,9),("l",12,9,12,16)],
"stamp": [("l",9,4,7,20),("l",17,4,15,20),("l",4,9,20,9),("l",3.5,15,19.5,15)],
"lock": [("r",5,11,19,21,2.5),("a",12,8,4.2,180,360),("l",7.8,8,7.8,11),("l",16.2,8,16.2,11),("f",12,16,1.3)],
"unlock": [("r",5,11,19,21,2.5),("a",12,7.5,4.2,180,340),("l",7.8,7.5,7.8,11),("f",12,16,1.3)],
"meta": [("l",3,3,11,3,21,13,13,21,3,11,3,3),("f",7.5,7.5,1.4)],
"batch": [("l",12,3,21,8,12,13,3,8,12,3),("l",3,12.5,12,17.5,21,12.5),("l",3,16.8,12,21.8,21,16.8)],
"gear": [("l",4,7,20,7),("l",4,17,20,17),("c",9,7,2.6),("c",15,17,2.6)],
"help": [("c",12,12,9.2),("a",12,9.6,2.7,170,400),("l",13.8,11.7,12,13.6),("f",12,17,1.1)],
"rotl": [("a",12,12.5,8,-60,200),("l",4,3.5,4,9.5,10,9.5)], "rotr": [("a",12,12.5,8,-20,240),("l",20,3.5,20,9.5,14,9.5)],
"copy": [("r",8,8,20,20,2.5),("l",5,15.5,4,15.5,4,4,15.5,4,15.5,5)],
"trash": [("l",4,6,20,6),("l",9,6,9,3,15,3,15,6),("l",6,6,7,21,17,21,18,6),("l",10,10.5,10,16.5),("l",14,10.5,14,16.5)],
"close": [("l",6,6,18,18),("l",18,6,6,18)], "check": [("l",4.5,12.5,10,18,20,6.5)],
"all": [("r",3,3,21,21,3),("l",7.5,12.3,10.8,15.5,16.5,8.7)],
"range": [("l",9,4,4,4,4,20,9,20),("l",15,4,20,4,20,20,15,20),("l",8.5,12,15.5,12)],
"invert": [("l",4,8,19,8),("l",15,4,19,8,15,12),("l",20,16,5,16),("l",9,12,5,16,9,20)],
"moon": [("a",11,13,8.3,55,305),("a",17.7,8.9,7.6,84,224)],
"sun": [("c",12,12,4.2),("l",12,2.5,12,4.5),("l",12,19.5,12,21.5),("l",2.5,12,4.5,12),("l",19.5,12,21.5,12),("l",5.3,5.3,6.7,6.7),("l",17.3,17.3,18.7,18.7),("l",5.3,18.7,6.7,17.3),("l",17.3,6.7,18.7,5.3)],
"update": [("a",12,12,8.4,200,335),("a",12,12,8.4,20,155),("l",20.3,3.8,20,8.9,15,8.4),("l",3.7,20.2,4,15.1,9,15.6)],
"joinsel": [("r",3,3,10,9,1.5),("r",14,3,21,9,1.5),("l",6.5,9,6.5,12.5,17.5,12.5,17.5,9),("l",12,12.5,12,15),("r",8,15,16,21,1.5)],
"organize": [("r",3,3,10,10,1.8),("r",14,3,21,10,1.8),("r",3,14,10,21,1.8),("l",14,17.5,21,17.5),("l",18,14.5,21,17.5,18,20.5)],
"tostart": [("l",4,4,4,20),("l",20,12,9,12),("l",13.5,7,8.5,12,13.5,17)], "toend": [("l",20,4,20,20),("l",4,12,15,12),("l",10.5,7,15.5,12,10.5,17)],
"reverse": [("l",7,20,7,4),("l",3.5,7.5,7,4,10.5,7.5),("l",17,4,17,20),("l",13.5,16.5,17,20,20.5,16.5)],
"addblank": [("l",11,21,5,21,5,3,13,3,18,8,18,12),("l",13,3,13,8,18,8),("l",17.5,15,17.5,22),("l",14,18.5,21,18.5)],
"merge": [("r",3,3,11,10,1.5),("r",3,14,11,21,1.5),("l",14,6.5,17,6.5,17,17.5,14,17.5),("l",17,12,21.5,12)],
"edit": [("l",4,20,5,15.5,16,4.5,19.5,8,8.5,19,4,20),("l",13.5,7,17,10.5)],
"type": [("l",5,7.5,5,4.5,19,4.5,19,7.5),("l",12,4.5,12,19.5),("l",9,19.5,15,19.5)],
"eraser": [("l",8,20,3,15,14,4,21,11,12,20,8,20),("l",8.5,9.5,15.5,16.5),("l",12,20,21,20)],
"globe": [("c",12,12,9),("l",3,12,21,12),("a",18.5,12,10.8,123.5,236.5),("a",5.5,12,10.8,-56.5,56.5)],
"heart": [("a",7.8,8.8,4.6,140,322),("a",16.2,8.8,4.6,218,400),("l",4.3,11.8,12,20,19.7,11.8)],
"plus": [("l",12,5,12,19),("l",5,12,19,12)], "minus": [("l",5,12,19,12)],
"alert": [("l",12,3.5,21.5,20,2.5,20,12,3.5),("l",12,10,12,14.5),("f",12,17.2,1.1)],
}

@lru_cache(maxsize=400)
def icon(name, px, color, width=1.8):
    u = px*SS/24; size = px*SS; w = max(1, width*u)
    m = Image.new("L", (size, size), 0); d = ImageDraw.Draw(m)
    def dot(x, y, r=w/2): d.ellipse((x-r, y-r, x+r, y+r), fill=255)
    for op, *v in ICONS[name]:
        v = [n*u for n in v] if op != "a" else v
        if op == "l":
            pts = list(zip(v[::2], v[1::2])); d.line(pts, fill=255, width=round(w))
            for p in pts: dot(*p)
        elif op == "r": d.rounded_rectangle((v[0]-w/2, v[1]-w/2, v[2]+w/2, v[3]+w/2), v[4]+w/2, outline=255, width=round(w))
        elif op == "c": d.ellipse((v[0]-v[2]-w/2, v[1]-v[2]-w/2, v[0]+v[2]+w/2, v[1]+v[2]+w/2), outline=255, width=round(w))
        elif op == "f": dot(*v)
        elif op == "a":
            import math
            cx, cy, r = (n*u for n in v[:3]); steps = 40
            pts = [(cx+r*math.cos(math.radians(v[3]+(v[4]-v[3])*i/steps)), cy+r*math.sin(math.radians(v[3]+(v[4]-v[3])*i/steps))) for i in range(steps+1)]
            for p in pts: dot(*p)
            d.line(pts, fill=255, width=round(w), joint="curve")
    out = Image.new("RGBA", (px, px), color+(0,)); out.putalpha(m.resize((px, px), Image.BOX)); return out

class Pen:
    """Draws on one RGB or RGBA image with logical units multiplied by scale."""
    def __init__(self, image, scale):
        self.im, self.s, self.d = image, scale, ImageDraw.Draw(image)
    def n(self, v): return round(v*self.s)
    def box(self, x, y, w, h, r, fill=None, border=None, alpha=1, line=1):
        x, y, X, Y = self.n(x), self.n(y), self.n(x+w), self.n(y+h); w, h, r = X-x, Y-y, self.n(r)
        if w < 2 or h < 2: return
        if border:
            self.im.paste(rgb(border) if isinstance(border, str) else border, (x, y), mask(w, h, r))
            t = max(1, self.n(line)); x += t; y += t; w -= 2*t; h -= 2*t; r = max(0, r-t)
        if fill:
            m = mask(w, h, r)
            if alpha < 1: m = m.point([round(v*alpha) for v in range(256)])
            self.im.paste(rgb(fill) if isinstance(fill, str) else fill, (x, y), m)
    def grad(self, x, y, w, h, r, a, b):
        g = gradient(self.n(w), self.n(h), rgb(a), rgb(b), self.n(r)); self.im.paste(g.convert("RGB"), (self.n(x), self.n(y)), g.getchannel("A"))
    def shade(self, x, y, w, h, r, blur=12, alpha=.12, dy=4):
        b = max(1, self.n(blur)); m = shadow(self.n(w), self.n(h), self.n(r), b, alpha)
        self.im.paste((8, 30, 28), (self.n(x)-2*b, self.n(y+dy)-2*b), m)
    def icon(self, name, x, y, size, color, width=1.8):
        i = icon(name, self.n(size), rgb(color) if isinstance(color, str) else color, width); self.im.paste(i.convert("RGB"), (self.n(x), self.n(y)), i.getchannel("A"))
    def width(self, text, size, weight="Regular"): return font(weight, self.n(size)).getlength(text)/self.s
    def fit(self, text, size, weight, limit):
        if limit is None or self.width(text, size, weight) <= limit: return text
        while text and self.width(text+"…", size, weight) > limit: text = text[:-1]
        return text.rstrip()+"…"
    def text(self, x, y, text, size, color, weight="Regular", anchor="lm", limit=None):
        self.d.text((x*self.s, y*self.s), self.fit(text, size, weight, limit), font=font(weight, self.n(size)), fill=rgb(color) if isinstance(color, str) else color, anchor=anchor)
    def wrap(self, text, size, weight, limit):
        lines = []
        for part in text.split("\n"):
            line = ""
            for word in part.split():
                trial = (line+" "+word).strip()
                if line and self.width(trial, size, weight) > limit: lines.append(line); line = word
                else: line = trial
            lines.append(line)
        return lines
    def paste(self, image, x, y): self.im.paste(image, (self.n(x), self.n(y)))
