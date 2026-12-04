import sys,cv2,numpy as np
for row in sys.argv[1:]:
 name,field,*rest=row.split(',')
 f=f'workfiles/crops/{name}_{field}_norm.png'
 if len(rest)>=4:
  x,y,w,h=map(int,rest[:4]); im=cv2.imread('workfiles/al/'+name+'-norm.png',0)[y:y+h,x:x+w]
  ref=cv2.imread('workfiles/al/'+rest[4]+'-ref.png',0)[y:y+h,x:x+w] if len(rest)==5 else None
 else:
  im=cv2.imread(f,0)[16:-16,18:-18]; im=cv2.resize(im,None,fx=1/3,fy=1/3,interpolation=cv2.INTER_AREA);ref=None
 print(name,field)
 for r in (im,ref):
  if r is None: continue
  a=r<(190 if r is im else 210)
  h,w=a.shape
  a=np.pad(a,((0,(-h)%4),(0,(-w)%2))); bases=np.array([[1,8],[2,16],[4,32],[64,128]])
  arr=(a.reshape(a.shape[0]//4,4,a.shape[1]//2,2)*bases[None,:,None,:]).sum((1,3)); print('\n'.join(''.join(chr(0x2800+c) for c in line).rstrip(chr(0x2800)) for line in arr))
