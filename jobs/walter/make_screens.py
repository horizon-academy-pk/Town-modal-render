from PIL import Image, ImageDraw, ImageFont
F='/home/claude/town-assets/fonts/Poppins-'
def f(w,s): return ImageFont.truetype(F+w+'.ttf',s)
def phone(name, draw):
    im=Image.new('RGB',(540,1060),(18,20,26));d=ImageDraw.Draw(im);d.rectangle([0,0,540,60],fill=(10,10,14))
    d.text((30,14),'11:42 PM' if name!='map' else '11:58 PM',font=f('Medium',28),fill=(230,230,235));draw(d,im);im.save(name+'.png')
def job(d,im):
    d.rectangle([30,110,510,980],fill=(250,250,252),outline=None);d.rectangle([30,110,510,250],fill=(242,107,29))
    d.text((60,140),'Bellhops',font=f('Bold',62),fill='white')
    y=290
    for t,s,c in [('Welcome to the crew,',34,(40,40,48)),('Walter!',52,(20,20,24)),('',20,0),('Your first move:',32,(90,90,100)),('TOMORROW',56,(242,107,29)),('8:00 AM',56,(20,20,24)),('Pelham, AL',38,(40,40,48))]:
        if t: d.text((60,y),t,font=f('Bold' if s>40 else 'Medium',s),fill=c)
        y+=s+30
def sorry(d,im):
    d.text((40,100),'Messages',font=f('Bold',44),fill='white')
    d.rounded_rectangle([140,420,510,620],30,fill=(52,120,246));d.multiline_text((170,445),"Sorry, my car\nbroke down. I\ncan't make it...",font=f('Medium',36),fill='white',spacing=8)
    d.rectangle([30,900,510,990],fill=(40,42,50));d.text((60,925),'Send',font=f('Bold',36),fill=(120,120,130))
def mapp(d,im):
    d.rectangle([0,60,540,1060],fill=(228,232,222))
    import math
    for k in range(0,540,60): d.line([k,60,k+300,1060],fill=(246,246,240),width=14)
    pts=[(120,900),(150,780),(230,700),(260,560),(330,470),(360,330),(420,200)]
    d.line(pts,fill=(52,120,246),width=16);d.ellipse([100,880,140,920],fill=(30,200,90));d.ellipse([400,180,440,220],fill=(230,50,50))
    d.text((60,960),'HOMEWOOD',font=f('Bold',30),fill=(40,40,48));d.text((300,120),'PELHAM',font=f('Bold',34),fill=(40,40,48))
    d.rectangle([30,80,510,190],fill='white');d.text((50,92),'20 mi',font=f('Bold',50),fill=(20,20,24));d.text((260,108),'walking: 6 h 40 min',font=f('Medium',26),fill=(90,90,100))
def post(d,im):
    d.rectangle([0,60,540,1060],fill=(240,242,245));d.rectangle([20,90,520,1000],fill='white')
    d.ellipse([40,110,110,180],fill=(200,140,160));d.text((125,115),'Jenny Lamey',font=f('Bold',32),fill=(20,20,24));d.text((125,155),'Just now',font=f('Regular',24),fill=(120,120,130))
    d.multiline_text((45,210),"This young man\nWALKED all night\nfrom Homewood to\nhelp us move today.\nHis car broke down,\nbut he would NOT\nmiss his first day.",font=f('Medium',34),fill=(20,20,24),spacing=10)
    d.rectangle([40,700,500,900],fill=(60,70,90));d.text((140,770),'#BeLikeWalter',font=f('Bold',34),fill='white')
    d.text((45,930),'👍 32K     Shares 61K',font=f('Bold',30),fill=(52,100,200))
phone('job',job);phone('sorry',sorry);phone('map',mapp);phone('post',post)
im=Image.open('post.png').resize((540,1060));L=Image.new('RGB',(960,640),(245,246,248));L.paste(im.crop((0,60,540,700)).resize((480,568)),(240,40));L.save('post_wide.png')
