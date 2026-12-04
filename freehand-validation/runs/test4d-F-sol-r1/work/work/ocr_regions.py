from pathlib import Path
import cv2,numpy as np,subprocess,os
from concurrent.futures import ThreadPoolExecutor
E={'issuer':(1150,170,1535,237),'billing_date':(1275,330,1538,420),'customer':(335,441,529,489),'contract':(1060,441,1390,489),'site':(334,496,600,544),'period':(335,604,819,661),'month':(1065,602,1390,660),'usage':(414,823,657,885),'billed':(1125,823,1478,888),'labels':(119,1049,580,1554),'amounts':(1400,1049,1535,1554),'calc':(850,1049,1160,1554)}
W={'issuer':(1080,198,1542,246),'billing_date':(1202,339,1538,390),'customer':(140,470,356,520),'site':(140,570,670,618),'period':(885,698,1400,749),'month':(835,565,1200,621),'usage':(525,920,725,974),'billed':(1190,916,1450,983),'labels':(125,1111,488,1374),'amounts':(1400,1111,1535,1374)}
V={'issuer':(111,99,415,157),'billing_date':(1242,258,1537,313),'customer':(395,405,686,461),'site':(395,467,727,526),'month':(394,528,735,593),'metering':(394,593,735,652),'period':(394,655,1000,721),'usage':(394,719,630,782),'labels':(126,896,560,1165),'amounts':(1400,896,1535,1165)}
ids={'1a33b0281a':E,'4724be9eda':E,'48e8b34f20':W,'4e346dccc1':W,'4e7da3151d':W,'96febcef4a':V,'9de53ba1ab':E,'a8ab4eaa3e':E,'b380323616':E,'c882dd620b':W,'d257daec41':W}
O=Path('work/regions');O.mkdir(exist_ok=True)
cv2.setNumThreads(1)
def run(t):
 n,a,field,xy,variant=t;x,y,x2,y2=xy
 b=a[y:y2,x:x2].copy(); 
 if variant=='clean':
  _,bw=cv2.threshold(b,172,255,cv2.THRESH_BINARY_INV)
  hor=cv2.morphologyEx(bw,cv2.MORPH_OPEN,np.ones((1,34),np.uint8));ver=cv2.morphologyEx(bw,cv2.MORPH_OPEN,np.ones((33,1),np.uint8))
  b[cv2.dilate(hor|ver,np.ones((3,3),np.uint8))>0]=255
  if n=='4e346dccc1': b=cv2.normalize(b,None,0,255,cv2.NORM_MINMAX)
 if n=='9de53ba1ab' and field=='usage': b=cv2.medianBlur(b,3)
 b=cv2.copyMakeBorder(cv2.resize(b,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC),16,16,16,16,cv2.BORDER_CONSTANT,value=255)
 path=O/f'{n}.{field}.{variant}.png';cv2.imwrite(str(path),b)
 psm='6' if field in ['labels','amounts','calc'] else '7'
 langs='eng' if field in ['customer','contract','amounts'] else ('jpn' if variant=='raw' else 'jpn+eng')
 s=subprocess.run(['tesseract',str(path),'stdout','-l',langs,'--psm',psm],capture_output=True,env=dict(os.environ,OMP_THREAD_LIMIT='1')).stdout.decode().strip()
 path.with_suffix('.txt').write_text(s)
tasks=[]
for n,d in ids.items():
 a=cv2.imread(f'work/img/{n}.aligned.png',0)
 for field,xy in d.items():
  if n=='1a33b0281a' and field in ('billing_date','billed','usage'): pass
  if field=='billing_date' and d is E: xy=(1340,362,1535,411)
  if field=='billing_date' and d is W: xy=(1195,340,1535,388)
  if field=='calc':xy=(840,1050,1164,1520)
  for variant in ['clean','raw']:
   tasks.append((n,a,field,xy,variant))
with ThreadPoolExecutor(8) as ex:list(ex.map(run,tasks))
