import cv2 as cv, numpy as np, sys, glob
for arg in sys.argv[1:]:
 p=glob.glob(f'work/{arg}*.orig.png')[0]; a=cv.imread(p)
 if '6976866b1a-2' in p: a=cv.rotate(a,cv.ROTATE_180)
 h,w=a.shape[:2]; b=cv.cvtColor(a,cv.COLOR_BGR2GRAY); mx=a.max(2).astype('int16'); mn=a.min(2); chrom=mx-mn
 print(f'===== {p} (width={w},height={h}), chrom p = ',np.percentile(chrom,[50,95,99,99.9,100]))
 for y in range(0,h,24):
  if y>h-100 and y<h-28: continue
  vals=[]
  for x in range(0,w,24):
   sb=b[y:y+24,x:x+24]; c=chrom[y:y+24,x:x+24]
   if (c>40).mean()>.025: vals.append('c'); continue
   v=(sb<150).mean(); v2=(sb<210).mean(); vals.append('█' if v>.32 else '@' if v>.15 else '#' if v>.06 else '+' if v2>.13 else '.' if v2>.04 else ' ')
  print(f'{y:4} '+''.join(vals).rstrip())
