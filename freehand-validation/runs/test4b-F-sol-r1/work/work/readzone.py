from pathlib import Path
import numpy as np, cv2 as cv, sys,re,csv
regions={ '2be502e39a-1': (70,80,1590,1730), '5f4e997b4d-1':(85,0,1580,1800),'5f4e997b4d-2':(85,0,1580,1190), '6549b42deb-1':(155,130,1300,1130), '6976866b1a-1':(85,70,1580,1010),'6976866b1a-2':(85,70,1570,1350),'7a02cc0356-1':(85,70,1570,1240),'7a02cc0356-2':(85,70,1570,1240),'7a02cc0356-3':(85,70,1570,1610), '9b42ddfd8c-1':(65,40,1580,1380),'a3b3452044-1':(85,0,1580,1540),'b146ec4861-1':(100,105,1540,1260),'b8c0d709ce-1':(85,0,1580,1610), 'ba11a426e5-1':(85,70,1580,1410),'d766143820-1':(85,60,1580,1570),'fca3b6af15-1':(90,55,2260,1270),'fca3b6af15-2':(85,50,2260,730)}
def get(f):
 a=cv.imread(f'work/{f}.orig.png',cv.IMREAD_COLOR)
 if f=='6976866b1a-2': a=cv.rotate(a,cv.ROTATE_180)
 return a
if __name__=='__main__':
 for arg in sys.argv[1:]:
  f,*args=arg.split(':'); f=next(fu for fu in regions if fu.startswith(f)); ox,oy,*_=regions[f]; print('====',f)
  if args and args[0].count(',')>=3:
   x,y,X,Y,*rest=map(int,args[0].split(',')); a=get(f)[y:Y,x:X]; g=a.max(2)
   w,h=(X-x,Y-y); scale= min(2, (int(rest[0]) if rest else 125)*2/w); g=cv.resize(g,(max(2,round(w*scale)),max(4,round(h*scale))),interpolation=cv.INTER_AREA if scale<1 else cv.INTER_CUBIC)
   th=int(args[1]) if len(args)>1 else 160
   if th<0:
    b=cv.morphologyEx(g,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_RECT,(19,19))); b=b.astype('int16')-g; ink=b>-th
   else: ink=g<th
   charset=[chr(0x2800+i) if i else ' ' for i in range(256)]; H,W=g.shape;pad=np.pad(ink,((0,-H%4),(0,-W%2))); idx=pad[0::4,0::2]+2*pad[1::4,0::2]+4*pad[2::4,0::2]+8*pad[0::4,1::2]+16*pad[1::4,1::2]+32*pad[2::4,1::2]+64*pad[3::4,0::2]+128*pad[3::4,1::2]
   for i,line in enumerate(idx): print(f'{y+i*4/scale:5.0f} '+''.join(charset[j] for j in line).rstrip())
   continue
  modes=args[0].split(',') if args else ['flat11']; minc=int(args[1]) if len(args)>1 else -1
  for mode in modes:
   print('---',mode)
   offx,offy,sc=ox,oy,2.3
   if mode.startswith(('norm','clear')):offx,offy,sc=0,0,2
   p=Path(f'work/{f}.{mode}.tsv')
   if not p.exists():continue
   rows={}
   for r in csv.DictReader(p.open(),delimiter='\t',quoting=csv.QUOTE_NONE):
    if not r['text'].strip() or float(r['conf'])<minc: continue
    key=tuple(r[k] for k in ('block_num','par_num','line_num')); rows.setdefault(key,[]).append((round(int(r['left'])/sc+offx),round(int(r['top'])/sc+offy),r['text']))
   for row in sorted(rows.values(),key=lambda row:(min(y for x,y,t in row)//10,min(x for x,y,t in row))):
    print(min(y for x,y,t in row),' '.join(f'{x}:{t}' if i==0 or x-prev[0]>100 else t for i,(_,x,y,t,prev) in enumerate((i,*v,row[i-1]) for i,v in enumerate(row))))
