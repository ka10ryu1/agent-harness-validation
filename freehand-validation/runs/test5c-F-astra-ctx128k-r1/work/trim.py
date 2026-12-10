import json,glob
p=glob.glob('/freehand-home/sessions/*/transcript.json')[0]; x=json.load(open(p));x['items']=[i for i in x['items'] if i.get('role')=='user'];json.dump(x,open(p,'w'))
