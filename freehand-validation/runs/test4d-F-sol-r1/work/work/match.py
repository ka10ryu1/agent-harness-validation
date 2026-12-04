import cv2,numpy as np
pairs={'1a33b0281a':'ea1cbae065','4724be9eda':'d0f51cbab1','48e8b34f20':'36116182e6','4e346dccc1':'4e7da3151d','4e7da3151d':'36116182e6','96febcef4a':'47284789bc','9de53ba1ab':'d0f51cbab1','a8ab4eaa3e':'5ae7507fd0','b380323616':'97d541fc04','c882dd620b':'dc26b3049a','d257daec41':'f4e4f1c537'}
s=cv2.SIFT_create(nfeatures=8000,contrastThreshold=.025)
for n,m in pairs.items():
 target=cv2.imread(f'work/img/{m}.'+('native' if m=='4e7da3151d' else 'ref')+'.png',0); sample=cv2.imread(f'work/img/{n}.native.png',0); assert target is not None
 k1,d1=s.detectAndCompute(sample,None);k2,d2=s.detectAndCompute(target,None)
 matches=cv2.BFMatcher().knnMatch(d1,d2,k=2); good=[(k1[a.queryIdx].pt,k2[a.trainIdx].pt) for a,b in matches if a.distance<.77*b.distance]; x,y=np.array(good,dtype=np.float32).transpose(1,0,2)
 M,st=cv2.findHomography(x,y,cv2.RANSAC,4.0); print(n,m,len(good),int(st.sum()),np.round(M,4).tolist())
 h,w=target.shape; sample=cv2.warpPerspective(sample,M,(w,h),borderValue=255)
 cv2.imwrite(f'work/img/{n}.aligned.png',sample)
 # Group substantial disagreements with the reference, omitting ordinary small perturbations.
 r=(target<140).astype(np.uint8); q=(sample<155).astype(np.uint8); overlap=cv2.dilate(r,np.ones((9,9),np.uint8)); d=q & ~overlap
 d[:35]=0; d[-35:]=0;d[:,:40]=0; d[:,-40:]=0
 c,l,boxes,_=cv2.connectedComponentsWithStats(cv2.dilate(d,np.ones((9,18),np.uint8)))
 print('   large-residual:',sorted([tuple(t) + (int(d[l==i].sum()),) for i,t in enumerate(boxes) if i and t[-1]>800],key=lambda v:v[1])[:35]);cv2.imwrite(f'work/img/{n}.diff.png',255-d*255)
