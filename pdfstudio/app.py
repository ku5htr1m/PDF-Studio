"""PDF Studio desktop interface. SPDX-License-Identifier: AGPL-3.0-or-later."""
import argparse, collections, queue, threading, traceback, sys, os
from pathlib import Path
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from PIL import Image, ImageTk
from . import engine as E, __version__
UI_FONT = "Segoe UI" if os.name == "nt" else "DejaVu Sans"

TRANSLATIONS = {
"PDF Studio":"PDF Studio","Open / add files":"Hap / shto skedarë","New project":"Projekt i ri","Save full PDF":"Ruaj PDF-në e plotë",
"Extract selected":"Nxirr faqet e zgjedhura","Split into files":"Ndaj në skedarë","Undo":"Zhbëj","Redo":"Ribëj",
"Select all":"Zgjidh të gjitha","Clear selection":"Hiq përzgjedhjen","Invert selection":"Përmbys përzgjedhjen",
"Select range":"Zgjidh intervalin","Rotate left":"Rrotullo majtas","Rotate right":"Rrotullo djathtas","Duplicate":"Dyfisho",
"Delete":"Fshi","Move earlier":"Zhvendos më herët","Move later":"Zhvendos më vonë","Crop":"Prit skajet","Reset crop":"Rikthe skajet",
"Remove blank pages":"Hiq faqet e zbrazëta","Export images":"Eksporto imazhe","Compress PDF":"Kompreso PDF",
"Deskew scans":"Drejto skanimet","Searchable PDF (OCR)":"PDF i kërkueshëm (OCR)","Page numbers / watermark":"Numrat e faqeve / filigrani",
"Protect PDF":"Mbro PDF-në","Save unlocked PDF":"Ruaj PDF pa fjalëkalim","Edit metadata":"Ndrysho metadatat",
"Batch processing":"Përpunim në grup","Dependencies":"Varësitë","Help":"Ndihmë","File":"Skedari","Edit":"Redakto","Tools":"Mjetet",
"Pages":"Faqet","Preview":"Parapamje","Ready":"Gati","Light":"E çelët","Dark":"E errët","Page range":"Intervali i faqeve",
"Enter page numbers, e.g. 1-3, 5":"Shkruaj numrat e faqeve, p.sh. 1-3, 5","Working…":"Duke punuar…",
"Done":"Përfundoi","Error":"Gabim","Select at least one page.":"Zgjidh së paku një faqe.","Add a PDF or image to begin":"Shto një PDF ose imazh për të filluar",
"Drag pages to reorder. Ctrl-click to toggle; Shift-click to select a range.":"Tërhiq faqet për renditje. Ctrl për zgjedhje; Shift për interval.",
"Selected":"Të zgjedhura","All pages":"Të gjitha faqet","Cancel":"Anulo","OK":"Në rregull","Zoom":"Zmadhim",
"Open files":"Hap skedarët","Save PDF":"Ruaj PDF","Choose folder":"Zgjidh dosjen","Password":"Fjalëkalimi",
"File password":"Fjalëkalimi i skedarit","No file is open.":"Nuk ka skedar të hapur.","English":"English","Albanian":"Shqip",
"Selected pages":"Faqet e zgjedhura","Number pages":"Numëro faqet","Watermark":"Filigrani","Export":"Eksporto",
"Save all pages without a password?":"T'i ruaj të gjitha faqet pa fjalëkalim?","Discard the current project?":"Të mbyllet projekti aktual?",
"File drag-and-drop unavailable; use Open / add files.":"Tërheqja e skedarëve nuk është e disponueshme; përdor Hap / shto skedarë.",
"Lossless":"Pa humbje","Raster compression":"Kompresim me imazhe","Image format":"Formati i imazhit",
"Pages per file":"Faqe për skedar","Resolution (DPI)":"Rezolucioni (DPI)","Language":"Gjuha","Operation":"Veprimi",
"Left":"Majtas","Top":"Lart","Right":"Djathtas","Bottom":"Poshtë","Apply":"Zbato","Move selected pages":"Zhvendos faqet e zgjedhura",
"Choose pages to process":"Zgjidh faqet për përpunim","Document":"Dokumenti",
"Source files are never changed.":"Skedarët origjinalë nuk ndryshohen.","Open PDF or images":"Hap PDF ose imazhe",
"Fit":"Përshtat","Deskew first":"Drejto më parë","Yes":"Po","No":"Jo","JPEG quality (1–95)":"Cilësia JPEG (1–95)",
"Split pages":"Ndaj faqet","Lossless compression":"Kompresim pa humbje","Export PNG":"Eksporto PNG",
"OCR English":"OCR anglisht","OCR Albanian":"OCR shqip","New PDF password":"Fjalëkalimi i ri i PDF-së",
"Confirm password":"Konfirmo fjalëkalimin","Passwords do not match.":"Fjalëkalimet nuk përputhen.",
"title":"Titulli","author":"Autori","subject":"Subjekti","keywords":"Fjalët kyçe","creator":"Krijuesi","producer":"Prodhuesi",
"Margins in PDF points (72 points = 1 inch); measured on the unrotated page. Values replace previous crop.":"Skajet në pika PDF (72 pika = 1 inç), të matura në faqen pa rrotullim. Vlerat zëvendësojnë prerjen e mëparshme.",
"Lossless retains page content; raster compression removes selectable text, links and vector quality. Size reduction varies.":"Kompresimi pa humbje ruan përmbajtjen. Kompresimi me imazhe heq tekstin e përzgjedhshëm, lidhjet dhe cilësinë vektoriale.",
"Straightens small text-line angles (up to 7°); rasterizes pages, so use OCR afterward if necessary.":"Drejton kënde të vogla të rreshtave (deri në 7°); faqet shndërrohen në imazhe, përdor OCR sipas nevojës.",
"OCR creates a new image-based PDF with a selectable text layer. Accuracy varies by scan quality.":"OCR krijon një PDF të bazuar në imazhe me tekst të përzgjedhshëm. Saktësia varet nga cilësia e skanimit.",
"Numbers start at 1 in the exported PDF. Use short watermark text (Latin characters).":"Numrat fillojnë nga 1 në PDF-në e eksportuar. Përdor filigran të shkurtër (shkronja latine).",
"Update":"Përditëso","Update now":"Përditëso tani","Later":"Më vonë","Close":"Mbyll","Try again":"Provo përsëri",
"Checking for updates…":"Duke kontrolluar për përditësime…","Contacting kamenica.net":"Duke u lidhur me kamenica.net",
"You have the latest version":"Ke versionin më të ri","Version":"Versioni","A new version is ready":"Një version i ri është gati",
"Downloading update…":"Duke shkarkuar përditësimin…","Installing update…":"Duke instaluar përditësimin…",
"Enter your computer password if asked.":"Shkruaj fjalëkalimin e kompjuterit nëse kërkohet.",
"Update installed":"Përditësimi u instalua","Restart PDF Studio to use the new version.":"Rinise PDF Studio për ta përdorur versionin e ri.",
"Restart now":"Rinise tani","Update did not finish":"Përditësimi nuk përfundoi","Open download page":"Hap faqen e shkarkimit",
"The installer will open and PDF Studio will close.":"Do të hapet instaluesi dhe PDF Studio do të mbyllet.",
"Merge PDFs":"Bashko PDF","Choose the PDFs to merge":"Zgjidh PDF-të për bashkim","Files are joined":"Skedarët u bashkuan",
"One file is open. Click Merge PDFs again to add the next one.":"Një skedar është hapur. Kliko përsëri Bashko PDF për ta shtuar tjetrin.",
"Save them as one PDF now, or drag the pages into a different order first.":"Ruaji tani si një PDF, ose më parë tërhiqi faqet në renditje tjetër.",
"Arrange first":"Rendit më parë","Save merged PDF":"Ruaj PDF-në e bashkuar","Edit page":"Redakto faqen","Change text":"Ndrysho tekstin","Add text":"Shto tekst","Erase area":"Fshi zonën",
"Finish":"Përfundo","Next page":"Faqja tjetër","Previous page":"Faqja e mëparshme","Click any text to change it.":"Kliko mbi një tekst për ta ndryshuar.",
"Click where the new text should start.":"Kliko aty ku duhet të fillojë teksti i ri.","Drag over the part you want to erase.":"Tërhiq mbi pjesën që do ta fshish.",
"No editable text here (a scan?). You can still add text or erase.":"Këtu nuk ka tekst të redaktueshëm (skanim?). Mund të shtosh tekst ose të fshish.",
"Text":"Teksti","Size":"Madhësia","Color":"Ngjyra","Black":"E zezë","Blue":"E kaltër","Red":"E kuqe","Delete text":"Fshi tekstin","Save change":"Ruaj ndryshimin",
"The size must be a number from 4 to 200.":"Madhësia duhet të jetë numër nga 4 deri në 200.",
"Page changed. Use Undo to go back, Save PDF to keep it.":"Faqja u ndryshua. Zhbëj për ta kthyer, Ruaj PDF për ta ruajtur.",
"This text overlaps other text, so it cannot be changed safely.":"Ky tekst mbulohet me tekst tjetër, prandaj nuk mund të ndryshohet pa rrezik.",
"This text cannot be changed in this document.":"Ky tekst nuk mund të ndryshohet në këtë dokument.","Some of these characters cannot be written.":"Disa nga këto shkronja nuk mund të shkruhen.",
"Merge selected":"Bashko të zgjedhurat","Organize":"Organizo","Files":"Skedarët","Move to start":"Në fillim","Move to end":"Në fund","Reverse order":"Kthe renditjen","Add blank page":"Shto faqe bosh",
"Select at least two pages first. Hold Ctrl to select several.":"Zgjidh së paku dy faqe. Mbaje Ctrl për të zgjedhur disa.","Which order should the new PDF have?":"Çfarë renditjeje të ketë PDF-ja e re?","Page order":"Renditja e faqeve","Order I clicked":"Si i klikova",
"Recognise text":"Njih tekstin","This page has no real text":"Kjo faqe nuk ka tekst të vërtetë","Not now":"Jo tani",
"Its letters are pictures or drawn shapes. PDF Studio can read them so you can change them.":"Shkronjat janë foto ose vizatime. PDF Studio mund t'i lexojë që t'i ndryshosh.",
"Language of the page":"Gjuha e faqes","English":"Anglisht","Albanian":"Shqip","Both":"Të dyja","Reading the page…":"Duke lexuar faqen…","This can take up to a minute.":"Mund të zgjasë deri në një minutë.",
"lines found. Click one to change it.":"rreshta u gjetën. Kliko njërin për ta ndryshuar.","No text was found on this page.":"Nuk u gjet tekst në këtë faqe.",
"Text recognition is not installed. On Linux, install tesseract-ocr and tesseract-ocr-sqi. On Windows, run the PDF Studio setup again and choose OCR.":"Njohja e tekstit nuk është e instaluar. Në Linux instalo tesseract-ocr dhe tesseract-ocr-sqi. Në Windows hape përsëri instaluesin e PDF Studio dhe zgjidh OCR.",
"About":"Rreth programit","Enter a whole number.":"Shkruaj një numër të plotë.","Replace":"Zëvendëso","This file already exists. Replace it?":"Ky skedar ekziston. Të zëvendësohet?",
"Could not reach kamenica.net. Check your internet connection.":"Nuk u arrit lidhja me kamenica.net. Kontrollo internetin.",
"The download was interrupted. Check your internet connection.":"Shkarkimi u ndërpre. Kontrollo internetin.",
"The download did not match the published file, so it was not installed.":"Skedari i shkarkuar nuk përputhet me atë të publikuar, prandaj nuk u instalua.",
"Installation was cancelled. Nothing was changed.":"Instalimi u anulua. Asgjë nuk ndryshoi.",
"The update information is not valid.":"Informacioni i përditësimit nuk është i vlefshëm.",
"Fit":"Përshtat","Zoom +":"Zmadho","Zoom −":"Zvogëlo","Open website":"Hap faqen","Visit Kamenica.Net":"Vizito Kamenica.Net",
"This software was made possible by Kushtrim Morina.":"Ky program u mundësua nga Kushtrim Morina.",
"Free for everyone, from Kamenica.Net. Your documents stay on your computer.":"Falas për të gjithë, nga Kamenica.Net. Dokumentet mbeten në kompjuterin tuaj.",
"Drop your PDFs here":"Lësho PDF-të këtu","or click to choose files":"ose kliko për të zgjedhur skedarë",
"Choose your files":"Zgjidh skedarët","Click to choose PDFs or images":"Kliko për të zgjedhur PDF ose imazhe",
"No page selected":"Asnjë faqe e zgjedhur","Click a page to see it here":"Kliko një faqe për ta parë këtu",
"Open":"Hap","Save PDF":"Ruaj PDF","selected":"të zgjedhura","pages":"faqe","page":"faqe","Theme":"Pamja","Saved":"U ruajt",
"Each input gets its own output subfolder. Password-protected files are skipped and reported.":"Çdo skedar ka nëndosjen e vet. Skedarët me fjalëkalim anashkalohen dhe raportohen.",
}

class App:
    def __init__(self, root, files=()):
        self.root=root; self.project=E.Project(); self.selected=set(); self.anchor=None
        self.lang="en"; self.dark=False; self.zoom=1.0; self.preview_zoom=1.0
        self.cache=collections.OrderedDict(); self.photos={}; self.pending=[]; self.generation=0
        self.busy=False; self.drag_start=None; self.drag_target=None; self.resize_job=None
        self.root.title("PDF Studio "+__version__)
        try:
            self.icon= tk.PhotoImage(file=str(Path(__file__).with_name("icon.png"))); self.root.iconphoto(True,self.icon)
        except tk.TclError:pass
        self.root.geometry("1270x790"); self.root.minsize(860,570)
        self.style=ttk.Style(root); self.style.theme_use("clam")
        self.build()
        self.root.protocol("WM_DELETE_WINDOW",self.quit)
        for key,fn in {"<Control-o>":self.open_files,"<Control-s>":self.save_all,"<Control-z>":self.undo,
                       "<Control-y>":self.redo,"<Control-a>":self.select_all,"<Delete>":self.delete,
                       "<Control-n>":self.new,"<Control-e>":self.extract,"<Escape>":self.clear_selection}.items():
            self.root.bind(key,lambda event,f=fn: (self.guard(f),"break")[1])
        if files: self.root.after(100,lambda:self.add_files(files))
    def t(self,s): return TRANSLATIONS.get(s,s) if self.lang=="sq" else s
    def guard(self,fn):
        if self.busy:return
        try: return fn()
        except Exception as exc: self.showerror(self.t("Error"),str(exc))
    # Standard pop-ups; the modern interface replaces these with its own
    def showerror(self,title,text):messagebox.showerror(title,text,parent=self.root)
    def showwarning(self,title,text):messagebox.showwarning(title,text,parent=self.root)
    def showinfo(self,title,text):messagebox.showinfo(title,text,parent=self.root)
    def askyesno(self,title,text):return messagebox.askyesno(title,text,parent=self.root)
    def askyesnocancel(self,title,text):return messagebox.askyesnocancel(title,text,parent=self.root)
    def askstring(self,title,text,**k):return simpledialog.askstring(title,text,parent=self.root,**k)
    def askinteger(self,title,text,**k):return simpledialog.askinteger(title,text,parent=self.root,**k)
    def askopenfilenames(self,**k):return filedialog.askopenfilenames(parent=self.root,**k)
    def asksaveasfilename(self,**k):return filedialog.asksaveasfilename(parent=self.root,**k)
    def askdirectory(self,**k):return filedialog.askdirectory(parent=self.root,**k)
    def palette(self):
        if self.dark: return dict(bg="#20252c",panel="#272e36",surface="#303944",text="#f1f5f9",muted="#aebdca",border="#43505e",accent="#65c6a7",select="#304e49")
        return dict(bg="#f0f3f5",panel="#ffffff",surface="#f7f9fa",text="#1d2b36",muted="#607384",border="#d8e1e6",accent="#157d66",select="#dbf2e8")
    def styles(self):
        c=self.c
        self.style.configure(".",background=c["panel"],foreground=c["text"],font=(UI_FONT,10))
        self.style.configure("TButton",padding=(9,7),background=c["surface"],foreground=c["text"])
        self.style.map("TButton",background=[("active",c["select"])])
        self.style.configure("Accent.TButton",background=c["accent"],foreground="#ffffff" if not self.dark else "#152b28",font=(UI_FONT,10,"bold"))
        self.style.configure("TFrame",background=c["panel"]);self.style.configure("TLabel",background=c["panel"],foreground=c["text"])
        self.style.configure("TEntry",fieldbackground=c["surface"],foreground=c["text"])
        self.style.configure("TCombobox",fieldbackground=c["surface"],foreground=c["text"])
    def build(self):
        for widget in self.root.winfo_children():widget.destroy()
        self.c=self.palette(); c=self.c
        self.root.configure(bg=c["bg"])
        self.styles()
        menu=tk.Menu(self.root)
        groups=[
            ("File",[("New project",self.new),("Open / add files",self.open_files),("Save full PDF",self.save_all),("Extract selected",self.extract),("Split into files",self.split)]),
            ("Edit",[("Undo",self.undo),("Redo",self.redo),("Select all",self.select_all),("Select range",self.range_select),("Invert selection",self.invert),("Clear selection",self.clear_selection),("Rotate left",lambda:self.rotate(-90)),("Rotate right",lambda:self.rotate(90)),("Duplicate",self.duplicate),("Delete",self.delete),("Move earlier",lambda:self.move(-1)),("Move later",lambda:self.move(1)),("Crop",self.crop),("Reset crop",self.reset_crop)]),
            ("Tools",[("Export images",self.export_images),("Compress PDF",self.compress),("Deskew scans",self.deskew),("Searchable PDF (OCR)",self.ocr),("Page numbers / watermark",self.stamp),("Remove blank pages",self.blank),("Protect PDF",self.protect),("Save unlocked PDF",self.unlock),("Edit metadata",self.metadata),("Batch processing",self.batch)]),
            ("Help",[("Dependencies",self.dependencies),("Help",self.help)])]
        for title,items in groups:
            m=tk.Menu(menu,tearoff=False)
            for label,fn in items:m.add_command(label=self.t(label),command=lambda f=fn:self.guard(f))
            menu.add_cascade(label=self.t(title),menu=m)
        self.root.config(menu=menu)
        top=ttk.Frame(self.root,padding=(14,12));top.pack(fill="x")
        ttk.Label(top,text="PDF Studio",font=(UI_FONT,20,"bold")).pack(side="left",padx=(0,20))
        for label,fn,accent in [("Open / add files",self.open_files,True),("Save full PDF",self.save_all,False),("Undo",self.undo,False),("Redo",self.redo,False)]:
            ttk.Button(top,text=self.t(label),style="Accent.TButton" if accent else "TButton",command=lambda f=fn:self.guard(f)).pack(side="left",padx=3)
        ttk.Button(top,text=self.t("Light" if self.dark else "Dark"),command=self.toggle_theme).pack(side="right",padx=3)
        ttk.Button(top,text="EN / SQ",command=self.toggle_lang).pack(side="right",padx=3)
        tools=ttk.Frame(self.root,padding=(10,8));tools.pack(fill="x")
        for label,fn in [("Select all",self.select_all),("Select range",self.range_select),("Clear selection",self.clear_selection),("Rotate left",lambda:self.rotate(-90)),("Rotate right",lambda:self.rotate(90)),("Duplicate",self.duplicate),("Delete",self.delete)]:
            ttk.Button(tools,text=self.t(label),command=lambda f=fn:self.guard(f)).pack(side="left",padx=2)
        main=ttk.Panedwindow(self.root,orient="horizontal");main.pack(fill="both",expand=True,padx=10,pady=8)
        left=ttk.Frame(main,padding=8);center=ttk.Frame(main,padding=8);right=ttk.Frame(main,padding=8)
        main.add(left,weight=0);main.add(center,weight=4);main.add(right,weight=2)
        ttk.Label(left,text=self.t("Tools"),font=(UI_FONT,14,"bold")).pack(anchor="w",pady=(0,8))
        sc=tk.Canvas(left,width=220,background=c["panel"],highlightthickness=0);sb=ttk.Scrollbar(left,command=sc.yview);sc.configure(yscrollcommand=sb.set)
        sb.pack(side="right",fill="y");sc.pack(side="left",fill="both",expand=True)
        side=ttk.Frame(sc);sid=sc.create_window(0,0,window=side,anchor="nw")
        side.bind("<Configure>",lambda e:sc.configure(scrollregion=sc.bbox("all")))
        sc.bind("<Configure>",lambda e:sc.itemconfigure(sid,width=e.width))
        sc.bind("<MouseWheel>",lambda e:sc.yview_scroll(-int(e.delta/120),"units"));sc.bind("<Button-4>",lambda e:sc.yview_scroll(-3,"units"));sc.bind("<Button-5>",lambda e:sc.yview_scroll(3,"units"))
        for header,buttons in [("Pages",[("Extract selected",self.extract),("Split into files",self.split),("Move earlier",lambda:self.move(-1)),("Move later",lambda:self.move(1)),("Crop",self.crop),("Reset crop",self.reset_crop),("Remove blank pages",self.blank)]),("Document",[("Export images",self.export_images),("Compress PDF",self.compress),("Deskew scans",self.deskew),("Searchable PDF (OCR)",self.ocr),("Page numbers / watermark",self.stamp),("Protect PDF",self.protect),("Save unlocked PDF",self.unlock),("Edit metadata",self.metadata),("Batch processing",self.batch),("Dependencies",self.dependencies)])]:
            ttk.Label(side,text=self.t(header),font=(UI_FONT,10,"bold")).pack(anchor="w",pady=(10,4))
            for label,fn in buttons:ttk.Button(side,text=self.t(label),command=lambda f=fn:self.guard(f)).pack(fill="x",pady=2)
        head=ttk.Frame(center);head.pack(fill="x",pady=(0,5))
        ttk.Label(head,text=self.t("Pages"),font=(UI_FONT,14,"bold")).pack(side="left")
        self.count=ttk.Label(head);self.count.pack(side="right")
        self.canvas=tk.Canvas(center,bg=c["bg"],highlightthickness=0);scroll=ttk.Scrollbar(center,command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set);scroll.pack(side="right",fill="y");self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",self.resize)
        self.canvas.bind("<ButtonPress-1>",self.press);self.canvas.bind("<B1-Motion>",self.motion);self.canvas.bind("<ButtonRelease-1>",self.release)
        self.canvas.bind("<MouseWheel>",lambda e:self.canvas.yview_scroll(-int(e.delta/120),"units"))
        self.canvas.bind("<Button-4>",lambda e:self.canvas.yview_scroll(-3,"units"));self.canvas.bind("<Button-5>",lambda e:self.canvas.yview_scroll(3,"units"))
        ttk.Label(center,text=self.t("Drag pages to reorder. Ctrl-click to toggle; Shift-click to select a range."),wraplength=425).pack(anchor="w",pady=5)
        ttk.Label(right,text=self.t("Preview"),font=(UI_FONT,14,"bold")).pack(anchor="w")
        preview_controls=ttk.Frame(right);preview_controls.pack(fill="x",pady=4)
        ttk.Button(preview_controls,text="−",command=lambda:self.preview_scale(.8)).pack(side="left")
        ttk.Button(preview_controls,text="+",command=lambda:self.preview_scale(1.25)).pack(side="left")
        ttk.Button(preview_controls,text=self.t("Fit"),command=self.preview_fit).pack(side="left")
        self.preview_label=ttk.Label(preview_controls);self.preview_label.pack(side="right")
        preview_frame=ttk.Frame(right);preview_frame.pack(fill="both",expand=True)
        self.preview=tk.Canvas(preview_frame,bg=c["bg"],highlightthickness=0)
        vs=ttk.Scrollbar(preview_frame,command=self.preview.yview);hs=ttk.Scrollbar(right,orient="horizontal",command=self.preview.xview)
        self.preview.configure(yscrollcommand=vs.set,xscrollcommand=hs.set);vs.pack(side="right",fill="y");self.preview.pack(fill="both",expand=True);hs.pack(fill="x")
        self.preview.bind("<Configure>",lambda e:self.schedule_preview())
        self.preview.bind("<Button-4>",lambda e:self.preview.yview_scroll(-3,"units"));self.preview.bind("<Button-5>",lambda e:self.preview.yview_scroll(3,"units"))
        self.status=tk.StringVar(value=self.t("Ready"));ttk.Label(self.root,textvariable=self.status,padding=(15,6)).pack(fill="x")
        self.register_drop()
        self.redraw()
    def register_drop(self):
        self.dnd=False
        try:
            if hasattr(self.canvas,"drop_target_register"):
                self.canvas.drop_target_register("DND_Files")
                self.canvas.dnd_bind("<<Drop>>",lambda event:self.drop_files(event.data))
            else:
                self.root.tk.call("package","require","tkdnd")
                self.root.tk.call("tkdnd::drop_target","register",self.canvas._w,"DND_Files")
                cmd=self.root.register(self.drop_files)
                self.root.tk.call("bind",self.canvas._w,"<<Drop>>",cmd+" %D")
            self.dnd=True
        except tk.TclError:pass
    def drop_files(self, data):
        if not self.busy:self.add_files(self.root.tk.splitlist(data))
        return "copy"
    def toggle_theme(self):
        if not self.busy:self.dark=not self.dark;self.build()
    def toggle_lang(self):
        if not self.busy:self.lang="sq" if self.lang=="en" else "en";self.build()
    def resize(self,e=None):
        if self.resize_job:self.root.after_cancel(self.resize_job)
        self.resize_job=self.root.after(100,self.redraw)
    def redraw(self):
        self.resize_job=None;self.generation+=1;g=self.generation
        self.selected={i for i in self.selected if 0<=i<len(self.project.pages)}
        if self.anchor is not None and self.anchor>=len(self.project.pages):self.anchor=None
        c=self.canvas; c.delete("all");self.photos={};self.pending=[]
        w=max(200,c.winfo_width());self.cols=max(1,w//148);self.cell=(w-12)/self.cols;self.row_h=190
        self.count.config(text=f"{len(self.selected)} / {len(self.project.pages)} {self.t('Selected')}")
        if not self.project.pages:
            c.create_text(w/2,100,text=self.t("Add a PDF or image to begin"),fill=self.c["text"],font=(UI_FONT,13,"bold"),width=w-20)
            c.create_text(w/2,148,text="PDF · JPG · PNG · TIFF · WEBP",fill=self.c["muted"])
            c.configure(scrollregion=(0,0,w,200));self.update_preview();return
        for i,ref in enumerate(self.project.pages):
            x=6+(i%self.cols)*self.cell;y=6+(i//self.cols)*self.row_h
            selected=i in self.selected
            c.create_rectangle(x+4,y+3,x+self.cell-6,y+self.row_h-7,fill=self.c["select"] if selected else self.c["panel"],outline=self.c["accent"] if selected else self.c["border"],width=2 if selected else 1,tags=(f"page{i}",))
            ident=c.create_image(x+self.cell/2,y+76,tags=(f"page{i}",))
            c.create_text(x+self.cell/2,y+155,text=f"{'✓  ' if selected else ''}{i+1}",fill=self.c["text"],font=(UI_FONT,11,"bold"),tags=(f"page{i}",))
            c.create_text(x+self.cell/2,y+171,text=Path(self.project.paths[ref.source]).stem[:17],fill=self.c["muted"],font=(UI_FONT,8),tags=(f"page{i}",))
            self.pending.append((i,ref,ident))
        c.configure(scrollregion=(0,0,w,((len(self.project.pages)+self.cols-1)//self.cols)*self.row_h+12))
        self.root.after(1,lambda:self.render_next(g));self.update_preview()
    def render_next(self,g):
        if g!=self.generation or not self.pending:return
        if self.busy:return
        i,ref,ident=self.pending.pop(0)
        try:
            key=(ref,round(self.cell))
            if key in self.cache:im=self.cache[key];self.cache.move_to_end(key)
            else:
                im=self.project.render(ref,.35);im.thumbnail((max(45,int(self.cell)-24),134))
                self.cache[key]=im
                if len(self.cache)>220:self.cache.popitem(last=False)
            photo=ImageTk.PhotoImage(im,master=self.root);self.photos[i]=photo;self.canvas.itemconfigure(ident,image=photo)
        except Exception: self.canvas.create_text(6+(i%self.cols+.5)*self.cell,80+(i//self.cols)*self.row_h,text="Preview unavailable",width=int(self.cell)-10,fill=self.c["muted"])
        self.root.after(1,lambda:self.render_next(g))
    def schedule_preview(self):
        if not self.busy:self.root.after_idle(self.update_preview)
    def update_preview(self):
        if self.busy:return
        self.preview.delete("all")
        if not self.selected or not self.project.pages:
            self.preview_label.config(text="");return
        i=min(self.selected)
        try:
            ref=self.project.pages[i];w,h=self.project.page_size(ref)
            pw=max(100,self.preview.winfo_width()-16);ph=max(100,self.preview.winfo_height()-16)
            scale=min(3.0,pw/w,ph/h)*self.preview_zoom
            im=self.project.render(ref,max(.08,min(5,scale)))
            self.preview_photo=ImageTk.PhotoImage(im,master=self.root)
            self.preview.create_image(8,8,image=self.preview_photo,anchor="nw")
            self.preview.configure(scrollregion=(0,0,im.width+16,im.height+16))
            self.preview_label.config(text=f"{i+1} · {round(scale*100)}%")
        except Exception as e:self.preview.create_text(10,10,text=str(e),anchor="nw",width=250,fill=self.c["text"])
    def preview_scale(self,m):self.preview_zoom=max(.3,min(4,self.preview_zoom*m)); self.update_preview()
    def preview_fit(self):self.preview_zoom=1;self.update_preview()
    def hit(self,e):
        x=e.x-6;y=self.canvas.canvasy(e.y)-6
        if x<0 or y<0:return None
        col=int(x/self.cell);r=int(y/self.row_h)
        if col>=self.cols:return None
        i=r*self.cols+col
        return i if i<len(self.project.pages) else None
    def press(self,e):
        if self.busy:return
        i=self.hit(e)
        if i is None:return
        ctrl=bool(e.state&4);shift=bool(e.state&1)
        if shift and self.anchor is not None:self.selected.update(range(min(i,self.anchor),max(i,self.anchor)+1))
        elif ctrl:
            if i in self.selected:self.selected.remove(i)
            else:self.selected.add(i)
            self.anchor=i
        elif i not in self.selected:self.selected={i};self.anchor=i
        self.drag_start=(e.x,e.y,i,ctrl or shift);self.drag_target=None;self.redraw()
    def motion(self,e):
        if self.busy or not self.drag_start:return
        x,y,i,modified=self.drag_start
        if modified or abs(e.x-x)+abs(e.y-y)<10:return
        j=self.hit(e)
        if j is None:return
        col=j%self.cols;after=e.x>6+(col+.5)*self.cell
        self.drag_target=j+int(after);self.canvas.delete("marker")
        xx=6+(col+int(after))*self.cell;yy=6+(j//self.cols)*self.row_h
        self.canvas.create_line(xx,yy,xx,yy+self.row_h-6,fill=self.c["accent"],width=4,tags="marker")
    def release(self,e):
        if self.drag_start and not self.busy:
            if self.drag_target is not None:self.selected=set(self.project.move(sorted(self.selected),self.drag_target));self.redraw()
            elif not self.drag_start[3]:self.selected={self.drag_start[2]};self.redraw()
        self.drag_start=None;self.drag_target=None
    def need(self):
        if not self.project.pages:raise ValueError(self.t("No file is open."))
    def sel(self):
        self.need()
        if not self.selected:raise ValueError(self.t("Select at least one page."))
        return sorted(self.selected)
    def scope(self):
        self.need()
        if not self.selected or len(self.selected)==len(self.project.pages):return list(range(len(self.project.pages)))
        answer=self.askyesnocancel(self.t("Choose pages to process"),self.t("Selected pages")+"?\n"+self.t("All pages")+" = No")
        if answer is None:return None
        return sorted(self.selected) if answer else list(range(len(self.project.pages)))
    def select_all(self):self.selected=set(range(len(self.project.pages)));self.redraw()
    def clear_selection(self):self.selected.clear();self.redraw()
    def invert(self):self.selected=set(range(len(self.project.pages)))-self.selected;self.redraw()
    def range_select(self):
        self.need();r=self.askstring(self.t("Page range"),self.t("Enter page numbers, e.g. 1-3, 5"))
        if r is not None:self.selected=set(E.parse_range(r,len(self.project.pages)));self.redraw()
    def open_files(self):
        paths=self.askopenfilenames(title=self.t("Open files"),filetypes=[("PDF / images","*.pdf *.PDF *.png *.jpg *.jpeg *.tif *.tiff *.webp *.bmp *.PNG *.JPG *.JPEG *.TIF *.TIFF *.WEBP *.BMP"),("All files","*")])
        if paths:self.add_files(paths)
    def add_files(self,paths):
        count=0;errors=[]
        for p in paths:
            try:
                try:self.project.add(p)
                except PermissionError:
                    pw=self.askstring(self.t("Password"),self.t("File password")+": "+Path(p).name,show="*")
                    if pw is None:continue
                    self.project.add(p,pw)
                count+=1
            except Exception as e:errors.append(f"{Path(p).name}: {e}")
        self.selected.clear();self.redraw();self.status.set(f"{count} file(s) added. "+self.t("Source files are never changed."))
        if errors:self.showwarning(self.t("Error"),"\n".join(errors))
    def new(self):
        if self.project.pages and not self.askyesno(self.t("New project"),self.t("Discard the current project?")):return
        self.project.close();self.cache.clear();self.selected.clear();self.anchor=None;self.redraw()
    def quit(self):
        if self.busy:return
        if self.project.pages and not self.askyesno("PDF Studio",self.t("Discard the current project?")):return
        self.project.close();self.root.destroy()
    def undo(self):self.project.undo();self.selected.clear();self.anchor=None;self.redraw()
    def redo(self):self.project.redo();self.selected.clear();self.anchor=None;self.redraw()
    def rotate(self,angle):self.project.apply(self.sel(),lambda r:replace(r,rotation=(r.rotation+angle)%360));self.redraw()
    def duplicate(self):self.project.duplicate(self.sel());self.selected.clear();self.redraw()
    def delete(self):self.project.delete(self.sel());self.selected.clear();self.anchor=None;self.redraw()
    def move(self,direction):
        ids=self.sel();target=max(0,ids[0]-1) if direction<0 else min(len(self.project.pages),ids[-1]+2)
        self.selected=set(self.project.move(ids,target));self.redraw()
    def crop(self):
        ids=self.sel()
        values=self.options("Crop",[(k,"0") for k in ("Left","Top","Right","Bottom")],"Margins in PDF points (72 points = 1 inch); measured on the unrotated page. Values replace previous crop.")
        if values is None:return
        margins=tuple(float(v) for v in values)
        if any(not 0<=v<100000 for v in margins):raise ValueError("Margins must be nonnegative.")
        for i in ids:
            ref=self.project.pages[i];test=replace(ref,crop=margins)
            with self.project.single(test):pass
        self.project.apply(ids,lambda r:replace(r,crop=margins));self.redraw()
    def reset_crop(self):self.project.apply(self.sel(),lambda r:replace(r,crop=(0,0,0,0)));self.redraw()
    def ask_pdf(self,name):
        return self.asksaveasfilename(title=self.t("Save PDF"),initialfile=name,defaultextension=".pdf",filetypes=[("PDF","*.pdf")])
    def folder(self):return self.askdirectory(title=self.t("Choose folder"))
    def work(self,fn,on_done=None):
        if self.busy:return
        self.busy=True;self.status.set(self.t("Working…"))
        modal=tk.Toplevel(self.root);modal.title(self.t("Working…"));modal.transient(self.root);modal.protocol("WM_DELETE_WINDOW",lambda:None)
        ttk.Label(modal,text=self.t("Working…"),padding=20).pack()
        pb=ttk.Progressbar(modal,mode="indeterminate",length=245);pb.pack(padx=20,pady=(0,20));pb.start(15);modal.grab_set()
        q=queue.Queue()
        def worker():
            try:q.put((True,fn()))
            except Exception as e:q.put((False,str(e)))
        threading.Thread(target=worker,daemon=True).start()
        def poll():
            try:ok,result=q.get_nowait()
            except queue.Empty:self.root.after(100,poll);return
            pb.stop();modal.destroy();self.busy=False
            if ok:
                self.status.set(self.t("Done"))
                if on_done:on_done(result)
                else:self.showinfo(self.t("Done"),str(result))
            else:self.status.set(self.t("Error"));self.showerror(self.t("Error"),result)
            self.redraw()
        self.root.after(100,poll)
    def output(self,ids,**kw):
        target=self.ask_pdf("PDF-Studio-output.pdf")
        if target:self.work(lambda:(E.export(self.project,target,ids,**kw),target)[1])
    def save_all(self):self.need();self.output(None)
    def extract(self):self.output(self.sel())
    def split(self):
        ids=self.scope()
        if ids is None:return
        chunk=self.askinteger(self.t("Split into files"),self.t("Pages per file"),initialvalue=1,minvalue=1)
        if not chunk:return
        folder=self.folder()
        if folder:self.work(lambda:f"{len(E.split(self.project,folder,ids,chunk))} PDF files saved in {folder}")
    def export_images(self):
        ids=self.scope()
        if ids is None:return
        v=self.options("Export images",[("Image format",("PNG","JPEG")),("Resolution (DPI)","150")])
        if not v:return
        folder=self.folder()
        if folder:self.work(lambda:f"{len(E.images(self.project,folder,ids,v[0],int(v[1])))} images saved in {folder}")
    def compress(self):
        ids=self.scope()
        if ids is None:return
        v=self.options("Compress PDF",[("Operation",("Lossless","Raster compression")),("Resolution (DPI)","150"),("JPEG quality (1–95)","75")],"Lossless retains page content; raster compression removes selectable text, links and vector quality. Size reduction varies.")
        if not v:return
        if v[0]=="Lossless":self.output(ids);return
        quality=int(v[2])
        if not 1<=quality<=95:raise ValueError("Quality must be 1–95.")
        self.raster(ids,int(v[1]),quality=quality)
    def raster(self,ids,dpi,**kw):
        target=self.ask_pdf("PDF-Studio-processed.pdf")
        if target:self.work(lambda:(E.raster_pdf(self.project,target,ids,dpi,**kw),target)[1])
    def deskew(self):
        ids=self.scope()
        if ids is None:return
        v=self.options("Deskew scans",[("Resolution (DPI)","200")],"Straightens small text-line angles (up to 7°); rasterizes pages, so use OCR afterward if necessary.")
        if v:self.raster(ids,int(v[0]),deskew=True)
    def ocr(self):
        ids=self.scope()
        if ids is None:return
        langs=E.ocr_languages()
        if not langs:raise RuntimeError("Install tesseract-ocr and language packs.")
        choices=["eng","sqi","eng+sqi"];choices=[x for x in choices if set(x.split("+"))<=set(langs)]
        if not choices:raise RuntimeError("Install tesseract-ocr-eng or tesseract-ocr-sqi.")
        v=self.options("Searchable PDF (OCR)",[("Language",tuple(choices)),("Resolution (DPI)","250"),("Deskew first",("No","Yes"))],"OCR creates a new image-based PDF with a selectable text layer. Accuracy varies by scan quality.")
        if v:self.raster(ids,int(v[1]),ocr=v[0],deskew=v[2]=="Yes")
    def stamp(self):
        ids=self.scope()
        if ids is None:return
        v=self.options("Page numbers / watermark",[("Number pages",("Yes","No")),("Watermark","")],"Numbers start at 1 in the exported PDF. Use short watermark text (Latin characters).")
        if v:self.output(ids,number=v[0]=="Yes",watermark=v[1])
    def protect(self):
        self.need()
        pw=self.askstring(self.t("Password"),self.t("New PDF password"),show="*")
        if not pw:return
        again=self.askstring(self.t("Password"),self.t("Confirm password"),show="*")
        if pw!=again:raise ValueError("Passwords do not match.")
        self.output(None,password=pw)
    def unlock(self):
        self.need()
        if self.askyesno(self.t("Save unlocked PDF"),self.t("Save all pages without a password?")):self.output(None)
    def metadata(self):
        self.need();fields=E.META_FIELDS[:6]
        v=self.options("Edit metadata",[(k,self.project.metadata.get(k,"")) for k in fields])
        if v:self.project.checkpoint();self.project.metadata.update(dict(zip(fields,v)));self.status.set(self.t("Done"))
    def blank(self):
        ids=self.scope()
        if ids is None:return
        def done(found):
            if not found:self.showinfo(self.t("Done"),"No likely blank pages found.");return
            self.selected=set(found)
            if self.askyesno(self.t("Remove blank pages"),"Likely blank pages: "+", ".join(str(i+1) for i in found)+". Remove?"):
                self.project.delete(found);self.selected.clear()
        self.work(lambda:E.blank_indices(self.project,ids),done)
    def batch(self):
        paths=self.askopenfilenames(title=self.t("Open files"),filetypes=[("PDF","*.pdf *.PDF")])
        if not paths:return
        v=self.options("Batch processing",[("Operation",("Split pages","Lossless compression","Export PNG","OCR English","OCR Albanian")),("Resolution (DPI)","200")],"Each input gets its own output subfolder. Password-protected files are skipped and reported.")
        if not v:return
        folder=self.folder()
        if not folder:return
        def task():
            errors=[];ok=0
            for path in paths:
                p=E.Project()
                try:
                    p.add(path);out=E.unique_path(folder,Path(path).stem+"-output");out.mkdir()
                    if v[0]=="Split pages":E.split(p,out)
                    elif v[0]=="Lossless compression":E.export(p,out/"compressed.pdf")
                    elif v[0]=="Export PNG":E.images(p,out,dpi=int(v[1]))
                    else:E.raster_pdf(p,out/"searchable.pdf",dpi=int(v[1]),ocr="eng" if v[0]=="OCR English" else "sqi")
                    ok+=1
                except Exception as e:errors.append(f"{Path(path).name}: {e}")
                finally:p.close()
            return f"{ok}/{len(paths)} files processed.\n{folder}"+("\n\n"+ "\n".join(errors) if errors else "")
        self.work(task)
    def dependencies(self):
        langs=E.ocr_languages()
        self.showinfo(self.t("Dependencies"),f"Python {sys.version.split()[0]}\nPyMuPDF {E.fitz.VersionBind}\nTk {tk.TkVersion}\nTesseract languages: {', '.join(langs) or 'not installed'}\nFile drag-and-drop: {'available' if self.dnd else 'not available (tkdnd optional)'}\n\nAlbanian OCR: install tesseract-ocr-sqi.")
    def help(self):
        self.showinfo("PDF Studio","Merge PDFs joins several files into one. Merge selected saves the selected pages as one PDF, in page order or in the order you clicked them (Ctrl+click). Organize arranges pages or whole files. Drag the handle beside the preview to resize it; double-click it for the usual size. Edit page changes, adds or erases text on a page. Recognise text (in Edit page) reads letters that are pictures or drawn shapes, so you can change them. Add PDFs or images to append their pages. Select thumbnails with click, Ctrl-click or Shift-click. Drag to reorder, or use Move. Save full PDF merges all pages. Extract selected saves only selected pages. Tools that ask scope can process all or selected pages.\n\nCtrl+O Open · Ctrl+S Save · Ctrl+E Extract · Ctrl+Z Undo · Ctrl+Y Redo · Ctrl+A All · Delete Remove.\n\nOriginal files are never modified. Saving builds a new PDF; links, bookmarks, forms and signatures are not guaranteed to be retained. OCR and raster tools make new image-based documents.\n\nYour documents never leave this computer. The app connects to kamenica.net only when you click Update.\n\nMade possible by Kushtrim Morina · Kamenica.Net")
    def options(self,title,fields,note=""):
        dialog=tk.Toplevel(self.root);dialog.title(self.t(title));dialog.transient(self.root);dialog.resizable(False,False)
        box=ttk.Frame(dialog,padding=18);box.pack(fill="both",expand=True)
        if note:ttk.Label(box,text=self.t(note),wraplength=420).grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,12))
        vars=[]; mappings=[]
        for row,(label,default) in enumerate(fields,1):
            ttk.Label(box,text=self.t(label)).grid(row=row,column=0,sticky="w",padx=(0,12),pady=5)
            mapping={self.t(x):x for x in default} if isinstance(default,tuple) else {}
            mappings.append(mapping)
            var=tk.StringVar(value=self.t(default[0]) if isinstance(default,tuple) else default);vars.append(var)
            if isinstance(default,tuple):item=ttk.Combobox(box,textvariable=var,values=list(mapping),state="readonly",width=28)
            else:item=ttk.Entry(box,textvariable=var,width=31)
            item.grid(row=row,column=1,sticky="ew",pady=5)
        result=[]
        def accept():result.extend(m.get(v.get(),v.get()) for v,m in zip(vars,mappings));dialog.destroy()
        buttons=ttk.Frame(box);buttons.grid(row=len(fields)+1,column=0,columnspan=2,sticky="e",pady=(10,0))
        ttk.Button(buttons,text=self.t("Cancel"),command=dialog.destroy).pack(side="left",padx=4)
        ttk.Button(buttons,text=self.t("OK"),style="Accent.TButton",command=accept).pack(side="left")
        dialog.bind("<Return>",lambda e:accept());dialog.bind("<Escape>",lambda e:dialog.destroy())
        dialog.grab_set();dialog.wait_window();return result or None

def main():
    parser=argparse.ArgumentParser(description="PDF Studio: offline PDF desktop editor")
    parser.add_argument("files",nargs="*");parser.add_argument("--check",action="store_true");parser.add_argument("--classic",action="store_true",help="use the plain interface")
    args=parser.parse_args()
    if args.check:
        print("PDF Studio "+__version__+"; PyMuPDF",E.fitz.VersionBind,"; OCR languages:",", ".join(E.ocr_languages()));return
    if os.name=="nt":
        try:
            import ctypes;ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:pass
    try:
        from tkinterdnd2 import TkinterDnD
        root=TkinterDnD.Tk()
    except (ImportError,RuntimeError,tk.TclError):
        root=tk.Tk()
    if args.classic:App(root,args.files)
    else:
        try:
            from .modern import ModernApp
            ModernApp(root,args.files)
        except Exception:
            traceback.print_exc();App(root,args.files)
    root.mainloop()

if __name__=="__main__":main()
