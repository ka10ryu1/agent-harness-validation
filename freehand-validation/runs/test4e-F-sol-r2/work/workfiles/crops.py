from pathlib import Path
import cv2, numpy as np
p=Path('workfiles/crops');p.mkdir(exist_ok=True)
E={'issuer':(1160,180,1540,220),'date':(1270,369,1540,400),'customer':(335,443,540,479),'contract':(1067,443,1260,479),'site':(336,501,590,531),'period':(333,610,795,644),'month':(1069,610,1290,644),'usage':(420,826,710,888),'amount':(1190,822,1475,888)}
W={'issuer':(1160,209,1541,243),'date':(1240,344,1540,377),'customer':(145,473,360,510),'site':(140,575,540,614),'month':(848,577,1110,614),'period':(895,705,1330,739),'usage':(536,918,695,981),'amount':(1235,919,1490,981),'meter':(300,760,403,791),'prev':(885,760,980,791),'reg':(1260,307,1541,330)}
B={'issuer':(108,109,356,152),'date':(1240,265,1540,304),'customer':(397,409,565,447),'site':(397,469,645,507),'month':(396,533,565,573),'period':(396,658,949,697),'usage':(396,721,502,760),'amount':(1400,1119,1530,1156)}
for ids,typ in [('1a33b0281a 4724be9eda 9de53ba1ab a8ab4eaa3e b380323616',E),('48e8b34f20 4e346dccc1 4e7da3151d c882dd620b d257daec41',W),('96febcef4a',B)]:
 for n in ids.split():
  coords=typ.copy()
  if typ==E:
   starts=[1050,1101,1152,1203,1255,1306,1357,1408] if n=='b380323616' else [1050,1101,1152,1203,1255,1306,1357]
   coords.update({f'l{i}':(120,y,625,y+34) for i,y in enumerate(starts,1)});coords.update({f'a{i}':(1420,y,1530,y+34) for i,y in enumerate(starts,1)})
   if n=='9de53ba1ab': coords['reg']=(1275,281,1543,308)
   if n in ('4724be9eda','a8ab4eaa3e'): coords['formula1']=(785,1051,1192,1086)
  if typ==W:
   coords.update({f'l{i}':(123,y,414,y+33) for i,y in enumerate([1115,1166,1217,1268,1320],1)})
   coords.update({f'a{i}':(1439,y,1532,y+33) for i,y in enumerate([1115,1166,1217,1268,1320],1)})
  if typ==B: coords.update({f'a{i}':(1433,y,1530,y+39) for i,y in enumerate([897,952,1007,1063,1119],1)})
  im=cv2.imread(f'workfiles/al/{n}.png',0)
  local=cv2.imread(f'workfiles/al/{n}-norm.png',0)
  for field,(x1,y1,x2,y2) in coords.items():
   r=im[y1:y2,x1:x2]; norm=local[y1:y2,x1:x2]
   for k,a in [('norm',norm),('raw',r)]:
    cv2.imwrite(str(p/f'{n}_{field}_{k}.png'),cv2.copyMakeBorder(cv2.resize(a,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC),16,16,18,18,cv2.BORDER_CONSTANT,value=255))
