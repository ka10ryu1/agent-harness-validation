from PIL import Image
import json,glob,base64,sys,io,fitz
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0];j=json.load(open(p));c=[]
for name in sys.argv[1:]:
 a=name.split(':'); imf=glob.glob('work/'+a[0]+'*.png');
 if imf: im=Image.open(sorted(imf)[int(a[3])-1 if len(a)>3 else 0]).convert('RGB')
 else:
  d=fitz.open(glob.glob('input/'+a[0]+'*.pdf')[0]);pm=d[0].get_pixmap(matrix=fitz.Matrix(2.6,2.6));im=Image.frombytes('RGB',(pm.width,pm.height),pm.samples)
 if len(a)>1 and a[1]: im=im.rotate(int(a[1]),expand=True)
 if len(a)>2 and a[2]: im=im.crop(tuple(map(int,a[2].split(','))))
 im.thumbnail((1250,1620));b=io.BytesIO();im.save(b,'JPEG',quality=85);c += [{'type':'input_text','text':name},{'type':'input_image','image_url':'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()}]
j['items'].append({'type':'message','role':'user','content':c});json.dump(j,open(p,'w'),ensure_ascii=False)
