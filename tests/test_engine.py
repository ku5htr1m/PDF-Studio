import tempfile, unittest
from pathlib import Path
from dataclasses import replace
import fitz
from PIL import Image, ImageDraw, ImageFont
from pdfstudio import engine as E

class EngineTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.src=self.root/"original.pdf"
        with fitz.open() as d:
            for label in ["FIRST PAGE","SECOND PAGE","THIRD PAGE",""]:
                p=d.new_page(width=400,height=500)
                if label:p.insert_text((40,90),label,fontsize=24)
            d.set_metadata({"title":"Sample"});d.save(self.src)
        self.p=E.Project();self.p.add(self.src)
    def tearDown(self):self.p.close();self.tmp.cleanup()
    def test_range(self):
        self.assertEqual(E.parse_range("1-3, 4, 2",4),[0,1,2,3])
        self.assertEqual(E.parse_range("4-2",4),[3,2,1])
        for x in ["0","5","a","1-","1,,2"]:
            with self.assertRaises(ValueError):E.parse_range(x,4)
    def test_extract_and_merge(self):
        out=self.root/"extract.pdf";E.export(self.p,out,[2,0])
        with fitz.open(out) as d:
            self.assertEqual(len(d),2);self.assertIn("THIRD",d[0].get_text());self.assertIn("FIRST",d[1].get_text())
        self.p.add(out);E.export(self.p,self.root/"merged.pdf")
        with fitz.open(self.root/"merged.pdf") as d:self.assertEqual(len(d),6)
        with self.assertRaises(ValueError):E.export(self.p,self.src)
    def test_split(self):
        out=E.split(self.p,self.root,chunk=2);self.assertEqual(len(out),2)
        for name in out:
            with fitz.open(name) as d:self.assertEqual(len(d),2)
        self.assertNotEqual(out,E.split(self.p,self.root,chunk=2))
    def test_edit_history(self):
        self.p.move([2],0);self.assertEqual(self.p.pages[0].index,2)
        self.p.duplicate([0]);self.assertEqual(len(self.p.pages),5)
        self.p.delete([1]);self.assertEqual(len(self.p.pages),4)
        self.p.undo();self.assertEqual(len(self.p.pages),5)
        self.p.redo();self.assertEqual(len(self.p.pages),4)
        self.p.apply([0],lambda r:replace(r,rotation=90,crop=(10,20,30,40)))
        with self.p.single(self.p.pages[0]) as d:
            self.assertEqual(d[0].rotation,90);self.assertAlmostEqual(d[0].rect.width,440)
            self.assertAlmostEqual(d[0].rect.height,360)
    def test_thumbnail_and_images(self):
        im=self.p.render(self.p.pages[0],.5);self.assertEqual(im.size,(200,250))
        for fmt in ["PNG","JPEG"]:
            files=E.images(self.p,self.root,[0,1],fmt,72)
            self.assertEqual(len(files),2)
            with Image.open(files[0]) as img:self.assertEqual(img.size,(400,500))
        im.save(self.root/"scan.png")
        self.p.add(self.root/"scan.png");self.assertEqual(len(self.p.pages),5)
        E.export(self.p,self.root/"images.pdf",[4])
        with fitz.open(self.root/"images.pdf") as d:self.assertEqual(len(d),1)
    def test_password(self):
        encrypted=self.root/"protected.pdf";E.export(self.p,encrypted,password="test-secret")
        with fitz.open(encrypted) as d:
            self.assertTrue(d.needs_pass);self.assertFalse(d.authenticate("bad"));self.assertTrue(d.authenticate("test-secret"))
        p=E.Project()
        try:
            with self.assertRaises(PermissionError):p.add(encrypted)
            p.add(encrypted,"test-secret");E.export(p,self.root/"unlocked.pdf")
            with fitz.open(self.root/"unlocked.pdf") as d:self.assertFalse(d.needs_pass);self.assertEqual(len(d),4)
        finally:p.close()
    def test_numbering_watermark_metadata(self):
        self.p.metadata["author"]="PDF Studio QA";out=self.root/"marked.pdf"
        E.export(self.p,out,[0],number=True,watermark="SAMPLE")
        with fitz.open(out) as d:
            text=d[0].get_text();self.assertIn("SAMPLE",text);self.assertIn("1",text);self.assertEqual(d.metadata["author"],"PDF Studio QA")
    def test_blank(self):
        self.assertEqual(E.blank_indices(self.p),[3])
    def test_raster_compression_deskew(self):
        output=self.root/"raster.pdf";E.raster_pdf(self.p,output,[0],dpi=100,quality=55,deskew=True)
        with fitz.open(output) as d:
            self.assertEqual(len(d),1);self.assertEqual(d[0].get_text().strip(),"");self.assertTrue(d[0].get_images())
        im=Image.new("RGB",(600,600),"white");draw=ImageDraw.Draw(im)
        try:
            f=ImageFont.truetype("DejaVuSans.ttf",22)
        except OSError:
            try:
                f=ImageFont.truetype("arial.ttf",22)
            except OSError:
                self.skipTest("Suitable system TrueType font unavailable")
        for y in range(80,500,45):draw.text((50,y),"The quick brown fox jumps",font=f,fill="black")
        _,angle=E.deskew_image(im.rotate(4,fillcolor="white"))
        self.assertLess(abs(angle+4),1.6)
    @unittest.skipUnless("eng" in E.ocr_languages(),"English OCR not installed")
    def test_ocr(self):
        output=self.root/"ocr.pdf";E.raster_pdf(self.p,output,[0],dpi=180,ocr="eng")
        with fitz.open(output) as d:self.assertIn("FIRST PAGE",d[0].get_text().upper())
    def test_lossless(self):
        out=self.root/"compressed.pdf";E.export(self.p,out,compress=True)
        with fitz.open(out) as d:self.assertEqual(len(d),4);self.assertIn("FIRST PAGE",d[0].get_text())
    def test_rotated_numbering(self):
        self.p.apply([0],lambda r:replace(r,rotation=90))
        out=self.root/"rotated.pdf";E.export(self.p,out,[0],number=True,watermark="TEST")
        with fitz.open(out) as d:self.assertIn("TEST",d[0].get_text());self.assertIn("1",d[0].get_text())

if __name__=="__main__":unittest.main()
