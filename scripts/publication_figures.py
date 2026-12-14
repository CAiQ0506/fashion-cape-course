"""Editable scientific figures using the K-Dense visualization skill.

Native photographs are unchanged; categorical prediction masks are resampled only
with nearest neighbour for display. No generative image enhancement is applied.
"""
from __future__ import annotations
import json,sys,string
from pathlib import Path
import cv2,numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,Patch
from matplotlib.colors import LinearSegmentedColormap,TwoSlopeNorm
from matplotlib.transforms import Bbox
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'skills/scientific-visualization/scripts'));sys.path.insert(0,str(ROOT/'skills/scientific-visualization/assets'))
from style_presets import style_context
from figure_export import export_figure
from export_mechanisms import export_mechanisms
from src.parser import CLASS_NAMES,PALETTE,visualize
from src.benchmark import Benchmark
FIG=ROOT/'results/figures';FIG.mkdir(exist_ok=True,parents=True)
INK='#202B36';MUTED='#566471';GRID='#E2E7EB';BLUE='#396F9E';TEAL='#428F7C';ORANGE='#BF704E';PURPLE='#8A6C9D'
COLORS={'course':'#89949E','segformer':BLUE,'multiview':TEAL,'cape':ORANGE,'cape_prior':PURPLE}
LABELS={'course':'Course person baseline','segformer':'Single view','multiview':'Multi-view','cape':'CAPE','cape_prior':'CAPE + title'}
MARKERS={'course':'s','segformer':'o','multiview':'D','cape':'^','cape_prior':'P'}
SEQ=LinearSegmentedColormap.from_list('manuscript_blue',['#F5F7F9','#D5E1EC','#8EACC7','#426F96','#173851'])
DIV=LinearSegmentedColormap.from_list('signed_change',['#B86849','#F8F8F7','#3B799E'])

# Left and right trims in millimetres, measured on the assembled figure canvas.
SIDE_TRIMS_MM = {
    'dataset_distribution': (12, 4.4),
    'benchmark_comparison': (9.6, 13.2),
    'paired_improvements': (14.7, 7.9),
    'calibration_sensitivity': (8.9, 1.5),
    'per_class_iou': (12.2, 6.4),
    'qualitative_comparison': (2.75, 2.72),
    'failure_analysis': (11.85, 6.25),
    'web_title_consistency': (17.6, 3.5),
    'web_qualitative': (2.75, 3.9),
}

def figure(height):return plt.figure(figsize=(183/25.4,height/25.4),facecolor='white')
def panel(ax,letter,title,y=1.08):
    ax.text(-.015,y,letter,transform=ax.transAxes,fontweight='bold',fontsize=9,va='bottom',color=INK)
    ax.text(.055,y,title,transform=ax.transAxes,fontsize=7.5,va='bottom',color=INK)
def tidy(ax,grid='x'):
    ax.spines[['top','right']].set_visible(False)
    for s in ['left','bottom']:ax.spines[s].set_color('#88939C');ax.spines[s].set_linewidth(.55)
    ax.tick_params(length=2.5,width=.55,pad=3)
    if grid:ax.grid(axis=grid,color=GRID,lw=.5,zorder=0);ax.set_axisbelow(True)
def save(fig,name,sources,description,transformations=None,outdir=FIG):
    fig.canvas.draw();renderer=fig.canvas.get_renderer()
    width, height = fig.get_size_inches()
    trim = SIDE_TRIMS_MM.get(name)
    export_bounds = None
    bounds = fig.bbox
    if trim is not None:
        left, right = (millimetres / 25.4 for millimetres in trim)
        export_bounds = Bbox.from_extents(left, 0, width - right, height)
        bounds = export_bounds.transformed(fig.dpi_scale_trans)
        width = export_bounds.width
        transformations = [*(transformations or []),
                           f'Outer canvas only: trimmed {trim[0]} mm left and {trim[1]} mm right']
    outside=[]
    for text in fig.findobj(match=matplotlib.text.Text):
        if not text.get_visible() or not text.get_text():continue
        box=text.get_window_extent(renderer)
        if box.x0<bounds.x0-2 or box.y0<bounds.y0-2 or box.x1>bounds.x1+2 or box.y1>bounds.y1+2:
            outside.append(text.get_text())
    qa=ROOT/'results/qa/figure_text_bounds.json';qa.parent.mkdir(exist_ok=True,parents=True)
    old=json.loads(qa.read_text(encoding='utf-8')) if qa.exists() else {}
    old[str((outdir/name).relative_to(ROOT))]={'text_outside_canvas':outside,'physical_size_mm':[round(width*25.4,2),round(height*25.4,2)]}
    qa.write_text(json.dumps(old,ensure_ascii=False,indent=2),encoding='utf-8')
    export_figure(fig,outdir/name,formats=['pdf','svg','png','tiff'],dpi=600,bbox_inches=export_bounds,overwrite=True,tiff_rgb=True,
        provenance={'raw_data':sources,'transformations':transformations or [],'uncertainty':'95% image-level percentile bootstrap where indicated; 2000 replicates; seed 20261108',
        'destination':'Course manuscript and defense; Nature figure-guide conventions are a visual reference, not journal acceptance certification.',
        'publisher_reference':'https://research-figure-guide.nature.com/figures/building-and-exporting-figure-panels/','reference_checked':'2026-11-09','physical_width_mm':round(width*25.4,2),'description':description,
        'image_policy':'Native RGB photographs unchanged; overlay alpha 0.36; exact pixel contours; categorical display resampling uses nearest neighbour; ROI coordinates recorded. No contrast/sharpness or generative enhancement.'},write_manifest=True)
    plt.close(fig);print('Rendered',name,flush=True)
def read_json(path):return json.loads((ROOT/path).read_text(encoding='utf-8'))
def native(path,mask=None):
    rgb=np.asarray(Image.open(ROOT/path).convert('RGB')).copy()
    if mask is not None:mask=cv2.resize(mask,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST)
    return rgb,mask
def show(ax,image):
    ax.imshow(image,interpolation='nearest');ax.set_xticks([]);ax.set_yticks([])
    for s in ax.spines.values():s.set_visible(False)
def legend(fig,classes,y=.025,extra=None,fontsize=6.3):
    handles=[Patch(facecolor=PALETTE[k]/255,edgecolor='none',label=CLASS_NAMES[k]) for k in sorted(classes) if 0<k<10]
    if extra:handles+=extra
    fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,y),ncol=min(10,len(handles)),frameon=False,fontsize=fontsize,handlelength=.85,handleheight=.75,columnspacing=1.0,handletextpad=.35)

def dataset_figures():
    df=pd.DataFrame([json.loads(x) for x in (ROOT/'data/manifests/web_images.jsonl').read_text(encoding='utf-8').splitlines()]);counts=pd.crosstab(df.weak_category,df.store).reindex(CLASS_NAMES[1:],fill_value=0)
    counts.to_csv(ROOT/'results/tables/web_category_counts.csv',encoding='utf-8-sig');counts=counts.loc[counts.sum(axis=1).sort_values(ascending=False).index]
    fig=figure(91);ax=fig.add_axes([.13,.19,.47,.68]);b=fig.add_axes([.70,.19,.27,.68]);panel(ax,'a','Official-store category distribution');panel(b,'b','Human-annotated evaluation')
    yy=np.arange(len(counts));left=np.zeros(len(counts))
    for store,color in [('tentree',BLUE),('colorfulstandard','#98AEBF')]:
        ax.barh(yy,counts[store],left=left,height=.58,color=color,label=('tentree' if store=='tentree' else 'Colorful Standard'),edgecolor='white',lw=.35);left+=counts[store]
    for y,n in enumerate(left):ax.text(n+12,y,str(int(n)),va='center',fontsize=6.5)
    ax.set_yticks(yy,counts.index);ax.invert_yaxis();ax.set(xlabel='Unique images',xlim=(0,left.max()*1.14));tidy(ax)
    ax.legend(loc='lower right',bbox_to_anchor=(1,.97),frameon=False,fontsize=6.1,ncol=2,columnspacing=.9,handlelength=1)
    b.barh([.67],[158],height=.16,color=TEAL,label='Calibration');b.barh([.67],[1000],left=[158],height=.16,color=ORANGE,label='Held out')
    b.text(79,.67,'158',ha='center',va='center',fontsize=6.2,color='white');b.text(658,.67,'1,000',ha='center',va='center',fontsize=6.5,color='white')
    b.text(0,.91,'Fashionpedia validation · n = 1,158',fontsize=6.5);b.text(0,.42,'Calibration\nParameter selection only',fontsize=6.8,linespacing=1.6);b.text(0,.13,'Held-out test\nFrozen parameters; four methods',fontsize=6.8,linespacing=1.6)
    b.set(xlim=(0,1158),ylim=(0,1));b.axis('off');b.legend(loc='upper left',bbox_to_anchor=(-.03,.02),frameon=False,fontsize=6.4,ncol=2,handlelength=1)
    save(fig,'dataset_distribution',['data/manifests/web_images.jsonl','data/manifests/benchmark_split.json'],'Category imbalance in 2,000 official-store images and the independent calibration/held-out source.',['Categories sorted by total; no images omitted'])

def benchmark_figures():
    data=pd.read_csv(ROOT/'results/tables/benchmark_summary.csv').set_index('method').loc[['course','segformer','multiview','cape']]
    fig=figure(105);axes=fig.subplots(2,2);fig.subplots_adjust(left=.20,right=.88,bottom=.14,top=.89,wspace=.35,hspace=.72)
    specs=[('mean_fg_iou','Foreground overlap','Foreground IoU (%)',100),('macro_garment_iou','Garment semantics','Macro IoU (%)',100),('mean_boundary_f1','Boundary agreement','Boundary F1 (%)',100),('median_inference_ms','Measured inference cost','Median inference (ms)',450)]
    for index,(ax,(field,title,xlabel,limit)) in enumerate(zip(axes.flat,specs)):
        for y,(method,r) in enumerate(data.iterrows()):
            v=r[field]*(100 if field!='median_inference_ms' else 1)
            if np.isnan(v):ax.text(.45,y,'not applicable',transform=ax.get_yaxis_transform(),va='center',fontsize=6.3,color=MUTED);continue
            if field=='median_inference_ms':ax.plot([0,v],[y,y],color=COLORS[method],lw=3.2,alpha=.7,solid_capstyle='butt')
            if field=='mean_fg_iou':ax.errorbar(v,y,xerr=[[v-r.fg_iou_ci_low*100],[r.fg_iou_ci_high*100-v]],fmt='none',ecolor=COLORS[method],lw=1,capsize=2)
            ax.scatter(v,y,s=22,c=COLORS[method],marker=MARKERS[method],edgecolor='white',lw=.35,zorder=3)
            ax.text(1.035,y,f'{v:.2f}' if field!='median_inference_ms' else f'{v:.1f}',transform=ax.get_yaxis_transform(),va='center',fontsize=6.7)
        ax.set(xlim=(0,limit),ylim=(3.55,-.55),xlabel=xlabel);ax.set_yticks(range(4),[LABELS[k] for k in data.index] if index%2==0 else ['']*4);tidy(ax);panel(ax,string.ascii_lowercase[index],title)
    save(fig,'benchmark_comparison',['results/tables/benchmark_summary.csv'],'Foreground overlap, garment semantics, boundary F1 and system cost in four aligned outcome panels.',['Common 0–100% metric axes; zero-based latency axis; course semantic metric explicitly undefined'])
    pc=pd.read_csv(ROOT/'results/tables/per_class_iou.csv');table=pc.pivot(index='method',columns='class',values='iou').reindex(index=['segformer','multiview','cape'],columns=CLASS_NAMES[1:])*100
    fig=figure(73);ax=fig.add_axes([.16,.41,.79,.42]);im=ax.imshow(table,cmap=SEQ,vmin=0,vmax=100,aspect='auto');panel(ax,'a','Per-class semantic IoU (%)',y=1.22)
    for i in range(3):
        for j in range(9):v=table.iloc[i,j];ax.text(j,i,f'{v:.1f}',ha='center',va='center',fontsize=6.8,color='white' if v>57 else INK)
    ax.set_xticks(range(9),table.columns,fontsize=6.3);ax.xaxis.tick_top();ax.tick_params(length=0,pad=4);ax.set_yticks(range(3),['Single view','Multi-view','CAPE']);ax.spines[:].set_visible(False)
    ax.set_xticks(np.arange(-.5,9,1),minor=True);ax.set_yticks(np.arange(-.5,3,1),minor=True);ax.grid(which='minor',color='white',lw=1);ax.tick_params(which='minor',length=0)
    bar=fig.add_axes([.60,.325,.35,.025]);fig.colorbar(im,cax=bar,orientation='horizontal',ticks=[0,25,50,75,100]);bar.tick_params(labelsize=6,length=2,pad=1)
    delta=table.loc['cape']-table.loc['segformer'];extent=max(1,float(np.ceil(np.abs(delta).max())))
    da=fig.add_axes([.16,.14,.79,.12]);da.imshow(delta.to_numpy()[None,:],cmap=DIV,norm=TwoSlopeNorm(vmin=-extent,vcenter=0,vmax=extent),aspect='auto')
    for j,v in enumerate(delta):da.text(j,0,f'{v:+.2f}',ha='center',va='center',fontsize=6.7,color=INK)
    da.set(xticks=[],yticks=[0],yticklabels=['CAPE − single']);da.tick_params(length=0);da.spines[:].set_visible(False)
    save(fig,'per_class_iou',['results/tables/per_class_iou.csv'],'Common-scale class IoU with a separate signed change row.',['Aggregate confusion matrices; no class exclusions; change in percentage points'])
    raw=pd.read_csv(ROOT/'results/tables/per_image_metrics.csv');pivot=raw.pivot(index='image_id',columns='method',values='fg_iou');delta=(pivot.cape-pivot.segformer)*100
    fig=figure(112);a=fig.add_axes([.10,.46,.34,.43]);b=fig.add_axes([.59,.46,.36,.43]);c=fig.add_axes([.31,.12,.48,.17])
    a.scatter(pivot.segformer*100,pivot.cape*100,s=5.5,alpha=.45,color=BLUE,linewidths=0);a.plot([0,100],[0,100],color='#778490',ls='--',lw=.7)
    a.set(xlim=(0,100),ylim=(0,100),xlabel='Single-view foreground IoU (%)',ylabel='CAPE foreground IoU (%)');a.set_aspect('equal');tidy(a,None);panel(a,'a','All 1,000 paired images')
    limit=np.ceil(abs(delta).max());bins=np.linspace(-limit,limit,49);b.hist(delta,bins=bins,color='#7C98B1',edgecolor='white',lw=.3);b.axvline(0,color=INK,ls='--',lw=.7)
    b.set(xlim=(-limit,limit),xlabel='CAPE − single view (pp)',ylabel='Images');tidy(b,'y');panel(b,'b','Complete change distribution')
    ticks = b.get_xticks()
    b.set_xticks(ticks[np.abs(ticks) <= limit])
    inset=b.inset_axes([.56,.53,.41,.40]);inset.hist(delta,bins=np.linspace(-1,1,25),color=ORANGE,edgecolor='white',lw=.25);inset.axvline(0,color=INK,lw=.5,ls='--');inset.set(xlim=(-1,1),xticks=[-1,0,1],yticks=[]);inset.set_title('Detail: −1 to +1 pp',fontsize=5.7,pad=2);inset.tick_params(labelsize=5.5,length=2);tidy(inset,None)
    paired=read_json('results/benchmark_summary.json')['paired'][:2]
    for i,r in enumerate(paired):
        v=r['mean_difference']*100;lo=r['ci_low']*100;hi=r['ci_high']*100;c.errorbar(v,i,xerr=[[v-lo],[hi-v]],fmt='o',ms=3.5,color=ORANGE if i==0 else TEAL,capsize=2,lw=1)
        c.text(1.02,i,f'{v:+.3f} [{lo:+.3f}, {hi:+.3f}]',va='center',transform=c.get_yaxis_transform(),fontsize=6)
    c.axvline(0,color=INK,lw=.6,ls='--');c.set(ylim=(1.6,-.6),xlim=(-.04,.25),xlabel='Mean paired IoU change (pp)',yticks=[0,1],yticklabels=['CAPE − single view','CAPE − multi-view']);tidy(c,None);panel(c,'c','Mean and 95% paired bootstrap interval')
    save(fig,'paired_improvements',['results/tables/per_image_metrics.csv','results/benchmark_summary.json'],'Complete paired distribution and the primary interval crossing zero.',['48 equal-width full-range bins; inset ±1 pp; no exclusions'])

def roi_for_change(single,cape):
    difference=(single!=cape).astype(np.uint8);n,_,stats,_=cv2.connectedComponentsWithStats(difference,8);h,w=single.shape
    if n>1:
        x,y,bw,bh,_=stats[1+np.argmax(stats[1:,4])];cx,cy=x+bw/2,y+bh/2;side=min(max(w,h),max(55,int(max(bw,bh)*1.25)))
    else:cx,cy=w/2,h/2;side=min(w,h)//2
    x0=max(0,min(int(cx-side/2),max(0,w-side)));y0=max(0,min(int(cy-side/2),max(0,h-side)))
    return x0,y0,min(w,x0+side),min(h,y0+side)

def qualitative():
    bench=Benchmark();lookup={r['id']:r for r in bench.split['test']};raw=pd.read_csv(ROOT/'results/tables/per_image_metrics.csv').pivot(index='image_id',columns='method',values='fg_iou')
    gain=(raw.cape-raw.segformer).sort_values();ids=[int(gain.index[-1]),int(gain.index[len(gain)//2]),int(gain.index[0])]
    fig=figure(155);left=.02;gap=.008;cw=(.96-4*gap)/5;classes=set();records=[]
    for j,name in enumerate(['Input photograph','Human annotation','Course person mask','Single view','CAPE']):fig.text(left+j*(cw+gap)+cw/2,.958,name,ha='center',fontsize=6.8)
    out=ROOT/'results/qualitative/selected';out.mkdir(parents=True,exist_ok=True)
    for i,image_id in enumerate(ids):
        row=lookup[image_id];working,gt=bench.load(row);rgb,_=native(row['path']);masks={k:np.asarray(Image.open(ROOT/f'results/masks/{k}/{image_id}.png')) for k in ['course','segformer','cape']}
        roi=roi_for_change(masks['segformer'],masks['cape']);sx=rgb.shape[1]/working.shape[1];sy=rgb.shape[0]/working.shape[0];x0,y0,x1,y1=[round(v*(sx if j%2==0 else sy)) for j,v in enumerate(roi)]
        shown={k:cv2.resize(m,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST) for k,m in masks.items()};ground=cv2.resize(gt,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST)
        course=rgb.copy();p=shown['course']>0;course[p]=(.64*rgb[p]+.36*np.array([137,148,158])).astype(np.uint8)
        images=[rgb,visualize(rgb,ground,False),course,visualize(rgb,shown['segformer'],False),visualize(rgb,shown['cape'],False)]
        classes.update(np.unique(ground));classes.update(np.unique(shown['segformer']));classes.update(np.unique(shown['cape']))
        top=.922-i*.28;title=['Largest gain','Median change','Largest loss'][i];delta=gain.loc[image_id]*100
        fig.text(.02,top,string.ascii_lowercase[i],fontsize=9,fontweight='bold');fig.text(.045,top,f'{title}  ·  ID {image_id}',fontsize=7);fig.text(.98,top,f'ΔIoU {delta:+.2f} pp',ha='right',fontsize=6.7)
        for j,(suffix,img) in enumerate(zip(['input','gt','course','single','cape'],images)):
            ax=fig.add_axes([left+j*(cw+gap),top-.174,cw,.16]);show(ax,img)
            ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='white',lw=1.1,ls='--'));ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='#313B45',lw=.45,ls='--'))
            crop=fig.add_axes([left+j*(cw+gap),top-.240,cw,.058]);show(crop,img[y0:y1,x0:x1]);crop.spines[:].set_visible(True)
            for s in crop.spines.values():s.set_color('#ADB8C1');s.set_linewidth(.45)
            if j in [3,4]:fig.text(left+j*(cw+gap)+cw/2,top-.259,f'IoU {raw.loc[image_id,"segformer" if j==3 else "cape"]*100:.2f}%',ha='center',fontsize=6.3)
            Image.fromarray(img).save(out/f'{image_id}_{suffix}.png')
        records.append({'image_id':image_id,'criterion':title,'roi_working_xyxy':roi,'roi_native_xyxy':[x0,y0,x1,y1],'native_size':[rgb.shape[1],rgb.shape[0]],'working_size':[working.shape[1],working.shape[0]]})
    legend(fig,classes,y=.035,extra=[Patch(facecolor='#ABB3BB',label='ignored annotation')],fontsize=6.0)
    save(fig,'qualitative_comparison',['results/tables/per_image_metrics.csv','data/manifests/benchmark_split.json'],'Fixed rank examples with full-field semantic overlays and matched native-photo ROI views.',['Same largest gain, median change and largest loss IDs; alpha 0.36; scientific comparison omits component boxes; ROI is largest connected model-disagreement region'])
    (ROOT/'results/tables/qualitative_selection.json').write_text(json.dumps({'criterion':['largest gain','median change','largest loss'],'image_ids':ids,'display_regions':records},indent=2),encoding='utf-8')

def web_figures():
    summary=pd.read_csv(ROOT/'results/tables/web_weak_label_summary.csv');allrows=summary[summary.store=='all'].set_index('method')
    fig=figure(87);a=fig.add_axes([.18,.24,.36,.61]);b=fig.add_axes([.71,.24,.255,.61]);panel(a,'a','Overall weak-label agreement');panel(b,'b','Source dependence')
    for y,(method,row) in enumerate(allrows.iterrows()):
        v=row.weak_title_agreement*100;a.errorbar(v,y,xerr=[[v-row.ci_low*100],[row.ci_high*100-v]],fmt=MARKERS[method],color=COLORS[method],ms=4,lw=.85,capsize=2,mfc='white' if method=='cape_prior' else COLORS[method]);a.text(1.04,y,f'{v:.2f}',transform=a.get_yaxis_transform(),va='center',fontsize=6.5)
    a.set(xlim=(0,100),ylim=(3.55,-.55),yticks=range(4),yticklabels=[LABELS[m] for m in allrows.index],xlabel='Title-category agreement (%)');tidy(a)
    for y,store in enumerate(['tentree','colorfulstandard']):
        s=summary[(summary.store==store)&(summary.method=='segformer')].iloc[0];p=summary[(summary.store==store)&(summary.method=='cape_prior')].iloc[0]
        b.plot([100*s.weak_title_agreement,100*p.weak_title_agreement],[y,y],color='#A6B2BD',lw=1)
        for r,m in [(s,'segformer'),(p,'cape_prior')]:b.scatter(100*r.weak_title_agreement,y,s=21,c=COLORS[m],marker=MARKERS[m],edgecolors='white',lw=.4,zorder=3)
        b.text(.98,y+.19,f'{s.weak_title_agreement*100:.1f} → {p.weak_title_agreement*100:.1f}',ha='right',va='center',transform=b.get_yaxis_transform(),fontsize=6.2)
    b.set(xlim=(0,100),ylim=(1.65,-.6),yticks=[0,1],yticklabels=['tentree','Colorful\nStandard'],xlabel='Agreement (%)');tidy(b)
    save(fig,'web_title_consistency',['results/tables/web_weak_label_summary.csv'],'Weak-title consistency overall and by source; the conditioned method is explicitly distinguished.')
    preds=[json.loads(x) for x in (ROOT/'results/web_predictions.jsonl').read_text(encoding='utf-8').splitlines()];selected=[]
    for store in ['tentree','colorfulstandard']:
        cats=set()
        for r in preds:
            if r['store']==store and r['weak_category'] not in cats:selected.append(r);cats.add(r['weak_category'])
            if len(cats)==3:break
    fig=figure(143);gap=.007;groupgap=.035;cw=(.96-groupgap-4*gap)/6;classes=set()
    for g,store in enumerate(['tentree','Colorful Standard']):
        start=.02+g*(3*cw+2*gap+groupgap);fig.text(start,.961,string.ascii_lowercase[g],fontweight='bold',fontsize=9);fig.text(start+.024,.961,store,fontsize=7.5)
        for j,label in enumerate(['Input','Single view','CAPE + title']):fig.text(start+j*(cw+gap)+cw/2,.932,label,ha='center',fontsize=6.3)
        for i,r in enumerate(selected[g*3:g*3+3]):
            rgb,_=native(r['path']);masks=[]
            for key in ['segformer','cape_prior']:
                m=np.asarray(Image.open(ROOT/f"results/web_masks/{r['sha256'][:24]}_{key}.png"));m=cv2.resize(m,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST);masks.append(m);classes.update(np.unique(m))
            top=.90-i*.27
            for j,img in enumerate([rgb,visualize(rgb,masks[0],False),visualize(rgb,masks[1],False)]):show(fig.add_axes([start+j*(cw+gap),top-.218,cw,.218]),img)
            fig.text(start,top-.239,f'Title: {r["weak_category"]}',fontsize=6.0)
            for j,key in enumerate(['segformer','cape_prior'],1):fig.text(start+j*(cw+gap)+cw/2,top-.239,r[key+'_dominant'],ha='center',fontsize=6.0)
    legend(fig,classes,y=.035,fontsize=5.8)
    save(fig,'web_qualitative',['results/web_predictions.jsonl','data/manifests/web_images.jsonl'],'Two source-matched image panels with exact overlays, observed titles and predicted dominant garment categories.',['Same six examples; native RGB; common opacity; scientific comparison omits component boxes'])

def extended_figures():
    grid=pd.read_csv(ROOT/'results/tables/calibration_grid.csv');baseline=grid.loc[grid.strength==0,'calibration_mean_fg_iou'].iloc[0]*100
    fig=figure(70);axes=fig.subplots(1,2);fig.subplots_adjust(left=.10,right=.87,bottom=.25,top=.80,wspace=.40)
    for i,ax in enumerate(axes):
        data=grid[(grid.strength>0)&(grid.iterations==i+1)].pivot(index='strength',columns='sigma',values='calibration_mean_fg_iou')*100;im=ax.imshow(data-baseline,cmap=SEQ,vmin=0,vmax=.25,aspect='auto')
        for y in range(3):
            for x in range(3):ax.text(x,y,f'{data.iloc[y,x]:.3f}',ha='center',va='center',fontsize=7,color='white' if data.iloc[y,x]-baseline>.15 else INK)
        ax.set(xticks=range(3),xticklabels=['0.05','0.10','0.20'],yticks=range(3),yticklabels=['0.3','0.6','0.9'],xlabel='RGB colour scale σ',ylabel='Propagation strength λ');ax.tick_params(length=0,pad=4);ax.spines[:].set_visible(False);panel(ax,string.ascii_lowercase[i],f'{i+1} propagation iteration'+('s' if i else ''))
        if i==1:ax.add_patch(Rectangle((.5,1.5),1,1,fill=False,edgecolor=INK,lw=1.1))
    cb=fig.add_axes([.91,.25,.018,.55]);fig.colorbar(im,cax=cb,label='Change from multi-view (pp)')
    save(fig,'calibration_sensitivity',['results/tables/calibration_grid.csv','configs/selected_parameters.json'],'Complete calibration grid; outlined cell is the existing selected setting. No held-out tuning.',['Colour is pp change from multi-view; cell text is absolute IoU'])
    groups=pd.read_csv(ROOT/'results/tables/occupancy_analysis.csv');cm=pd.read_csv(ROOT/'results/tables/cape_row_normalized_confusion.csv',index_col=0)*100
    fig=figure(108);a=fig.add_axes([.15,.26,.24,.61]);b=fig.add_axes([.53,.26,.43,.61]);panel(a,'a','Garment-area strata');panel(b,'b','CAPE semantic errors')
    for y,r in groups.iterrows():
        v=100*r.paired_mean_difference;a.errorbar(v,y,xerr=[[v-r.ci_low*100],[r.ci_high*100-v]],fmt='o',color=BLUE,ms=3.5,lw=.8,capsize=2)
    a.axvline(0,color=INK,lw=.7,ls='--');a.set(ylim=(3.5,-.5),yticks=range(4),yticklabels=[f'{r.quartile}: {r.occupancy_min*100:.0f}–{r.occupancy_max*100:.0f}%' for _,r in groups.iterrows()],xlabel='CAPE − single view (pp)');tidy(a)
    im=b.imshow(cm.iloc[1:],cmap=SEQ,vmin=0,vmax=100,aspect='auto')
    for y in range(9):
        for x in range(10):
            v=cm.iloc[y+1,x]
            if v>=2:b.text(x,y,f'{v:.0f}',ha='center',va='center',fontsize=5.1,color='white' if v>57 else INK)
    b.set_xticks(range(10),['bg','top','pants','skirt','dress','hat','bag','shoe','scarf','belt'],rotation=50,ha='right',fontsize=5.8);b.set_yticks(range(9),CLASS_NAMES[1:],fontsize=6);b.set(xlabel='Predicted class',ylabel='Reference class');b.tick_params(length=0);b.spines[:].set_visible(False)
    bar=fig.add_axes([.56,.125,.37,.021]);fig.colorbar(im,cax=bar,orientation='horizontal',ticks=[0,25,50,75,100]);bar.tick_params(length=2,pad=1,labelsize=5.8)
    save(fig,'failure_analysis',['results/tables/occupancy_analysis.csv','results/tables/cape_row_normalized_confusion.csv'],'Exploratory garment-area strata and complete row-normalized CAPE semantic confusion.',['Occupancy from valid GT pixels; descriptive strata not used for tuning; all confusion cells retained'])

def main():
    with style_context('default',palette_name='okabe_ito_on_white'):
        plt.rcParams.update({'font.family':'Arial','font.size':7,'axes.labelsize':7,'axes.titlesize':7.5,'xtick.labelsize':6.5,'ytick.labelsize':6.5,'legend.fontsize':6.4,'text.color':INK,'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','figure.facecolor':'white','savefig.facecolor':'white','axes.linewidth':.55,'mathtext.fontset':'dejavusans'})
        export_mechanisms(ROOT, FIG)
        if '--mechanisms' in sys.argv:return
        dataset_figures();benchmark_figures();qualitative();web_figures()
        if (ROOT/'results/extended_analysis.json').exists():extended_figures()
    print('Manuscript figures:',len(list(FIG.glob('*.pdf'))),flush=True)
if __name__=='__main__':main()
