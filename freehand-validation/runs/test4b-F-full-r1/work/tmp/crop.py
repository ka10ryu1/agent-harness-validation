from PIL import Image,ImageOps, ImageFilter
import glob,sys
for s in sys.argv[1:]:
 pat,low,high=s.split(':');
 for f in glob.glob('tmp/'+pat+'*.png'):
  im=Image.open(f);im=im.crop((0,int(low),im.width,int(high)))
  if pat.startswith('b146'):im=ImageOps.autocontrast(im.convert('L'),cutoff=(0.2,0.2))
  im.save(f[:-4]+'.jpg',quality=94)
