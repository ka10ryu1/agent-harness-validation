import sys,json,glob,base64,io,fitz
from PIL import Image
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0]; a=json.load(open(p));parts=[]
for s in sys.argv[1:]:
 f=glob.glob('input/'+s.split(':')[0]+'*')[0];pg=int(s.split(':')[1]) if ':' in s else 1;d=fitz.open(f);pp=d[pg-1];im=Image.open(io.BytesIO(d.extract_image(pp.get_images()[0][0])['image'])).convert('RGB');
 if im.width>im.height and '5c9' in f: im=im.rotate(90,expand=True)
 im.thumbnail((1350,1850));b=io.BytesIO();im.save(b,format='JPEG',quality=88);parts += [dict(type='input_text',text=f+' p'+str(pg)),dict(type='input_image',image_url='data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode())]
a['items']=[i for i in a['items'] if not(i.get('role')=='user' and any(j.get('type')=='input_image' for j in i.get('content',[])))];a['items'].append(dict(type='message',role='user',content=parts));json.dump(a,open(p,'w'))
