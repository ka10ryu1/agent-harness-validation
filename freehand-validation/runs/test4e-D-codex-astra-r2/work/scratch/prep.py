from pathlib import Path
import subprocess,fitz
from PIL import Image
from io import BytesIO
for f in sorted(Path('input').glob('*')):
 d=fitz.open(f); p=d[0]
 if p.get_text():
  subprocess.run(['pdftotext','-layout',str(f),'scratch/'+f.stem+'.txt'],check=True)
 else:
  img=d.extract_image(p.get_images()[0][0]); im=Image.open(BytesIO(img['image']))
  print(f.stem, im.size); im.thumbnail((1250,1600)); im.convert('RGB').save('scratch/'+f.stem+'.jpg',quality=90)
