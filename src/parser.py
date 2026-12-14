"""Frozen fashion parser with multi-view fusion and confidence-gated edge refinement."""
from __future__ import annotations
import json,time
from pathlib import Path
import cv2,numpy as np,torch
import torch.nn.functional as F
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parents[1]
CLASS_NAMES=['background','top','pants','skirt','dress','hat','bag','footwear','scarf','belt']
RAW_TO_COMMON={0:0,1:5,2:0,3:0,4:1,5:3,6:2,7:4,8:9,9:7,10:7,11:0,12:0,13:0,14:0,15:0,16:6,17:8}
PALETTE=np.array([[0,0,0],[57,111,158],[205,155,64],[66,143,124],[161,108,153],[97,161,190],[191,112,78],[143,120,51],[112,94,147],[109,119,130]],dtype=np.uint8)

def image_array(path,max_side=512):
    im=Image.open(path).convert('RGB')
    if max(im.size)>max_side:
        scale=max_side/max(im.size);im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
    return np.asarray(im).copy()

class FashionParser:
    def __init__(self,model_dir=None,device=None):
        from transformers import SegformerForSemanticSegmentation
        self.device=torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        self.model=SegformerForSemanticSegmentation.from_pretrained(str(model_dir or ROOT/'models/segformer'),local_files_only=True).eval().to(self.device)
        self.mean=torch.tensor([.485,.456,.406],device=self.device).view(1,3,1,1)
        self.std=torch.tensor([.229,.224,.225],device=self.device).view(1,3,1,1)

    @torch.inference_mode()
    def probability(self,rgb,size=512,flip=False):
        x=torch.from_numpy(rgb.copy()).permute(2,0,1).unsqueeze(0).to(self.device,dtype=torch.float32)/255
        x=F.interpolate(x,size=(size,size),mode='bilinear',align_corners=False)
        if flip: x=x.flip(-1)
        x=(x-self.mean)/self.std
        with torch.autocast(device_type=self.device.type,dtype=torch.float16,enabled=self.device.type=='cuda'):
            logits=self.model(pixel_values=x).logits
        p=logits.float().softmax(1)[0]
        common=torch.zeros((10,*p.shape[1:]),device=p.device)
        for raw,cat in RAW_TO_COMMON.items():common[cat]+=p[raw]
        if flip:common=common.flip(-1)
        return common

    def predict(self,rgb,multiview=True):
        if self.device.type=='cuda': torch.cuda.synchronize()
        t=time.perf_counter();base=self.probability(rgb)
        if self.device.type=='cuda':torch.cuda.synchronize()
        base_ms=(time.perf_counter()-t)*1000
        if multiview:
            t=time.perf_counter();small=self.probability(rgb,384);flipped=self.probability(rgb,512,True)
            small=F.interpolate(small[None],size=base.shape[1:],mode='bilinear',align_corners=False)[0]
            fused=(base+small+flipped)/3
            if self.device.type=='cuda':torch.cuda.synchronize()
            full_ms=base_ms+(time.perf_counter()-t)*1000
        else:fused=base;full_ms=base_ms
        return base.cpu().numpy(),fused.cpu().numpy(),{'base_ms':base_ms,'multiview_ms':full_ms}

def resize_prob(p,shape):
    return np.stack([cv2.resize(x,(shape[1],shape[0]),interpolation=cv2.INTER_LINEAR) for x in p])

def edge_refine(prob,rgb,strength=.6,sigma=.1,threshold=.85,iterations=1):
    """Eight-neighbour bilateral probability propagation, gated to uncertain pixels.

    High-confidence pixels are held fixed; no labels or training data enter this step.
    """
    rgb=rgb.astype(np.float32)/255
    conf=prob.max(0)
    gate=np.clip((threshold-conf)/threshold,0,1)*strength
    q=prob.astype(np.float32).copy()
    h,w=rgb.shape[:2]
    for _ in range(iterations):
        padded=np.pad(q,((0,0),(1,1),(1,1)),mode='edge');colors=np.pad(rgb,((1,1),(1,1),(0,0)),mode='edge')
        accum=np.zeros_like(q);denom=np.zeros((h,w),np.float32)
        for dy,dx in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]:
            neighbor=colors[1+dy:1+dy+h,1+dx:1+dx+w]
            weights=np.exp(-np.sum((rgb-neighbor)**2,axis=2)/(2*sigma*sigma))/np.sqrt(dx*dx+dy*dy)
            accum+=padded[:,1+dy:1+dy+h,1+dx:1+dx+w]*weights[None];denom+=weights
        smoothed=accum/np.maximum(denom[None],1e-8)
        q=(1-gate[None])*q+gate[None]*smoothed
    return q/np.maximum(q.sum(0,keepdims=True),1e-8)

def product_prior(prob,category,strength=.5):
    """Adjust relative garment probabilities using an observed product-title label.

    Keeps background probability and total garment probability unchanged. This is a
    weakly supervised product-specific mode, never used with benchmark ground truth.
    """
    if category not in CLASS_NAMES[1:]:return prob
    k=CLASS_NAMES.index(category);q=prob.copy();mass=q[1:].sum(0,keepdims=True)
    garment=q[1:].copy();garment[k-1]*=np.exp(strength)
    q[1:]=garment/np.maximum(garment.sum(0,keepdims=True),1e-8)*mass
    return q

def component_boxes(mask,min_area=45):
    boxes=[]
    for cat in range(1,len(CLASS_NAMES)):
        n,labels,stats,_=cv2.connectedComponentsWithStats((mask==cat).astype(np.uint8),connectivity=8)
        for x,y,w,h,area in stats[1:]:
            if area>=min_area:boxes.append({'label':CLASS_NAMES[cat],'class_id':cat,'box':[int(x),int(y),int(x+w),int(y+h)],'area':int(area)})
    return boxes

def visualize(rgb,mask,boxes=True,alpha=.36):
    """Display unchanged labels with common opacity and exact pixel contours.

    All >=45-pixel component boxes remain visible; label each class once to avoid
    repeated overprinting. This function never changes the prediction mask.
    """
    out=rgb.copy();fg=(mask>0)&(mask<10)
    out[fg]=((1-alpha)*rgb[fg]+alpha*PALETTE[mask[fg]]).astype(np.uint8)
    for cat in np.unique(mask[fg]):
        contours,_=cv2.findContours((mask==cat).astype(np.uint8),cv2.RETR_LIST,cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(out,contours,-1,tuple(int(c) for c in PALETTE[cat]),1,cv2.LINE_AA)
    ignored=mask==255
    out[ignored]=(.55*rgb[ignored]+.45*np.array([180,184,189])).astype(np.uint8)
    if boxes:
        items=component_boxes(mask)
        for item in items:
            x1,y1,x2,y2=item['box'];color=tuple(int(x) for x in PALETTE[item['class_id']])
            cv2.rectangle(out,(x1,y1),(x2,y2),color,1,cv2.LINE_AA)
        canvas=Image.fromarray(out);draw=ImageDraw.Draw(canvas)
        try:font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',max(11,round(rgb.shape[1]/38)))
        except OSError:font=ImageFont.load_default()
        occupied=[]
        for cat in sorted({b['class_id'] for b in items}):
            item=max((b for b in items if b['class_id']==cat),key=lambda b:b['area'])
            x1,y1,x2,y2=item['box'];text=item['label'];bb=draw.textbbox((0,0),text,font=font)
            tw,th=bb[2]-bb[0]+10,bb[3]-bb[1]+8;x=max(0,min(x1,rgb.shape[1]-tw))
            y=max(0,y1-th-3)
            while any(not(x+tw<a or x>b or y+th<c or y>d) for a,b,c,d in occupied) and y+th+3<rgb.shape[0]-th:y+=th+3
            occupied.append((x,x+tw,y,y+th));color=tuple(int(c) for c in PALETTE[cat])
            draw.rectangle((x,y,x+tw,y+th),fill='white',outline=color,width=1)
            draw.text((x+5,y+3-bb[1]),text,font=font,fill=(27,35,44))
        out=np.asarray(canvas).copy()
    return out

def write_image(path,array):
    """Unicode-safe OpenCV image writing on Windows."""
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    ok,encoded=cv2.imencode(path.suffix,array)
    if not ok:raise IOError(f'Image encoding failed: {path}')
    encoded.tofile(path)

class CourseBaseline:
    def __init__(self,device=None):
        import torchvision
        self.device=torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
        self.detector=torchvision.models.detection.fasterrcnn_resnet50_fpn(weights=None,weights_backbone=None)
        self.detector.load_state_dict(torch.load(ROOT/'models/fasterrcnn_resnet50_fpn_coco-258fb6c6.pth',map_location='cpu',weights_only=True))
        self.detector.transform.min_size=(512,);self.detector.transform.max_size=768
        self.detector.eval().to(self.device)
        self.segmenter=torchvision.models.segmentation.deeplabv3_resnet50(weights=None,weights_backbone=None,aux_loss=True)
        self.segmenter.load_state_dict(torch.load(ROOT/'models/deeplabv3_resnet50_coco-cd0a2569.pth',map_location='cpu',weights_only=True))
        self.segmenter.eval().to(self.device)

    @torch.inference_mode()
    def predict(self,rgb):
        x=torch.from_numpy(rgb.copy()).permute(2,0,1).to(self.device,dtype=torch.float32)/255
        mean=torch.tensor([.485,.456,.406],device=self.device)[:,None,None];std=torch.tensor([.229,.224,.225],device=self.device)[:,None,None]
        if self.device.type=='cuda':torch.cuda.synchronize()
        start=time.perf_counter()
        # Course-compatible architectures with current weight loading and full-image preprocessing.
        segmentation=self.segmenter(((x-mean)/std)[None])['out'][0].argmax(0)
        detections=self.detector([x])[0]
        if self.device.type=='cuda':torch.cuda.synchronize()
        elapsed=(time.perf_counter()-start)*1000
        det=[{'box':b.tolist(),'class_id':int(l),'score':float(s)} for b,l,s in zip(detections['boxes'].cpu(),detections['labels'].cpu(),detections['scores'].cpu()) if float(s)>=.5 and int(l) in {1,27,28,31,32,33}]
        return (segmentation==15).cpu().numpy().astype(np.uint8),det,elapsed
