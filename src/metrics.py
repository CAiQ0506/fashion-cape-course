"""Metrics operate on external human annotations; missing classes remain explicit."""
import cv2,numpy as np

def confusion_matrix(gt,pred,n_classes=10):
    valid=gt!=255
    return np.bincount(n_classes*gt[valid].astype(np.int64)+pred[valid].astype(np.int64),minlength=n_classes*n_classes).reshape(n_classes,n_classes)

def boundary_f1(gt,pred,tolerance=2):
    valid=(gt!=255).astype(np.uint8);g=((gt>0)&(gt!=255)).astype(np.uint8);p=((pred>0)&(gt!=255)).astype(np.uint8)
    safe=cv2.erode(valid,np.ones((3,3),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0)
    gb=(g-cv2.erode(g,np.ones((3,3),np.uint8)))*safe;pb=(p-cv2.erode(p,np.ones((3,3),np.uint8)))*safe
    if not gb.sum() and not pb.sum():return 1.
    if not gb.sum() or not pb.sum():return 0.
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*tolerance+1,2*tolerance+1))
    precision=(pb*cv2.dilate(gb,kernel)).sum()/pb.sum();recall=(gb*cv2.dilate(pb,kernel)).sum()/gb.sum()
    return float(2*precision*recall/(precision+recall+1e-12))

def image_metrics(gt,pred,semantic=True):
    valid=gt!=255;g=(gt>0)&valid;p=(pred>0)&valid
    inter=np.sum(g&p);union=np.sum(g|p)
    return {'fg_iou':float(inter/union) if union else 1.,'dice':float(2*inter/(g.sum()+p.sum())) if g.sum()+p.sum() else 1.,
            'boundary_f1':boundary_f1(gt,pred),'fg_precision':float(inter/max(1,p.sum())),'fg_recall':float(inter/max(1,g.sum()))}

def class_iou(confusion):
    inter=np.diag(confusion);union=confusion.sum(0)+confusion.sum(1)-inter
    return np.divide(inter,union,out=np.full(len(inter),np.nan),where=union>0)

def bootstrap_mean(values,seed=20261108,repeats=2000):
    values=np.asarray(values,float);values=values[np.isfinite(values)]
    if not len(values):return [None,None]
    rng=np.random.default_rng(seed);means=np.mean(rng.choice(values,(repeats,len(values)),replace=True),axis=1)
    return [float(x) for x in np.percentile(means,[2.5,97.5])]

def paired_bootstrap_difference(a,b,seed=20261108,repeats=2000):
    return bootstrap_mean(np.asarray(a)-np.asarray(b),seed,repeats)
