"""Modern interface for PDF Studio. SPDX-License-Identifier: AGPL-3.0-or-later.

The window is one Tk canvas; every region is painted with Pillow, so it looks the
same on Linux and Windows. All document actions are inherited from app.App.
"""
import json, locale, os, queue, shutil, subprocess, threading, time, traceback
from pathlib import Path
import tkinter as tk
from PIL import Image, ImageTk, ImageFilter, ImageChops
from . import __version__, engine, recognise, textedit, updater
from .app import App, UI_FONT
from .paint import Pen, mask, mix, rgb

SIDE, TOP, CARD_H = 250, 76, 204
LIGHT = dict(bg="#ebf1ef", panel="#ffffff", surface="#f4f8f6", text="#14302b", muted="#5b726c", border="#d6e2de", accent="#0b8a6e",
             select="#dff5ec", grad1="#0fa07f", grad2="#086555", side1="#0d2d28", side2="#14483e", page="#ffffff", shade=.13)
DARK = dict(bg="#0e1615", panel="#172220", surface="#1f2d2a", text="#e8f1ee", muted="#9bb0aa", border="#2c3d39", accent="#3ecfa6",
            select="#1a4036", grad1="#12a583", grad2="#0a6e5c", side1="#0a1311", side2="#10231f", page="#ffffff", shade=.4)
CORAL = "#f2694b"

def settings_path():
    base = Path(os.environ.get("APPDATA") or Path.home()) / "PDF Studio" if os.name == "nt" else Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config") / "pdf-studio"
    return base / "settings.json"

class Status:
    """Stands in for the classic status line; messages appear as a toast."""
    def __init__(self, app): self.app = app
    def set(self, text): self.app.toast(text)

class ModernApp(App):
    ready = False; failed = False; share = None  # width of the preview as a share of the window
    # ---- window -------------------------------------------------------
    def build(self):
        if not self.ready:
            self.scale = max(1.0, min(3.0, round(self.root.winfo_fpixels("1i")/96*4)/4))
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            self.root.minsize(min(int(940*self.scale), sw-40), min(int(600*self.scale), sh-90))
            self.root.geometry(f"{min(int(1280*self.scale), sw-20)}x{min(int(820*self.scale), sh-80)}")
            self.load_settings()
        for widget in self.root.winfo_children(): widget.destroy()
        self.root.config(menu="")
        self.c = self.palette(); self.root.configure(bg=self.c["bg"]); self.styles()
        self.canvas = tk.Canvas(self.root, bg=self.c["bg"], highlightthickness=0, bd=0); self.canvas.pack(fill="both", expand=True)
        self.tiles = {}; self.placed = {}; self.hot = {}; self.hover = None; self.down = None; self.layers = {}
        if not self.ready:
            self.scroll = 0; self.side_scroll = 0; self.pan = [0, 0]; self.overlay = None; self.note = None; self.note_job = None
            self.tip_job = None; self.preview_cache: tuple = (None, None); self.found = None; self.spin = 0; self.drag_xy = None; self.progress = None; self.waiting = None; self.last_folder = None; self.editing = None; self.organizing = None; self.order = []; self.order_pages = []; self.resizing = False; self.grip_time = 0.0; self.recent = {}; self.recognised = {}
        self.status = Status(self); self.size = (0, 0); self.ready = True
        for event, fn in {"<Configure>": self.resize, "<Motion>": self.on_motion, "<ButtonPress-1>": self.on_press, "<B1-Motion>": self.on_drag,
                          "<ButtonRelease-1>": self.on_release, "<Leave>": self.on_leave, "<MouseWheel>": self.on_wheel,
                          "<Button-4>": self.on_wheel, "<Button-5>": self.on_wheel}.items(): self.canvas.bind(event, fn)
        self.root.bind("<Return>", self.on_return)
        self.register_drop(); self.redraw()
    def palette(self): return dict(DARK if self.dark else LIGHT)
    def load_settings(self):
        try: self.lang = "sq" if (locale.getlocale()[0] or "").lower().startswith(("sq", "albanian")) else "en"
        except Exception: pass
        try:
            data = json.loads(settings_path().read_text("utf-8")); self.dark = bool(data.get("dark"))
            if data.get("lang") in ("en", "sq"): self.lang = data["lang"]
            if isinstance(data.get("preview"), (int, float)) and .1 <= data["preview"] <= .9: self.share = float(data["preview"])
        except (OSError, ValueError, AttributeError): pass
    def save_settings(self):
        try:
            path = settings_path(); path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(dict(lang=self.lang, dark=self.dark, preview=self.share)), "utf-8")
        except OSError: pass
    def toggle_theme(self): super().toggle_theme(); self.save_settings()
    def toggle_lang(self): super().toggle_lang(); self.save_settings()
    def guard(self, fn):
        if self.waiting and not self.overlay: return
        if self.overlay and getattr(fn, "__name__", "") != "clear_selection": return
        return super().guard(fn)
    def fail(self):
        """If painting ever fails, continue in the plain interface with the same project."""
        if self.failed: return
        self.failed = True; traceback.print_exc()
        if self.waiting: self.waiting[1](None)
        classic = App(self.root); classic.project = self.project; classic.lang = self.lang; classic.dark = self.dark; classic.build()
    def later(self, ms, fn): return self.root.after(ms, lambda: None if self.failed else fn())
    # ---- layout and painting ------------------------------------------
    def rects(self):
        w, h = self.size[0]/self.scale, self.size[1]/self.scale; body = w-SIDE
        prev = 0 if body < 640 or self.editing or self.organizing else max(250, min(440, body*.34)) if self.share is None else max(220, min(body-330, body*self.share)); gw = body-prev
        r = dict(side=(0, 0, SIDE, h), top=(SIDE, 0, body, TOP), grid=(SIDE, TOP, gw, h-TOP))
        if prev: r["prev"] = (SIDE+gw, TOP, prev, h-TOP)
        return r
    def resize(self, e=None):
        if self.resize_job: self.root.after_cancel(self.resize_job)
        self.resize_job = self.later(40, self.redraw)
    def redraw(self):
        self.resize_job = None; count = len(self.project.pages)
        self.selected = {i for i in self.selected if 0 <= i < count}
        if self.anchor is not None and self.anchor >= count: self.anchor = None
        self.track_order(); size = (self.canvas.winfo_width(), self.canvas.winfo_height())
        if size[0] < 100 or size[1] < 100: return
        if size != self.size:
            self.size = size; self.canvas.delete("all"); self.placed = {}; self.tiles = {}; self.layers = {}; self.hot = {}
        self.editor_sync(); shown = set(self.rects())
        for name in [n for n in self.layers if n not in shown]: self.layers.pop(name); self.hot.pop(name, None); self.drop_tile(name)
        self.paint("side", "top", "grid", "prev")
        if self.overlay: self.show_overlay()
    def paint(self, *names):
        if self.failed or not self.size[0]: return
        try:
            for name, rect in self.rects().items():
                if name not in names: continue
                x, y = round(rect[0]*self.scale), round(rect[1]*self.scale); X, Y = round((rect[0]+rect[2])*self.scale), round((rect[1]+rect[3])*self.scale)
                im = Image.new("RGB", (X-x, Y-y), rgb(self.c["bg"])); self.hot[name] = []; self.origin = rect[:2]; self.region = name
                pen = Pen(im, self.scale); getattr(self, "paint_"+name)(pen, rect[2], rect[3])
                if name == "grid" and "prev" in self.rects():
                    # Handle between the pages and the preview
                    hot = self.area("split", rect[2]-19, 0, 19, rect[3]-20, lambda: None) or self.resizing; tall = 64 if hot else 44
                    pen.box(rect[2]-12.5, (rect[3]-20-tall)/2, 5, tall, 2.5, self.c["accent"] if hot else mix(self.c["border"], self.c["muted"], .45))
                self.layers[name] = (im, x, y); self.put(name, im, x, y)
        except Exception: self.fail()
    def put(self, name, im, x, y):
        old = self.tiles.get(name)
        if old and (old[0].width(), old[0].height()) == im.size and im.mode == "RGB":
            old[0].paste(im); self.canvas.coords(old[1], x, y); return
        photo = ImageTk.PhotoImage(im, master=self.root)
        if old: self.canvas.delete(old[1])
        self.tiles[name] = (photo, self.canvas.create_image(x, y, image=photo, anchor="nw"))
        if name not in ("cover", "dialog", "tip"):
            for top in ("cover", "dialog", "tip"):
                if top in self.tiles: self.canvas.tag_raise(self.tiles[top][1])
    def drop_tile(self, name):
        if name in self.tiles: self.canvas.delete(self.tiles.pop(name)[1])
    def area(self, key, x, y, w, h, fn, tip=None, enabled=True):
        """Register a clickable area; returns True while the pointer is over it."""
        if enabled: self.hot[self.region].append((self.origin[0]+x, self.origin[1]+y, w, h, key, fn, tip))
        return enabled and self.hover == key
    def pill(self, p, key, x, y, label, icon, fn, kind="plain", tip=None, h=42, enabled=True):
        """A button; returns its width."""
        c = self.c; w = h if not label else 18+(26 if icon else 0)+p.width(label, 14.5, "SemiBold")+18
        hot = self.area(key, x, y, w, h, fn, tip, enabled)
        if kind == "main":
            p.shade(x, y, w, h, 12, 7, .3 if hot else .2, 3); p.grad(x, y, w, h, 12, c["grad1"], c["grad1"] if hot else c["grad2"]); color = "#ffffff"
        else:
            if kind == "plain": p.box(x, y, w, h, 12, c["select"] if hot else c["panel"], c["accent"] if hot else c["border"])
            elif hot: p.box(x, y, w, h, 12, c["select"])
            color = c["text"] if enabled else mix(c["muted"], c["bg"], .55)
        if icon: p.icon(icon, x+(w/2-10 if not label else 16), y+h/2-10, 20, color)
        if label: p.text(x+18+(26 if icon else 0), y+h/2, label, 14.5, color, "SemiBold")
        return w
    def paint_side(self, p, w, h):
        c = self.c; t = self.t; a, b = rgb(c["side1"]), rgb(c["side2"])
        back = Image.composite(Image.new("RGB", p.im.size, b), Image.new("RGB", p.im.size, a), Image.linear_gradient("L").resize(p.im.size, Image.BILINEAR)); p.im.paste(back)
        ink, soft = "#dcece7", "#8fb3a9"; have = bool(self.project.pages); sel = bool(self.selected)
        groups = [("Pages", [("merge", "Merge PDFs", self.merge, True), ("joinsel", "Merge selected", self.merge_selected, len(self.selected) > 1), ("organize", "Organize", self.organize, have), ("extract", "Extract selected", self.extract, sel), ("split", "Split into files", self.split, have), ("crop", "Crop", self.crop, sel),
                             ("uncrop", "Reset crop", self.reset_crop, sel), ("blank", "Remove blank pages", self.blank, have)]),
                  ("Document", [("edit", "Edit page", self.edit_page, have), ("image", "Export images", self.export_images, have), ("compress", "Compress PDF", self.compress, have), ("deskew", "Deskew scans", self.deskew, have),
                                ("ocr", "Searchable PDF (OCR)", self.ocr, have), ("stamp", "Page numbers / watermark", self.stamp, have), ("lock", "Protect PDF", self.protect, have),
                                ("unlock", "Save unlocked PDF", self.unlock, have), ("meta", "Edit metadata", self.metadata, have), ("batch", "Batch processing", self.batch, True)])]
        top, bottom, row = 84, h-109, 30; total = sum(34+row*len(g[1]) for g in groups)+6
        self.side_max = max(0, total-(bottom-top)); self.side_scroll = max(0, min(self.side_scroll, self.side_max)); y = top-self.side_scroll
        def item(ic, label, fn, on, y):
            # Rows partly under the header or footer stay clickable only where visible
            y0, y1 = max(y, top if y < bottom else y), min(y+row, bottom if y < bottom else y+row)
            hot = y1 > y0 and self.area("side-"+label, 12, y0, w-24, y1-y0, fn, None, on)
            if hot: p.box(12, y+1, w-24, row-2, 9, mix(b, "#ffffff", .13))
            color = "#ffffff" if hot else ink if on else mix(b, soft, .55)
            p.icon(ic, 23, y+row/2-9, 18, "#5fe0ba" if hot else mix(b, "#7fd6bd", .9 if on else .4)); p.text(52, y+row/2, t(label), 14, color, limit=w-62)
        for title, items in groups:
            if top-20 < y+20 < bottom: p.text(24, y+19, t(title), 12.5, soft, "SemiBold")
            y += 34
            for ic, label, fn, on in items:
                if y+row > top and y < bottom: item(ic, label, fn, on, y)
                y += row
        # Header and footer cover rows that scrolled past them
        for y0, y1 in ((0, top), (bottom, h)):
            box = (0, p.n(y0), p.im.width, min(p.im.height, p.n(y1))); p.im.paste(back.crop(box), box[:2])
        self.logo(p, 20, 20, 42); p.text(74, 33, "PDF Studio", 18, "#ffffff", "Bold"); p.text(74, 54, t("Version")+" "+__version__, 12, soft)
        p.box(20, bottom+3, w-40, 1.5, 0, mix(b, "#ffffff", .16))
        item("gear", "Dependencies", self.dependencies, True, bottom+9); item("help", "Help", self.help, True, bottom+9+row); item("heart", "About", self.about, True, bottom+9+2*row)
        if self.side_max:
            track = bottom-top; size = track*track/total; p.box(w-6, top+(track-size)*self.side_scroll/self.side_max, 3, size, 1.5, mix(b, "#ffffff", .3))
    def logo(self, p, x, y, s):
        k = s/42; p.grad(x, y, s, s, 12*k, "#2fd3a6", "#0c8a70"); p.box(x+11*k, y+8*k, 20*k, 26*k, 3.5*k, "#ffffff")
        p.box(x+15*k, y+14*k, 12*k, 2.4*k, 1.2*k, "#9adfcb"); p.box(x+15*k, y+19.5*k, 12*k, 2.4*k, 1.2*k, "#9adfcb"); p.box(x+15*k, y+25*k, 7*k, 2.4*k, 1.2*k, CORAL)
    def paint_top(self, p, w, h):
        c = self.c; t = self.t; y = 18; roomy = w > 940; x = 20
        x += self.pill(p, "new", x, y, "", "new", self.new, tip="New project")+8
        x += self.pill(p, "undo", x, y, "", "undo", self.undo, tip="Undo", enabled=bool(self.project.undo_stack))+8
        x += self.pill(p, "redo", x, y, "", "redo", self.redo, tip="Redo", enabled=bool(self.project.redo_stack))+14
        lw = 34+p.width("Kamenica.Net", 15, "Bold"); hot = self.area("site", x, y, lw, 42, self.open_site, "Open website")
        p.icon("globe", x+4, y+11, 20, c["accent"]); p.text(x+31, y+21, "Kamenica.Net", 15, c["accent"] if hot else c["text"], "Bold")
        if hot: p.box(x+31, y+31, lw-34, 1.6, .8, c["accent"])
        def right(label, icon): return 42 if not label else 36+(26 if icon else 0)+p.width(label, 14.5, "SemiBold")
        X = w-20
        for key, label, icon, fn, kind, on, always in [("open", "Open", "plus", self.open_files, "main", True, True), ("save", "Save PDF", "save", self.save_all, "plain", bool(self.project.pages), False),
                                             ("update", "Update", "update", self.update_click, "plain", True, False), ("theme", "", "sun" if self.dark else "moon", self.toggle_theme, "plain", True, False)]:
            text = t(label) if label and (always or roomy) else ""; width = right(text, icon); X -= width
            self.pill(p, key, X, y, text, icon, fn, kind, "Theme" if key == "theme" else None if text else label, enabled=on)
            if key == "update" and self.found: p.box(X+width-8, y-4, 13, 13, 6.5, CORAL, c["bg"], line=2)
            X -= 8
        X -= 84; p.box(X, y, 84, 42, 12, c["panel"], c["border"])
        for i, code in enumerate(("en", "sq")):
            on = self.lang == code; bx = X+4+i*38; hot = self.area("lang-"+code, bx, y+4, 38, 34, self.toggle_lang if not on else (lambda: None))
            if on: p.box(bx, y+4, 38, 34, 9, c["accent"])
            p.text(bx+19, y+21, code.upper(), 13.5, (c["panel"] if self.dark else "#ffffff") if on else c["text"] if hot else c["muted"], "SemiBold", "mm")
    def paint_grid(self, p, w, h):
        if self.editing: self.paint_editor(p, w, h); return
        c = self.c; t = self.t; count = len(self.project.pages); self.view = (20, 0, w-40, h-20)
        x, y, vw, vh = self.view; p.shade(x, y, vw, vh, 18, 9, .07, 3); p.box(x, y, vw, vh, 18, c["panel"], c["border"])
        if not count:
            hot = self.area("drop", x+22, y+22, vw-44, vh-44, self.open_files)
            self.dashes(p, x+22, y+22, vw-44, vh-44, c["accent"] if hot else mix(c["border"], c["muted"], .45), c["select"] if hot else c["surface"])
            cx, cy = x+vw/2, y+vh/2-34
            for dx, dy, tint in ((-30, 12, .9), (30, 12, .45), (0, 0, 0)):
                p.shade(cx+dx-37, cy+dy-94, 74, 96, 9, 8, c["shade"], 4); p.box(cx+dx-37, cy+dy-94, 74, 96, 9, mix("#ffffff", c["accent"], tint*.35), mix("#cfe3dc", c["accent"], tint*.4))
            for i, ww in enumerate((46, 46, 28)): p.box(cx-23, cy-74+i*13, ww, 5, 2.5, "#cfe6de" if i < 2 else CORAL)
            p.grad(cx-19, cy-28, 38, 38, 19, c["grad1"], c["grad2"]); p.icon("plus", cx-10, cy-19, 20, "#ffffff", 2.4)
            p.text(cx, cy+48, t("Drop your PDFs here") if self.dnd else t("Choose your files"), 23, c["text"], "Bold", "mm", vw-80)
            p.text(cx, cy+78, t("or click to choose files") if self.dnd else t("Click to choose PDFs or images"), 14.5, c["muted"], "Regular", "mm", vw-80)
            p.text(cx, cy+112, "PDF · JPG · PNG · TIFF · WEBP", 12.5, c["accent"], "SemiBold", "mm")
            self.draw_toast(p, w, h); return
        head = 60; gx, gy, gw, gh = x+14, y+head, vw-28, vh-head-8; units = self.units(); total = len(units); files = self.organizing == "files"; CARD_H = self.card_h()
        self.cols = max(1, int(gw//(190 if self.organizing else 150))); self.cell = gw/self.cols; rows = (total+self.cols-1)//self.cols; extra = 74 if self.selected else 10
        self.max_scroll = max(0, rows*CARD_H+extra-gh); self.scroll = max(0, min(self.scroll, self.max_scroll)); self.gridbox = (gx, gy, gw, gh)
        first = int(self.scroll//CARD_H)*self.cols; last = min(total, (int((self.scroll+gh)//CARD_H)+1)*self.cols); self.pending = []; empty = p.im.copy()
        places = {page: n+1 for n, page in enumerate(self.order)}
        for i in range(first, last):
            unit = units[i]; ref = self.project.pages[unit[0]]; cx = gx+(i%self.cols)*self.cell+6; cy = gy+(i//self.cols)*CARD_H-self.scroll+4; cw, ch = self.cell-12, CARD_H-10
            on = self.selected.issuperset(unit); hot = self.hover == ("page", i)
            p.box(cx, cy, cw, ch, 13, c["select"] if on else c["surface"], c["accent"] if on else mix(c["border"], c["accent"], .55) if hot else c["surface"], line=2)
            low = 64 if files else 46; key = (ref, p.n(cw), low); im = self.cache.get(key); bx, by, bw, bh = cx+12, cy+12, cw-24, ch-low
            if im is None and ref in self.recent:
                # Stretch the last picture until a sharp one is ready
                self.pending.append((ref, key, p.n(bw), p.n(bh))); old = self.recent[ref]; f = min(p.n(bw)/old.width, p.n(bh)/old.height)
                im = old.resize((max(1, round(old.width*f)), max(1, round(old.height*f))), Image.BILINEAR); iw, ih = im.width/self.scale, im.height/self.scale; ix, iy = bx+(bw-iw)/2, by+(bh-ih)/2
                p.shade(ix, iy, iw, ih, 2, 5, c["shade"]*1.5, 2); p.paste(im, ix, iy)
            elif im is None: self.pending.append((ref, key, p.n(bw), p.n(bh))); p.box(bx+bw/2-bh*.36, by, bh*.72, bh, 4, mix(c["surface"], c["border"], .6))
            else:
                self.cache.move_to_end(key); iw, ih = im.width/self.scale, im.height/self.scale; ix, iy = bx+(bw-iw)/2, by+(bh-ih)/2
                p.shade(ix, iy, iw, ih, 2, 5, c["shade"]*1.5, 2); p.paste(im, ix, iy)
            if files:
                name = Path(self.project.paths[ref.source]).name; tw = p.width(p.fit(name, 13, "SemiBold", cw-24), 13, "SemiBold"); p.text(cx+(cw-tw)/2, cy+ch-36, name, 13, c["text"], "SemiBold", limit=cw-24)
                p.text(cx+cw/2, cy+ch-17, f"{len(unit)} {t('page' if len(unit) == 1 else 'pages')}", 12, c["muted"], "Regular", "mm")
            label = str(i+1); lw = max(26, p.width(label, 12.5, "SemiBold")+16)
            if not files: p.box(cx+cw/2-lw/2, cy+ch-29, lw, 21, 10.5, c["accent"] if on else c["panel"]); p.text(cx+cw/2, cy+ch-18.5, label, 12.5, (c["panel"] if self.dark else "#ffffff") if on else c["text"], "SemiBold", "mm")
            if on and len(self.selected) > 1 and not files:
                # The number is this page's place in the order it was clicked
                label = str(places[unit[0]]); lw = max(22, p.width(label, 12, "Bold")+12); p.box(cx+cw-lw-8, cy+8, lw, 22, 11, c["accent"]); p.text(cx+cw-lw/2-8, cy+19, label, 12, c["panel"] if self.dark else "#ffffff", "Bold", "mm")
            elif on: p.box(cx+cw-28, cy+8, 20, 20, 10, c["accent"]); p.icon("check", cx+cw-25, cy+11, 14, c["panel"] if self.dark else "#ffffff", 3)
        if self.drag_target is not None:
            col, r = self.drag_target%self.cols, self.drag_target//self.cols
            if col == 0 and self.drag_after: col, r = self.cols, r-1
            p.box(gx+col*self.cell-2, gy+r*CARD_H-self.scroll+6, 4, CARD_H-14, 2, CORAL)
        # Header covers scrolled cards
        p.box(x+2, y+2, vw-4, head-4, 16, c["panel"]); p.box(x+2, y+24, vw-4, head-24, 0, c["panel"])
        if self.organizing: self.organize_bar(p, x, y, vw)
        else: self.pages_header(p, x, y, vw, count)
        if self.max_scroll:
            size = max(30, gh*gh/(gh+self.max_scroll)); p.box(x+vw-9, gy+(gh-size)*self.scroll/self.max_scroll, 4, size, 2, mix(c["border"], c["muted"], .5))
        # Clip cards at the rounded panel edge
        inside = Image.new("L", p.im.size, 0); inside.paste(mask(p.n(vw)-p.n(3), p.n(vh)-p.n(3), p.n(17)), (p.n(x)+p.n(1.5), p.n(y)+p.n(1.5)))
        p.im.paste(empty, (0, 0), ImageChops.invert(inside))
        if self.selected: self.selection_bar(p, x, y, vw, vh)
        self.draw_toast(p, w, h)
        if self.pending and not self.busy and not self.resizing: self.queue_thumbs()
    def pages_header(self, p, x, y, vw, count):
        c = self.c; t = self.t
        p.text(x+20, y+31, t("Pages"), 17, c["text"], "Bold"); tx = x+28+p.width(t("Pages"), 17, "Bold"); label = str(count); lw = p.width(label, 12, "SemiBold")+16
        p.box(tx, y+20, lw, 22, 11, c["select"]); p.text(tx+lw/2, y+31, label, 12, c["accent"], "SemiBold", "mm"); X = x+vw-12
        for key, icon, fn, tip in (("invert", "invert", self.invert, "Invert selection"), ("range", "range", self.range_select, "Select range"), ("all", "all", self.select_all, "Select all")):
            X -= 38; self.pill(p, key, X, y+12, "", icon, fn, "ghost", tip, 38)
    def selection_bar(self, p, x, y, vw, vh):
        c = self.c; text = f"{len(self.selected)} {self.t('selected')}"; tw = p.width(text, 14.5, "SemiBold")
        items = ([("joinsel", self.merge_selected, "Merge selected")] if len(self.selected) > 1 else [])+[("edit", self.edit_page, "Edit page"), ("rotl", lambda: self.rotate(-90), "Rotate left"), ("rotr", lambda: self.rotate(90), "Rotate right"), ("copy", self.duplicate, "Duplicate"), ("left", lambda: self.move(-1), "Move earlier"),
                 ("right", lambda: self.move(1), "Move later"), ("trash", self.delete, "Delete"), ("close", self.clear_selection, "Clear selection")]
        full = tw+40+len(items)*38+8; show = full <= vw-20; w = full if show else len(items)*38+16; bx, by = x+(vw-w)/2, y+vh-64
        ink = "#12332d" if not self.dark else "#2b403b"; p.shade(bx, by, w, 50, 16, 12, .3, 6); p.box(bx, by, w, 50, 16, ink, mix(ink, "#ffffff", .12))
        self.area("bar", bx, by, w, 50, lambda: None); X = bx+8
        if show: p.text(bx+20, by+25, text, 14.5, "#ffffff", "SemiBold"); X = bx+tw+40
        for icon, fn, tip in items:
            hot = self.area("bar-"+icon, X, by+6, 38, 38, fn, tip)
            if hot: p.box(X, by+6, 38, 38, 10, mix(ink, "#ffffff", .16))
            p.icon(icon, X+9, by+15, 20, "#ff9d86" if icon == "trash" else "#ffffff" if hot else "#cfe6de"); X += 38
    def dashes(self, p, x, y, w, h, color, fill):
        p.box(x, y, w, h, 16, fill, color, line=1.6); r = 16
        pos = x+r+6
        while pos < x+w-r-6: p.box(pos, y, 6, 1.6, 0, fill); p.box(pos, y+h-1.6-.5, 6, 2.6, 0, fill); pos += 14
        pos = y+r+6
        while pos < y+h-r-6: p.box(x, pos, 1.6, 6, 0, fill); p.box(x+w-1.6-.5, pos, 2.6, 6, 0, fill); pos += 14
    def paint_prev(self, p, w, h):
        c = self.c; t = self.t; vw, vh = w-20, h-20; p.shade(0, 0, vw, vh, 18, 9, .07, 3); p.box(0, 0, vw, vh, 18, c["panel"], c["border"])
        p.text(20, 31, t("Preview"), 17, c["text"], "Bold"); bx, by, bw, bh = 14, 60, vw-28, vh-74; self.prevbox = (bx, by, bw, bh); p.box(bx, by, bw, bh, 12, c["surface"])
        self.pan_max = (0, 0)
        if not self.selected or not self.project.pages:
            p.icon("image", vw/2-20, by+bh/2-52, 40, mix(c["border"], c["muted"], .4), 1.3)
            p.text(vw/2, by+bh/2+8, t("No page selected"), 14.5, c["text"], "SemiBold", "mm", bw-20)
            for i, line in enumerate(p.wrap(t("Click a page to see it here"), 13, "Regular", bw-30)): p.text(vw/2, by+bh/2+32+i*19, line, 13, c["muted"], "Regular", "mm")
            return
        i = min(self.selected); ref = self.project.pages[i]
        if self.busy: return  # the worker thread is using the document
        try:
            pw, ph = self.project.page_size(ref); fit = min(3*self.scale, p.n(bw-28)/pw, p.n(bh-28)/ph); zoom = max(.08, min(5, fit*self.preview_zoom)); key = (ref, round(zoom, 4))
            if self.resizing and self.preview_cache[0] and self.preview_cache[0][0] == ref:
                old = self.preview_cache[1]; f = zoom/self.preview_cache[0][1]; im = old.resize((max(1, round(old.width*f)), max(1, round(old.height*f))), Image.BILINEAR)
            else:
                if self.preview_cache[0] != key: self.preview_cache = (key, self.project.render(ref, zoom))
                im = self.preview_cache[1]
            box = (p.n(bw), p.n(bh)); self.pan_max = (max(0, im.width+p.n(28)-box[0]), max(0, im.height+p.n(28)-box[1]))
            self.pan = [max(0, min(v, m)) for v, m in zip(self.pan, self.pan_max)]; view = Image.new("RGB", box, rgb(c["surface"])); q = Pen(view, self.scale)
            ix, iy = (((box[k]-im.size[k])//2 if not self.pan_max[k] else p.n(14)-round(self.pan[k])) for k in (0, 1))
            q.shade(ix/self.scale, iy/self.scale, im.width/self.scale, im.height/self.scale, 2, 9, c["shade"]*1.6, 4); view.paste(im, (ix, iy)); p.im.paste(view, (p.n(bx), p.n(by)), mask(*box, p.n(12)))
            label = f"{round(zoom*100/self.scale)}%"
        except Exception as error:
            for k, line in enumerate(p.wrap(str(error), 13, "Regular", bw-30)[:5]): p.text(bx+14, by+24+k*19, line, 13, c["text"])
            label = ""
        X = vw-12
        for key, icon, fn, tip in (("zin", "plus", lambda: self.preview_scale(1.25), "Zoom +"), ("zout", "minus", lambda: self.preview_scale(.8), "Zoom −")):
            X -= 36; self.pill(p, key, X, 13, "", icon, fn, "ghost", tip, 36)
        fw = p.width(label, 12.5, "SemiBold")+16
        if X-fw < 26+p.width(t("Preview"), 17, "Bold"): return
        X -= fw; hot = self.area("fit", X, 15, fw, 32, self.preview_fit, "Fit")
        if hot: p.box(X, 15, fw, 32, 9, c["select"])
        p.text(X+fw/2, 31, label, 12.5, c["accent"] if hot else c["muted"], "SemiBold", "mm")
    def queue_thumbs(self):
        self.generation += 1; g = self.generation; self.later(1, lambda: self.render_next(g))
    def render_next(self, g):
        if g != self.generation or not self.pending or self.busy: return
        for ref, key, bw, bh in self.pending[:4]:
            try:
                pw, ph = self.project.page_size(ref); im = self.project.render(ref, max(.02, min(bw/pw, bh/ph))); im.thumbnail((bw, bh))
            except Exception: im = Image.new("RGB", (max(8, int(bh*.7)), max(8, bh)), (246, 224, 218))
            self.cache[key] = im; self.recent[ref] = im
            while len(self.cache) > 400: self.cache.popitem(last=False)
            while len(self.recent) > 400: self.recent.pop(next(iter(self.recent)))
        self.paint("grid")
    def update_preview(self): self.paint("prev")
    def schedule_preview(self): self.update_preview()
    def preview_scale(self, m): self.preview_zoom = max(.3, min(6, self.preview_zoom*m)); self.paint("prev")
    def preview_fit(self): self.preview_zoom = 1; self.pan = [0, 0]; self.paint("prev")
    # ---- toast, tooltip -----------------------------------------------
    def toast(self, text):
        self.note = str(text)
        if self.note_job: self.root.after_cancel(self.note_job)
        def clear(): self.note = None; self.note_job = None; self.paint("grid")
        self.note_job = self.later(5000, clear); self.paint("grid")
    def draw_toast(self, p, w, h):
        if not self.note or self.overlay: return
        x, y, vw, vh = self.view; text = p.fit(self.note, 13, "SemiBold", vw-90); tw = p.width(text, 13, "SemiBold")+58; bx = x+(vw-tw)/2; by = y+(68 if self.project.pages else 40); c = self.c
        p.shade(bx, by, tw, 40, 12, 10, .22, 5); p.box(bx, by, tw, 40, 12, c["panel"], c["accent"]); p.icon("check", bx+14, by+11, 18, c["accent"], 2.4); p.text(bx+42, by+20, text, 13, c["text"], "SemiBold")
    def show_tip(self, area):
        x, y, w, h, key, fn, tip = area
        if not tip or self.hover != key or self.overlay: return
        text = self.t(tip); im = Image.new("RGBA", (1, 1)); tw = Pen(im, self.scale).width(text, 12.5, "SemiBold")+20; n = self.scale
        im = Image.new("RGBA", (round(tw*n), round(28*n)), (18, 40, 36, 0)); p = Pen(im, n); p.box(0, 0, tw, 28, 8, "#122824"); p.text(tw/2, 14, text, 12.5, "#ffffff", "SemiBold", "mm")
        W = self.size[0]/n; tx = max(4, min(W-tw-4, x+w/2-tw/2)); ty = y+h+7 if key[:3] != "bar" else y-40
        self.drop_tile("tip"); self.put("tip", im, round(tx*n), round(ty*n))
    # ---- pointer ------------------------------------------------------
    def at(self, e): return e.x/self.scale, e.y/self.scale
    def find(self, x, y):
        for name in (["dialog"] if self.overlay else [n for n in self.hot if n != "dialog"]):
            for a in reversed(self.hot.get(name, [])):
                if a[0] <= x < a[0]+a[2] and a[1] <= y < a[1]+a[3]: return name, a
        return None, None
    def page_at(self, x, y):
        if not self.project.pages or self.overlay or self.editing: return None
        gx, gy, gw, gh = self.gridbox; x -= SIDE+gx; y -= TOP+gy
        if not (0 <= x < gw and 0 <= y < gh): return None
        i = int((y+self.scroll)//self.card_h())*self.cols+min(self.cols-1, int(x//self.cell)); return i if i < len(self.units()) else None
    def region_of(self, key):
        if isinstance(key, tuple): return "grid"
        return next((n for n, areas in self.hot.items() if any(a[4] == key for a in areas)), None)
    def set_hover(self, key, area=None):
        if key == self.hover: return
        old = self.region_of(self.hover) if self.hover else None; self.hover = key; new = self.region_of(key) if key else None
        self.drop_tile("tip")
        if self.tip_job: self.root.after_cancel(self.tip_job); self.tip_job = None
        names = {n for n in (old, new) if n}
        if "dialog" in names: self.paint_dialog(); names.discard("dialog")
        if names: self.paint(*names)
        if area and area[6]: self.tip_job = self.later(450, lambda: self.show_tip(area))
        self.canvas.configure(cursor="sb_h_double_arrow" if key == "split" else "hand2" if key and key != "bar" else "")
    def on_motion(self, e):
        x, y = self.at(e); name, area = self.find(x, y)
        if area: self.set_hover(area[4], area)
        elif self.editing: self.editor_motion(x, y)
        else:
            i = self.page_at(x, y); self.set_hover(("page", i) if i is not None else None)
    def on_leave(self, e): self.set_hover(None)
    def on_press(self, e):
        x, y = self.at(e); name, area = self.find(x, y); self.down = area[4] if area else None; self.drag_start = None; self.drag_target = None
        if self.down == "split" and not self.overlay and not self.waiting:
            now = time.monotonic(); again = now-self.grip_time < .4; self.grip_time = now; self.resizing = True
            if again: self.share = None; self.redraw()  # double-click: usual width
            return
        if area or self.busy or self.overlay or self.waiting: return
        if self.editing: self.editor_press(x, y); return
        i = self.page_at(x, y)
        if i is not None:
            ctrl, shift = bool(e.state & 4), bool(e.state & 1)
            units = self.units(); unit = set(units[i])
            if shift and self.anchor is not None and self.anchor < len(units): self.selected.update(n for u in units[min(i, self.anchor):max(i, self.anchor)+1] for n in u)
            elif ctrl: self.selected = self.selected-unit if unit <= self.selected else self.selected | unit; self.anchor = i
            elif not unit <= self.selected: self.selected = unit; self.anchor = i
            self.drag_start = (x, y, i, ctrl or shift); self.pan = [0, 0]; self.redraw(); return
        box = self.rects().get("prev")
        if box and x >= box[0] and y >= box[1]+60: self.drag_xy = (x, y)
        elif self.project.pages and SIDE < x < SIDE+self.rects()["grid"][2] and y > TOP+60 and self.selected: super().clear_selection()
    def on_drag(self, e):
        x, y = self.at(e)
        if self.resizing:
            body = self.size[0]/self.scale-SIDE; self.share = max(220, min(body-330, body-(x-SIDE)-10))/body; self.grip_time = 0.0; self.paint("grid", "prev"); return
        if self.editing: self.editor_drag(x, y); return
        if self.drag_xy:
            self.pan = [self.pan[0]-(x-self.drag_xy[0])*self.scale, self.pan[1]-(y-self.drag_xy[1])*self.scale]; self.drag_xy = (x, y); self.paint("prev"); return
        if self.busy or not self.drag_start or self.drag_start[3] or abs(x-self.drag_start[0])+abs(y-self.drag_start[1]) < 8: return
        gx, gy, gw, gh = self.gridbox; top = TOP+gy
        if y < top+24: self.scroll -= 18
        elif y > top+gh-24: self.scroll += 18
        i = self.page_at(max(SIDE+gx, min(SIDE+gx+gw-1, x)), max(top, min(top+gh-1, y)))
        if i is None: i, after = len(self.units())-1, True
        else: after = x-SIDE-gx > (i%self.cols+.5)*self.cell
        self.drag_target = i+int(after); self.drag_after = after; self.paint("grid")
    def on_release(self, e):
        x, y = self.at(e); start, target = self.drag_start, self.drag_target; self.drag_start = None; self.drag_target = None; self.drag_xy = None
        if self.resizing: self.resizing = False; self.down = None; self.save_settings(); self.redraw(); return
        if self.down is not None:
            name, area = self.find(x, y); down, self.down = self.down, None
            if area and area[4] == down: self.canvas.after_idle(lambda: self.click(area))
            return
        if self.editing: self.editor_release(x, y); return
        if start and not self.busy:
            if target is not None:
                units = self.units(); self.selected = set(self.project.move(sorted(self.selected), units[target][0] if target < len(units) else len(self.project.pages))); self.redraw()
            elif not start[3] and start[2] < len(self.units()) and self.selected != set(self.units()[start[2]]): self.selected = set(self.units()[start[2]]); self.anchor = start[2]; self.redraw()
    def click(self, area):
        if self.failed: return
        self.drop_tile("tip")
        if self.overlay: area[5]()
        else: self.guard(area[5])
    def on_wheel(self, e):
        if self.overlay: return
        step = -1 if getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0 else 1; x, y = self.at(e); prev = self.rects().get("prev")
        if x < SIDE: self.side_scroll += step*50; self.paint("side")
        elif prev and x >= prev[0]: self.pan[1] += step*60*self.scale; self.paint("prev")
        elif self.editing: self.editing["pan"][1] += step*70*self.scale; self.paint("grid")
        elif self.project.pages: self.scroll += step*90; self.paint("grid")
    def on_return(self, e):
        if self.overlay and self.overlay.get("buttons"): self.overlay["buttons"][-1][1]()
    def clear_selection(self):
        if self.overlay:
            if self.overlay.get("cancel"): self.overlay["cancel"]()
            elif self.overlay.get("closable"): self.close_overlay()
            return
        if self.editing: self.edit_done(); return
        if self.organizing and not self.selected: self.organize_done(); return
        super().clear_selection()
    # ---- dialogs drawn over the window ----------------------------------
    def open_overlay(self, title, text="", icon=None, buttons=(), notes=(), closable=True, progress=None, fields=(), cancel=None):
        """progress: None, "spin", or a number from 0 to 1. The last button is the main one."""
        self.overlay = dict(title=title, text=text, icon=icon, buttons=list(buttons), notes=list(notes), closable=closable, fields=list(fields), cancel=cancel); self.progress = progress; self.hover = None
        self.drop_tile("tip"); self.canvas.configure(cursor=""); self.show_overlay()
        if progress == "spin": self.spin_id = object(); self.animate(self.spin_id)
    def animate(self, ident):
        if self.overlay and self.progress == "spin" and ident is self.spin_id: self.spin += 1; self.paint_dialog(); self.later(60, lambda: self.animate(ident))
    def close_overlay(self):
        self.overlay = None; self.progress = None; self.hover = None; self.hot.pop("dialog", None); self.drop_tile("dialog"); self.drop_tile("cover"); self.redraw()
    def show_overlay(self):
        if self.failed or not self.size[0]: return
        try:
            shot = Image.new("RGB", self.size, rgb(self.c["bg"]))
            for im, x, y in self.layers.values(): shot.paste(im, (x, y))
            small = shot.resize((max(1, shot.width//4), max(1, shot.height//4)), Image.BOX).filter(ImageFilter.GaussianBlur(1.6*self.scale)).resize(shot.size, Image.BICUBIC)
            self.cover = Image.blend(small, Image.new("RGB", shot.size, (6, 22, 19)), .5); self.put("cover", self.cover, 0, 0)
        except Exception: self.fail(); return
        self.paint_dialog()
    def paint_dialog(self):
        if self.failed or not self.overlay: return
        try:
            o = self.overlay; c = self.c; t = self.t; n = self.scale; W, H = self.size[0]/n, self.size[1]/n; long = len(o["text"]) > 260; w = min(640 if long or o.get("wide") else 470, W-40); probe = Pen(Image.new("RGB", (1, 1)), n)
            title = probe.wrap(o["title"], 20, "Bold", w-56); text = probe.wrap(o["text"], 14, "Regular", w-56) if o["text"] else []
            fields = [self.field_rows(probe, f, w-56) for f in o["fields"]]; fh = sum(24+46*len(rows)+10 for rows in fields); side = 0
            if fh and fh+300 > H:  # low window: labels beside the fields
                side = 150; fields = [self.field_rows(probe, f, w-56-side) for f in o["fields"]]; fh = sum(46*len(rows)+2 for rows in fields)
            room = max(3, int((H-250-fh)//21))
            if len(text) > room: text = text[:room-1]+["…"]
            notes = [probe.wrap(line, 13.5, "Regular", w-104) for line in o["notes"]]; nh = sum(len(l)*20+8 for l in notes)+20 if notes else 0
            h = 112+len(title)*27+(len(text)*21+6 if text else 0)+(nh+16 if nh else 0)+(fh+8 if fh else 0)+(34 if isinstance(self.progress, (int, float)) else 0)+(66 if o["buttons"] else 14)
            m = 40; X, Y = round((W-w)/2*n)-round(m*n), round(max(8, (H-h)/2)*n)-round(m*n); im = self.cover.crop((X, Y, X+round((w+2*m)*n), Y+round((h+2*m)*n))); p = Pen(im, n)
            self.hot["dialog"] = []; self.origin = (X/n, Y/n); self.region = "dialog"; cx = m+w/2
            p.shade(m, m, w, h, 22, 18, .5, 10); p.box(m, m, w, h, 22, c["panel"], c["border"]); y = m+26
            tone = CORAL if o["icon"] == "alert" else c["accent"]; p.box(cx-30, y, 60, 60, 30, mix(c["panel"], tone, .16))
            if self.progress == "spin":
                from math import cos, sin, pi
                for k in range(10):
                    a = 2*pi*(k+self.spin)/10; p.box(cx+17*cos(a)-3, y+30+17*sin(a)-3, 6, 6, 3, mix(mix(c["panel"], tone, .16), tone, (k+1)/10))
            elif o["icon"]: p.icon(o["icon"], cx-15, y+15, 30, tone, 2.1)
            y += 82
            for line in title: p.text(cx, y, line, 20, c["text"], "Bold", "mm"); y += 27
            y += 2
            for line in text:
                if long: p.text(m+28, y, line, 14, c["muted"])
                else: p.text(cx, y, line, 14, c["muted"], "Regular", "mm")
                y += 21
            if text: y += 4
            if notes:
                p.box(m+28, y, w-56, nh, 14, c["surface"]); q = y+20
                for lines in notes:
                    p.icon("check", m+42, q-8, 16, c["accent"], 2.6)
                    for line in lines: p.text(m+68, q, line, 13.5, c["text"]); q += 20
                    q += 8
                y += nh+16
            if fields: y = self.paint_fields(p, o["fields"], fields, m+28, y+4, w-56, side)
            if isinstance(self.progress, (int, float)):
                p.box(m+40, y+6, w-80, 10, 5, c["surface"], c["border"]); f = max(0, min(1, self.progress))
                if f > .03: p.grad(m+40, y+6, (w-80)*f, 10, 5, c["grad1"], c["accent"])
                y += 34
            if o["buttons"]:
                y = m+h-66; sizes = [44+probe.width(t(label), 15, "SemiBold") for label, fn in o["buttons"]]; x = cx-(sum(sizes)+10*(len(sizes)-1))/2
                for k, ((label, fn), bw) in enumerate(zip(o["buttons"], sizes)):
                    main = k == len(sizes)-1; hot = self.area("dialog-"+label, x, y, bw, 44, fn)
                    if main: p.grad(x, y, bw, 44, 13, c["grad1"], c["grad1"] if hot else c["grad2"])
                    else: p.box(x, y, bw, 44, 13, c["select"] if hot else c["surface"], c["border"])
                    p.text(x+bw/2, y+22, t(label), 15, "#ffffff" if main else c["text"], "SemiBold", "mm"); x += bw+10
            self.put("dialog", im, X, Y)
        except Exception: self.fail()
    # ---- questions and form fields --------------------------------------
    # A field is dict(label, value, choices or None, secret, entry)
    def field_rows(self, probe, f, w):
        """Choices flow into rows; a text field is one row."""
        if not f["choices"]: return [[]]
        rows = [[]]; x = 0
        for raw in f["choices"]:
            cw = probe.width(self.t(raw), 14, "SemiBold")+28
            if rows[-1] and x+cw > w: rows.append([]); x = 0
            rows[-1].append((raw, cw)); x += cw+8
        return rows
    def paint_fields(self, p, fields, layout, x, y, w, side=0):
        c = self.c; left = x; x += side; w -= side
        for k, (f, rows) in enumerate(zip(fields, layout)):
            p.text(left, y+(20 if side else 9), (lambda n: n[:1].upper()+n[1:])(self.t(f["label"])), 13.5, c["text"], "SemiBold", limit=side-12 if side else w)
            if not side: y += 24
            for row in rows:
                if not f["choices"]:
                    p.box(x, y, w, 40, 11, c["surface"], c["accent"], line=1.4)
                    ox, oy = self.origin; spot = (round((ox+x+14)*self.scale), round((oy+y+7)*self.scale), round((w-28)*self.scale), round(26*self.scale))
                    if self.placed.get(k, (None, None))[1] != spot:
                        if k in self.placed: self.canvas.delete(self.placed[k][0])
                        self.placed[k] = (self.canvas.create_window(spot[0], spot[1], window=f["entry"], anchor="nw", width=spot[2], height=spot[3]), spot)
                X = x
                for raw, cw in row:
                    def choose(raw=raw, f=f): f["value"] = raw; self.paint_dialog()
                    on = f["value"] == raw; hot = self.area(f"field-{k}-{raw}", X, y, cw, 40, choose)
                    p.box(X, y, cw, 40, 11, c["accent"] if on else c["select"] if hot else c["surface"], c["accent"] if on or hot else c["border"])
                    p.text(X+cw/2, y+20, self.t(raw), 14, (c["panel"] if self.dark else "#ffffff") if on else c["text"], "SemiBold", "mm"); X += cw+8
                y += 46
            y += 2 if side else 10
        return y+4
    def wait_for(self, start):
        """Keep the window alive until start's callback delivers an answer."""
        var = tk.IntVar(self.root, 0); box = [None]
        def finish(value): box[0] = value; var.set(1)
        previous, self.waiting = self.waiting, (var, finish)
        try: start(finish); self.root.wait_variable(var)
        finally: self.waiting = previous
        return box[0]
    def modal(self, title, text="", icon="help", buttons=(("OK", True),), cancel=None, fields=(), wide=False):
        """Show a question and return the chosen button's value (cancel on Escape)."""
        for f in fields:
            f["entry"] = None
            if not f["choices"]:
                f["entry"] = tk.Entry(self.canvas, bd=0, relief="flat", highlightthickness=0, bg=self.c["surface"], fg=self.c["text"], insertbackground=self.c["text"], font=(UI_FONT, -round(15*self.scale)), show="•" if f.get("secret") else "")
                f["entry"].insert(0, f["value"])
        def start(finish):
            self.placed = {}
            self.open_overlay(title, text, icon, [(label, lambda v=value: finish(v)) for label, value in buttons], fields=fields, cancel=lambda: finish(cancel)); self.overlay["wide"] = wide; self.paint_dialog()
            first = next((f["entry"] for f in fields if f["entry"]), None)
            if first: first.focus_set(); first.select_range(0, "end")
        answer = self.wait_for(start)
        if self.failed: return cancel
        for f in fields:
            if f["entry"]: f["value"] = f["entry"].get(); f["entry"].destroy()
        for item, spot in self.placed.values(): self.canvas.delete(item)
        self.placed = {}; self.root.focus_set(); self.close_overlay(); return answer
    def showerror(self, title, text): return super().showerror(title, text) if self.failed else self.modal(title, self.t(str(text)), "alert", [("OK", None)])
    def showwarning(self, title, text): return super().showwarning(title, text) if self.failed else self.modal(title, str(text), "alert", [("OK", None)])
    def showinfo(self, title, text): return super().showinfo(title, text) if self.failed else self.modal(title, str(text), "help", [("OK", None)])
    def askyesno(self, title, text): return super().askyesno(title, text) if self.failed else self.modal(title, text, "help", [("No", False), ("Yes", True)], False)
    def askstring(self, title, text, show=None):
        field = dict(label=text, value="", choices=None, secret=bool(show))
        return field["value"] if self.modal(title, "", "lock" if show else "range", [("Cancel", False), ("OK", True)], False, [field]) else None
    def askinteger(self, title, text, initialvalue=1, minvalue=1):
        field = dict(label=text, value=str(initialvalue), choices=None)
        if not self.modal(title, "", "split", [("Cancel", False), ("OK", True)], False, [field]): return None
        if not field["value"].strip().isdigit() or int(field["value"]) < minvalue: raise ValueError(self.t("Enter a whole number."))
        return int(field["value"])
    def scope(self):
        self.need(); everything = list(range(len(self.project.pages)))
        if not self.selected or len(self.selected) == len(everything): return everything
        chosen = sorted(self.selected)
        answer = self.modal(self.t("Choose pages to process"), f"{len(chosen)} / {len(everything)} {self.t('Selected').lower()}", "range", [("Cancel", None), ("All pages", "all"), ("Selected pages", "selected")])
        return None if answer is None else everything if answer == "all" else chosen
    def options(self, title, fields, note=""):
        items = [dict(label=label, value=default[0] if isinstance(default, tuple) else default, choices=default if isinstance(default, tuple) else None) for label, default in fields]
        if not self.modal(self.t(title), self.t(note) if note else "", "gear", [("Cancel", False), ("OK", True)], False, items): return None
        return [f["value"] for f in items]
    def drop_files(self, data): return "copy" if self.overlay or self.waiting else super().drop_files(data)
    def quit(self):
        if not self.waiting: super().quit()
    # ---- file windows ---------------------------------------------------
    def desktop_dialog(self, *args):
        """Linux: the desktop's own file window. Returns (handled, text or None)."""
        program = shutil.which("zenity") if os.name != "nt" else None
        if not program or self.failed: return False, None
        try: process = subprocess.Popen([program, "--file-selection", *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        except OSError: return False, None
        def start(finish):
            def read(): self.reply = process.communicate()[0]
            thread = threading.Thread(target=read, daemon=True); thread.start()
            def poll():
                if thread.is_alive(): self.root.after(60, poll)
                else: finish(True)
            self.root.after(60, poll)
        self.reply = b""; self.wait_for(start)
        if process.returncode == 0: return True, os.fsdecode(self.reply).rstrip("\n") or None
        # 1 means cancelled; anything else means this version could not show it
        return process.returncode == 1, None
    def start_folder(self):
        if self.last_folder and Path(self.last_folder).is_dir(): return Path(self.last_folder)
        return Path(self.project.paths[-1]).parent if self.project.paths else Path.home()
    def askopenfilenames(self, title="", filetypes=()):
        filters = ["--file-filter="+name+" | "+pattern for name, pattern in filetypes]
        done, text = self.desktop_dialog("--multiple", "--separator=\n", "--title="+title, "--filename="+str(self.start_folder())+"/", *filters)
        paths = tuple(line for line in (text or "").split("\n") if line) if done else super().askopenfilenames(title=title, filetypes=filetypes)
        if paths: self.last_folder = str(Path(paths[0]).parent)
        return paths
    def asksaveasfilename(self, title="", initialfile="", defaultextension="", filetypes=()):
        filters = ["--file-filter="+name+" | "+pattern for name, pattern in filetypes]
        done, path = self.desktop_dialog("--save", "--confirm-overwrite", "--title="+title, "--filename="+str(self.start_folder()/initialfile), *filters)
        if not done: path = super().asksaveasfilename(title=title, initialfile=initialfile, defaultextension=defaultextension, filetypes=filetypes)
        elif path and not Path(path).suffix:
            path += defaultextension
            if Path(path).exists() and not self.modal(title, self.t("This file already exists. Replace it?")+"\n"+Path(path).name, "alert", [("Cancel", False), ("Replace", True)], False): return ""
        if path: self.last_folder = str(Path(path).parent)
        return path or ""
    def askdirectory(self, title=""):
        done, path = self.desktop_dialog("--directory", "--title="+title, "--filename="+str(self.start_folder())+"/")
        if not done: path = super().askdirectory(title=title)
        if path: self.last_folder = str(path)
        return path or ""
    def run(self, fn, done):
        """Run fn in a thread, then done(ok, result) in the window's thread."""
        q = queue.Queue()
        def worker():
            try: q.put((True, fn()))
            except Exception as error: q.put((False, str(error)))
        threading.Thread(target=worker, daemon=True).start()
        def poll():
            try: ok, result = q.get_nowait()
            except queue.Empty: self.root.after(80, poll); return
            done(ok, result)
        self.root.after(80, poll)
    def work(self, fn, on_done=None):
        if self.busy: return
        self.busy = True; self.open_overlay(self.t("Working…"), self.t("Source files are never changed."), closable=False, progress="spin")
        def done(ok, result):
            self.busy = False
            if self.failed: self.showinfo("PDF Studio", str(result)); return
            self.close_overlay()
            if not ok: self.showerror(self.t("Error"), result)
            elif on_done: on_done(result); self.redraw()
            else:
                text = str(result); self.toast(self.t("Saved")+": "+Path(text).name if text.lower().endswith(".pdf") and "\n" not in text else text.split("\n")[0])
                if "\n\n" in text: self.showwarning("PDF Studio", text)
        self.run(fn, done)
    def new(self): super().new(); self.recognised = {} if not self.project.pages else self.recognised; self.editing = None if not self.project.pages else self.editing; self.organizing = None if not self.project.pages else self.organizing; self.preview_cache = (None, None); self.scroll = 0; self.redraw()
    def open_site(self):
        import webbrowser
        webbrowser.open("https://kamenica.net/")
    def about(self):
        def visit(): self.close_overlay(); self.open_site()
        self.open_overlay("PDF Studio "+__version__, self.t("This software was made possible by Kushtrim Morina.")+"\n"+self.t("Free for everyone, from Kamenica.Net. Your documents stay on your computer."), "heart", [("Close", self.close_overlay), ("Visit Kamenica.Net", visit)])
    # ---- merge ----------------------------------------------------------
    def merge(self):
        paths = self.askopenfilenames(title=self.t("Choose the PDFs to merge"), filetypes=[("PDF / images", "*.pdf *.PDF *.png *.jpg *.jpeg *.tif *.tiff *.webp *.bmp *.PNG *.JPG *.JPEG *.TIF *.TIFF *.WEBP *.BMP"), ("All files", "*")])
        if not paths: return
        self.editing = None; before = len(self.project.pages); self.add_files(paths); total = len(self.project.pages)
        if total == before: return
        if not before and len(paths) == 1: self.modal(self.t("Merge PDFs"), self.t("One file is open. Click Merge PDFs again to add the next one."), "merge", [("OK", None)]); return
        text = f"{total} {self.t('pages')}. "+self.t("Save them as one PDF now, or drag the pages into a different order first.")
        if self.modal(self.t("Files are joined"), text, "merge", [("Arrange first", False), ("Save merged PDF", True)], False): self.save_all()
    def track_order(self):
        """Remember the order in which pages were selected."""
        if self.order_pages != self.project.pages: self.order = []; self.order_pages = list(self.project.pages)
        known = set(self.order); self.order = [i for i in self.order if i in self.selected]+sorted(self.selected-known)
    def merge_selected(self):
        self.need(); ids = sorted(self.selected)
        if len(ids) < 2: raise ValueError(self.t("Select at least two pages first. Hold Ctrl to select several."))
        if self.order != ids:
            answer = self.modal(self.t("Merge selected"), f"{len(ids)} {self.t('pages')}. "+self.t("Which order should the new PDF have?"), "joinsel", [("Cancel", None), ("Page order", "page"), ("Order I clicked", "click")])
            if answer is None: return
            if answer == "click": ids = list(self.order)
        self.output(ids)
    # ---- organize -------------------------------------------------------
    # self.organizing: None, "pages" or "files". A unit is a page, or all neighbouring pages of one file
    def units(self):
        if self.organizing != "files": return [[i] for i in range(len(self.project.pages))]
        result = []; last = None
        for i, ref in enumerate(self.project.pages):
            path = self.project.paths[ref.source]
            if result and path == last: result[-1].append(i)
            else: result.append([i])
            last = path
        return result
    def card_h(self): return 256 if self.organizing else CARD_H
    def organize(self): self.need(); self.editing = None; self.organize_view(self.organizing or "pages")
    def organize_view(self, view): self.organizing = view; self.anchor = None; self.scroll = 0; self.hover = None; self.redraw()
    def organize_done(self): self.organizing = None; self.anchor = None; self.scroll = 0; self.hover = None; self.redraw()
    def organize_bar(self, p, x, y, vw):
        c = self.c; t = self.t; X = x+14; some = bool(self.selected)
        for view, label in (("pages", "Pages"), ("files", "Files")):
            text = t(label); bw = p.width(text, 14, "SemiBold")+28; on = self.organizing == view; hot = self.area("view-"+view, X, y+12, bw, 40, lambda view=view: self.organize_view(view))
            if on or hot: p.box(X, y+12, bw, 40, 11, c["accent"] if on else c["select"])
            p.text(X+bw/2, y+32, text, 14, (c["panel"] if self.dark else "#ffffff") if on else c["text"], "SemiBold", "mm"); X += bw+4
        p.box(X+6, y+20, 1.5, 24, 0, c["border"]); X += 16; done = p.width(t("Finish"), 14.5, "SemiBold")+62
        tools = [("tostart", "Move to start", lambda: self.move_to(0), some), ("toend", "Move to end", lambda: self.move_to(len(self.project.pages)), some),
                 ("reverse", "Reverse order", self.reverse, len(self.project.pages) > 1), ("addblank", "Add blank page", self.add_blank, True)]
        roomy = X+sum(p.width(t(label), 14, "SemiBold")+48 for _, label, _, _ in tools)+done+20 < x+vw
        for icon, label, fn, on in tools:
            text = t(label); bw = p.width(text, 14, "SemiBold")+46 if roomy else 40; hot = self.area("org-"+icon, X, y+12, bw, 40, fn, None if roomy else label, on)
            if hot: p.box(X, y+12, bw, 40, 11, c["select"])
            color = c["text"] if on else mix(c["muted"], c["panel"], .55); p.icon(icon, X+10, y+22, 20, color)
            if roomy: p.text(X+36, y+32, text, 14, color, "SemiBold")
            X += bw+2
        self.pill(p, "org-done", x+vw-14-done, y+11, t("Finish"), "check", self.organize_done, "main")
    def move_to(self, target): self.selected = set(self.project.move(self.sel(), target)); self.scroll = 0 if target == 0 else 10**9; self.redraw()
    def move(self, direction):
        if self.organizing != "files": return super().move(direction)
        units = self.units(); chosen = [n for n, u in enumerate(units) if self.selected & set(u)]
        if not chosen: return
        if direction < 0: target = units[max(0, chosen[0]-1)][0]
        else: target = units[chosen[-1]+2][0] if chosen[-1]+2 < len(units) else len(self.project.pages)
        self.selected = set(self.project.move(sorted(self.selected), target)); self.redraw()
    def reverse(self):
        """Turn round the selected pages or files, or all of them."""
        units = self.units(); chosen = [n for n, u in enumerate(units) if self.selected & set(u)]
        if len(chosen) < 2: chosen = list(range(len(units)))
        blocks = [[self.project.pages[i] for i in u] for u in units]
        for a, b in zip(chosen[:len(chosen)//2], reversed(chosen)): blocks[a], blocks[b] = blocks[b], blocks[a]
        self.project.checkpoint(); self.project.pages = [ref for block in blocks for ref in block]; self.selected.clear(); self.redraw()
    def add_blank(self):
        """Add an empty page of the same size after the selection, or at the end."""
        self.need(); at = max(self.selected)+1 if self.selected else len(self.project.pages); textedit.add_blank(self.project, at)
        self.selected = {at}; self.anchor = None; self.redraw()
        if at == len(self.project.pages)-1: self.scroll = 10**9; self.paint("grid")
    # ---- page editor ------------------------------------------------------
    # self.editing: index, ref, lines, size and angle of the page, tool, zoom, pan, drag
    def edit_page(self):
        self.need(); self.edit_open(min(self.selected) if self.selected else 0)
    def edit_open(self, index):
        old = self.editing or dict(tool="text", zoom=1.0); ref = self.project.pages[index]
        self.editing = dict(self.editor_load(ref), index=index, ref=ref, tool=old["tool"], zoom=old["zoom"], pan=[0, 0], drag=None, image=(None, None), max=(0, 0))
        self.selected = {index}; self.anchor = index; self.hover = None; self.redraw()
        if not self.editing["lines"] and self.editing["tool"] == "text": self.offer_recognition()
    def editor_load(self, ref):
        """Page details with real text and, where it was read, recognised text."""
        page = textedit.load(self.project, ref); read = self.recognised.get((ref.source, ref.index))
        if read: page["lines"] = recognise.combine(page["lines"], read)
        return page
    def offer_recognition(self):
        o = self.editing; low, high = textedit.picture(self.project, o["ref"], .4, 0).convert("L").getextrema()
        if high-low < 40: return  # an empty page
        if self.modal(self.t("This page has no real text"), self.t("Its letters are pictures or drawn shapes. PDF Studio can read them so you can change them."), "ocr", [("Not now", False), ("Recognise text", True)], False): self.recognise_text()
    def recognise_text(self):
        t = self.t; o = self.editing; ref = o["ref"]; langs = engine.ocr_languages()
        choices = [c for c in ("eng", "sqi", "eng+sqi") if set(c.split("+")) <= set(langs)]
        if not choices: raise RuntimeError(t("Text recognition is not installed. On Linux, install tesseract-ocr and tesseract-ocr-sqi. On Windows, run the PDF Studio setup again and choose OCR."))
        names = {"eng": "English", "sqi": "Albanian", "eng+sqi": "Both"}; lang = choices[0]
        if len(choices) > 1:
            field = dict(label="Language of the page", value=self.ocr_lang if self.ocr_lang in choices else choices[0], choices=tuple(names[c] for c in choices)); field["value"] = names[field["value"]]
            if not self.modal(t("Recognise text"), "", "ocr", [("Cancel", False), ("Recognise text", True)], False, [field]): return
            lang = next(c for c in choices if names[c] == field["value"]); self.ocr_lang = lang
        self.busy = True; self.open_overlay(t("Reading the page…"), t("This can take up to a minute."), closable=False, progress="spin")
        def done(ok, result):
            self.busy = False
            if self.failed: return
            self.close_overlay()
            if not ok: self.showerror(t("Error"), result); return
            size = o["size"]; live = textedit.load(self.project, ref)["lines"]; read = recognise.without_live([recognise.finish_line(line, size) for line in result], live)
            self.recognised[(ref.source, ref.index)] = read
            if self.editing is o and o["ref"] == ref: o["lines"] = recognise.combine(live, read); o["tool"] = "text"; o["drag"] = None
            self.redraw(); self.toast(f"{len(read)} {t('lines found. Click one to change it.')}" if read else t("No text was found on this page."))
        self.run(lambda: recognise.read_page(self.project, ref, lang), done)
    ocr_lang = None
    def edit_done(self): self.editing = None; self.hover = None; self.drag_start = None; self.redraw()
    def editor_sync(self):
        """After undo or delete, show the page as it is now."""
        o = self.editing
        if not o: return
        if o["index"] >= len(self.project.pages): self.editing = None; return
        ref = self.project.pages[o["index"]]
        if ref != o["ref"]: o.update(self.editor_load(ref), ref=ref); self.selected = {o["index"]}
    def edit_tool(self, tool): self.editing["tool"] = tool; self.editing["drag"] = None; self.paint("grid")
    def edit_zoom(self, m): self.editing["zoom"] = max(.5, min(4, self.editing["zoom"]*m)); self.paint("grid")
    def paint_editor(self, p, w, h):
        c = self.c; t = self.t; o = self.editing; self.view = (20, 0, w-40, h-20); x, y, vw, vh = self.view
        p.shade(x, y, vw, vh, 18, 9, .07, 3); p.box(x, y, vw, vh, 18, c["panel"], c["border"])
        # Tools
        X = x+14; labels = [("text", "edit", "Change text"), ("add", "type", "Add text"), ("erase", "eraser", "Erase area"), ("read", "ocr", "Recognise text")]; roomy = vw > 960
        for tool, icon, label in labels:
            text = t(label) if roomy else ""; bw = 40 if not text else p.width(text, 14, "SemiBold")+54; on = o["tool"] == tool
            hot = self.area("tool-"+tool, X, y+12, bw, 40, self.recognise_text if tool == "read" else lambda tool=tool: self.edit_tool(tool), None if text else label)
            if on or hot: p.box(X, y+12, bw, 40, 11, c["accent"] if on else c["select"])
            color = (c["panel"] if self.dark else "#ffffff") if on else c["text"]; p.icon(icon, X+(12 if text else 10), y+22, 20, color)
            if text: p.text(X+38, y+32, text, 14, color, "SemiBold")
            X += bw+6
        R = x+vw-14; bw = p.width(t("Finish"), 14.5, "SemiBold")+62; R -= bw; self.pill(p, "edit-done", R, y+11, t("Finish"), "check", self.edit_done, "main"); R -= 10
        count = len(self.project.pages)
        for key, icon, fn, tip, on in (("ezin", "plus", lambda: self.edit_zoom(1.25), "Zoom +", True), ("ezout", "minus", lambda: self.edit_zoom(.8), "Zoom −", True), (None,)*5,
                                       ("enext", "right", lambda: self.edit_open(o["index"]+1), "Next page", o["index"]+1 < count), ("eprev", "left", lambda: self.edit_open(o["index"]-1), "Previous page", o["index"] > 0)):
            if key is None:
                label = f"{o['index']+1} / {count}"; tw = p.width(label, 13.5, "SemiBold")+14; R -= tw+6; p.text(R+tw/2+3, y+32, label, 13.5, c["muted"], "SemiBold", "mm"); continue
            R -= 38; self.pill(p, key, R, y+13, "", icon, fn, "ghost", tip, 38, on)
        hints = dict(text="Click any text to change it.", add="Click where the new text should start.", erase="Drag over the part you want to erase.")
        p.text(x+vw/2, y+vh-17, t(hints[o["tool"]]), 13, c["muted"], "Regular", "mm", vw-40)
        # Page
        bx, by, bw, bh = x+14, y+62, vw-28, vh-94; o["box"] = (bx, by, bw, bh); box = (p.n(bw), p.n(bh)); view = Image.new("RGB", box, rgb(c["surface"])); q = Pen(view, self.scale)
        pw, ph = o["size"] if o["angle"] % 180 == 0 else o["size"][::-1]; k = min((box[0]-p.n(32))/pw, 1.7*self.scale)*o["zoom"]; k = max(.1, min(6, k))
        if o["image"][0] != (o["ref"], round(k, 4)):
            if self.busy: return
            o["image"] = ((o["ref"], round(k, 4)), textedit.picture(self.project, o["ref"], k, o["angle"]))
        im = o["image"][1]; pad = p.n(16); o["max"] = tuple(max(0, im.size[i]+2*pad-box[i]) for i in (0, 1)); o["pan"] = [max(0, min(v, m)) for v, m in zip(o["pan"], o["max"])]
        ix, iy = ((box[i]-im.size[i])//2 if not o["max"][i] else pad-round(o["pan"][i]) for i in (0, 1)); o["at"] = (ix, iy); o["k"] = k; s = self.scale
        q.shade(ix/s, iy/s, im.width/s, im.height/s, 2, 9, c["shade"]*1.6, 4); view.paste(im, (ix, iy))
        if o["tool"] == "text":
            for n, line in enumerate(o["lines"]):
                a, b, A, B = (v*k/s for v in textedit.view_rect(line["bbox"], o["size"], o["angle"])); a += ix/s; A += ix/s; b += iy/s; B += iy/s
                if B < 0 or b > bh: continue
                if self.hover == ("line", n): q.box(a-4, b-3, A-a+8, B-b+6, 4, LIGHT["accent"], alpha=.18); q.box(a-4, B+2, A-a+8, 2, 1, LIGHT["accent"])
                else: q.box(a, B, A-a, 2, 0, LIGHT["accent"], alpha=.32)
        if o["drag"]:
            a, b, A, B = o["drag"]; a, A = sorted((a, A)); b, B = sorted((b, B)); ox, oy = self.origin; q.box(a-ox-bx, b-oy-by, A-a, B-b, 2, CORAL, alpha=.3)
            for edge in ((a, b, A-a, 1.5), (a, B-1.5, A-a, 1.5), (a, b, 1.5, B-b), (A-1.5, b, 1.5, B-b)): q.box(edge[0]-ox-bx, edge[1]-oy-by, max(1.5, edge[2]), max(1.5, edge[3]), 0, CORAL)
        p.im.paste(view, (p.n(bx), p.n(by)), mask(*box, p.n(12)))
        if o["max"][1]:
            size = max(30, bh*box[1]/(box[1]+o["max"][1])); p.box(x+vw-9, by+(bh-size)*o["pan"][1]/o["max"][1], 4, size, 2, mix(c["border"], c["muted"], .5))
        self.draw_toast(p, w, h)
    def editor_point(self, x, y):
        """Window position to page coordinates, or None outside the page."""
        o = self.editing; bx, by, bw, bh = o["box"]; ox, oy = self.rects()["grid"][:2]; x -= ox+bx; y -= oy+by
        if not (0 <= x < bw and 0 <= y < bh): return None
        u, v = (x*self.scale-o["at"][0])/o["k"], (y*self.scale-o["at"][1])/o["k"]; pw, ph = o["size"] if o["angle"] % 180 == 0 else o["size"][::-1]
        return textedit.to_page((u, v), o["size"], o["angle"]) if 0 <= u <= pw and 0 <= v <= ph else None
    def editor_line(self, x, y):
        at = self.editor_point(x, y)
        if at is None or self.editing["tool"] != "text": return None
        hits = [((b[2]-b[0])*(b[3]-b[1]), n) for n, b in ((n, l["bbox"]) for n, l in enumerate(self.editing["lines"])) if b[0]-2 <= at[0] <= b[2]+2 and b[1]-1 <= at[1] <= b[3]+1]
        return min(hits)[1] if hits else None
    def editor_motion(self, x, y):
        n = self.editor_line(x, y); self.set_hover(("line", n) if n is not None else None)
        if n is None: self.canvas.configure(cursor="crosshair" if self.editing["tool"] != "text" and self.editor_point(x, y) else "")
    def editor_press(self, x, y):
        self.editing["start"] = (x, y) if self.editor_point(x, y) else None
    def editor_drag(self, x, y):
        o = self.editing
        if not o.get("start"): return
        if o["tool"] == "erase": o["drag"] = (*o["start"], x, y); self.paint("grid")
        else:
            last = o.get("grab", o["start"]); o["grab"] = (x, y)
            if abs(x-o["start"][0])+abs(y-o["start"][1]) > 8: o["moved"] = True
            if o.get("moved"): o["pan"] = [o["pan"][0]-(x-last[0])*self.scale, o["pan"][1]-(y-last[1])*self.scale]; self.paint("grid")
    def editor_release(self, x, y):
        o = self.editing; start, drag, moved = o.pop("start", None), o["drag"], o.pop("moved", False); o.pop("grab", None); o["drag"] = None
        if not start or moved or self.busy: return
        self.canvas.after_idle(lambda: None if self.failed or self.editing is not o else self.guard(lambda: self.editor_act(start, drag)))
    def editor_act(self, start, drag):
        o = self.editing; t = self.t
        if o["tool"] == "text":
            n = self.editor_line(*start)
            if n is None: return
            line = o["lines"][n]; field = dict(label="Text", value=line["text"], choices=None)
            answer = self.modal(t("Change text"), "", "edit", [("Cancel", None), ("Delete text", "delete"), ("Save change", "save")], None, [field], True)
            if answer is None or answer == "save" and field["value"] == line["text"]: return
            text = field["value"] if answer == "save" else ""; old = o["ref"]
            if "words" in line:
                read = self.recognised[(old.source, old.index)]; ref, new = recognise.change_line(self.project, old, line, text, o["lines"] and read)
                self.recognised[(ref.source, ref.index)] = [m for m in (new if l is line else l for l in read) if m]; self.editor_apply(ref)
            else: self.editor_apply(textedit.change_line(self.project, old, line, text), True)
        elif o["tool"] == "add":
            at = self.editor_point(*start); fields = [dict(label="Text", value="", choices=None), dict(label="Size", value=self.text_size, choices=None), dict(label="Color", value=self.text_color, choices=tuple(textedit.COLORS))]
            if at is None or not self.modal(t("Add text"), "", "type", [("Cancel", False), ("Add text", True)], False, fields, True) or not fields[0]["value"].strip(): return
            try: size = float(fields[1]["value"].replace(",", "."))
            except ValueError: size = 0
            if not 4 <= size <= 200: raise ValueError(t("The size must be a number from 4 to 200."))
            self.text_size, self.text_color = fields[1]["value"], fields[2]["value"]
            self.editor_apply(textedit.add_text(self.project, o["ref"], at, fields[0]["value"].strip(), size, textedit.COLORS[self.text_color], textedit.reading_direction(o["angle"])), True)
        elif drag:
            # Keep the rectangle inside the page
            bx, by, bw, bh = o["box"]; ox, oy = self.rects()["grid"][:2]; pw, ph = o["size"] if o["angle"] % 180 == 0 else o["size"][::-1]
            view = [max(0, min(limit, ((v-shift)*self.scale-o["at"][i])/o["k"])) for v, shift, i, limit in ((drag[0], ox+bx, 0, pw), (drag[1], oy+by, 1, ph), (drag[2], ox+bx, 0, pw), (drag[3], oy+by, 1, ph))]
            rect = textedit.view_rect(tuple(view), o["size"], o["angle"], textedit.to_page)
            if rect[2]-rect[0] < 2 or rect[3]-rect[1] < 2: self.paint("grid"); return
            old = o["ref"]; ref = textedit.erase(self.project, old, rect); read = self.recognised.get((old.source, old.index))
            if read: self.recognised[(ref.source, ref.index)] = recognise.after_erase(read, rect, o["size"])
            self.editor_apply(ref)
    text_size, text_color = "12", "Black"
    def editor_apply(self, ref, carry=False):
        old = self.editing["ref"]
        if carry and (old.source, old.index) in self.recognised: self.recognised[(ref.source, ref.index)] = self.recognised[(old.source, old.index)]
        self.project.checkpoint(); self.project.pages[self.editing["index"]] = ref; self.hover = None; self.redraw(); self.toast(self.t("Page changed. Use Undo to go back, Save PDF to keep it."))
    # ---- updates --------------------------------------------------------
    def update_click(self):
        t = self.t; self.busy = True; self.open_overlay(t("Checking for updates…"), t("Contacting kamenica.net"), closable=False, progress="spin")
        def done(ok, result):
            self.busy = False
            if self.failed: return
            if not ok: self.update_problem(result, self.update_click)
            elif result is None:
                self.found = None; self.open_overlay(t("You have the latest version"), t("Version")+" "+__version__, "check", [("Close", self.close_overlay)])
            else:
                self.found = result; notes = result["notes"].get(self.lang) or result["notes"].get("en") or []
                notes = [str(line)[:200] for line in notes[:6]] if isinstance(notes, list) else []
                auto = updater.can_install(); text = f"{t('Version')} {__version__}  →  {result['version']}"
                if os.name == "nt": text += "\n"+t("The installer will open and PDF Studio will close.")
                self.open_overlay(t("A new version is ready"), text, "update", [("Later", self.close_overlay), ("Update now", self.update_start) if auto else ("Open download page", self.update_page)], notes)
        self.run(updater.check, done)
    def update_problem(self, message, retry):
        self.open_overlay(self.t("Update did not finish"), self.t(message), "alert", [("Close", self.close_overlay), ("Open download page", self.update_page), ("Try again", retry)])
    def update_page(self):
        import webbrowser
        self.close_overlay(); webbrowser.open(updater.PAGE)
    def update_start(self):
        t = self.t; update = self.found
        # On Windows the setup program replaces this window, so ask about open work first
        if os.name == "nt" and self.project.pages and not self.askyesno("PDF Studio", t("Discard the current project?")): return
        state = dict(f=0.0); self.busy = True; self.open_overlay(t("Downloading update…"), t("Version")+" "+update["version"], "update", closable=False, progress=0.0)
        def tick():
            if self.overlay and isinstance(self.progress, float): self.progress = float(state["f"]); self.paint_dialog(); self.later(100, tick)
        tick()
        def downloaded(ok, path):
            if self.failed: self.busy = False; return
            if not ok: self.busy = False; self.update_problem(path, self.update_start); return
            self.open_overlay(t("Installing update…"), "" if os.name == "nt" else t("Enter your computer password if asked."), closable=False, progress="spin"); self.run(lambda: updater.install(path), installed)
        def installed(ok, result):
            self.busy = False
            if self.failed: return
            if not ok: self.update_problem(result, self.update_start)
            elif os.name == "nt": self.project.close(); self.root.destroy()
            else:
                self.found = None; self.open_overlay(t("Update installed"), t("Restart PDF Studio to use the new version."), "check", [("Later", self.close_overlay), ("Restart now", self.update_restart)])
        self.run(lambda: updater.download(update, lambda f: state.update(f=f)), downloaded)
    def update_restart(self):
        if self.project.pages and not self.askyesno("PDF Studio", self.t("Discard the current project?")): return
        updater.restart(); self.project.close(); self.root.destroy()
