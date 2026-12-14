"""Collect public official-store sitemap images with provenance and restart support."""
from __future__ import annotations
import argparse, concurrent.futures, hashlib, io, json, random, re, threading, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET
import requests
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
UA='FashionCourseResearch/1.0 (academic image segmentation; public sitemap collection)'
NS={'s':'http://www.sitemaps.org/schemas/sitemap/0.9','i':'http://www.google.com/schemas/sitemap-image/1.1'}
STORES={'tentree':'https://www.tentree.com','colorfulstandard':'https://colorfulstandard.com'}
STORE_URLS={**STORES,'organicbasics':'https://organicbasics.com','kotn':'https://kotn.com'}
_locks={}; _last={}; _global=threading.Lock()

def download(url, delay=0.4):
    host=urlsplit(url).netloc
    with _global: lock=_locks.setdefault(host,threading.Lock())
    with lock:
        time.sleep(max(0,delay-(time.monotonic()-_last.get(host,0))))
        _last[host]=time.monotonic()
    r=requests.get(url,headers={'User-Agent':UA},timeout=(15,50))
    r.raise_for_status()
    return r

def weak_category(title):
    t=title.lower().replace('-',' ')
    patterns=[('dress',r'\bdress(?:es)?\b'),('skirt',r'\bskirt'),('pants',r'\b(pants?|trousers?|joggers?|shorts?|leggings?|sweatpants?|jeans?)\b'),
              ('bag',r'\b(bag|backpack|tote|purse)\b'),('hat',r'\b(beanie|cap|hat)\b'),('scarf',r'\b(scarf|scarves)\b'),
              ('footwear',r'\b(shoes?|sneakers?|boots?|sandals?|socks?)\b'),('belt',r'\bbelt\b'),
              ('top',r'\b(tee|t shirt|tshirt|shirt|sweater|crewneck|hoodie|sweatshirt|jacket|coat|top|tank|cardigan|polo|knit|pullover|vest|longsleeve|fleece|bra|turtleneck|overshirt|anorak|parka)\b')]
    for cat,pat in patterns:
        if re.search(pat,t): return cat
    return None

def discover(store,base,seed):
    robots_text=download(base+'/robots.txt',0).text
    (ROOT/'data/manifests'/f'{store}_robots.txt').write_text(robots_text,encoding='utf-8')
    rp=RobotFileParser();rp.parse(robots_text.splitlines())
    sitemap=base+'/sitemap.xml'
    if not rp.can_fetch(UA,sitemap): raise RuntimeError(f'Sitemap disallowed: {sitemap}')
    index=download(sitemap).content
    (ROOT/'data/manifests'/f'{store}_sitemap.xml').write_bytes(index)
    urls=[e.text for e in ET.fromstring(index).findall('s:sitemap/s:loc',NS) if '/sitemap_products_' in e.text and urlsplit(e.text).path.count('/')==1]
    found=[]
    for n,url in enumerate(urls):
        if not rp.can_fetch(UA,url): continue
        raw=download(url).content
        (ROOT/'data/manifests'/f'{store}_products_{n+1}.xml').write_bytes(raw)
        for item in ET.fromstring(raw).findall('s:url',NS):
            page=item.findtext('s:loc',namespaces=NS)
            if not page or not rp.can_fetch(UA,page): continue
            for image in item.findall('i:image',NS)[:1]:
                image_url=image.findtext('i:loc',namespaces=NS)
                title=image.findtext('i:title',default='',namespaces=NS)
                title=title or page.rsplit('/',1)[-1].replace('-',' ')
                cat=weak_category(title)
                if cat and image_url:
                    found.append({'store':store,'product_url':page,'source_image_url':image_url,'title':title,'weak_category':cat,
                                  'product_group':store+':'+page.rsplit('/',1)[-1]})
    random.Random(seed).shuffle(found)
    print(f'{store}: {len(found)} eligible products from {len(urls)} public sitemaps',flush=True)
    return found

def fetch_one(row):
    try:
        url=row['source_image_url']
        parts=urlsplit(url)
        query=dict(parse_qsl(parts.query));query['width']='768'
        request_url=urlunsplit((parts.scheme,parts.netloc,parts.path,urlencode(query),''))
        raw=download(request_url).content
        im=Image.open(io.BytesIO(raw));im.load()
        if min(im.size)<160: return None,'small image'
        sha=hashlib.sha256(raw).hexdigest()
        gray=im.convert('L').resize((9,8))
        vals=list(gray.getdata());bits=[vals[y*9+x]>vals[y*9+x+1] for y in range(8) for x in range(8)]
        dhash=f'{sum(int(v)<<i for i,v in enumerate(bits)):016x}'
        ext='.png' if im.format=='PNG' else '.webp' if im.format=='WEBP' else '.jpg'
        rel=Path('data/raw')/row['store']/(sha[:24]+ext)
        (ROOT/rel).parent.mkdir(parents=True,exist_ok=True)
        if not (ROOT/rel).exists(): (ROOT/rel).write_bytes(raw)
        return {**row,'path':rel.as_posix(),'sha256':sha,'dhash':dhash,'width':im.width,'height':im.height,'bytes':len(raw),
                'request_url':request_url,'retrieved_utc':datetime.now(timezone.utc).isoformat(),'label_type':'product_title_weak_label_not_pixel_ground_truth'},None
    except Exception as e: return None,f'{type(e).__name__}: {str(e)[:150]}'

def restore_existing(rows, verify_existing=False):
    """Restore exact recorded bytes; changed sources must not alter the dataset."""
    raw_root=(ROOT/'data/raw').resolve();restored=0
    for row in rows:
        destination=(ROOT/row['path']).resolve()
        if not destination.is_relative_to(raw_root):raise ValueError('Manifest image path escapes data/raw')
        if destination.exists():
            if verify_existing and hashlib.sha256(destination.read_bytes()).hexdigest()!=row['sha256']:
                raise RuntimeError(f"Existing image failed SHA256 verification: {row['path']}")
            continue
        url=row.get('request_url')
        if not url:
            parts=urlsplit(row['source_image_url']);query=dict(parse_qsl(parts.query));query['width']='768'
            url=urlunsplit((parts.scheme,parts.netloc,parts.path,urlencode(query),''))
        raw=download(url).content
        if hashlib.sha256(raw).hexdigest()!=row['sha256']:
            raise RuntimeError(f"Source bytes changed; original dataset cannot be restored: {row['path']}. Preserve the manifest and obtain the archived original image.")
        destination.parent.mkdir(parents=True,exist_ok=True)
        temporary=destination.with_suffix(destination.suffix+'.part')
        temporary.write_bytes(raw);temporary.replace(destination);restored+=1
        if restored%50==0:print(f'Restored {restored} original images',flush=True)
    print(f'Manifest restoration complete: {len(rows)} images available, {restored} restored',flush=True)
    return restored

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--target',type=int,default=2000);ap.add_argument('--seed',type=int,default=20261108)
    ap.add_argument('--restore-only',action='store_true',help='Restore missing manifest images with exact SHA256 verification; do not discover new images')
    ap.add_argument('--verify-existing',action='store_true',help='Also verify every existing image SHA256')
    ap.add_argument('--store-target', action='append', default=[], metavar='STORE=COUNT',
                    help='Explicit per-store quota; may be repeated and must sum to --target')
    args=ap.parse_args()
    out=ROOT/'data/manifests/web_images.jsonl';out.parent.mkdir(parents=True,exist_ok=True)
    old=[json.loads(x) for x in out.read_text(encoding='utf-8').splitlines()] if out.exists() else []
    if args.restore_only and not old:raise RuntimeError('No source manifest is available to restore')
    restore_existing(old,args.verify_existing)
    if args.restore_only:return
    quotas = {}
    if args.store_target:
        for specification in args.store_target:
            store, count = specification.split('=', 1)
            if store not in STORE_URLS or store in quotas or int(count) < 0:
                ap.error(f'Invalid store quota: {specification}')
            quotas[store] = int(count)
        if sum(quotas.values()) != args.target:
            ap.error('Store quotas must sum to --target')
        if any(row['store'] not in quotas for row in old):
            ap.error('Existing stores must be included in explicit quotas')
    else:
        for index, store in enumerate(STORES):
            quotas[store] = args.target // len(STORES) + (index < args.target % len(STORES))
    seen={x['sha256'] for x in old};pages={x['product_url'] for x in old};rows=list(old)
    errors=[]
    for store,quota in quotas.items():
        base=STORE_URLS[store]
        if sum(x['store']==store for x in rows)>=quota:continue
        found=discover(store,base,args.seed)
        todo=[x for x in found if x['product_url'] not in pages]
        needed=quota-sum(x['store']==store for x in rows)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            # Bounded chunks prevent queued requests from running beyond the quota.
            for start in range(0,len(todo),30):
                if needed<=0: break
                for row,error in pool.map(fetch_one,todo[start:start+min(30,needed+5)]):
                    if error: errors.append({'store':store,'error':error});continue
                    if row['sha256'] in seen or row['product_url'] in pages: continue
                    if needed<=0: continue
                    seen.add(row['sha256']);rows.append(row);pages.add(row['product_url']);needed-=1
                    with out.open('a',encoding='utf-8') as f: f.write(json.dumps(row,ensure_ascii=False)+'\n')
                print(f'{store}: collected {quota-needed}/{quota}; total={len(rows)}; errors={len(errors)}',flush=True)
    (ROOT/'data/manifests/acquisition_errors.json').write_text(json.dumps(errors,ensure_ascii=False,indent=2),encoding='utf-8')
    summary={'requested':args.target,'downloaded_unique':len(rows),'stores':{k:sum(r['store']==k for r in rows) for k in dict.fromkeys(r['store'] for r in rows)},
             'seed':args.seed,'no_pixel_ground_truth':True,'exact_duplicates_removed':True,'raw_bytes_preserved':True}
    (ROOT/'data/manifests/web_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(summary,flush=True)
    if len(rows) < args.target:
        raise RuntimeError(f'Collection incomplete: {len(rows)} of {args.target} images available')
if __name__=='__main__': main()
