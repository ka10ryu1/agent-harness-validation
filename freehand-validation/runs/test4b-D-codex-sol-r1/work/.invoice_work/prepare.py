from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import fitz

root = Path('.invoice_work')
jobs = []
for path in sorted(Path('input').glob('*.pdf')):
    with fitz.open(path) as pdf:
        for page in pdf:
            prefix = root / f'{path.stem}-{page.number + 1}'
            if page.get_images():
                data = pdf.extract_image(page.get_images()[0][0])
                image = prefix.with_suffix('.' + data['ext'])
                image.write_bytes(data['image'])
                jobs.append((image, prefix))
            else:
                page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False).save(str(prefix) + '-render.png')

def run(job):
    image, prefix = job
    subprocess.run(['tesseract', str(image), str(prefix), '-l', 'jpn+eng', '--psm', '11', 'txt', 'tsv'], check=True, env={**os.environ, 'OMP_THREAD_LIMIT': '1'}, capture_output=True)
    print(prefix, flush=True)

with ThreadPoolExecutor(max_workers=6) as executor:
    list(executor.map(run, jobs))
