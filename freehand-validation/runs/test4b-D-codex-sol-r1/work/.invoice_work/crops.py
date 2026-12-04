from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance
p=Path('.invoice_work')
for path in sorted(p.iterdir()):
 if path.suffix not in ['.png','.jpeg'] or '-render' in path.name or '-crop' in path.name: continue
 im=Image.open(path).convert('RGB')
 if path.stem=='6976866b1a-2':
  im=im.rotate(180); im.save(p/'6976866b1a-2-rot.png')
 if path.stem=='b146ec4861-1':
  im=ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=(5,.2)); im=ImageEnhance.Contrast(im).enhance(1.45)
 if path.stem=='6549b42deb-1':
  im=im.rotate(-2.1,Image.Resampling.BICUBIC,fillcolor='white')
 x,y=im.size
 box=(.05,.02,.96,.75) if y>x else (.04,.01,.965,.66)
 im=im.crop(tuple(round(a*b) for a,b in zip(box,(x,y,x,y))))
 im.thumbnail((1600,1600))
 im.save(p/f'{path.stem}-crop.png')
