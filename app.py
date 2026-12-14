"""Local research dashboard and real image parsing; run with python app.py."""
import csv,json,threading,uuid
import numpy as np
from PIL import Image,UnidentifiedImageError
from fastapi import FastAPI,UploadFile,File,Form,HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
import uvicorn
from src.parser import ROOT,FashionParser,CLASS_NAMES,PALETTE
from demo import run

app=FastAPI(title='衣析 · 时尚图像解析研究工作台')
lock=threading.Lock();_parser=None
OUT=ROOT/'results/interactive';OUT.mkdir(parents=True,exist_ok=True)
WEB=ROOT/'web';WEB.mkdir(exist_ok=True)
EXAMPLES=ROOT/'results/demo_examples';EXAMPLES.mkdir(parents=True,exist_ok=True)
app.mount('/outputs',StaticFiles(directory=str(OUT)),name='outputs')
app.mount('/static',StaticFiles(directory=str(WEB)),name='static')
app.mount('/examples',StaticFiles(directory=str(EXAMPLES)),name='examples')

def read_json(path,default=None):
    source=ROOT/path
    return json.loads(source.read_text(encoding='utf-8')) if source.is_file() else default
def read_csv(path):
    source=ROOT/path
    if not source.is_file():return []
    with source.open(encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))

@app.get('/')
def home():return FileResponse(WEB/'index.html')

@app.get('/api/health')
def health():
    return {'service':'fashion-parsing','status':'ready','model_loaded':_parser is not None}

@app.get('/api/research')
def research():
    dataset=read_json('results/web_expansion_analysis.json')
    if dataset is None:
        website=read_json('data/manifests/web_summary.json',{})
        split=read_json('data/manifests/benchmark_split.json',{})
        calibration=len(split.get('calibration',[]));held_out=len(split.get('test',[]))
        website_images=website.get('downloaded_unique',0)
        dataset={'total_images':website_images+calibration+held_out,
                 'website_images':website_images,'calibration_images':calibration,
                 'held_out_images':held_out,'stores':website.get('stores',{}),
                 'categories':{},'total_image_bytes':None}
    benchmark=read_json('results/benchmark_summary.json',{})
    return {'dataset':dataset,'benchmark':benchmark.get('summary',[]),
            'paired_summary':benchmark.get('paired',[]),
            'paired':read_csv('results/tables/paired_metric_analysis.csv'),
            'website':read_csv('results/tables/web_weak_label_summary.csv')}

def present(folder,prefix,result,cached=False):
    with Image.open(folder/'mask.png') as image:mask=np.asarray(image)
    counts=np.bincount(mask.ravel(),minlength=len(CLASS_NAMES))
    return {'input':prefix+'/input.jpg','result':prefix+'/detection_and_parsing.jpg',
            'semantic':prefix+'/semantic_map.png','uncertainty':prefix+'/uncertainty_map.png',
            'download':prefix+'/prediction.json','boxes':result['boxes'],'method':result.get('method','single'),
            'timing':result.get('timing',{}),'cached':cached,'size':[mask.shape[1],mask.shape[0]],
            'foreground_coverage':float(1-counts[0]/mask.size),
            'classes':[{'id':i,'name':CLASS_NAMES[i],'pixels':int(counts[i]),'fraction':float(counts[i]/mask.size),
                        'color':'#'+''.join(f'{v:02x}' for v in PALETTE[i])}
                       for i in range(1,len(CLASS_NAMES)) if counts[i]>0]}

@app.get('/api/examples')
def examples():
    required=('input.jpg','mask.png','detection_and_parsing.jpg',
              'semantic_map.png','uncertainty_map.png','prediction.json')
    return [{'id':i,'name':f'示例 {i:02}','thumbnail':f'/examples/example_{i}/input.jpg'}
            for i in range(1,6) if all((EXAMPLES/f'example_{i}'/name).is_file() for name in required)]

@app.get('/api/example/{number}')
def example(number:int):
    if number not in {item['id'] for item in examples()}:raise HTTPException(404,'示例不存在')
    folder=EXAMPLES/f'example_{number}'
    return present(folder,f'/examples/example_{number}',json.loads((folder/'prediction.json').read_text(encoding='utf-8')),True)

def infer(path,folder,category,method):
    global _parser
    with lock:
        if _parser is None:
            if not (ROOT/'models/segformer/model.safetensors').is_file():
                raise HTTPException(503,'模型尚未就绪，请先下载模型权重。')
            _parser=FashionParser()
        return run(path,folder,category or None,parser=_parser,method=method)

@app.post('/predict')
async def predict(image:UploadFile=File(...),category:str=Form(''),method:str=Form('single')):
    if category and category not in CLASS_NAMES[1:]:raise HTTPException(400,'请选择支持的服装类别')
    if method not in ['single','cape']:raise HTTPException(400,'请选择支持的解析模式')
    content=await image.read(20*1024*1024+1)
    if len(content)>20*1024*1024:raise HTTPException(413,'图片不能超过20 MB')
    if not content:raise HTTPException(422,'请选择一张图片')
    from io import BytesIO
    try:
        with Image.open(BytesIO(content)) as check:
            if check.width*check.height>30_000_000:raise HTTPException(413,'图片分辨率过大，请缩小后上传')
            check.verify()
    except (UnidentifiedImageError,OSError,ValueError):raise HTTPException(422,'文件不是可读取的图片')
    folder=OUT/uuid.uuid4().hex;folder.mkdir();path=folder/'upload';path.write_bytes(content)
    result=await run_in_threadpool(infer,path,folder,category,method)
    return present(folder,f'/outputs/{folder.name}',result)

if __name__=='__main__':uvicorn.run(app,host='127.0.0.1',port=7860)
