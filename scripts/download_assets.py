"""Download checksum-verified model weights and optional benchmark assets."""
from pathlib import Path
import argparse,concurrent.futures,json,requests,time,zipfile,hashlib
ROOT=Path(__file__).resolve().parents[1]
ASSETS={
 'data/benchmark/instances_attributes_val2020.json':'https://s3.amazonaws.com/ifashionist-dataset/annotations/instances_attributes_val2020.json',
 'data/benchmark/val_test2020.zip':'https://s3.amazonaws.com/ifashionist-dataset/images/val_test2020.zip',
 'models/segformer/config.json':'https://huggingface.co/mattmdjaga/segformer_b2_clothes/resolve/main/config.json',
 'models/segformer/preprocessor_config.json':'https://huggingface.co/mattmdjaga/segformer_b2_clothes/resolve/main/preprocessor_config.json',
 'models/segformer/model.safetensors':'https://huggingface.co/mattmdjaga/segformer_b2_clothes/resolve/main/model.safetensors',
 'models/fasterrcnn_resnet50_fpn_coco-258fb6c6.pth':'https://download.pytorch.org/models/fasterrcnn_resnet50_fpn_coco-258fb6c6.pth',
 'models/deeplabv3_resnet50_coco-cd0a2569.pth':'https://download.pytorch.org/models/deeplabv3_resnet50_coco-cd0a2569.pth',
}
HASH_FILE=ROOT/'configs/assets_sha256.json'
EXPECTED=json.loads(HASH_FILE.read_text(encoding='utf-8')) if HASH_FILE.exists() else {}

def verify(path,rel):
    expected=EXPECTED.get(rel,{}).get('sha256')
    if not expected:raise RuntimeError(f'No frozen asset SHA256: {rel}')
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    if digest.hexdigest()!=expected:
        raise RuntimeError(f'Asset SHA256 mismatch: {rel}. The upstream file may have changed; do not substitute it into the recorded experiment.')
def fetch(item):
    rel,url=item;p=ROOT/rel;p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():verify(p,rel);print('verified',rel,p.stat().st_size,flush=True);return
    part=p.with_suffix(p.suffix+'.part')
    try:
        r=requests.get(url,stream=True,timeout=(20,120));r.raise_for_status()
        total=int(r.headers.get('content-length',0));done=0;t=time.monotonic();last=t
        with part.open('wb') as f:
            for chunk in r.iter_content(1024*1024):
                f.write(chunk);done+=len(chunk)
                if time.monotonic()-last>20:
                    print(rel,round(done/1e6,1),'MB /',round(total/1e6,1),flush=True);last=time.monotonic()
        verify(part,rel);part.replace(p)
        print('downloaded',rel,round(done/1e6,1),'MB',round(time.monotonic()-t,1),'seconds',flush=True)
    except Exception as e:raise RuntimeError(f'Download failed for {rel}: {e}') from e

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parser-only',action='store_true',help='Download only SegFormer assets needed by the web app')
    args=parser.parse_args()
    assets={path:url for path,url in ASSETS.items() if not args.parser_only or path.startswith('models/segformer/')}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(fetch,assets.items()))
    z=ROOT/'data/benchmark/val_test2020.zip'
    if not args.parser_only and z.exists():
        with zipfile.ZipFile(z) as archive:
            for info in archive.infolist():
                dest=(z.parent/info.filename).resolve()
                if z.parent.resolve() not in dest.parents:raise RuntimeError('Unsafe ZIP path')
            archive.extractall(z.parent)
        print('Benchmark images extracted.',flush=True)

if __name__=='__main__':main()
