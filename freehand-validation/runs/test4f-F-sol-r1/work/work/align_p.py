from pathlib import Path
import cv2,fitz,numpy as np
cv2.setNumThreads(1)
refs={'e':['07880c6641','2303c17236','4b7d07a743','002ad431a3','7872c3af24','841e7e7917','143b23c694','08a88cd818','8ecd62d63f','22a8aa989a','0f9b0ebbcc','f2d68c83a2','4c915813b0','1598472b9c','3d3d0197ef'], 'w':['941b577df3','107bc37993','7aca0d430e','3cee58af1d'],'a':['1bc169a8e3','66ffa9a337'],'c':['06ffdc713d','0871cf3d5f','b79afb17d0'],'g':['ab1970c3e6','cac43f0555','1e3fcf5e53']}
refs["e"]=["f2d68c83a2","4b7d07a743","08a88cd818"]
families={**dict.fromkeys('31f4a638fa 4a33ba489f aa1a166dc7'.split(),'w'),**dict.fromkeys('175a4841fb 529dcd5651'.split(),'a'), '42cdaf370d':'g','f8e5b8e39b':'c'}
size=(1654,2339)
sift=cv2.SIFT_create(nfeatures=5000,contrastThreshold=.025)
matcher=cv2.BFMatcher()
def feat(im):
 k,d=sift.detectAndCompute(im,None);return np.float32([p.pt for p in k]),d
r={}
for typ,ns in refs.items():
 for n in ns:
  with fitz.open('input/'+n+'.pdf') as d:
   p=d[0]; pix=p.get_pixmap(matrix=fitz.Matrix(size[0]/p.rect.width,size[1]/p.rect.height),colorspace=fitz.csGRAY,alpha=False)
   im=np.frombuffer(pix.samples,'uint8').reshape(pix.height,pix.width)[:size[1],:size[0]].copy()
   r[n]=feat(im)
for path in sorted(Path('work/ocr').glob('*.png')):
 n=path.stem;
 if n not in ['0915f23698','45b25cfee0']: continue
 im=cv2.imread(str(path),0); co,de=feat(im); best=None
 for ref in refs[families.get(n,'e')]:
  cr,dr=r[ref]; pairs=matcher.knnMatch(de,dr,2); sel=[m for m,b in pairs if m.distance<.78*b.distance]; a=np.array([co[m.queryIdx] for m in sel]); b=np.array([cr[m.trainIdx] for m in sel]); mat,mask=cv2.findHomography(a,b,cv2.USAC_MAGSAC,3); cnt=mask.sum() if mask is not None else 0
  if best is None or cnt>best[0]: best=cnt,mat,ref
 cnt,mat,ref=best
 print(n,families.get(n,'e'),cnt,ref,mat.round(3).tolist(),flush=True)
 cv2.imwrite('work/aligned/'+n+'.png',cv2.warpPerspective(im,mat,size,borderValue=255))
 if path.with_suffix('.jpeg').exists():
  clr=cv2.imread(str(path.with_suffix('.jpeg')))
 else: clr=cv2.imread(str(path));
 cv2.imwrite('work/aligned/'+n+'.color.png',cv2.warpPerspective(clr,mat,size,borderValue=(255,255,255)))
