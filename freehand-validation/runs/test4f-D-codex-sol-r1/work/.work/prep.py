from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import cv2
import fitz
import numpy as np
from PIL import Image, ImageDraw, ImageOps

base=Path('.work')
pc=base/'clean'
pc.mkdir(exist_ok=True)
pt=base/'v'
pt.mkdir(exist_ok=True)
photos={'0915f23698','45b25cfee0'}
fax={'a04af42595','e10f61be2a','529dcd5651'}
water={'175a4841fb','31f4a638fa','4a33ba489f','529dcd5651','aa1a166dc7'}
waste={'42cdaf370d','f8e5b8e39b'}

def extract(path):
    n=path.stem
    d=fitz.open(Path('input')/(n+'.pdf'))
    data=d.extract_image(d[0].get_images()[0][0])['image']
    image=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
    if n in photos:
        gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
        _, light=cv2.threshold(gray,135,255,cv2.THRESH_BINARY)
        contours,_=cv2.findContours(light,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        biggest=max(contours,key=cv2.contourArea)
        corners=cv2.approxPolyDP(biggest,0.02*cv2.arcLength(biggest,True),True).reshape(-1,2)
        assert len(corners)==4,(n,corners)
        ordered=np.float32([min(corners,key=sum),max(corners,key=lambda p:p[0]-p[1]),max(corners,key=sum),min(corners,key=lambda p:p[0]-p[1])])
        transform=cv2.getPerspectiveTransform(ordered,np.float32([[0,0],[1653,0],[1653,2338],[0,2338]]))
        image=cv2.warpPerspective(image,transform,(1654,2339))
    image=cv2.resize(image,(1654,2339),interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(str(pt/f'{n}.png'),image)
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    if n in fax:
        _, black=cv2.threshold(gray,170,255,cv2.THRESH_BINARY_INV)
    else:
        black=cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,41,17)
    horiz=cv2.morphologyEx(black,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(57,1)))
    vert=cv2.morphologyEx(black,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(1,40)))
    binary=cv2.bitwise_not(cv2.subtract(black,cv2.bitwise_or(horiz,vert)))
    binary=cv2.resize(binary,(0,0),fx=1.6,fy=1.6,interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(str(pc/f'{n}.png'),binary)
    for psm in (6,11):
        subprocess.run(['tesseract',str(pc/f'{n}.png'),str(pc/f'{n}-{psm}'),'-l','jpn+eng','--psm',str(psm)],stderr=subprocess.DEVNULL,check=True)

if __name__=='__main__':
    import os
    os.environ['OMP_THREAD_LIMIT']='1'
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(extract,sorted((base/'img').glob('*.png'))))
