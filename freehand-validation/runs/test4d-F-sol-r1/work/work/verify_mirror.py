import cv2,fitz,numpy as np
for n,m in [('9de53ba1ab','d0f51cbab1'),('c882dd620b','dc26b3049a')]:
 p=fitz.open('input/'+m+'.pdf')[0]; im=cv2.imread(f'work/img/{n}.aligned.png',0); ref=cv2.imread(f'work/img/{m}.ref.png',0)
 F=200/72; print(n,'→',m)
 for block in p.get_text('dict')['blocks']:
  for l in block.get('lines',[]):
   s=''.join(t['text'] for t in l['spans']); x,y,x2,y2=map(lambda x:round(x*F),l['bbox'])
   if not (y>320 and y<1430 and (any(c.isdigit() for c in s) or s=='港南第三工場' or s=='いずみ港町倉庫')):continue
   # Compare the foreground of the printed span, not the surrounding blank cells.
   a=ref[y:y2,x:x2]; b=im[y-3:y2+3,x-3:x2+3];
   msk=(a<235).astype(np.uint8); i=cv2.matchTemplate(b,a,cv2.TM_CCOEFF_NORMED,mask=cv2.dilate(msk,np.ones((3,3),np.uint8))); v=i[np.isfinite(i)].max();
   print(f'  {s}: {v:.2f}')
