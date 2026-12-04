import base64,json,sys,io
from PIL import Image
p='/freehand-home/sessions/20261204-162036-23226e/transcript.json';d=json.load(open(p));print(type(d));print(list(d)[:6] if isinstance(d,dict) else d[-1].keys());
