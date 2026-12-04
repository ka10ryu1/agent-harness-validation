import cv2 as cv, numpy as np, fitz, re, os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess
os.environ['OMP_THREAD_LIMIT']='1'

def rot(a,angle):
 h,w=a.shape[:2]; return cv.warpAffine(a,cv.getRotationMatrix2D((w/2,h/2),angle,1),(w,h),borderValue=(255,255,255) if a.ndim==3 else 255,flags=cv.INTER_CUBIC)

def prepare(fname):
 stem,pn=re.fullmatch(r'(.+)-(\d+)',fname.stem).groups(); pn=int(pn)
 with fitz.open(f'input/{stem}.pdf') as d:
  refs=d[pn-1].get_images(); im=cv.imdecode(np.frombuffer(d.extract_image(refs[0][0])['image'],dtype=np.uint8),cv.IMREAD_COLOR)
 g=cv.cvtColor(im,cv.COLOR_BGR2GRAY); h,w=g.shape
 print(stem,pn,'image',w,h,'range',np.percentile(g,[0,1,3,5,10,25,50,95,99,100]).astype(int),flush=True)
 # Max channel reduces many colored marks. Remove global background variation.
 v=im.max(axis=2)
 v=cv.divide(v,cv.morphologyEx(v,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_RECT,(35,35))),scale=255)
 s=cv.resize(v,None,fx=.5,fy=.5,interpolation=cv.INTER_AREA)
 def score(ang):
  rr=rot(s,ang); a=(rr<205)[15:-15,15:-15].sum(axis=1).astype(np.float32); return (np.diff(a)**2).sum()
 ang=max(np.arange(-6,6.1,.2),key=score)
 ang=max(np.arange(ang-.15,ang+.151,.05),key=score)
 print(stem,pn,'angle',round(ang,2),flush=True)
 im=rot(im,ang); g=rot(g,ang); v=rot(v,ang)
 cv.imwrite(str(fname.with_suffix('.orig.png')),im)
 no_lines=v.copy()
 bb=(v<180).astype('uint8'); ker=lambda k: cv.getStructuringElement(cv.MORPH_RECT,k)
 lines=cv.morphologyEx(bb,cv.MORPH_OPEN,ker((52,1))) | cv.morphologyEx(bb,cv.MORPH_OPEN,ker((1,24)))
 no_lines[cv.dilate(lines,ker((2,2)))>0]=255
 a=cv.adaptiveThreshold(no_lines,255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY,35,17)
 cv.imwrite(str(fname.with_suffix('.clear.png')),cv.resize(a,None,fx=2,fy=2,interpolation=cv.INTER_CUBIC))
 cv.imwrite(str(fname.with_suffix('.norm.png')),cv.resize(v,None,fx=2,fy=2,interpolation=cv.INTER_CUBIC))
 cv.imwrite(str(fname.with_suffix('.gray.png')),cv.resize(g,None,fx=2,fy=2,interpolation=cv.INTER_CUBIC))
 return fname

def ocr(data):
 p,im,m=data
 subprocess.run(['tesseract',f'{p}.{im}.png',f'{p}.{im}{m}','-l','jpn+eng','--psm',str(m),'tsv','txt'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)

ps=[Path(str(f)[:-4]) for f in sorted(Path('work').glob('*-?.png'))]
with ThreadPoolExecutor(max_workers=5) as pool:
 ff=list(pool.map(prepare,ps))
 list(pool.map(ocr,[(f,i,m) for f in ff for i,m in [('clear',6),('clear',11),('norm',11)]]))
