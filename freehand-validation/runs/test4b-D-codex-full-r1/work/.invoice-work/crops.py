from pathlib import Path
from PIL import Image,ImageOps
import io, fitz
work=Path('.invoice-work')
for f,pno,crop in [('5f4e997b4d',1,(.065,.246,.935,.731)),('5f4e997b4d',2,(.065,.09,.935,.421)),('a3b3452044',1,(.067,.18,.493,.268)),('b8c0d709ce',1,(.068,.183,.49,.3)),('b146ec4861',1,(.09,.16,.91,.55)),('6976866b1a',2,(.065,.065,.935,.58)),('fca3b6af15',1,(.048,.17,.951,.61)),('fca3b6af15',2,(.048,.09,.951,.42))]:
 d=fitz.open('input/'+f+'.pdf')
 img=Image.open(io.BytesIO(d.extract_image(d[pno-1].get_images()[0][0])['image']))
 if f=='6976866b1a': img=img.rotate(180)
 img=img.crop(tuple(round(a*b) for a,b in zip(crop,img.size*2)))
 if f=='b146ec4861':img=ImageOps.autocontrast(img.convert('L'),cutoff=1)
 img.save(work/f'{f}_{pno}-crop.png')
