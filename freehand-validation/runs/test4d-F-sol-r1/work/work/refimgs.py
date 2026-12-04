import fitz,cv2,numpy as np
from pathlib import Path
for f in Path('input').glob('*.pdf'):
 p=fitz.open(f)[0]
 if not p.get_text().strip():continue
 px=p.get_pixmap(dpi=200,alpha=False,colorspace=fitz.csGRAY)
 im=np.frombuffer(px.samples,np.uint8).reshape(px.height,px.width)
 cv2.imwrite(f'work/img/{f.stem}.ref.png',im)
