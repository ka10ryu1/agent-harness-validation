import cv2 as cv, numpy as np, subprocess, os
from concurrent.futures import ThreadPoolExecutor
from readzone import get
os.environ['OMP_THREAD_LIMIT']='1'
boxes={
'9b_issuer':('9b42ddfd8c-1',(110,48,690,99),'rev'),
'9b_issuer_short':('9b42ddfd8c-1',(120,58,495,87),'rev'),
'9b_number':('9b42ddfd8c-1',(140,572,474,683),'flat'),
'9b_note':('9b42ddfd8c-1',(130,635,380,685),'flat'),
'5f1_site':('5f4e997b4d-1',(290,637,650,706),'flat'),
'5f1_labels':('5f4e997b4d-1',(121,535,651,704),'flat'),
'5f2_21':('5f4e997b4d-2',(840,454,1548,501),'flat'),
'5f2_23':('5f4e997b4d-2',(840,549,1548,592),'flat'),
'5f2_27':('5f4e997b4d-2',(840,647,1548,693),'flat'),
'b8_site':('b8c0d709ce-1',(310,490,672,535),'flat'),
'b8_date':('b8c0d709ce-1',(1330,360,1521,401),'flat'),
'b8_duration':('b8c0d709ce-1',(321,595,775,642),'flat'),
'a3_amount':('a3b3452044-1',(1254,921,1520,976),'flat'),
'a3_number':('a3b3452044-1',(140,476,359,512),'flat'),
'b146_site':('b146ec4861-1',(349,516,752,574),'flat'),
'b146_dates':('b146ec4861-1',(989,380,1322,568),'flat'),
'b146_rows':('b146ec4861-1',(320,695,740,981),'flat'),
'b146_q4':('b146ec4861-1',(807,875,919,914),'flat'),
'fca_mail':('fca3b6af15-1',(93,0,2000,68),'flat'),
'fca_billing':('fca3b6af15-1',(1920,310,2256,351),'flat'),
'fca_subtotal':('fca3b6af15-1',(90,1060,458,1190),'flat'),
'ba_amount':('ba11a426e5-1',(1120,816,1510,866),'flat'),
'ba_note':('ba11a426e5-1',(1190,855,1532,899),'flat'),
'd_amount':('d766143820-1',(642,484,900,527),'flat'),
'697_last':('6976866b1a-2',(1400,1293,1546,1320),'flat'),
'2be_charge':('2be502e39a-1',(130,1390,635,1425),'flat'),
}
def run(pair):
 name,(f,(x,y,X,Y),mode)=pair
 a=get(f)[y:Y,x:X].max(2)
 if mode=='rev': a=255-a
 scale=3
 for variant in (0,1,2):
  if variant:
   b=cv.morphologyEx(a,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_RECT,(31,31))); d=b.astype('float32')-a
   if variant==1: im=np.uint8(np.clip(255-d*(220/max(17,np.percentile(d,97))),0,255))
   else: im=np.uint8(np.where(d>max(12,np.percentile(d,97)*.43),0,255))
  else: im=a
  img=cv.copyMakeBorder(cv.resize(im,None,fx=scale,fy=scale,interpolation=cv.INTER_CUBIC),24,24,24,24,cv.BORDER_CONSTANT,value=255)
  cv.imwrite(f'work/crop-{name}-{variant}.png',img)
  for model,psm in (('jpn','7'),('jpn+eng','6'),('eng','7')):
   res=subprocess.run(['tesseract','stdin','stdout','-l',model,'--psm',psm],input=cv.imencode('.png',img)[1].tobytes(),capture_output=True).stdout.decode().strip().replace('\n',' / ')
   print(name,variant,model,psm,res,flush=True)
with ThreadPoolExecutor(max_workers=7) as ex: list(ex.map(run,boxes.items()))
