import fitz,cv2,numpy as np,glob,os
for f in glob.glob('input/6895*'):
 d=fitz.open(f)
 if d[0].get_text():continue
 for i,p in enumerate(d):
  im=cv2.imdecode(np.frombuffer(d.extract_image(p.get_images()[0][0])['image'],np.uint8),0)
  if im.shape[1]>im.shape[0]:im=cv2.rotate(im,cv2.ROTATE_90_COUNTERCLOCKWISE)
  if im.shape[1]<1000:im=cv2.resize(im,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
  # estimate table skew and remove long rules
  ed=cv2.Canny(im,50,150);ls=cv2.HoughLinesP(ed,1,np.pi/1800,125,minLineLength=250,maxLineGap=10);angs=[np.arctan2(y2-y1,x2-x1)*180/np.pi for [[x1,y1,x2,y2]] in ls];a=np.nan_to_num(np.median([v for v in angs if abs(v)<12]));im=cv2.warpAffine(im,cv2.getRotationMatrix2D((im.shape[1]/2,im.shape[0]/2),a,1),im.shape[::-1],borderValue=255)
  _,bin=cv2.threshold(im,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU);mask=cv2.bitwise_or(cv2.morphologyEx(bin,cv2.MORPH_OPEN,np.ones((1,60),np.uint8)),cv2.morphologyEx(bin,cv2.MORPH_OPEN,np.ones((45,1),np.uint8)));im[cv2.dilate(mask,np.ones((3,3),np.uint8))>0]=255
  cv2.imwrite('work/aud'+f[6:10]+str(i)+'.png',im)
