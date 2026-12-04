from pathlib import Path
import cv2, numpy as np
for n,r in [('9de53ba1ab','d0f51cbab1'),('c882dd620b','dc26b3049a'),('4e346dccc1','4e7da3151d'),('b380323616','97d541fc04'),('48e8b34f20','36116182e6'),('96febcef4a','47284789bc'),('1a33b0281a','ea1cbae065'),('4724be9eda','d0f51cbab1'),('a8ab4eaa3e','d0f51cbab1'),('d257daec41','dc26b3049a')]:
 folder='workfiles/al/'; a=cv2.imread(folder+n+'-norm.png',0); b=cv2.imread(folder+r+'-ref.png',0)
 dr=(a<180)&(~cv2.dilate((b<215).astype('uint8'),np.ones((7,7),np.uint8)).astype(bool)); dr[:30]=0;dr[:, :20]=0;dr[:,-22:]=0;dr[-25:]=0
 xx=cv2.dilate(dr.astype('uint8'), np.ones((5,12),np.uint8)); k,lb,stats,cents=cv2.connectedComponentsWithStats(xx,8)
 print('\n',n)
 print('Extra printed/other boxes (x y w h area):', [list(map(int,s)) for s in stats[1:] if s[4]>170 and (s[2]>18 or s[3]>18)])
 cv2.imwrite(folder+n+'-diff.png',(~dr).astype('uint8')*255)
 if n=='4e346dccc1':
  im=cv2.resize(cv2.imread(f'workfiles/img/{n}.png'),None,fx=2/3,fy=2/3,interpolation=cv2.INTER_AREA)
  al=cv2.warpPerspective(im,np.load(folder+n+'-H.npy'),(1654,2339),borderValue=(255,255,255)); bl,g,re=[p.astype('int16') for p in cv2.split(al)]; q=(bl-g>30)&(bl-re>35)
  cv2.imwrite(folder+n+'-blue.png',(~q).astype('uint8')*255); k,lb,stats,cents=cv2.connectedComponentsWithStats(cv2.dilate(q.astype('uint8'),np.ones((8,12),np.uint8)),8); print('Blue:',[s.tolist() for s in stats[1:] if s[-1]>30]);
