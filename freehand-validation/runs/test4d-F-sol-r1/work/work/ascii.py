import cv2,sys,numpy as np
for arg in sys.argv[1:]:
 f,*coords=arg.split(':'); im=cv2.imread('work/img/'+f+'.png',0); h,w=im.shape; x,y,x2,y2=map(int,coords) if coords else (0,0,w,h)
 a=im[y:y2,x:x2]; W=min(144,(a.shape[1]+1)//2); H=max(1,round(a.shape[0]/a.shape[1]*W*.5)); a=cv2.resize((a<170).astype('float32'),(2*W,4*H),interpolation=cv2.INTER_AREA); b=a>.20
 groups=b.reshape(H,4,W,2).transpose(0,2,1,3).astype('uint16'); canvas=groups@np.array([[1,8],[2,16],[4,32],[64,128]],dtype='uint16') if False else (groups*np.array([[1,8],[2,16],[4,32],[64,128]])).sum(axis=(2,3));print(arg);print('\n'.join(''.join(chr(0x2800+int(v)) for v in row).rstrip('⠀') for row in canvas))
