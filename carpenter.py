"""Sample: cartoon carpenter changes a light bulb. Voice: Kokoro (if model files exist)."""
import array,json,math,os,subprocess,sys,tempfile,wave
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
from render import F,wrap,run,soundtrack,SR,W,H
INK=(45,35,35);SKIN=(240,190,150);SHIRT=(200,70,60);DENIM=(60,90,140);HAT=(255,200,40);WOOD=(170,115,65)
S=2
BULB=(760,1065);PLUG=(875,1190);OUT=(800,1310);REST_L=(290,1340);REST_R=(560,1340)
def ease(p): p=max(0,min(1,p));return p*p*(3-2*p)
def mix(a,b,p): p=ease(p);return (a[0]+(b[0]-a[0])*p,a[1]+(b[1]-a[1])*p)
def path(p,*k):
    """k = (time, point) keyframes"""
    for (t0,a),(t1,b) in zip(k,k[1:]):
        if p<=t1: return mix(a,b,(p-t0)/(t1-t0))
    return k[-1][1]
def state(i,p,t):
    """hands, plug position, held/lamp bulbs, lamp lit"""
    s=dict(l=REST_L,r=REST_R,plug=OUT if 1<i<5 else PLUG,lamp="old" if i<3 else "new" if i>4 else None,
           lbulb=None,rbulb=None,lit=i in(0,6))
    grip=(BULB[0],BULB[1]+55);wig=lambda:(grip[0]+22*math.sin(t*9),grip[1])
    if i==0: s["r"]=path(p,(0,REST_R),(.25,(640,930)),(1,(660+20*math.sin(t*5),920)))
    elif i==1:
        s["r"]=path(p,(0,REST_R),(.3,PLUG),(.4,PLUG),(.65,OUT),(1,REST_R))
        s["plug"]=PLUG if p<.4 else mix(PLUG,OUT,(p-.4)/.25)
    elif i==2:
        if p<.25: s["r"]=mix(REST_R,grip,p/.25)
        elif p<.65: s["r"]=wig()
        else:
            s["r"]=path(p,(.65,grip),(.95,(600,1060)));s["lamp"]=None;s["rbulb"]="old"
    elif i==3:
        s.update(l=mix(REST_L,(250,1010),p/.25),r=mix((600,1060),(640,1010),p/.25),lbulb="old",rbulb="new")
    elif i==4:
        s["l"]=REST_L
        if p<.3: s["r"]=mix((640,1010),grip,p/.3);s["rbulb"]="new"
        elif p<.8: s["r"]=wig();s["lamp"]="new"
        else: s["r"]=mix(grip,REST_R,(p-.8)/.2);s["lamp"]="new"
    elif i==5:
        s["r"]=path(p,(0,REST_R),(.15,OUT),(.4,PLUG),(.5,PLUG),(.7,(765,1285)),(1,REST_R))
        s["plug"]=OUT if p<.15 else mix(OUT,PLUG,(p-.15)/.25)
        s["lit"]=p>.7
    else: s["r"]=mix(REST_R,(620,1000),p/.3);s["thumb"]=True
    return s
class Pen:
    def __init__(s,d): s.d=d
    def box(s,xy,r,fill,o=True): s.d.rounded_rectangle([v*S for v in xy],r*S,fill=fill,outline=INK if o else None,width=6*S)
    def oval(s,x,y,rx,ry,fill,o=True): s.d.ellipse([(x-rx)*S,(y-ry)*S,(x+rx)*S,(y+ry)*S],fill=fill,outline=INK if o else None,width=6*S)
    def line(s,pts,w,fill):
        s.d.line([(x*S,y*S) for x,y in pts],fill=fill,width=w*S,joint="curve")
        for x,y in (pts[0],pts[-1]): s.oval(x,y,w/2,w/2,fill,False)
    def arc(s,x,y,r,a,b,fill,w): s.d.arc([(x-r)*S,(y-r)*S,(x+r)*S,(y+r)*S],a,b,fill=fill,width=w*S)
def elbow(a,b,side,n=190):
    dx,dy=b[0]-a[0],b[1]-a[1];d=min(math.hypot(dx,dy) or 1,2*n-1);h=math.sqrt(n*n-d*d/4)
    u,v=dx/(math.hypot(dx,dy) or 1),dy/(math.hypot(dx,dy) or 1)
    return (a[0]+u*d/2-v*h*side,a[1]+v*d/2+u*h*side)
def arm(g,sh,hand,side):
    e=elbow(sh,hand,side)
    for w,c in ((62,INK),(50,SHIRT)): g.line([sh,e,hand],w,c)
    g.oval(*hand,32,32,SKIN)
def bulb(g,x,y,kind,lit=False):
    if lit:
        for k in range(10):
            a=k*math.pi/5;g.line([(x+75*math.cos(a),y+75*math.sin(a)),(x+120*math.cos(a),y+120*math.sin(a))],10,HAT)
    g.oval(x,y,48,52,(255,235,120) if lit else (150,140,135) if kind=="old" else (225,240,255))
    g.box((x-25,y+40,x+25,y+90),6,(150,155,165))
    for k in (55,70): g.line([(x-24,y+k),(x+24,y+k+5)],5,INK)
@lru_cache(maxsize=64)
def emoji(ch,size):
    f=ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",109)
    im=Image.new("RGBA",(170,170));ImageDraw.Draw(im).text((85,85),ch,font=f,embedded_color=True,anchor="mm")
    im=im.crop(im.getbbox());k=size*S/max(im.size)
    return im.resize((int(im.width*k),int(im.height*k)),Image.LANCZOS)
def put(im,ch,x,y,size):
    e=emoji(ch,size);im.paste(e,(int(x*S-e.width/2),int(y*S-e.height/2)),e)
def act(kind,p,t):
    """Hand position for the generic actions."""
    top=(720,1100)
    if kind=="place": return path(p,(0,(640,940)),(.25,(640,940)),(.6,(740,1150)),(.75,(740,1150)),(1,REST_R))
    if kind=="rub": return mix(REST_R,(730+75*math.sin(t*7),1140),p/.2)
    if kind=="twist": return mix(REST_R,(top[0]+35*math.cos(t*8),top[1]+25*math.sin(t*8)),p/.2)
    if kind=="tap": return mix(REST_R,(720,1090-70*abs(math.sin(t*6))),p/.2)
    if kind=="show": return mix(REST_R,(660,960),p/.25)
    if kind=="thumb": return mix(REST_R,(620,1000),p/.3)
    return mix(REST_R,(635+14*math.sin(t*4),1040),p/.25)
def stage(item,i,p,t):
    im=Image.new("RGB",(W*S,H*S),(232,215,190));g=Pen(ImageDraw.Draw(im));lamp=item["kind"]=="lamp";fact=item["kind"]=="f"
    if lamp: s=state(i,p,t)
    else:
        kind,tool,obj=item["acts"][i]
        s=dict(l=REST_L,r=act(kind,p,t),lbulb=None,rbulb=None,thumb=kind=="thumb")
        gone=kind=="place" and p>.65
    g.box((-20,1640,1100,1940),0,(150,105,70))
    for x,y,w in ((90,800,200),(800,780,190)):  # tool shelves
        g.box((x,y,x+w,y+22),6,WOOD)
        for k,c in enumerate(((90,140,170),HAT,(120,160,90))): g.box((x+18+k*58,y-55-k*9,x+60+k*58,y),6,c)
    for x in (570,990): g.box((x,1345,x+40,1640),5,(130,85,50))
    g.box((520,1325,1060,1375),10,WOOD)
    if lamp:
        g.box((845,1150,915,1240),12,(245,245,240))
        # workbench and lamp
        g.oval(760,1315,90,22,(70,110,110));g.box((746,1150,774,1315),6,(70,110,110));g.box((722,1125,798,1170),8,(90,90,95))
        px,py=s["plug"];g.line([(800,1315),(850,1325),(px+10,(py+1325)/2),(px,py)],10,INK);g.box((px-24,py-20,px+24,py+22),8,(70,70,75))
        if s["lamp"]: bulb(g,*BULB,s["lamp"],s["lit"])
        # carpenter
    elif fact:
        g.box((590,820,1040,1270),40,(250,246,235));put(im,obj,815,1045,330)
    elif obj=="micro":
        g.box((620,1100,1020,1322),18,(225,228,232));g.box((645,1125,905,1297),12,(80,100,120))
        for k in range(3): g.oval(962,1150+k*55,18,18,(120,125,135))
    else: put(im,obj,800,1220,220)
    g.d.text((540*S,180*S),"@random.facts.diy",font=F(38*S),fill=(120,90,70),anchor="mm")
    bob=4*math.sin(t*2.5)
    for x in (360,440): g.box((x,1360,x+75,1620),20,DENIM);g.box((x-10,1590,x+90,1650),22,(100,65,40))
    g.box((320,1085+bob,520,1400),50,SHIRT);g.box((350,1210+bob,490,1400),18,DENIM)
    for x in (362,458): g.line([(x,1220+bob),(x-8 if x<400 else x+8,1095+bob)],20,DENIM)
    g.box((325,1345,515,1385),10,(125,80,45))
    for x in (335,470): g.box((x,1375,x+40,1445),8,(150,100,55))
    hx,hy=420,985+bob
    g.oval(hx,hy,95,100,SKIN)
    look=10
    for x in (-30,38):
        if t%3.4<.12: g.line([(hx+x-10+look,hy-8),(hx+x+10+look,hy-8)],7,INK)
        else: g.oval(hx+x+look,hy-8,10,13,INK,False)
    g.oval(hx+look+6,hy+20,14,12,(225,160,125),False)
    g.arc(hx+look,hy+22,52,35,145,(120,75,45),16)  # beard line
    g.d.chord([(hx+look-24)*S,(hy+26)*S,(hx+look+32)*S,(hy+70)*S],0,180,fill=(255,255,255),outline=INK,width=5*S)
    g.d.pieslice([(hx-108)*S,(hy-145)*S,(hx+108)*S,(hy+45)*S],180,360,fill=HAT,outline=INK,width=6*S)
    g.box((hx-125,hy-58,hx+135,hy-35),10,HAT)
    arm(g,(345,1125+bob),s["l"],-1 if s["l"][1]<1125 else 1);arm(g,(495,1125+bob),s["r"],1)
    for hand,kind in (("l",s["lbulb"]),("r",s["rbulb"])):
        if kind: x,y=s[hand];bulb(g,x,y-62,kind);g.oval(x,y,32,22,SKIN)
    if not lamp and tool and not gone: put(im,tool,s["r"][0]+10,s["r"][1]-55,120)
    if s.get("thumb"): x,y=s["r"];g.line([(x-5,y-10),(x-5,y-62)],30,SKIN)
    return im.reduce(S)
def chunks(text,n=4):
    """Caption groups of at most n words, never crossing punctuation."""
    out=[[]]
    for w in text.split():
        out[-1].append(w)
        if len(out[-1])==n or w[-1] in ",.!?:": out.append([])
    return [" ".join(c) for c in out if c]
def caption_at(text,sec,length):
    """Timing follows the share of characters spoken; pauses after punctuation count extra."""
    c=chunks(text);weight=[len(x)+(6 if x[-1] in ",.!?:" else 0) for x in c];acc=0
    for x,wt in zip(c,weight):
        acc+=wt
        if sec<length*acc/sum(weight): return x
    return c[-1]
def card(line):
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t);size=64
    while d.textlength(line,font=F(size))>900: size-=2
    d.text((540,600),line,font=F(size),fill=(255,255,255),anchor="mm",stroke_width=7,stroke_fill=(0,0,0))
    return t
def voices(texts,tmp):
    if not os.path.exists("voices/kokoro-v1.0.onnx"): return [array.array("h")]*len(texts)
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k=Kokoro("voices/kokoro-v1.0.onnx","voices/voices-v1.0.bin");out=[]
    for i,text in enumerate(texts):
        a,rate=k.create(text,voice="am_michael",speed=0.95,lang="en-us")
        sf.write(f"{tmp}/k{i}.wav",a,rate);run("-i",f"{tmp}/k{i}.wav","-ar",str(SR),"-ac","1",f"{tmp}/r{i}.wav")
        with wave.open(f"{tmp}/r{i}.wav") as w: out.append(array.array("h",w.readframes(w.getnframes())))
    return out
def render(item,out):
    tmp=tempfile.mkdtemp();texts=[item["title"],*item["steps"],item["outro"]]
    texts[0]=texts[0] if texts[0][-1] in ".!?" else texts[0]+"."
    parts=voices(texts,tmp)
    durs=[math.ceil(max(3.0,len(x)/SR+.6 if x else len(s.split())/2.5+.8)*30)/30 for x,s in zip(parts,texts)]
    soundtrack(f"{tmp}/m.wav",parts,durs)
    part_file=out[:-4]+".part.mp4"
    enc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-",
        "-i",f"{tmp}/m.wav","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-shortest",
        "-movflags","+faststart",part_file],stdin=subprocess.PIPE)
    t=0
    for i,(part,dur) in enumerate(zip(parts,durs)):
        n=round(dur*30);length=len(part)/SR if part else dur-.6;cards={}
        for k in range(n):
            line=caption_at(texts[i],k/30-.2,length)
            if line not in cards: cards[line]=card(line)
            c=cards[line];f=stage(item,i,k/max(1,n-1),t);f.paste(c,(0,0),c);enc.stdin.write(f.tobytes());t+=1/30
    enc.stdin.close()
    if enc.wait(): sys.exit("ffmpeg failed")
    os.rename(part_file,out)
