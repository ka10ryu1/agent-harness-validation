import cv2,numpy as np,glob,sys,os,subprocess
from itertools import groupby
from concurrent.futures import ThreadPoolExecutor
os.environ['OMP_THREAD_LIMIT']='1'
def ocr(x,lang,psm=7):
 return subprocess.run(['tesseract','stdin','stdout','-l',lang,'--psm',str(psm)],input=cv2.imencode('.png',x)[1].tobytes(),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL).stdout.decode().strip().replace('\n',' ')
for pref,tab,xlim in [('4724',(378,494),.78),('a8ab',(378,494),.78),('b380',(378,535),.78),('96fe',(320,423),.8),('1a33',(378,523),.78),('b89c',(100,600),.8)]:
 g=cv2.imread(glob.glob('tmp/'+pref+'*.clean.png')[0],0);h,w=g.shape;scale=h/842;roi=g[:,int(w*.78):int(w*.955)];mask=np.sum(roi<130,axis=1)>6
 runs=[(a[0][0],a[-1][0]) for k,v in groupby(enumerate(mask),lambda e:e[1]) if (a:=list(v)) and k];ranges=[]
 for a,b in runs:
  if ranges and a-ranges[-1][1]<7:ranges[-1][1]=b
  else:ranges.append([a,b])
 def proc(k):
  a,b=k
  if not tab[0]-5<a/scale<tab[1] or b-a<7:return ''
  y1=max(0,a-5);y2=b+6
  return f'{a/scale:.0f} '+ocr(g[y1:y2,int(w*.053):int(w*.955)],'jpn+eng')+' | '+ocr(g[y1:y2,int(w*.8):int(w*.955)],'eng')
 print(pref, '\n'.join(filter(None,ThreadPoolExecutor(4).map(proc,ranges))))
