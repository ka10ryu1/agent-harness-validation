import fitz,cv2,numpy as np
from pathlib import Path
from collections import Counter
for path in sorted(Path('input').glob('*.pdf')):
 with fitz.open(path) as doc:
  p=doc[0]
  if p.get_text().strip():continue
  x=p.get_images()[0][0]; a=cv2.imdecode(np.frombuffer(doc.extract_image(x)['image'],np.uint8),cv2.IMREAD_COLOR)
  h,w=a.shape[:2]; n=path.stem
  gray=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY); edges=cv2.Canny(gray,70,170); lines=cv2.HoughLinesP(edges,1,np.pi/1800,80,minLineLength=w*.19,maxLineGap=35)
  sl=[]
  if lines is not None:
   for x1,y1,x2,y2 in lines[:,0]:
    z=np.degrees(np.arctan2(y2-y1,x2-x1));
    if abs(z)<12: sl.append(z)
  deg=np.median(sl) if sl else 0
  if abs(deg)>0.09:
   a=cv2.warpAffine(a,cv2.getRotationMatrix2D((w/2,h/2),deg,1),(w,h),borderValue=(255,255,255))
  cv2.imwrite(f'work/img/{n}.native.png',a)
  b,g,r=a.transpose(2,0,1).astype(np.int16)
  chroma=np.maximum(np.maximum(b,g),r)-np.minimum(np.minimum(b,g),r)
  sat=(chroma>45)&(np.minimum(np.minimum(b,g),r)<190)
  red=(r-g>28)&(r-b>25)&(g<190); blue=(b-r>35)&(r<180); green=(g-r>30)&(r<180)
  coords=[]
  for m in (red,blue,green):
   dil=cv2.dilate(m.astype('uint8'),np.ones((11,15),np.uint8)); _,_,boxes,_=cv2.connectedComponentsWithStats(dil)
   coords.append([tuple(map(int,t)) for t in boxes[1:] if t[-1]>160])
  gray=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY)
  bw=(gray<175).astype(np.uint8)*255
  hor=cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((1,max(35,w//24)), np.uint8)); ver=cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((max(35,w//30),1), np.uint8))
  mask=cv2.dilate(hor|ver, np.ones((3,3),np.uint8));
  # Remove just the long table strokes and chromatic markings for OCR; keep originals separately.
  clean=gray.copy();clean[(mask>0)|sat]=255
  cv2.imwrite(f'work/img/{n}.clean.png',clean)
  cv2.imwrite(f'work/img/{n}.binary.png',255-(bw&~mask&~(sat.astype('uint8')*255)))
  print(n,w,h,round(deg,2),len(sl),'chromatic',int(sat.sum()),str(coords)[:1400])
