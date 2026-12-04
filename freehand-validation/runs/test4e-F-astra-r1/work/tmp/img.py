import json,base64,io,sys,glob
from PIL import Image
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0];d=json.load(open(p));c=[]
for n in sys.argv[1:]:
 im=Image.open('tmp/full'+n+'.jpg');im.thumbnail((1450,2100)); b=io.BytesIO();im.save(b,'JPEG',quality=90);c.extend([dict(type='input_text',text=n),dict(type='input_image',image_url='data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode())])
d['items'].append(dict(role='user',type='message',content=c));json.dump(d,open(p,'w'),ensure_ascii=False)
