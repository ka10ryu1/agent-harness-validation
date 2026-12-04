import cv2,glob,numpy as np,os,math
cv2.setNumThreads(1)
for f in glob.glob('tmp/*-000.jpg'):
 g=cv2.imread(f,0); h,w=g.shape; m=cv2.threshold(g,130,255,cv2.THRESH_BINARY_INV)[1];ls=cv2.HoughLinesP(m,1,np.pi/1800,100,minLineLength=w//5,maxLineGap=10); ang=np.median([np.degrees(np.arctan2(y2-y1,x2-x1)) for x1,y1,x2,y2 in ls[:,0] if abs(y2-y1)<abs(x2-x1)/8]);g=cv2.warpAffine(g,cv2.getRotationMatrix2D((w/2,h/2),ang,1),(w,h),borderValue=255);b=(g<130).astype('uint8');
 for k in [(40,1),(1,40)]:
  lines=cv2.morphologyEx(b,cv2.MORPH_OPEN,np.ones(k,np.uint8));g[cv2.dilate(lines,np.ones((3,3),np.uint8))>0]=255
 g[g>170]=255; cv2.imwrite(f.replace('-000.jpg','.clean.png'),g)
