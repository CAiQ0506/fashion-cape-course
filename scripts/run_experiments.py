"""Frozen-model inference, calibration-only selection and held-out experiments."""
from __future__ import annotations
import argparse,csv,gc,hashlib,itertools,json,os,platform,sys,time
from pathlib import Path
import cv2,numpy as np,torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.parser import ROOT,FashionParser,CourseBaseline,resize_prob,edge_refine,product_prior,CLASS_NAMES,visualize,component_boxes,write_image,image_array
from src.metrics import image_metrics,confusion_matrix,class_iou,bootstrap_mean,paired_bootstrap_difference
from src.benchmark import Benchmark

def write_csv(path,rows):
    if not rows:return
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def cache_benchmark():
    bench=Benchmark();cache=ROOT/'results/cache/benchmark';cache.mkdir(parents=True,exist_ok=True)
    parser=FashionParser();parser.predict(np.zeros((256,192,3),np.uint8))
    rows=bench.split['calibration']+bench.split['test']
    for i,row in enumerate(rows):
        p=cache/f"{row['id']}.npz"
        if p.exists():continue
        rgb=image_array(ROOT/row['path']);base,fused,timing=parser.predict(rgb)
        np.savez_compressed(p,base=base.astype(np.float16),fused=fused.astype(np.float16),**timing)
        if (i+1)%25==0:print('Fashion parser benchmark cache',i+1,'/',len(rows),flush=True)
    environment={'python':sys.version,'platform':platform.platform(),'torch':torch.__version__,'cuda_runtime':torch.version.cuda,
                 'gpu':torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
                 'model':'mattmdjaga/segformer_b2_clothes','precision':'CUDA autocast float16; probability aggregation float32',
                 'total_model_parameters':sum(p.numel() for p in parser.model.parameters()),'seed':20261108,
                 'peak_gpu_allocated_mb':torch.cuda.max_memory_allocated()/1024**2 if torch.cuda.is_available() else None}
    (ROOT/'results/environment.json').write_text(json.dumps(environment,indent=2),encoding='utf-8')

def calibrate():
    bench=Benchmark();candidates=[]
    for strength in [0,.3,.6,.9]:
        for sigma,iterations in ([(.1,1)] if strength==0 else itertools.product([.05,.1,.2],[1,2])):
            candidates.append({'strength':strength,'sigma':sigma,'threshold':.85,'iterations':iterations})
    scores=[[] for _ in candidates]
    for i,row in enumerate(bench.split['calibration']):
        rgb,gt=bench.load(row);cache=np.load(ROOT/f"results/cache/benchmark/{row['id']}.npz")
        p=resize_prob(cache['fused'].astype(np.float32),rgb.shape[:2])
        for j,params in enumerate(candidates):
            q=edge_refine(p,rgb,**params) if params['strength'] else p
            # Calibration optimizes declared primary foreground IoU only.
            valid=gt!=255;g=(gt>0)&valid;pred=(q.argmax(0)>0)&valid
            scores[j].append(float(np.sum(g&pred)/max(1,np.sum(g|pred))))
        if (i+1)%20==0:print('Calibration',i+1,'/',len(bench.split['calibration']),flush=True)
    result=[{**c,'calibration_mean_fg_iou':float(np.mean(s))} for c,s in zip(candidates,scores)]
    best=max(result,key=lambda x:x['calibration_mean_fg_iou'])
    best_params={k:best[k] for k in candidates[0]}
    record={'selection_metric':'mean foreground IoU on calibration images only','n_calibration':len(bench.split['calibration']),'selected':best_params,'candidates':result}
    (ROOT/'configs/selected_parameters.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    write_csv(ROOT/'results/tables/calibration_grid.csv',result)
    print('Selected without test labels',best,flush=True)

def course_cache():
    bench=Benchmark();cache=ROOT/'results/cache/course';cache.mkdir(parents=True,exist_ok=True)
    model=CourseBaseline();model.predict(np.zeros((256,192,3),np.uint8))
    for i,row in enumerate(bench.split['test']):
        p=cache/f"{row['id']}.npz"
        if p.exists():continue
        rgb=image_array(ROOT/row['path']);mask,det,ms=model.predict(rgb)
        np.savez_compressed(p,mask=mask,elapsed_ms=ms)
        p.with_suffix('.json').write_text(json.dumps(det),encoding='utf-8')
        if (i+1)%25==0:print('Course baseline',i+1,'/',len(bench.split['test']),flush=True)

def evaluate():
    bench=Benchmark();params=json.loads((ROOT/'configs/selected_parameters.json').read_text())['selected']
    records=[];confusions={m:np.zeros((10,10),np.int64) for m in ['segformer','multiview','cape']}
    for i,row in enumerate(bench.split['test']):
        rgb,gt=bench.load(row);cache=np.load(ROOT/f"results/cache/benchmark/{row['id']}.npz")
        base=resize_prob(cache['base'].astype(np.float32),rgb.shape[:2]);fused=resize_prob(cache['fused'].astype(np.float32),rgb.shape[:2])
        t=time.perf_counter();refined=edge_refine(fused,rgb,**params);refine_ms=(time.perf_counter()-t)*1000
        variants={'segformer':base.argmax(0).astype(np.uint8),'multiview':fused.argmax(0).astype(np.uint8),'cape':refined.argmax(0).astype(np.uint8)}
        timing={'segformer':float(cache['base_ms']),'multiview':float(cache['multiview_ms']),'cape':float(cache['multiview_ms'])+refine_ms}
        course_file=ROOT/f"results/cache/course/{row['id']}.npz"
        if course_file.exists():
            course=np.load(course_file);variants['course']=course['mask'];timing['course']=float(course['elapsed_ms'])
        for method,pred in variants.items():
            records.append({'image_id':row['id'],'method':method,**image_metrics(gt,pred),'inference_ms':timing[method],
                            'gt_garment_pixels':int(((gt>0)&(gt!=255)).sum()),'changed_vs_single':float(np.mean(pred!=variants['segformer']))})
            if method in confusions:confusions[method]+=confusion_matrix(gt,pred)
        # All held-out masks are retained, not just selected attractive examples.
        for method,mask in variants.items():
            directory=ROOT/'results/masks'/method;directory.mkdir(parents=True,exist_ok=True)
            write_image(directory/f"{row['id']}.png",mask)
        if i<12:
            directory=ROOT/'results/qualitative/benchmark';directory.mkdir(parents=True,exist_ok=True)
            write_image(directory/f"{row['id']}_input.jpg",cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
            write_image(directory/f"{row['id']}_gt.png",gt)
        if (i+1)%100==0:print('Held-out evaluation',i+1,'/',len(bench.split['test']),flush=True)
    write_csv(ROOT/'results/tables/per_image_metrics.csv',records)
    methods=list(dict.fromkeys(r['method'] for r in records));summary=[];perclass=[]
    for method in methods:
        selected=[r for r in records if r['method']==method];values=[r['fg_iou'] for r in selected]
        ci=bootstrap_mean(values)
        row={'method':method,'n_images':len(selected),'mean_fg_iou':float(np.mean(values)),'fg_iou_ci_low':ci[0],'fg_iou_ci_high':ci[1],
             'mean_dice':float(np.mean([r['dice'] for r in selected])),'mean_boundary_f1':float(np.mean([r['boundary_f1'] for r in selected])),
             'mean_inference_ms':float(np.mean([r['inference_ms'] for r in selected])),'median_inference_ms':float(np.median([r['inference_ms'] for r in selected])),
             'macro_garment_iou':None}
        if method in confusions:
            ciou=class_iou(confusions[method]);row['macro_garment_iou']=float(np.nanmean(ciou[1:]))
            for name,value in zip(CLASS_NAMES[1:],ciou[1:]):perclass.append({'method':method,'class':name,'iou':float(value) if np.isfinite(value) else None})
            np.save(ROOT/f'results/tables/confusion_{method}.npy',confusions[method])
        summary.append(row)
    paired=[]
    for a,b in [('cape','segformer'),('cape','multiview'),('segformer','course')]:
        av={r['image_id']:r['fg_iou'] for r in records if r['method']==a};bv={r['image_id']:r['fg_iou'] for r in records if r['method']==b};ids=sorted(av.keys()&bv.keys())
        if ids:
            diff=np.array([av[k]-bv[k] for k in ids]);ci=bootstrap_mean(diff)
            paired.append({'comparison':a+' - '+b,'n_pairs':len(ids),'mean_difference':float(diff.mean()),'ci_low':ci[0],'ci_high':ci[1],
                           'images_improved':int(np.sum(diff>1e-6)),'images_worsened':int(np.sum(diff< -1e-6)),'images_unchanged':int(np.sum(np.abs(diff)<=1e-6))})
    write_csv(ROOT/'results/tables/benchmark_summary.csv',summary);write_csv(ROOT/'results/tables/per_class_iou.csv',perclass);write_csv(ROOT/'results/tables/paired_differences.csv',paired)
    (ROOT/'results/benchmark_summary.json').write_text(json.dumps({'summary':summary,'paired':paired,'selected_parameters':params},indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)

def web_inference():
    source=ROOT/'data/manifests/web_images.jsonl';rows=[json.loads(x) for x in source.read_text(encoding='utf-8').splitlines()]
    params=json.loads((ROOT/'configs/selected_parameters.json').read_text())['selected'];parser=FashionParser()
    out=ROOT/'results/web_predictions.jsonl';existing=[json.loads(x) for x in out.read_text(encoding='utf-8').splitlines()] if out.exists() else []
    done={r['sha256'] for r in existing};cache=ROOT/'results/web_masks';cache.mkdir(exist_ok=True)
    for i,row in enumerate(rows):
        if row['sha256'] in done:continue
        rgb=image_array(ROOT/row['path']);base,fused,timing=parser.predict(rgb)
        base=resize_prob(base,rgb.shape[:2]);fused=resize_prob(fused,rgb.shape[:2]);refined=edge_refine(fused,rgb,**params);prior=product_prior(refined,row['weak_category'],.5)
        result={k:row[k] for k in ['sha256','path','store','title','weak_category','product_url','product_group','dhash']};result.update(timing)
        for method,p in [('segformer',base),('multiview',fused),('cape',refined),('cape_prior',prior)]:
            mask=p.argmax(0).astype(np.uint8);mass=np.bincount(mask.ravel(),minlength=10);dominant=CLASS_NAMES[int(1+np.argmax(mass[1:]))] if mass[1:].sum()>0 else 'none'
            result[method+'_dominant']=dominant;result[method+'_title_agreement']=int(dominant==row['weak_category']);result[method+'_fg_fraction']=float(np.mean(mask>0))
            if method in ['segformer','cape_prior']:write_image(cache/f"{row['sha256'][:24]}_{method}.png",mask)
        result['mean_max_probability']=float(prior.max(0).mean());result['pixel_gt_available']=False
        with out.open('a',encoding='utf-8') as f:f.write(json.dumps(result,ensure_ascii=False)+'\n')
        existing.append(result)
        if (i+1)%50==0:print('Official-store inference',i+1,'/',len(rows),flush=True)
    summary=[]
    for store in ['all']+sorted({r['store'] for r in existing}):
        subset=[r for r in existing if store=='all' or r['store']==store]
        for method in ['segformer','multiview','cape','cape_prior']:
            agreements=[r[method+'_title_agreement'] for r in subset];ci=bootstrap_mean(agreements)
            summary.append({'store':store,'method':method,'n_images':len(subset),'weak_title_agreement':float(np.mean(agreements)),
                            'ci_low':ci[0],'ci_high':ci[1],'empty_mask_rate':float(np.mean([r[method+'_fg_fraction']==0 for r in subset])),
                            'metric_is_not_pixel_accuracy':True,'uses_title_at_inference':method=='cape_prior'})
    write_csv(ROOT/'results/tables/web_weak_label_summary.csv',summary)
    print('Web inference finished:',len(existing),'images',flush=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('stage',choices=['cache','calibrate','course','evaluate','web']);args=ap.parse_args()
    np.random.seed(20261108);torch.manual_seed(20261108);torch.set_num_threads(4)
    torch.backends.cudnn.benchmark=False
    {'cache':cache_benchmark,'calibrate':calibrate,'course':course_cache,'evaluate':evaluate,'web':web_inference}[args.stage]()
if __name__=='__main__':main()
