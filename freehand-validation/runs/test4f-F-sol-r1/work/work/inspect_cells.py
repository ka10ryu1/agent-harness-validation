import cv2,numpy as np,fitz,sys,os,shlex
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from cells import BOX,families,crop,sx,sy
from subprocess import run

def pp(n):
 p=Path(f'work/aligned/{n}.png');
 if p.exists():return cv2.imread(str(p),0)
 with fitz.open('input/'+n+'.pdf') as d:
  p=d[0];pix=p.get_pixmap(matrix=fitz.Matrix(sx,sy), colorspace=fitz.csGRAY);return np.frombuffer(pix.samples,'uint8').reshape(pix.height,pix.width)[:2339,:1654].copy()

def get(n,k):
 if ',' in k:return crop(pp(n),('q',*map(float,k.split(','))))
 return crop(pp(n),next(v for v in BOX[families.get(n,'e')] if v[0]==k))

def char(im,xscale=1,asc=True):
 if xscale!=1:im=cv2.resize(im,None,fx=xscale,fy=xscale,interpolation=cv2.INTER_AREA)
 nz=np.nonzero(im<130)
 if len(nz[0]):im=im[max(0,min(nz[0])-1):max(nz[0])+2,max(0,min(nz[1])-1):max(nz[1])+2]
 for row in im[::2]:print(''.join('█' if x<85 else '▓' if x<130 else '░' if x<180 else ' ' for x in row))

def recog(p):
 n,key,mode=p;a=get(n,key); ts=[]
 k=np.ones((max(2,round(.62*a.shape[0])),1),np.uint8); bg=cv2.morphologyEx(255-a,cv2.MORPH_OPEN,k); gs=a.copy();gs[bg>140]=255
 gs=gs[:, (gs<150).sum(axis=0)<a.shape[0]*.65]
 if gs.size<1:return n,key,[]
 for threshold in [90,135,180,202]:
  m=np.where(gs>threshold,255,0).astype('uint8');m=cv2.resize(m,None,fx=2,fy=2,interpolation=cv2.INTER_LINEAR);m=cv2.copyMakeBorder(m,20,20,26,26,cv2.BORDER_CONSTANT,value=255)
  args=['tesseract','stdin','stdout','--psm','7','--dpi','300','-l', 'eng' if mode=='n' else 'jpn+eng']+(['-c','tessedit_char_whitelist=0123456789+-,./'] if mode=='n' else [])
  o=run(args,input=cv2.imencode('.png',m)[1].tobytes(),capture_output=True).stdout.decode().strip()
  ts.append(o)
 return n,key,ts

if __name__=='__main__':
 if sys.argv[1]=='ascii':
  for n in sys.argv[3:]:
   print(n,sys.argv[2]);char(get(n,sys.argv[2]))
 else:
  tasks=[]
  for s in sys.argv[1:]:
   n,*ks=s.split(':');tasks.extend((n,k.lstrip('#'),'n' if k.startswith('#') else 'j') for k in ks)
  with ThreadPoolExecutor(5) as e:
   for r in e.map(recog,tasks):print(*r,flush=True)
