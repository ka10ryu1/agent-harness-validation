from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os, subprocess
import fitz
os.environ['OMP_THREAD_LIMIT']='1'
jobs=[]
for t in Path('work').glob('*.txt'):
 if t.stat().st_size>30: continue
 with fitz.open(f'input/{t.stem}.pdf') as d:
  for i,p in enumerate(d,1):
   path=f'work/{t.stem}-{i}'
   p.get_pixmap(dpi=300,alpha=False).save(path+'.png')
   jobs.extend((path,mode) for mode in (6,11))
def ocr(j):
 path,mode=j
 subprocess.run(['tesseract',path+'.png',f'{path}-psm{mode}','-l','jpn+eng','--psm',str(mode)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
with ThreadPoolExecutor(max_workers=6) as p: list(p.map(ocr,jobs))
