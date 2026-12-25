"""Offline PDF operations. SPDX-License-Identifier: AGPL-3.0-or-later."""
from dataclasses import dataclass, replace
from pathlib import Path
import io, os, re, shutil, subprocess, tempfile
import fitz
from PIL import Image, ImageOps, ImageStat

@dataclass(frozen=True)
class PageRef:
    source: int
    index: int
    rotation: int = 0
    crop: tuple = (0, 0, 0, 0)

class Project:
    def __init__(self):
        self.docs = []
        self.paths = []
        self.pages = []
        self.undo_stack = []
        self.redo_stack = []
        self.metadata = {}
    def close(self):
        for d in self.docs: d.close()
        self.__init__()
    def snapshot(self):
        return (self.pages[:], self.metadata.copy())
    def checkpoint(self):
        self.undo_stack.append(self.snapshot())
        self.undo_stack = self.undo_stack[-80:]
        self.redo_stack.clear()
    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.snapshot())
            self.pages, self.metadata = self.undo_stack.pop()
    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.snapshot())
            self.pages, self.metadata = self.redo_stack.pop()
    def add(self, path, password=""):
        path = Path(path).resolve()
        if path.suffix.lower() == ".pdf":
            doc = fitz.open(str(path))
            if doc.needs_pass and not doc.authenticate(password):
                doc.close()
                raise PermissionError("Password required or incorrect.")
        else:
            with Image.open(path) as im:
                frames = []
                for n in range(getattr(im, "n_frames", 1)):
                    im.seek(n)
                    frame = ImageOps.exif_transpose(im).convert("RGBA")
                    bg = Image.new("RGB", frame.size, "white")
                    bg.paste(frame, mask=frame.getchannel("A"))
                    frames.append(bg)
                out = io.BytesIO()
                frames[0].save(out, "PDF", save_all=True, append_images=frames[1:], resolution=150)
            doc = fitz.open(stream=out.getvalue(), filetype="pdf")
        if not len(doc):
            doc.close()
            raise ValueError("Empty input.")
        self.checkpoint()
        if not self.pages:
            self.metadata = {k: v for k, v in (doc.metadata or {}).items()
                             if k in META_FIELDS and v}
        source = len(self.docs)
        self.docs.append(doc)
        self.paths.append(path)
        self.pages.extend(PageRef(source, i) for i in range(len(doc)))
    def apply(self, selected, fn):
        self.checkpoint()
        for i in selected: self.pages[i] = fn(self.pages[i])
    def delete(self, selected):
        self.checkpoint()
        s = set(selected)
        self.pages = [p for i,p in enumerate(self.pages) if i not in s]
    def duplicate(self, selected):
        self.checkpoint()
        s = set(selected)
        self.pages = [q for i,p in enumerate(self.pages) for q in ([p,p] if i in s else [p])]
    def move(self, selected, target):
        s = set(selected)
        if not s: return []
        target = max(0, min(target, len(self.pages)))
        moved = [p for i,p in enumerate(self.pages) if i in s]
        remaining = [p for i,p in enumerate(self.pages) if i not in s]
        at = target - sum(i < target for i in s)
        self.checkpoint()
        self.pages = remaining[:at] + moved + remaining[at:]
        return list(range(at,at+len(moved)))
    def _insert(self, out, ref):
        src = self.docs[ref.source]
        original = src[ref.index]
        out.insert_pdf(src, from_page=ref.index, to_page=ref.index, links=True)
        page = out[-1]
        if any(ref.crop):
            b = page.cropbox
            l,t,r,d = ref.crop
            rect = fitz.Rect(b.x0+l,b.y0+t,b.x1-r,b.y1-d)
            if rect.width < 5 or rect.height < 5: raise ValueError("Crop leaves less than 5 points.")
            page.set_cropbox(rect)
        page.set_rotation((original.rotation + ref.rotation) % 360)
        return page
    def single(self, ref):
        out = fitz.open()
        try:
            self._insert(out, ref)
            return out
        except:
            out.close()
            raise
    def render(self, ref, scale=1):
        with self.single(ref) as d:
            pm = d[0].get_pixmap(matrix=fitz.Matrix(scale,scale), alpha=False)
            return Image.frombytes("RGB",(pm.width,pm.height),pm.samples)
    def page_size(self, ref):
        with self.single(ref) as d: return tuple(d[0].rect)[2:]
    def document(self, indices=None):
        out = fitz.open()
        try:
            for i in (range(len(self.pages)) if indices is None else indices):
                self._insert(out,self.pages[i])
            if not len(out): raise ValueError("No pages to export.")
            out.set_metadata({k:str(v) for k,v in self.metadata.items() if k in META_FIELDS})
            return out
        except:
            out.close()
            raise
    def safe_target(self, target):
        target = Path(target).resolve()
        if target in self.paths: raise ValueError("Choose a new name; source files are never overwritten.")
        return target

META_FIELDS = ("title","author","subject","keywords","creator","producer","creationDate","modDate")

def parse_range(value, count):
    if not value.strip(): raise ValueError("Enter a page range.")
    result = []
    for part in value.split(","):
        match = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?",part)
        if not match: raise ValueError("Use page numbers and ranges, e.g. 1-3, 5.")
        a = int(match[1]); b = int(match[2] or a)
        if not (1 <= a <= count and 1 <= b <= count): raise ValueError("Page outside document.")
        for n in range(a,b+(1 if b>=a else -1),1 if b>=a else -1):
            if n-1 not in result: result.append(n-1)
    return result

def save_pdf(doc, target, password="", compress=True):
    target = Path(target)
    fd,temp = tempfile.mkstemp(suffix=".pdf",dir=target.parent)
    os.close(fd)
    try:
        opts = dict(garbage=4 if compress else 0, deflate=compress)
        if password:
            opts.update(encryption=fitz.PDF_ENCRYPT_AES_256,user_pw=password,owner_pw=password,
                        permissions=fitz.PDF_PERM_ACCESSIBILITY|fitz.PDF_PERM_PRINT|fitz.PDF_PERM_COPY)
        else: opts["encryption"] = fitz.PDF_ENCRYPT_NONE
        doc.save(temp,**opts)
        os.replace(temp,target)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def export(project,target,indices=None,password="",number=False,watermark="",compress=True):
    with project.document(indices) as doc:
        overlay(doc,number,watermark)
        save_pdf(doc,project.safe_target(target),password,compress)

def overlay(doc,number=False,watermark=""):
    for i,p in enumerate(doc):
        # Coordinates for insertion are unrotated; use transformed display coordinates.
        if number:
            pt = fitz.Point(max(10,p.rect.width/2-12),max(15,p.rect.height-14))*p.derotation_matrix
            p.insert_text(pt,str(i+1),fontsize=11,color=(.15,.15,.15),rotate=p.rotation)
        if watermark:
            pt = fitz.Point(16,max(20,p.rect.height/2))*p.derotation_matrix
            p.insert_text(pt,watermark,fontsize=min(25,max(8,(p.rect.width-32)/(max(1,len(watermark))*.6))),
                          color=(.3,.3,.3),fill_opacity=.35,rotate=p.rotation)

def unique_path(folder, name):
    folder=Path(folder); p=folder/name; count=2
    while p.exists():
        p=folder/(Path(name).stem+f"-{count}"+Path(name).suffix); count+=1
    return p

def split(project,folder,indices=None,chunk=1):
    ids=list(range(len(project.pages)) if indices is None else indices)
    if chunk <= 0: raise ValueError("Chunk must be positive.")
    result=[]
    for start in range(0,len(ids),chunk):
        group=ids[start:start+chunk]
        p=unique_path(folder,f"pages-{group[0]+1:04d}-{group[-1]+1:04d}.pdf")
        export(project,p,group)
        result.append(p)
    return result

def images(project,folder,indices=None,fmt="PNG",dpi=150):
    if not 36<=dpi<=600: raise ValueError("DPI must be between 36 and 600.")
    result=[]
    for i in (range(len(project.pages)) if indices is None else indices):
        p=unique_path(folder,f"page-{i+1:04d}."+("jpg" if fmt=="JPEG" else "png"))
        image=project.render(project.pages[i],dpi/72)
        image.save(p,fmt,**({"quality":92} if fmt=="JPEG" else {}))
        result.append(p)
    return result

def blank_indices(project,indices=None,threshold=.002):
    results=[]
    for i in (range(len(project.pages)) if indices is None else indices):
        im=ImageOps.grayscale(project.render(project.pages[i],.5))
        hist=im.histogram()
        if sum(hist[:215])/max(1,im.width*im.height)<threshold: results.append(i)
    return results

def deskew_image(image):
    gray=ImageOps.grayscale(image)
    gray.thumbnail((750,750))
    mask=gray.point(lambda p: 255 if p<160 else 0)
    def score(angle):
        r=mask.rotate(angle,expand=False,fillcolor=0)
        # Row projection; aligned text lines maximize differences between adjacent rows.
        rows=r.resize((1,r.height),getattr(Image,"Resampling",Image).BOX)
        projection=list(rows.get_flattened_data() if hasattr(rows,"get_flattened_data") else rows.getdata())
        return sum((a-b)**2 for a,b in zip(projection,projection[1:]))
    angles=[i/2 for i in range(-14,15)]
    best=max(angles,key=score)
    if score(best)<=score(0)*1.06: return image,0
    return image.rotate(best,getattr(Image,"Resampling",Image).BICUBIC,expand=False,fillcolor="white"),best

def tesseract_executable():
    found=shutil.which("tesseract")
    if found: return found
    if os.name=="nt":
        for root in (os.environ.get("ProgramFiles"),os.environ.get("ProgramFiles(x86)"),os.environ.get("LOCALAPPDATA")):
            if root:
                for sub in ("Tesseract-OCR","Programs/Tesseract-OCR"):
                    candidate=Path(root)/sub/"tesseract.exe"
                    if candidate.is_file(): return str(candidate)
    return None

def ocr_env():
    env=os.environ.copy()
    data=Path(__file__).resolve().parent.parent/"tessdata"
    if data.is_dir() and (data/"eng.traineddata").is_file():
        env["TESSDATA_PREFIX"]=str(data)
    return env

def tesseract_run(args,**kwargs):
    exe=tesseract_executable()
    if not exe: raise RuntimeError("Tesseract is not installed.")
    return subprocess.run([exe,*args],env=ocr_env(),
        creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),**kwargs)

def raster_pdf(project,target,indices=None,dpi=200,deskew=False,ocr=None,quality=82):
    if not 72<=dpi<=400: raise ValueError("DPI must be between 72 and 400.")
    if ocr and not tesseract_executable(): raise RuntimeError("Tesseract is not installed.")
    if ocr:
        missing=set(ocr.split("+"))-set(ocr_languages())
        if missing: raise RuntimeError("Missing Tesseract language: "+", ".join(sorted(missing)))
    out=fitz.open()
    try:
        with tempfile.TemporaryDirectory(prefix="pdfstudio-") as tmp:
            for i in (range(len(project.pages)) if indices is None else indices):
                ref=project.pages[i]
                image=project.render(ref,dpi/72)
                if deskew: image,_=deskew_image(image)
                width,height=project.page_size(ref)
                if ocr:
                    source=Path(tmp)/"page.png"; prefix=Path(tmp)/"ocr"
                    image.save(source,dpi=(dpi,dpi))
                    tesseract_run([str(source),str(prefix),"-l",ocr,"--dpi",str(dpi),"pdf"],
                                   check=True,capture_output=True,timeout=300)
                    with fitz.open(str(prefix)+".pdf") as recognized:
                        out.insert_pdf(recognized)
                else:
                    stream=io.BytesIO(); image.save(stream,"JPEG",quality=quality)
                    p=out.new_page(width=width,height=height)
                    p.insert_image(p.rect,stream=stream.getvalue())
        if not len(out): raise ValueError("No pages to export.")
        out.set_metadata(project.metadata)
        save_pdf(out,project.safe_target(target))
    finally: out.close()

def ocr_languages():
    if not tesseract_executable(): return []
    proc=tesseract_run(["--list-langs"],capture_output=True,text=True,timeout=10)
    return [n.strip() for n in proc.stdout.splitlines() if re.fullmatch(r"[a-zA-Z0-9_]+",n.strip())]
