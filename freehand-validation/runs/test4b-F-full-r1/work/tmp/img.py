from PIL import Image,ImageOps,ImageDraw
import fitz,glob,io
ims=[]
for f in sorted(glob.glob('input/*')):
 d=fitz.open(f)
 for i,p in enumerate(d):
  if not p.get_images():continue
  img=Image.open(io.BytesIO(d.extract_image(p.get_images()[0][0])['image'])); n=f[6:-4]+'_'+str(i+1);img.save('tmp/'+n+'.png'); print(n,img.size,img.mode); img.thumbnail((250,340));ims.append((n,img.copy()))
can=Image.new('RGB',(250*5,370*((len(ims)+4)//5)),'#aaa'); dr=ImageDraw.Draw(can)
for k,(n,img) in enumerate(ims):
 x=k%5*250;y=k//5*370;can.paste(img,(x,y+20));dr.text((x,y),n,fill='black')
can.save('tmp/mont.jpg')
