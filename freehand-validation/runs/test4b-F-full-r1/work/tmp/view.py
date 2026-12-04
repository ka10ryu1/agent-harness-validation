import sys,json,glob,base64,io
from PIL import Image
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0];a=json.load(open(p));parts=[]
for pat in sys.argv[1:]:
 for f in sorted(glob.glob(pat)):
  im=Image.open(f).convert('RGB');im.thumbnail((1800,1900));buf=io.BytesIO();im.save(buf,format='JPEG',quality=87);parts +=[{'type':'input_text','text':f},{'type':'input_image','image_url':'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()}]
a['items'].append({'type':'message','role':'user','content':parts});json.dump(a,open(p,'w'),ensure_ascii=False)
