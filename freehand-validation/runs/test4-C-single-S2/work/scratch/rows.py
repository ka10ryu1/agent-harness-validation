from PIL import Image,ImageOps
import pytesseract as t
im=Image.open('scratch/page-000.jpg')
for x1,x2,y1,y2 in [(0,1654,90,155),(900,1640,202,246),(900,1640,338,383),(90,800,435,472),(90,800,473,520),(830,1560,533,575),(830,1560,571,621),(0,1654,689,749),(0,1654,900,990)]+[(0,1654,y-8,y+29) for y in [1071,1122,1173,1224,1276,1327]]:
 a=im.crop((x1,y1,x2,y2)).resize(((x2-x1)*2,(y2-y1)*2));print(y1,t.image_to_string(a,lang='jpn+eng',config='--psm 7').strip())
