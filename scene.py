from PIL import Image,ImageDraw
import random,math,subprocess
random.seed(71)
W,H=960,540
img=Image.new("RGB",(W,H));d=ImageDraw.Draw(img)
for y in range(H):
 f=min(y/353,1)**2
 d.line((0,y,W,y),tuple(int(a+(b-a)*f) for a,b in zip((14,24,51),(217,131,117))))
for i in range(220):
 x=random.randrange(W);y=random.randrange(230)
 d.point((x,y),'#ffedcd')
d.ellipse((668,73,743,148),'#ffedcd')
for k,c in enumerate(['#555070','#373958','#1b2840']):
 for x in range(-150,W+200,150):
  y=random.randint(145,230)+k*55
  d.polygon([(x-200,y+188),(x,y),(x+245,y+188),(x+245,H),(x-200,H)],c)
  if k==0:d.polygon([(x-55,y+52),(x,y),(x+68,y+52),(x+8,y+30),(x-7,y+39),(x-12,y+28)],'#d3aab3')
def tree(x,y,h,c):
 d.rectangle((x-2,y-h,x+2,y),c)
 for k in range(5):
  w=h*(.09+.025*k); z=y-h+k*.145*h
  d.polygon([(x-w,z+h*.32),(x,z),(x+w,z+h*.32)],c)
for i in range(140):tree(random.randrange(W),419,random.randint(45,133),'#142137')
d.ellipse((-140,380,1180,720),'#657697')
d.polygon([(380,412),(380,326),(482,326),(540,271),(604,330),(604,412)],'#392539')
d.polygon([(330,337),(397,264),(543,264),(482,337)],'#1d192c')
d.line([(330,337),(397,264),(543,264),(614,337)],'#cfbfca',8)
d.line([(478,337),(543,264)],'#d4cddc',8)
for x in [399,448,538,564]:
 d.rectangle((x,351,x+17,378),'#ffb151')
 d.line((x,364,x+17,364),'#a45636',2)
 d.line((x+8,351,x+8,378),'#a45636',2)
d.ellipse((-180,447,1260,790),'#394963')
for x in [0,50,112,189,720,785,882,938]:tree(x,495,random.randrange(210,390),'#101a2d')
d.ellipse((-220,480,600,710),'#101a2d')
img.save("alpine.png")
flakes=[(random.randrange(W),random.randrange(H),random.choice([1,1,1,2]),random.random()*6.28) for i in range(460)]
p=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','24','-i','-','-f','lavfi','-i','anoisesrc=color=pink:amplitude=0.28:d=12:r=48000:seed=71,lowpass=f=1800','-c:v','libx264','-threads','3','-crf','20','-pix_fmt','yuv420p','-c:a','aac','alpine.mp4'],stdin=subprocess.PIPE)
for i in range(288):
 frame=img.copy();d=ImageDraw.Draw(frame,'RGBA')
 for x,y,r,t in flakes:
  xx=x+13*math.sin(t+i*math.pi/144);yy=(y+r*i*H/288)%H
  d.ellipse((xx,yy,xx+r,yy+r),(245,248,255,90+r*32))
 p.stdin.write(frame.tobytes())
p.stdin.close();assert p.wait()==0
