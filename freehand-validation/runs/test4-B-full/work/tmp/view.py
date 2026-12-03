import sys,io,json,base64,glob
from PIL import Image
f=glob.glob('/freehand-home/sessions/*/transcript.json')[0];j=json.load(open(f)); parts=[]
for pref in sys.argv[1:]:
 for path in sorted(glob.glob('tmp/'+pref+'*.jpg')):
  a=Image.open(path);buf=io.BytesIO();a.save(buf,format='JPEG',quality=90);parts.extend([{'type':'input_text','text':path},{'type':'input_image','image_url':'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode()}])
j['items'].append({'type':'message','role':'user','content':parts});json.dump(j,open(f,'w'))
