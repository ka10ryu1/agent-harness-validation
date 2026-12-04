import fitz,glob,os,io
from PIL import Image,ImageDraw
imgs=[]
for f in sorted(glob.glob('input/*')):
 d=fitz.open(f);p=d[0]; n=f[6:-4]; print(n,len(d),len(p.get_images()),len(p.get_text()),len(p.get_drawings()), len(list(p.annots() or [])))
 pix=p.get_pixmap(matrix=fitz.Matrix(1.65,1.65)); im=Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB'); im.save('tmp/'+n+'.jpg',quality=89)
 if not p.get_text().strip():
  imgs.append(n)
open('tmp/scans','w').write('\n'.join(imgs)+'\n')
