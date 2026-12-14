import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import torch
from src.parser import FashionParser
from demo import run
torch.set_num_threads(4)
parser=FashionParser()
for p in sorted((ROOT/'examples').glob('example_*.jpg')):
    run(p,ROOT/'results/demo_examples'/p.stem,parser=parser,method='single')
    print('Prepared single-view example',p.name,flush=True)
# One explicitly selected full comparison includes the exact course architectures.
run(ROOT/'examples/example_1.jpg',ROOT/'results/demo_cape',course=True,parser=parser,method='cape')
print('Prepared course and CAPE demo comparison',flush=True)
