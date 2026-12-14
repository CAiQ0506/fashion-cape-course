"""Populate extended report tables from frozen experimental/descriptive results."""
from pathlib import Path
import json
import numpy as np,pandas as pd

def prepare_extensions(root,table,names,pct):
    report=root/'report';td=report/'tables';analysis=json.loads((root/'results/extended_analysis.json').read_text(encoding='utf-8'))
    paired=pd.read_csv(root/'results/tables/paired_metric_analysis.csv').set_index('metric')
    raw=pd.read_csv(root/'results/tables/per_image_metrics.csv').pivot(index='image_id',columns='method',values='fg_iou');delta=(raw.cape-raw.segformer)*100
    macros={'BoundaryDeltaLow':pct(paired.loc['boundary_f1','ci_low']),'BoundaryDeltaHigh':pct(paired.loc['boundary_f1','ci_high']),
            'DiceDelta':pct(paired.loc['dice','mean_difference']),'DiceDeltaLow':pct(paired.loc['dice','ci_low']),'DiceDeltaHigh':pct(paired.loc['dice','ci_high']),
            'ForegroundMedianDelta':pct(paired.loc['fg_iou','median_difference']),'ForegroundImproved':int(paired.loc['fg_iou','n_improved']),
            'ForegroundWorsened':int(paired.loc['fg_iou','n_worsened']),'ForegroundUnchanged':int(paired.loc['fg_iou','n_unchanged']),
            'PositiveDeltaMean':f'{delta[delta>1e-4].mean():.3f}','NegativeDeltaMean':f'{delta[delta< -1e-4].mean():.3f}',
            'MeanGarmentFraction':pct(analysis['mean_garment_fraction']),'MeanIgnoredFraction':pct(analysis['ignored_pixel_fraction_mean']),
            'MeanGarmentClasses':f"{analysis['mean_garment_classes']:.2f}"}
    (report/'generated_analysis.tex').write_text('\n'.join('\\newcommand{\\'+key+'}{'+str(value)+'}' for key,value in macros.items())+'\n',encoding='utf-8')
    rows=[]
    for key,label in [('fg_iou','前景IoU'),('dice','Dice'),('boundary_f1','边界F1')]:
        r=paired.loc[key];rows.append([label,pct(r.mean_difference),f'[{pct(r.ci_low)}, {pct(r.ci_high)}]',str(int(r.n_improved)),str(int(r.n_worsened))])
    table(td/'paired_metrics_table.tex','CAPE相对单视图的配对变化',['指标','均值差','95\\%区间','改善图数','退化图数'],rows,'tab:pairedmetrics')
    support=pd.read_csv(root/'results/tables/class_support.csv').set_index('class');classes=pd.read_csv(root/'results/tables/per_class_iou.csv').pivot(index='class',columns='method',values='iou')
    translated={'top':'上衣','pants':'裤子','skirt':'裙子','dress':'连衣裙','hat':'帽子','bag':'包','footwear':'鞋','scarf':'围巾','belt':'腰带'}
    rows=[]
    for name,r in support.iterrows():
        scores=classes.loc[name];rows.append([translated[name],str(int(r.n_images)),pct(scores.segformer),pct(scores.cape),pct(scores.cape-scores.segformer)])
    table(td/'class_support_table.tex','类别出现图片数与语义IoU。单图可包含多个类别，出现图片数之和不等于1000。IoU及其差值单位为百分比/百分点。',['服装类别','出现图数','单视图IoU','CAPE IoU','变化'],rows,'tab:classsupport')
    occupancy=pd.read_csv(root/'results/tables/occupancy_analysis.csv');rows=[]
    for _,r in occupancy.iterrows():
        rows.append([r.quartile,f'{r.occupancy_min*100:.2f}--{r.occupancy_max*100:.2f}',str(int(r.n_images)),pct(r.single_mean_iou),pct(r.cape_mean_iou),pct(r.paired_mean_difference)])
    table(td/'occupancy_table.tex',r'服装面积四分位的前景IoU及配对变化（\%、百分点）',['分层','占比范围','图数','单视图','CAPE','变化'],rows,'tab:occupancy')
    latency=pd.read_csv(root/'results/tables/latency_distribution.csv').set_index('method');rows=[]
    for method in ['course','segformer','multiview','cape']:
        r=latency.loc[method];rows.append([names[method],*[f'{r[k]:.1f}' for k in ['q25_ms','median_ms','q75_ms','p95_ms']]])
    table(td/'latency_table.tex','本机逐图推理耗时分布（ms）',['方法','P25','中位数','P75','P95'],rows,'tab:latency')
