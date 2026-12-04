import fitz, glob,io
from PIL import Image
from pathlib import Path
for f in sorted(glob.glob('input/*')):
 d=fitz.open(f)
 for i,p in enumerate(d):
  if not p.get_images():continue
  pix=p.get_pixmap(matrix=fitz.Matrix(2,2)); a=Image.frombytes('RGB',[pix.width,pix.height],pix.samples);a.save('tmp/'+Path(f).stem+'_'+str(i+1)+'.jpg',quality=92)
