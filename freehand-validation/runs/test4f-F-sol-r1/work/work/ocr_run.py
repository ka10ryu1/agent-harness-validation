import fitz,glob,pathlib,subprocess,os
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageOps
os.environ['OMP_THREAD_LIMIT']='1'
def run(f):
 n=pathlib.Path(f).stem; d=fitz.open(f); p=d[0]; x=p.get_images()[0][0]; a=d.extract_image(x); raw='work/ocr/'+n+'.'+a['ext']; pathlib.Path(raw).write_bytes(a['image']); im=Image.open(raw); print(n,im.size,flush=True); im=ImageOps.grayscale(im); g='work/ocr/'+n+'.png'; im.save(g); subprocess.run(['tesseract',g,'work/ocr/'+n,'-l','jpn+eng','--psm','6','txt','tsv'],stderr=subprocess.DEVNULL)
fs=[f for f in sorted(glob.glob('input/*')) if not pathlib.Path('work/txt/'+pathlib.Path(f).stem+'.txt').read_text().strip()]
with ThreadPoolExecutor(5) as e: list(e.map(run,fs))
