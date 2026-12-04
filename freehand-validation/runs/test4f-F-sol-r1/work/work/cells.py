from pathlib import Path
import cv2, numpy as np, os, subprocess,json,csv
from concurrent.futures import ThreadPoolExecutor
os.environ['OMP_THREAD_LIMIT']='1'

def col(a,b,y,keys,d=18.38,h=13): return [(key,a,y+i*d,b,y+i*d+h) for i,key in enumerate(keys)]
def one(k,x,y,x2,y2):return (k,x,y,x2,y2)
def ee():
 r=[one('issuer',400,65,557,81),one('bill',445,131,556,145),one('customer',117,159,260,173),one('contract',380,159,536,173),one('site',117,179,283,193),one('period',117,218,297,233),one('month',379,218,540,233),one('usage',126,293,275,322),one('amount',410,293,552,322),one('plan',381,179,540,193)]
 keys=[f'd{i}' for i in range(7)];r+=col(44,160,378,keys)+col(306,436,378,['q'+k[1:] for k in keys])+col(484,554,378,['a'+k[1:] for k in keys]);
 for y in [518,536,554,560,576,591]:r.append((f'num{y}',40,y,290,y+16))
 return r
def ww():
 r=[one('issuer',393,73,557,89),one('bill',439,123,557,137),one('customer',47,170,210,186),one('site',47,206,218,222),one('period',256,252,536,266),one('month',301,206,481,222),one('usage',130,327,276,354),one('amount',402,327,553,354)]
 r+=col(44,164,400,['d'+str(i) for i in range(5)])+col(488,555,400,['a'+str(i) for i in range(5)]);r+=[one('num',39,523,309,537),one('old',39,539,309,554)];return r

def aa():
 r=[one('issuer',39,38,300,54),one('bill',441,94,556,108),one('customer',137,146,380,160),one('site',137,169,380,183),one('month',137,191,380,206),one('period',137,237,380,251),one('usage',137,259,380,274),one('num',39,449,290,462)]
 keys=range(5);r+=col(44,160,323,['d'+str(i) for i in keys],19.85)+col(264,340,323,['q'+str(i) for i in keys],19.85)+col(490,554,323,['a'+str(i) for i in keys],19.85);return r

def gg():
 r=[one('issuer',367,79,558,95),one('bill',449,141,558,156),one('num',441,157,557,171),one('customer',111,216,275,230),one('contract',402,216,538,230),one('site',111,235,270,250),one('month',111,255,375,270),one('period',111,275,380,291),one('usage',126,498,277,515),one('amount',212,172,359,194)]
 g=list(range(9));r+=col(55,206,329,['d'+str(i) for i in g],18.14)+col(302,369,329,['q'+str(i) for i in g],18.14)+col(388,457,329,['p'+str(i) for i in g],18.14)+col(488,554,329,['a'+str(i) for i in g],18.14);return r

def cc():
 r=[one('issuer',362,85,545,101),one('bill',357,147,510,162),one('num',52,699,285,713),one('customer',122,147,268,162),one('contract',122,169,268,184),one('site',122,192,260,207),one('month',357,169,510,184),one('period',357,192,519,207),one('usage',414,391,536,409),one('amount',415,437,536,454)]
 g=list(range(6));r+=col(69,220,255,['d'+str(i) for i in g],19.84)+col(286,364,255,['q'+str(i) for i in g],19.84)+col(385,446,255,['p'+str(i) for i in g],19.84)+col(470,538,255,['a'+str(i) for i in g],19.84);return r
families={**dict.fromkeys('31f4a638fa 4a33ba489f aa1a166dc7'.split(),'w'),**dict.fromkeys('175a4841fb 529dcd5651'.split(),'a'), '42cdaf370d':'g','f8e5b8e39b':'c'}
BOX={'e':ee(),'w':ww(),'a':aa(),'g':gg(),'c':cc()}
sx=1654/595.2756;sy=2339/841.8898

def crop(im,box):
 _,x,y,a,b=box;return im[round(y*sy):round(b*sy),round(x*sx):round(a*sx)]

def run(f):
 n=f.stem; boxes=BOX[families.get(n,'e')];a=cv2.imread(str(f),0)
 data={}; w=830; h=82
 for method in ['cut','soft']:
  m=np.full((len(boxes)*h,w),255,np.uint8)
  for i,box in enumerate(boxes):
   q=crop(a,box)
   if method=='cut': q=np.where(q>137,255,0).astype(np.uint8)
   else: q=np.clip((q.astype('int16')-30)*2,0,255).astype('uint8')
   q=cv2.resize(q,None,fx=1.0,fy=1.0)
   m[i*h+10:i*h+10+q.shape[0],25:25+q.shape[1]]=q
  fout='work/cells/'+n+'.'+method
  cv2.imwrite(fout+'.png',m)
  p=subprocess.run(['tesseract',fout+'.png','stdout','-l','jpn+eng','--psm','6','tsv'],capture_output=True,text=True)
  out={}
  for row in csv.DictReader(p.stdout.splitlines(),delimiter='\t'):
   if row['level']!='5' or not row['text']:continue
   i=(int(row['top'])+min(int(row['height']),25)//2)//h
   if i<len(boxes):
    out.setdefault(boxes[i][0],[]).append((int(row['left']),row['text']))
  data[method]={k:' '.join(t for _,t in sorted(l)) for k,l in out.items()}
 Path('work/cells/'+n+'.json').write_text(json.dumps(data,ensure_ascii=False))
 print(n,flush=True)

if __name__=='__main__':
 with ThreadPoolExecutor(5) as ex:list(ex.map(run,[p for p in sorted(Path('work/aligned').glob('*.png')) if '.' not in p.stem]))
