"""Inspect actual figure exports and rendered-document metadata after rebuilding."""
from pathlib import Path
import hashlib,json,xml.etree.ElementTree as ET
from PIL import Image, ImageChops
from pypdf import PdfReader
ROOT=Path(__file__).resolve().parents[1]
GENERATED_SCHEMATICS = {'pipeline_mechanism', 'refinement_mechanism'}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def main():
    records=[]
    pdfs=sorted((ROOT/'results/figures').glob('*.pdf'))+sorted((ROOT/'results/demo_examples').glob('*/publication_panel.pdf'))
    for pdf in pdfs:
        reader=PdfReader(pdf);page=reader.pages[0];width=float(page.mediabox.width)*25.4/72;height=float(page.mediabox.height)*25.4/72
        provenance = json.loads(pdf.with_suffix('.export.json').read_text(encoding='utf-8'))
        crop = provenance.get('settings', {}).get('bbox_inches')
        expected_width = (crop[2] - crop[0]) * 25.4 if isinstance(crop, list) else 183
        generated = pdf.stem in GENERATED_SCHEMATICS
        if generated:
            expected_width = provenance['physical_size_mm'][0]
        assert len(reader.pages)==1 and abs(width-expected_width)<.02 and height<=170.01,(pdf,width,height)
        png=pdf.with_suffix('.png');tiff=pdf.with_suffix('.tiff');svg=pdf.with_suffix('.svg')
        with Image.open(png) as im:
            size = im.size
            ppi = im.width / (width / 25.4)
            if generated:
                source = ROOT / 'assets' / 'diagrams' / png.name
                assert sha(source) == provenance['source_sha256'] and ppi >= 240
                with Image.open(source) as original:
                    assert list(original.size) == provenance['native_pixels']
                    expected = original.crop(provenance['crop_box_xyxy']).convert('RGB')
                    assert expected.size == size
                    assert ImageChops.difference(expected, im.convert('RGB')).getbbox() is None
                assert size in {image.image.size for image in page.images}
            else:
                assert abs(ppi-600)<1 and min(im.info.get('dpi',(0,0)))>=599
            if im.mode=='RGBA':assert im.getextrema()[3]==(255,255)
            raster={'pixels':list(size),'effective_ppi':round(ppi,1),'mode':im.mode}
        with Image.open(tiff) as im:
            assert im.mode == 'RGB' and im.size == size
            assert min(im.info.get('dpi', (0, 0))) >= (240 if generated else 599)
        tree = ET.parse(svg)
        if generated:
            assert any(element.tag.endswith('}image') for element in tree.iter())
        else:
            assert any(element.tag.endswith('}text') for element in tree.iter()), 'SVG must retain editable text'
        types=[]
        for obj in page.get('/Resources',{}).get('/Font',{}).values():
            font=obj.get_object();types.append(str(font.get('/Subtype')))
            if font.get('/Subtype')=='/Type0':
                descendants=font['/DescendantFonts'];assert all(f.get_object().get('/Subtype')=='/CIDFontType2' for f in descendants)
        records.append({'path':str(pdf.relative_to(ROOT)),'width_mm':round(width,3),'height_mm':round(height,3),'raster':raster,'pdf_font_types':types,'svg_text_retained':not generated,'rgb_tiff':True,'generated_schematic':generated})
    assert len(records)==18
    (ROOT/'results/figure_export_audit.json').write_text(json.dumps({'passed':True,'figures':records,'scientific_review':'Metadata and format screening only; scientific meaning and layout require separate visual review.'},ensure_ascii=False,indent=2),encoding='utf-8')
    docs={}
    for label,relative,folder,pattern in [('TeX PDF','report/main.pdf','tex_gallery_final','page-*.png'),('Word','results/qa/word_gallery_final/课程论文.pdf','word_gallery_final','page-*.png')]:
        path=ROOT/relative;reader=PdfReader(path);rendered=len(list((ROOT/f'results/qa/{folder}').glob(pattern)))
        assert rendered==len(reader.pages),(label,rendered,len(reader.pages))
        docs[label]={'pages':len(reader.pages),'rendered_pages':rendered,'pdf_path':relative,'pdf_sha256':sha(path),'render_folder':folder}
    slide_folder = 'slides_black_final'
    slides = len(list((ROOT/f'results/qa/{slide_folder}').glob('slide-*.png')))
    assert slides == 12
    docs['PowerPoint'] = {'pages':slides, 'rendered_pages':slides, 'render_folder':slide_folder,
                         'pptx_sha256':sha(ROOT/'slides/课程答辩.pptx')}
    (ROOT/'results/document_manifest.json').write_text(json.dumps(docs,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS: 16 publication figure sets and two native GPT Image schematics.');print(json.dumps(docs,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
