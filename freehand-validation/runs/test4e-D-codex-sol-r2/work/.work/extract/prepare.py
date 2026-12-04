from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os, subprocess, fitz
out = Path('.work/extract')
def process(f):
    with fitz.open(f) as doc:
        page = doc[0]
        if page.get_text().strip():
            txt = subprocess.check_output(['pdftotext','-layout',str(f),'-']).decode()
            (out / (f.stem + '.txt')).write_text(txt)
        else:
            page.get_pixmap(dpi=300).save(out / (f.stem + '.png'))
            for psm in (3, 6, 11):
                with (out / (f.stem + f'.ocr{psm}.txt')).open('w') as target:
                    subprocess.run(['tesseract', str(out / (f.stem + '.png')), 'stdout', '-l','jpn+eng','--psm',str(psm)], stdout=target, stderr=subprocess.DEVNULL, check=True, env=dict(os.environ, OMP_THREAD_LIMIT='1'))
with ThreadPoolExecutor(max_workers=8) as pool:
    list(pool.map(process, sorted(Path('input').glob('*.pdf'))))
