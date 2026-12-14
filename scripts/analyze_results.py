"""Descriptive follow-up analyses of frozen results; no model/parameter selection."""
from pathlib import Path
import json,sys
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.benchmark import Benchmark
from src.metrics import bootstrap_mean
from src.parser import CLASS_NAMES

def main():
    raw=pd.read_csv(ROOT/'results/tables/per_image_metrics.csv')
    bench=Benchmark();descriptors=[];support=np.zeros(10,np.int64);pixels=np.zeros(10,np.int64)
    for i,row in enumerate(bench.split['test']):
        _,gt=bench.load(row);valid=gt!=255;fg=(gt>0)&valid
        counts=np.bincount(gt[valid],minlength=10);pixels+=counts;support+=(counts>0)
        descriptors.append({'image_id':row['id'],'garment_fraction':float(fg.sum()/max(1,valid.sum())),
                            'ignored_fraction':float((~valid).mean()),'garment_classes':int(np.count_nonzero(counts[1:]))})
        if (i+1)%250==0:print('Descriptive GT analysis',i+1,'/ 1000',flush=True)
    desc=pd.DataFrame(descriptors);desc['occupancy_quartile']=pd.qcut(desc.garment_fraction,4,labels=['Q1','Q2','Q3','Q4'])
    desc.to_csv(ROOT/'results/tables/image_descriptors.csv',index=False,encoding='utf-8-sig')
    support_df=pd.DataFrame({'class':CLASS_NAMES[1:],'n_images':support[1:],'gt_pixels':pixels[1:]})
    support_df.to_csv(ROOT/'results/tables/class_support.csv',index=False,encoding='utf-8-sig')
    paired=[]
    for metric in ['fg_iou','dice','boundary_f1']:
        pivot=raw.pivot(index='image_id',columns='method',values=metric)
        delta=(pivot.cape-pivot.segformer).to_numpy();ci=bootstrap_mean(delta)
        paired.append({'metric':metric,'n_images':len(delta),'mean_difference':float(delta.mean()),'median_difference':float(np.median(delta)),
                       'ci_low':ci[0],'ci_high':ci[1],'n_improved':int((delta>1e-6).sum()),'n_worsened':int((delta< -1e-6).sum()),'n_unchanged':int((np.abs(delta)<=1e-6).sum())})
    pd.DataFrame(paired).to_csv(ROOT/'results/tables/paired_metric_analysis.csv',index=False,encoding='utf-8-sig')
    pivot=raw.pivot(index='image_id',columns='method',values='fg_iou');groups=[]
    for group,part in desc.groupby('occupancy_quartile',observed=True):
        ids=sorted(part.image_id);delta=(pivot.loc[ids,'cape']-pivot.loc[ids,'segformer']).to_numpy();ci=bootstrap_mean(delta)
        groups.append({'quartile':str(group),'n_images':len(ids),'occupancy_min':float(part.garment_fraction.min()),'occupancy_max':float(part.garment_fraction.max()),
                       'single_mean_iou':float(pivot.loc[ids,'segformer'].mean()),'cape_mean_iou':float(pivot.loc[ids,'cape'].mean()),
                       'paired_mean_difference':float(delta.mean()),'ci_low':ci[0],'ci_high':ci[1]})
    pd.DataFrame(groups).to_csv(ROOT/'results/tables/occupancy_analysis.csv',index=False,encoding='utf-8-sig')
    latency=[]
    for method,part in raw.groupby('method'):
        q=np.percentile(part.inference_ms,[25,50,75,95])
        latency.append({'method':method,'n_images':len(part),'q25_ms':q[0],'median_ms':q[1],'q75_ms':q[2],'p95_ms':q[3]})
    pd.DataFrame(latency).to_csv(ROOT/'results/tables/latency_distribution.csv',index=False,encoding='utf-8-sig')
    cm=np.load(ROOT/'results/tables/confusion_cape.npy');normalized=cm/np.maximum(cm.sum(1,keepdims=True),1)
    pd.DataFrame(normalized,index=CLASS_NAMES,columns=CLASS_NAMES).to_csv(ROOT/'results/tables/cape_row_normalized_confusion.csv',encoding='utf-8-sig')
    details={'analysis_type':'Post-hoc descriptive analysis of existing held-out results; not used for model selection. Quartile intervals are unadjusted descriptive 95% image-bootstrap CIs.',
             'n_images':1000,'metrics':paired,'occupancy_groups':groups,'latency':latency,'class_support':support_df.to_dict(orient='records'),
             'ignored_pixel_fraction_mean':float(desc.ignored_fraction.mean()),'mean_garment_fraction':float(desc.garment_fraction.mean()),'mean_garment_classes':float(desc.garment_classes.mean())}
    (ROOT/'results/extended_analysis.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(details,ensure_ascii=False,indent=2),flush=True)
if __name__=='__main__':main()
