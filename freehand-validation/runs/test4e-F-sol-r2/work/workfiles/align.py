from pathlib import Path
import numpy as np,cv2,fitz
refs=dict(zip('1a33b0281a 4724be9eda 48e8b34f20 4e346dccc1 4e7da3151d 96febcef4a 9de53ba1ab a8ab4eaa3e b380323616 c882dd620b d257daec41'.split(),'ea1cbae065 d0f51cbab1 36116182e6 4e7da3151d 36116182e6 47284789bc d0f51cbab1 d0f51cbab1 97d541fc04 dc26b3049a dc26b3049a'.split()))
W,H=1654,2339
sift=cv2.SIFT_create(9000,contrastThreshold=.012)
cv2.setNumThreads(2)
path=Path('workfiles/al'); path.mkdir(exist_ok=True)
def read(name):
 f=f'workfiles/img/{name}.png'
 if Path(f).exists():
  im=cv2.imread(f,0); return cv2.resize(im,None,fx=2/3,fy=2/3,interpolation=cv2.INTER_AREA)
 d=fitz.open(f'input/{name}.pdf'); p=d[0].get_pixmap(matrix=fitz.Matrix(200/72,200/72),colorspace=fitz.csGRAY); return np.frombuffer(p.samples,np.uint8).reshape(p.h,p.w)
def flatten(im):
 bg=cv2.GaussianBlur(im,(0,0),15)
 return cv2.divide(im, np.maximum(bg,35),scale=230)
for name,ref in refs.items():
 a,b=map(read,(name,ref)); aa=flatten(a); bb=flatten(b)
 ka, da=sift.detectAndCompute(aa,None); kb, db=sift.detectAndCompute(bb,None)
 pairs=cv2.BFMatcher().knnMatch(da,db,k=2)
 good=[m for m,n in pairs if m.distance<.73*n.distance]; pts1,pts2=[np.array([k[getattr(m,key)].pt for m in good]) for k,key in [(ka,'queryIdx'),(kb,'trainIdx')]]
 M,ok=cv2.findHomography(pts1,pts2,cv2.USAC_MAGSAC,4.0,maxIters=20000)
 if M is None: continue
 print(name,ref,len(good),ok.sum(),np.round(M,3).tolist(),flush=True)
 np.save(path/(name+"-H.npy"),M)
 al=cv2.warpPerspective(a,M,(W,H),borderValue=255); cv2.imwrite(str(path/(name+'.png')),al)
 cv2.imwrite(str(path/(name+'-norm.png')),flatten(al))
 cv2.imwrite(str(path/(ref+'-ref.png')),b)
