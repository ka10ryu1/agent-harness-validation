import json,base64,sys,glob,io
from PIL import Image
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0];a=json.load(open(p));print(type(a),list(a)[:3] if isinstance(a,dict) else [m.keys() for m in a[-1:]])
