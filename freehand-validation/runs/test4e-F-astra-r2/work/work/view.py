import glob,json,base64,sys,io
from PIL import Image,ImageOps
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0]; d=json.load(open(p)); parts=[]
for pref in sys.argv[1:]:
 f=glob.glob('work/'+pref+'*.png')[0]; im=Image.open(f).convert('L'); im.thumbnail((1410,1998));buf=io.BytesIO();im.save(buf,format='JPEG',quality=84);parts.extend([{'type':'input_text','text':f},{'type':'input_image','image_url':'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()}]);
d['items'].append({'type':'message','role':'user','content':parts});json.dump(d,open(p,'w'))
