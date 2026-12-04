import glob,base64,json,sys,io
from PIL import Image
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0];j=json.load(open(p));c=[]
for s in sys.argv[1:]:
 f=glob.glob('tmp/'+s+'*-000.png')[0];im=Image.open(f).convert('RGB'); im.thumbnail((1050,1600));b=io.BytesIO();im.save(b,format='JPEG',quality=90); c.extend([{'type':'input_text','text':f},{'type':'input_image','image_url':'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()}]);
j['items'].append({'type':'message','role':'user','content':c});json.dump(j,open(p,'w'))
