from inspect_cells import pp,get,BOX,families
import cv2,sys,numpy as np
cv2.setNumThreads(1)
def prob(a,b):
 # Fraction of ink not covered by counterpart glyphs within 2 pixels.
 a=(a<120).astype('uint8'); b=(b<110).astype('uint8');
 if not a.any() or not b.any():return (None,None)
 k=np.ones((5,5),'uint8');r=[]
 for u,v in [(a,b),(b,a)]:r.append(round(float((u*(1-cv2.dilate(v,k))).sum()/u.sum()),2))
 return tuple(r)
pairs={'529dcd5651':'1bc169a8e3','a04af42595':'fb9d602c3f','e10f61be2a':'841e7e7917','f8e5b8e39b':'0871cf3d5f','1dd788a212':'f96c5c9047','ef0f4b1847':'7872c3af24','0915f23698':'7932862979','45b25cfee0':'716988c585','175a4841fb':'66ffa9a337'}
for n,b in pairs.items():
 fam=families.get(n,'e');a=pp(n);z=pp(b); print(n,b)
 from cells import crop
 for box in BOX[fam]:
  k=box[0]
  if k.startswith('num'):continue
  x=crop(a,box);y=crop(z,box);p=prob(x,y)
  print(k,*p,end=' | ')
 print()
