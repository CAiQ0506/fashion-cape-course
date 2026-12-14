"""Render the optimized manuscript figures from the saved experiment outputs."""
from __future__ import annotations
import argparse,json,sys,string
from pathlib import Path
import cv2,numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.text import Text
from matplotlib.patches import Rectangle,Patch
from matplotlib.colors import LinearSegmentedColormap,TwoSlopeNorm
from PIL import Image
from optimized_diagrams import draw_diagrams, panel_header
from trim_figure_edges import trim_figure_edges

args = argparse.ArgumentParser(description=__doc__)
args.add_argument('--project', type=Path, required=True)
args.add_argument('--out', type=Path, required=True)
args.add_argument('--dataset-only', action='store_true', help='Render only the dataset figure')
args.add_argument('--web-only', action='store_true', help='Render website and dataset figures only')
args.add_argument('--extended-only', action='store_true', help='Render calibration and error-analysis figures only')
config = args.parse_args()
ROOT = config.project.resolve()
FIG = config.out.resolve()
FIG.mkdir(parents=True, exist_ok=True)
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(Path.home()/'.codex/skills/scipilot-figure-skill/scripts'))
from export_figure import export_figure
from setup_style import setup_style
from visual_qa import audit_layout
from src.parser import CLASS_NAMES,PALETTE,visualize
from src.benchmark import Benchmark
INK='#17304C';MUTED='#526379';GRID='#D9E1E8'
BLUE='#315C91';TEAL='#1F6F78';ORANGE='#E07A5F';PURPLE='#8A7DB3'
COLORS={'course':'#6D7783','segformer':BLUE,'multiview':TEAL,'cape':ORANGE,'cape_prior':PURPLE}
LABELS={'course':'Course person baseline','segformer':'Single view','multiview':'Multi-view','cape':'CAPE','cape_prior':'CAPE + title'}
STORE_NAMES={'tentree':'tentree','colorfulstandard':'Colorful Standard','organicbasics':'Organic Basics','kotn':'Kotn'}
MARKERS={'course':'s','segformer':'o','multiview':'D','cape':'^','cape_prior':'P'}
SEQ=LinearSegmentedColormap.from_list('review_blue',['#F5F8FC','#E3ECF4','#CEDDEB','#B6CCDE','#9CB6CF'])
DIV=LinearSegmentedColormap.from_list('review_signed_change',['#E5B9B2','#F6F7F8','#B0C7DF'])

def figure(height):return plt.figure(figsize=(183/25.4,height/25.4),facecolor='white')
def panel(ax,letter,title,y=1.08):
    position = ax.get_position(original=True)
    bottom = position.y0 + y * position.height - 2 / (ax.figure.get_figheight() * 72)
    panel_header(ax.figure, position.x0, bottom, position.width, letter, title)
def tidy(ax,grid='x'):
    ax.spines[['top','right']].set_visible(False)
    for s in ['left','bottom']:ax.spines[s].set_color('#718196');ax.spines[s].set_linewidth(.72)
    ax.tick_params(length=3,width=.65,pad=3)
    if grid:
        ax.grid(axis=grid,color=GRID,lw=.64,ls=':',zorder=0)
        ax.set_axisbelow(True)

def save(fig,name,sources,description,transformations=None):
    for text in fig.findobj(match=Text):
        text.set_color('#000000')
        text.set_text(text.get_text().replace('\u2212','-'))
        properties=text.get_fontproperties().copy()
        properties.set_file('C:/Windows/Fonts/simsun.ttc')
        properties.set_family('SimSun')
        text.set_fontproperties(properties)
    issues = audit_layout(fig)
    if any(severity == 'FAIL' for severity, _ in issues):
        raise RuntimeError((name, issues))
    export_figure(fig,str(FIG/name),formats=['pdf','svg','png'],dpi=600,pad_inches=.055)
    manifest = {'sources':sources,'description':description,'transformations':transformations or [],
                'scipilot_layout_audit':issues,'horizontal_crop':trim_figure_edges(FIG/name),
                'typeset_text_color':'#000000','typeset_font':'SimSun'}
    (FIG/f'{name}.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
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
    counts=counts.loc[counts.sum(axis=1).sort_values(ascending=False).index]
    fig=figure(91);ax=fig.add_axes([.13,.19,.47,.68]);b=fig.add_axes([.70,.19,.28,.68]);panel(ax,'a','Official-store category distribution');panel(b,'b','Fashionpedia label diversity')
    yy=np.arange(len(counts));left=np.zeros(len(counts))
    for store,color,hatch in [('tentree',BLUE,''),('colorfulstandard','#79B8C9','//'),('organicbasics','#D9A35E','..'),('kotn','#769275','xx')]:
        if store not in counts: continue
        ax.barh(yy,counts[store],left=left,height=.63,color=color,label=STORE_NAMES[store],edgecolor='white',lw=.45,hatch=hatch);left+=counts[store]
    for y,n in enumerate(left):ax.text(n+12,y,str(int(n)),va='center',fontsize=6.5)
    ax.set_yticks(yy,counts.index);ax.invert_yaxis();ax.set(xlabel='Unique images',xlim=(0,left.max()*1.14));tidy(ax)
    ax.set_ylim(len(counts)-.5,-1.5)
    ax.legend(loc='upper right',bbox_to_anchor=(1,1.02),frameon=False,fontsize=5.8,ncol=2,columnspacing=.9,handlelength=1)

    descriptors = pd.read_csv(ROOT/'results/tables/image_descriptors.csv')
    test_ids = {row['id'] for row in read_json('data/manifests/benchmark_split.json')['test']}
    if not descriptors.image_id.is_unique or set(descriptors.image_id) != test_ids:
        raise ValueError('Image descriptors must match the held-out split')
    classes = descriptors.garment_classes
    if not classes.isin(range(len(CLASS_NAMES))).all():
        raise ValueError('Invalid number of garment classes in image descriptors')
    frequencies = classes.value_counts().reindex(range(int(classes.max()) + 1), fill_value=0)
    shares = frequencies * (100 / len(classes))
    for count, share in shares.items():
        color = TEAL if count >= 2 else MUTED
        b.vlines(count, 0, share, color=color, lw=1.35, zorder=2)
        b.plot(count, share, 'o', color=color, markerfacecolor=color if count >= 2 else 'white',
               markersize=4.5, markeredgewidth=1, clip_on=False, zorder=3)
        b.annotate(f'{share:.1f}', (count, share), xytext=(0, 4), textcoords='offset points',
                   ha='center', va='bottom', fontsize=6.2, color=INK)
    upper = int(np.ceil(shares.max() / 10)) * 10
    b.set(xlim=(-.5, shares.index.max() + .5), ylim=(0, upper + 10),
          xticks=shares.index, yticks=range(0, upper + 1, 10),
          xlabel='Garment classes per image', ylabel='Share of images (%)')
    b.text(.02, .96, f'n = {len(classes):,}', transform=b.transAxes, va='top', fontsize=6.5, color=MUTED)
    b.text(.98, .96, f'{classes.ge(2).mean():.0%} with ≥2 classes', transform=b.transAxes,
           ha='right', va='top', fontsize=7, fontweight='bold')
    tidy(b, grid='y')
    save(fig, 'dataset_distribution',
         ['data/manifests/web_images.jsonl', 'data/manifests/benchmark_split.json',
          'results/tables/image_descriptors.csv'],
         'Website title categories and the diversity of human-annotated garment classes in the held-out split.',
         ['A: website categories sorted by total',
          'B: one observation per held-out image; background and ignored pixels excluded; zero-class images retained',
          'B: visual analysis adapted from Jia et al. (2020), Figure 3(c), https://arxiv.org/abs/2004.12276'])

def benchmark_figures():
    data=pd.read_csv(ROOT/'results/tables/benchmark_summary.csv').set_index('method').loc[['course','segformer','multiview','cape']]
    fig=figure(105);axes=fig.subplots(2,2);fig.subplots_adjust(left=.20,right=.88,bottom=.14,top=.89,wspace=.35,hspace=.72)
    specs=[('mean_fg_iou','Foreground overlap','Foreground IoU (%)',100),('macro_garment_iou','Garment semantics','Macro IoU (%)',100),('mean_boundary_f1','Boundary agreement','Boundary F1 (%)',100),('median_inference_ms','Measured inference cost','Median inference (ms)',450)]
    for index,(ax,(field,title,xlabel,limit)) in enumerate(zip(axes.flat,specs)):
        for row in (0,2):
            ax.axhspan(row-.48,row+.48,color='#F2F6FA',zorder=0)
        for y,(method,r) in enumerate(data.iterrows()):
            v=r[field]*(100 if field!='median_inference_ms' else 1)
            if np.isnan(v):ax.text(.45,y,'not applicable',transform=ax.get_yaxis_transform(),va='center',fontsize=6.3,color=MUTED);continue
            if field=='median_inference_ms':ax.plot([0,v],[y,y],color=COLORS[method],lw=3.2,alpha=.7,solid_capstyle='butt')
            if field=='mean_fg_iou':ax.errorbar(v,y,xerr=[[v-r.fg_iou_ci_low*100],[r.fg_iou_ci_high*100-v]],fmt='none',ecolor=COLORS[method],lw=1,capsize=2)
            ax.scatter(v,y,s=27,c=COLORS[method],marker=MARKERS[method],edgecolor=INK if method=='cape' else 'white',lw=.48,zorder=3)
            ax.text(1.03,y,f'{v:.2f}' if field!='median_inference_ms' else f'{v:.1f}',transform=ax.get_yaxis_transform(),va='center',fontsize=7.2,fontweight='bold' if method=='cape' else 'normal')
        ax.set(xlim=(0,limit),ylim=(3.55,-.55),xlabel=xlabel);ax.set_yticks(range(4),[LABELS[k] for k in data.index] if index%2==0 else ['']*4);tidy(ax);panel(ax,string.ascii_lowercase[index],title)
    save(fig,'benchmark_comparison',['results/tables/benchmark_summary.csv'],'Foreground overlap, garment semantics, boundary F1 and system cost in four aligned outcome panels.',['Common 0–100% metric axes; zero-based latency axis; course semantic metric explicitly undefined'])
    pc=pd.read_csv(ROOT/'results/tables/per_class_iou.csv');table=pc.pivot(index='method',columns='class',values='iou').reindex(index=['segformer','multiview','cape'],columns=CLASS_NAMES[1:])*100
    fig=figure(78);ax=fig.add_axes([.16,.43,.79,.40]);im=ax.imshow(table,cmap=SEQ,vmin=0,vmax=100,aspect='auto');panel(ax,'a','Per-class semantic IoU (%)',y=1.22)
    for i in range(3):
        for j in range(9):v=table.iloc[i,j];ax.text(j,i,f'{v:.1f}',ha='center',va='center',fontsize=6.8,color='white' if v>57 else INK)
    ax.set_xticks(range(9),table.columns,fontsize=6.3);ax.xaxis.tick_top();ax.tick_params(length=0,pad=4);ax.set_yticks(range(3),['Single view','Multi-view','CAPE']);ax.spines[:].set_visible(False)
    ax.set_xticks(np.arange(-.5,9,1),minor=True);ax.set_yticks(np.arange(-.5,3,1),minor=True);ax.grid(which='minor',color='white',lw=1);ax.tick_params(which='minor',length=0)
    bar=fig.add_axes([.60,.355,.35,.022]);fig.colorbar(im,cax=bar,orientation='horizontal',ticks=[0,25,50,75,100]);bar.tick_params(labelsize=6,length=2,pad=1)
    delta=table.loc['cape']-table.loc['segformer'];extent=max(1,float(np.ceil(np.abs(delta).max())))
    da=fig.add_axes([.16,.095,.79,.132]);da.imshow(delta.to_numpy()[None,:],cmap=DIV,norm=TwoSlopeNorm(vmin=-extent,vcenter=0,vmax=extent),aspect='auto')
    panel(da,'b','CAPE minus single view (pp)',y=1.18)
    for j,v in enumerate(delta):
        da.text(j,0,f'{v:+.2f}',ha='center',va='center',fontsize=7.2,fontweight='bold',
                color='white' if abs(v)/extent > .72 else INK)
    da.set(xticks=[],yticks=[0],yticklabels=['CAPE - single']);da.tick_params(length=0);da.spines[:].set_visible(False)
    save(fig,'per_class_iou',['results/tables/per_class_iou.csv'],'Common-scale class IoU with a separate signed change row.',['Aggregate confusion matrices; no class exclusions; change in percentage points'])

def paired_figure():
    raw=pd.read_csv(ROOT/'results/tables/per_image_metrics.csv');pivot=raw.pivot(index='image_id',columns='method',values='fg_iou');delta=(pivot.cape-pivot.segformer)*100
    fig = figure(115)
    a = fig.add_axes([.17,.54,.31,.34])
    b = fig.add_axes([.64,.54,.31,.34])
    c = fig.add_axes([.17,.105,.31,.27])
    d = fig.add_axes([.64,.105,.31,.27])
    a.scatter(pivot.segformer*100,pivot.cape*100,s=5.5,alpha=.45,color=BLUE,linewidths=0);a.plot([0,100],[0,100],color='#778490',ls='--',lw=.7)
    a.set(xlim=(0,100),ylim=(0,100),xlabel='Single-view foreground IoU (%)',ylabel='CAPE foreground IoU (%)');a.set_aspect('equal');tidy(a,None);panel(a,'a','All 1,000 paired images')
    limit=np.ceil(abs(delta).max());bins=np.linspace(-limit,limit,49);b.hist(delta,bins=bins,color='#7C98B1',edgecolor='white',lw=.3);b.axvline(0,color=INK,ls='--',lw=.7)
    b.set(xlim=(-limit,limit),xlabel='CAPE - single view (pp)',ylabel='Images');tidy(b,'y');panel(b,'b','Complete change distribution')
    ticks = b.get_xticks()
    b.set_xticks(ticks[np.abs(ticks) <= limit])
    inset=b.inset_axes([.56,.53,.41,.40]);inset.hist(delta,bins=np.linspace(-1,1,25),color=ORANGE,edgecolor='white',lw=.25);inset.axvline(0,color=INK,lw=.5,ls='--');inset.set(xlim=(-1,1),xticks=[-1,0,1],yticks=[]);inset.set_title('Detail: -1 to +1 pp',fontsize=5.7,pad=2);inset.tick_params(labelsize=5.5,length=2);tidy(inset,None)
    for spine in inset.spines.values():
        spine.set(visible=True,color='#718196',linewidth=.55)
    paired=read_json('results/benchmark_summary.json')['paired'][:2]
    for i,r in enumerate(paired):
        v=r['mean_difference']*100;lo=r['ci_low']*100;hi=r['ci_high']*100;c.errorbar(v,i,xerr=[[v-lo],[hi-v]],fmt='o',ms=3.5,color=ORANGE if i==0 else TEAL,capsize=2,lw=1)
        c.text(.97,i+.30,f'{v:+.3f} [{lo:+.3f}, {hi:+.3f}]',va='center',ha='right',
               transform=c.get_yaxis_transform(),fontsize=6.1)
    c.axvline(0,color=INK,lw=.6,ls='--')
    c.set(ylim=(1.62,-.48),xlim=(-.04,.25),xlabel='Mean paired IoU change (pp)',
          yticks=[0,1],yticklabels=['CAPE - single view','CAPE - multi-view'])
    tidy(c,None)
    panel(c,'c','Mean change and 95% bootstrap CI')

    summary = pd.read_csv(ROOT/'results/tables/paired_metric_analysis.csv').set_index('metric')
    counts = summary.loc['fg_iou', ['n_improved','n_unchanged','n_worsened']].astype(int)
    if counts.sum() != len(delta):
        raise ValueError('Direction counts and paired image count disagree.')
    d.barh(range(3), counts, height=.48, color=[TEAL,'#9CA9B7',ORANGE])
    d.set(xlim=(0,750), ylim=(2.55,-.55), xticks=[0,200,400,600],
          yticks=range(3), yticklabels=['Improved','Unchanged','Worsened'],
          xlabel='Number of held-out images')
    for row, count in enumerate(counts):
        d.text(count+13,row,str(count),va='center',color=INK,fontsize=7.2,fontweight='bold')
    tidy(d)
    panel(d,'d','Direction of foreground IoU change')
    save(fig,'paired_improvements',
         ['results/tables/per_image_metrics.csv','results/benchmark_summary.json','results/tables/paired_metric_analysis.csv'],
         'Four panels show paired overlap, the full change distribution, mean effects with intervals, and direction counts.',
         ['48 equal-width full-range bins; inset ±1 pp; no exclusions',
          'Direction classification uses the existing IoU tolerance of 1e-6, before conversion to percentage points'])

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
    for j,name in enumerate(['Input photograph','Human annotation','Course person mask','Single view','CAPE']):fig.text(left+j*(cw+gap)+cw/2,.958,name,ha='center',fontsize=7.2,fontweight='bold')
    for i,image_id in enumerate(ids):
        row=lookup[image_id];working,gt=bench.load(row);rgb,_=native(row['path']);masks={k:np.asarray(Image.open(ROOT/f'results/masks/{k}/{image_id}.png')) for k in ['course','segformer','cape']}
        roi=roi_for_change(masks['segformer'],masks['cape']);sx=rgb.shape[1]/working.shape[1];sy=rgb.shape[0]/working.shape[0];x0,y0,x1,y1=[round(v*(sx if j%2==0 else sy)) for j,v in enumerate(roi)]
        shown={k:cv2.resize(m,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST) for k,m in masks.items()};ground=cv2.resize(gt,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST)
        course=rgb.copy();p=shown['course']>0;course[p]=(.64*rgb[p]+.36*np.array([137,148,158])).astype(np.uint8)
        images=[rgb,visualize(rgb,ground,False),course,visualize(rgb,shown['segformer'],False),visualize(rgb,shown['cape'],False)]
        classes.update(np.unique(ground));classes.update(np.unique(shown['segformer']));classes.update(np.unique(shown['cape']))
        top=.922-i*.28;title=['Largest gain','Median change','Largest loss'][i];delta=gain.loc[image_id]*100
        panel_header(fig,.018,top-.006,.963,string.ascii_uppercase[i],f'{title}  ·  ID {image_id}',
                     right_text=f'ΔIoU {delta:+.2f} pp')
        for j,img in enumerate(images):
            ax=fig.add_axes([left+j*(cw+gap),top-.174,cw,.16]);show(ax,img)
            ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='white',lw=1.1,ls='--'));ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,edgecolor='#313B45',lw=.45,ls='--'))
            crop=fig.add_axes([left+j*(cw+gap),top-.240,cw,.058]);show(crop,img[y0:y1,x0:x1]);crop.spines[:].set_visible(True)
            for s in crop.spines.values():s.set_color('#ADB8C1');s.set_linewidth(.45)
            if j in [3,4]:fig.text(left+j*(cw+gap)+cw/2,top-.259,f'IoU {raw.loc[image_id,"segformer" if j==3 else "cape"]*100:.2f}%',ha='center',fontsize=6.3)
        records.append({'image_id':image_id,'criterion':title,'roi_working_xyxy':roi,'roi_native_xyxy':[x0,y0,x1,y1],'native_size':[rgb.shape[1],rgb.shape[0]],'working_size':[working.shape[1],working.shape[0]]})
    legend(fig,classes,y=.035,extra=[Patch(facecolor='#ABB3BB',label='ignored annotation')],fontsize=6.4)
    save(fig,'qualitative_comparison',['results/tables/per_image_metrics.csv','data/manifests/benchmark_split.json'],'Fixed rank examples with full-field semantic overlays and matched native-photo ROI views.',['Same largest gain, median change and largest loss IDs; alpha 0.36; scientific comparison omits component boxes; ROI is largest connected model-disagreement region'])
    (FIG/'qualitative_selection.json').write_text(json.dumps({'criterion':['largest gain','median change','largest loss'],'image_ids':ids,'display_regions':records},indent=2),encoding='utf-8')

def web_figures():
    summary=pd.read_csv(ROOT/'results/tables/web_weak_label_summary.csv');allrows=summary[summary.store=='all'].set_index('method')
    fig=figure(74);a=fig.add_axes([.18,.24,.36,.61]);b=fig.add_axes([.71,.24,.255,.61]);panel(a,'a','Overall weak-label agreement');panel(b,'b','Source dependence')
    for y,(method,row) in enumerate(allrows.iterrows()):
        v=row.weak_title_agreement*100;a.errorbar(v,y,xerr=[[v-row.ci_low*100],[row.ci_high*100-v]],fmt=MARKERS[method],color=COLORS[method],ms=4,lw=.85,capsize=2,mfc='white' if method=='cape_prior' else COLORS[method]);a.text(1.04,y,f'{v:.2f}',transform=a.get_yaxis_transform(),va='center',fontsize=6.5)
    a.set(xlim=(0,100),ylim=(3.55,-.55),yticks=range(4),yticklabels=[LABELS[m] for m in allrows.index],xlabel='Title-category agreement (%)');tidy(a)
    stores=[key for key in STORE_NAMES if key in set(summary.store)]
    for y,store in enumerate(stores):
        s=summary[(summary.store==store)&(summary.method=='segformer')].iloc[0];p=summary[(summary.store==store)&(summary.method=='cape_prior')].iloc[0]
        b.plot([100*s.weak_title_agreement,100*p.weak_title_agreement],[y,y],color='#A6B2BD',lw=1)
        for r,m in [(s,'segformer'),(p,'cape_prior')]:b.scatter(100*r.weak_title_agreement,y,s=21,c=COLORS[m],marker=MARKERS[m],edgecolors='white',lw=.4,zorder=3)
        b.text(.98,y+.19,f'{s.weak_title_agreement*100:.1f} → {p.weak_title_agreement*100:.1f}',ha='right',va='center',transform=b.get_yaxis_transform(),fontsize=6.2)
    b.set(xlim=(0,100),ylim=(len(stores)-.3,-.6),yticks=range(len(stores)),yticklabels=[STORE_NAMES[key].replace(' ','\n') for key in stores],xlabel='Agreement (%)');tidy(b)
    save(fig,'web_title_consistency',['results/tables/web_weak_label_summary.csv'],'Weak-title consistency overall and by source; the conditioned method is explicitly distinguished.')
    preds=[json.loads(x) for x in (ROOT/'results/web_predictions.jsonl').read_text(encoding='utf-8').splitlines()];selected=[]
    for store in stores:
        cats=set()
        for r in preds:
            if r['store']==store and r['weak_category'] not in cats:selected.append(r);cats.add(r['weak_category'])
            if len(cats)==2:break
    fig=figure(150);gap=.007;groupgap=.035;cw=(.96-groupgap-4*gap)/6;classes=set()
    for g,store in enumerate(stores):
        start=.02+(g%2)*(3*cw+2*gap+groupgap)
        band=.960-(g//2)*.45
        panel_header(fig,start,band,3*cw+2*gap,string.ascii_uppercase[g],STORE_NAMES[store])
        for j,label in enumerate(['Input','Single view','CAPE + title']):fig.text(start+j*(cw+gap)+cw/2,band-.019,label,ha='center',fontsize=6.3)
        for i,r in enumerate(selected[g*2:g*2+2]):
            rgb,_=native(r['path']);masks=[]
            for key in ['segformer','cape_prior']:
                m=np.asarray(Image.open(ROOT/f"results/web_masks/{r['sha256'][:24]}_{key}.png"));m=cv2.resize(m,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST);masks.append(m);classes.update(np.unique(m))
            top=band-.045-i*.196
            for j,img in enumerate([rgb,visualize(rgb,masks[0],False),visualize(rgb,masks[1],False)]):show(fig.add_axes([start+j*(cw+gap),top-.157,cw,.157]),img)
            fig.text(start,top-.178,f'Title: {r["weak_category"]}',fontsize=6.0)
            for j,key in enumerate(['segformer','cape_prior'],1):fig.text(start+j*(cw+gap)+cw/2,top-.178,r[key+'_dominant'],ha='center',fontsize=6.0)
    legend(fig,classes,y=.035,fontsize=6.4)
    save(fig,'web_qualitative',['results/web_predictions.jsonl','data/manifests/web_images.jsonl'],'Four source-matched panels with exact overlays and title categories.',['First two distinct title categories per source in acquisition order; native RGB; common opacity'])

def extended_figures():
    grid=pd.read_csv(ROOT/'results/tables/calibration_grid.csv');baseline=grid.loc[grid.strength==0,'calibration_mean_fg_iou'].iloc[0]*100
    fig=figure(70);axes=fig.subplots(1,2);fig.subplots_adjust(left=.10,right=.87,bottom=.25,top=.80,wspace=.40)
    for i,ax in enumerate(axes):
        data=grid[(grid.strength>0)&(grid.iterations==i+1)].pivot(index='strength',columns='sigma',values='calibration_mean_fg_iou')*100;im=ax.imshow(data-baseline,cmap=SEQ,vmin=0,vmax=.25,aspect='auto')
        for y in range(3):
            for x in range(3):ax.text(x,y,f'{data.iloc[y,x]:.3f}',ha='center',va='center',fontsize=7,color='white' if data.iloc[y,x]-baseline>.15 else INK)
        ax.set(xticks=range(3),xticklabels=['0.05','0.10','0.20'],yticks=range(3),yticklabels=['0.3','0.6','0.9'],xlabel='RGB colour scale σ',ylabel='Propagation strength λ');ax.tick_params(length=0,pad=4);ax.spines[:].set_visible(False);panel(ax,string.ascii_lowercase[i],f'{i+1} propagation iteration'+('s' if i else ''))
        if i==1:
            ax.add_patch(Rectangle((.5,1.5),1,1,fill=False,edgecolor='white',lw=2.1))
            ax.add_patch(Rectangle((.5,1.5),1,1,fill=False,edgecolor='#AC503E',lw=1.0))
    cb=fig.add_axes([.91,.25,.018,.55]);fig.colorbar(im,cax=cb,label='Change from multi-view (pp)')
    save(fig,'calibration_sensitivity',['results/tables/calibration_grid.csv','configs/selected_parameters.json'],'Complete calibration grid; outlined cell is the existing selected setting. No held-out tuning.',['Colour is pp change from multi-view; cell text is absolute IoU'])
    groups=pd.read_csv(ROOT/'results/tables/occupancy_analysis.csv');cm=pd.read_csv(ROOT/'results/tables/cape_row_normalized_confusion.csv',index_col=0)*100
    fig=figure(98);a=fig.add_axes([.15,.26,.24,.61]);b=fig.add_axes([.53,.26,.43,.61]);panel(a,'a','Garment-area strata');panel(b,'b','CAPE semantic errors')
    for y,r in groups.iterrows():
        v=100*r.paired_mean_difference;a.errorbar(v,y,xerr=[[v-r.ci_low*100],[r.ci_high*100-v]],fmt='o',color=BLUE,ms=3.5,lw=.8,capsize=2)
    a.axvline(0,color=INK,lw=.7,ls='--');a.set(ylim=(3.5,-.5),yticks=range(4),yticklabels=[f'{r.quartile}: {r.occupancy_min*100:.0f}–{r.occupancy_max*100:.0f}%' for _,r in groups.iterrows()],xlabel='CAPE - single view (pp)');tidy(a)
    im=b.imshow(cm.iloc[1:],cmap=SEQ,vmin=0,vmax=100,aspect='auto')
    for y in range(9):
        for x in range(10):
            v=cm.iloc[y+1,x]
            if v>=2:b.text(x,y,f'{v:.0f}',ha='center',va='center',fontsize=5.1,color='white' if v>57 else INK)
    b.set_xticks(range(10),['bg','top','pants','skirt','dress','hat','bag','shoe','scarf','belt'],rotation=50,ha='right',fontsize=5.8);b.set_yticks(range(9),CLASS_NAMES[1:],fontsize=6);b.set(xlabel='Predicted class',ylabel='Reference class');b.tick_params(length=0);b.spines[:].set_visible(False)
    bar=fig.add_axes([.56,.125,.37,.021]);fig.colorbar(im,cax=bar,orientation='horizontal',ticks=[0,25,50,75,100]);bar.tick_params(length=2,pad=1,labelsize=5.8)
    save(fig,'failure_analysis',['results/tables/occupancy_analysis.csv','results/tables/cape_row_normalized_confusion.csv'],'Exploratory garment-area strata and complete row-normalized CAPE semantic confusion.',['Occupancy from valid GT pixels; descriptive strata not used for tuning; all confusion cells retained'])

def main():
    setup_style(journal='general',lang='en',use_sciplots=False)
    plt.rcParams.update({'font.family':'SimSun','axes.unicode_minus':False,'font.size':7.5,'axes.labelsize':7.7,'axes.titlesize':8,
                         'xtick.labelsize':7.2,'ytick.labelsize':7.2,'legend.fontsize':7.1,'text.color':INK,
                         'axes.labelcolor':INK,'xtick.color':INK,'ytick.color':INK,'pdf.fonttype':42,
                         'figure.facecolor':'white','savefig.facecolor':'white','hatch.linewidth':.4,
                         'figure.constrained_layout.use':False,'figure.autolayout':False})
    if config.extended_only:
        extended_figures()
        return
    dataset_figures()
    if config.web_only:
        web_count=sum(bool(line.strip()) for line in (ROOT/'data/manifests/web_images.jsonl').read_text(encoding='utf-8').splitlines())
        draw_diagrams(save, web_count=web_count)
        web_figures()
        return
    if config.dataset_only:
        return
    web_count=sum(bool(line.strip()) for line in (ROOT/'data/manifests/web_images.jsonl').read_text(encoding='utf-8').splitlines())
    draw_diagrams(save, web_count=web_count)
    benchmark_figures()
    paired_figure()
    qualitative()
    web_figures()
    extended_figures()
if __name__=='__main__':main()
