"""Two reproducible website galleries from frozen masks, without rerunning inference."""
from pathlib import Path
import hashlib,json,shutil,string,sys
import cv2,numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.text import Text

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'skills/scientific-visualization/scripts'))
from figure_export import export_figure
from src.parser import CLASS_NAMES,PALETTE,visualize
from optimized_diagrams import panel_header
from trim_figure_edges import trim_figure_edges

STORES={'tentree':'tentree','colorfulstandard':'Colorful Standard',
        'organicbasics':'Organic Basics','kotn':'Kotn'}
PRIMARY=ROOT/'results/figures';OPT=PRIMARY/'optimized'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def choose(predictions):
    used=set();groups=set();original=[]
    for store in STORES:
        categories=set()
        for r in predictions:
            if r['store']==store and r['weak_category'] not in categories:
                original.append(r);categories.add(r['weak_category'])
                used.add(r['sha256']);groups.add(r['product_group'])
            if len(categories)==2:break
    selected={}
    for name in ['web_category_examples','web_disagreement_examples']:
        rows=[]
        for store in STORES:
            previous={r['weak_category'] for r in original if r['store']==store}
            pool=[r for r in predictions if r['store']==store
                  and r['sha256'] not in used and r['product_group'] not in groups]
            if name=='web_disagreement_examples':
                pool=[r for r in pool if r['segformer_dominant']!=r['weak_category']]
            # First eligible product of a category not yet shown; then fill by fixed acquisition order.
            picked=[];categories=set()
            for prefer_unseen in [True,False]:
                for r in pool:
                    if r['sha256'] in used or r['product_group'] in groups:continue
                    if r['weak_category'] in categories:continue
                    if prefer_unseen and r['weak_category'] in previous:continue
                    picked.append(r);categories.add(r['weak_category'])
                    used.add(r['sha256']);groups.add(r['product_group'])
                    if len(picked)==2:break
                if len(picked)==2:break
            if len(picked)<2:
                for r in pool:
                    if r['sha256'] in used or r['product_group'] in groups:continue
                    picked.append(r);used.add(r['sha256']);groups.add(r['product_group'])
                    if len(picked)==2:break
            assert len(picked)==2,store
            rows.extend(picked)
        selected[name]=rows
    assert len({r['sha256'] for rows in selected.values() for r in rows})==16
    return selected

def show(ax,img):
    ax.imshow(img,interpolation='nearest');ax.set_axis_off()

def draw(name,rows):
    fig=plt.figure(figsize=(183/25.4,150/25.4),facecolor='white')
    gap=.008;group_gap=.032;cw=(.966-group_gap-4*gap)/6;classes=set();records=[]
    for g,(store,title) in enumerate(STORES.items()):
        left=.017+(g%2)*(3*cw+2*gap+group_gap);band=.965-(g//2)*.45
        panel_header(fig,left,band,3*cw+2*gap,string.ascii_uppercase[g],title)
        for j,label in enumerate(['Input','Single view','CAPE + title']):
            fig.text(left+j*(cw+gap)+cw/2,band-.019,label,ha='center',fontsize=6.3)
        for i,r in enumerate(rows[g*2:g*2+2]):
            photo=ROOT/r['path'];rgb=np.asarray(Image.open(photo).convert('RGB'))
            masks=[];source_hashes={'photo':sha(photo)}
            for key in ['segformer','cape_prior']:
                path=ROOT/f"results/web_masks/{r['sha256'][:24]}_{key}.png"
                m=np.asarray(Image.open(path));classes.update(np.unique(m))
                masks.append(cv2.resize(m,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST))
                source_hashes[key]=sha(path)
            top=band-.047-i*.196
            images=[rgb,visualize(rgb,masks[0],False),visualize(rgb,masks[1],False)]
            for j,img in enumerate(images):show(fig.add_axes([left+j*(cw+gap),top-.157,cw,.157]),img)
            # These short labels identify the weak condition and predictions; no footer prose.
            fig.text(left,top-.177,'Title: '+r['weak_category'],fontsize=6.0)
            for j,key in enumerate(['segformer','cape_prior'],1):
                fig.text(left+j*(cw+gap)+cw/2,top-.177,r[key+'_dominant'],ha='center',fontsize=6.0)
            records.append({k:r[k] for k in ['sha256','path','store','title','weak_category','product_url','product_group','segformer_dominant','cape_prior_dominant']}|{'source_sha256':source_hashes})
    handles=[Patch(facecolor=PALETTE[k]/255,label=CLASS_NAMES[k]) for k in sorted(classes) if 0<k<10]
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.025),ncol=len(handles),
               frameon=False,fontsize=6.3,handlelength=.85,handleheight=.75,columnspacing=.9,handletextpad=.35)
    for text in fig.findobj(Text):
        text.set_color('black');props=text.get_fontproperties().copy()
        props.set_file('C:/Windows/Fonts/simsun.ttc');props.set_family('SimSun');text.set_fontproperties(props)
    fig.canvas.draw();renderer=fig.canvas.get_renderer();outside=[]
    for text in fig.findobj(Text):
        if not text.get_visible() or not text.get_text():continue
        box=text.get_window_extent(renderer)
        if box.x0<0 or box.y0<0 or box.x1>fig.bbox.width or box.y1>fig.bbox.height:outside.append(text.get_text())
    assert not outside,outside
    rule=('First two eligible distinct title categories per source, preferring categories not shown in Figure 11; acquisition order; unique product groups.'
          if name=='web_category_examples' else
          'Single-view dominant category differs from the observed title; first two eligible distinct categories per source, preferring previously unshown categories; acquisition order; unique product groups.')
    provenance={'raw_data':['results/web_predictions.jsonl','data/manifests/web_images.jsonl'],
        'transformations':[rule,'All 16 photos are disjoint from Figure 11 and each other.',
            'Native RGB photographs unchanged; saved masks resized only with nearest neighbour; common alpha 0.36; all prediction pixels retained.'],
        'description':'Additional cross-brand qualitative comparison using existing frozen predictions.',
        'uncertainty':'No pixel ground truth and no accuracy claim for these website samples.',
        'image_policy':'No generative enhancement, local retouching, contrast adjustment, or selection by visual quality.'}
    with matplotlib.rc_context({'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none'}):
        export_figure(fig,PRIMARY/name,formats=['pdf','png','svg','tiff'],dpi=600,
                      overwrite=True,tiff_rgb=True,provenance=provenance,write_manifest=True)
    for ext in ['pdf','png','svg']:shutil.copy2(PRIMARY/f'{name}.{ext}',OPT/f'{name}.{ext}')
    crop=trim_figure_edges(OPT/name)
    manifest=provenance|{'selected_samples':records,'typeset_font':'SimSun','typeset_text_color':'#000000',
        'horizontal_crop':crop,'text_outside_canvas':outside,'selection_rule':rule,'n_images':len(records)}
    (OPT/f'{name}.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    plt.close(fig)
    return manifest

def main():
    predictions=[json.loads(x) for x in (ROOT/'results/web_predictions.jsonl').read_text(encoding='utf-8').splitlines()]
    selected=choose(predictions);report={}
    for name,rows in selected.items():report[name]=draw(name,rows)
    (ROOT/'results/tables/additional_qualitative_selection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Rendered 2 new galleries: 16 new official-store images, 48 image views; frozen masks unchanged.')

if __name__=='__main__':main()
