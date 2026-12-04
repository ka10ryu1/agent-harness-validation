import cv2 as cv, numpy as np, os, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
os.environ['OMP_THREAD_LIMIT']='1'
regions={
'2be502e39a-1': (70,80,1590,1730), '5f4e997b4d-1':(85,0,1580,1800),'5f4e997b4d-2':(85,0,1580,1190), '6549b42deb-1':(155,130,1300,1130),
'6976866b1a-1':(85,70,1580,1010),'6976866b1a-2':(85,70,1570,1350),'7a02cc0356-1':(85,70,1570,1240),'7a02cc0356-2':(85,70,1570,1240),'7a02cc0356-3':(85,70,1570,1610),
'9b42ddfd8c-1':(65,40,1580,1380),'a3b3452044-1':(85,0,1580,1540),'b146ec4861-1':(100,105,1540,1260),'b8c0d709ce-1':(85,0,1580,1610),
'ba11a426e5-1':(85,70,1580,1410),'d766143820-1':(85,60,1580,1570),'fca3b6af15-1':(90,55,2260,1270),'fca3b6af15-2':(85,50,2260,730)}
ker=lambda x,y: cv.getStructuringElement(cv.MORPH_RECT,(x,y))
def run(f):
 im=cv.imread(f'work/{f}.orig.png')
 if f=='6976866b1a-2':im=cv.rotate(im,cv.ROTATE_180)
 x0,y0,x1,y1=regions[f]; a=im[y0:y1,x0:x1].max(2)
 # Estimate a local background, amplify ink, suppress grid rules without erasing characters.
 b=cv.morphologyEx(a,cv.MORPH_CLOSE,ker(25,25))
 d=(b.astype('float32')-a); d=cv.GaussianBlur(d,(3,3),.55)
 h=cv.morphologyEx(d,cv.MORPH_OPEN,ker(90,1)); v=cv.morphologyEx(d,cv.MORPH_OPEN,ker(1,93)); lin=np.maximum(h,v)
 d=np.maximum(0,d-(lin*.9));
 p99=np.percentile(d,98); cutoff=max(14,min(54,p99*.36)); print(f,p99,cutoff,flush=True)
 choices={'flat':np.uint8(np.clip(255-d*(225/max(24,p99)),0,255)), 'bw':np.uint8(np.where(d>cutoff,0,255))}
 for k,img in choices.items():
  img=cv.resize(img,None,fx=2.3,fy=2.3,interpolation=cv.INTER_CUBIC)
  cv.imwrite(f'work/{f}.{k}.png',img)
  for m in (6,11):
   subprocess.run(['tesseract',f'work/{f}.{k}.png',f'work/{f}.{k}{m}','-l','jpn+eng','--psm',str(m),'tsv','txt'],stderr=subprocess.DEVNULL,check=True)
with ThreadPoolExecutor(max_workers=7) as ex:list(ex.map(run,regions))
