"""Real footage from Pixabay with voice, captions and end card. Falls back to the cartoon."""
import json,math,os,random,subprocess,sys,tempfile,urllib.parse,urllib.request
from PIL import Image
import carpenter as cartoon
from carpenter import voices,soundtrack,caption_at,card,headline,badge,follow,SR,W,H
UA={"User-Agent":"Mozilla/5.0 random-facts-diy"}
def search(q,key,**extra):
    url="https://pixabay.com/api/videos/?"+urllib.parse.urlencode({"key":key,"q":q,"safesearch":"true","per_page":50,"video_type":"film",**extra})
    return json.load(urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=60)).get("hits",[])
def fetch(q,key,used,tmp,need):
    def ok(h):
        tags=h.get("tags","").lower()
        return h["id"] not in used and h["duration"]>=min(need,5) and all(w in tags for w in q.lower().split())
    hits=[h for h in search(q,key) if ok(h)]
    if not hits: raise RuntimeError(f"no clip for {q!r}")
    h=random.Random(q).choice(hits[:6]);used.add(h["id"])
    v=h["videos"].get("large") or {};v=v if v.get("url") else h["videos"]["medium"]
    path=f"{tmp}/c{h['id']}.mp4"
    with urllib.request.urlopen(urllib.request.Request(v["url"],headers=UA),timeout=120) as r,open(path,"wb") as f: f.write(r.read())
    return path,h
def fetch_id(vid,key,tmp):
    h=search("",key,id=vid)[0]
    v=h["videos"].get("large") or {};v=v if v.get("url") else h["videos"]["medium"]
    path=f"{tmp}/c{vid}.mp4"
    with urllib.request.urlopen(urllib.request.Request(v["url"],headers=UA),timeout=120) as r,open(path,"wb") as f: f.write(r.read())
    return path,h
def contact(queries,key,outdir="previews/search"):
    """Contact sheet per query: top 8 film clips with id and tags, so clips can be chosen by eye."""
    from PIL import ImageDraw
    from carpenter import F
    os.makedirs(outdir,exist_ok=True)
    for q in queries:
        hits=search(q,key)[:8];sheet=Image.new("RGB",(4*400,2*330),(20,20,20));d=ImageDraw.Draw(sheet);info=[]
        for n,h in enumerate(hits):
            t=(h["videos"].get("small") or h["videos"]["tiny"]).get("thumbnail")
            try: im=Image.open(urllib.request.urlopen(urllib.request.Request(t,headers=UA),timeout=60)).convert("RGB")
            except Exception: im=Image.new("RGB",(400,225))
            im.thumbnail((400,240));x,y=n%4*400,n//4*330;sheet.paste(im,(x,y))
            d.text((x+6,y+245),f'{h["id"]} {h["duration"]}s',font=F(26),fill=(255,220,80));d.text((x+6,y+280),h["tags"][:40],font=F(18),fill=(230,230,230))
            info.append({"id":h["id"],"tags":h["tags"],"duration":h["duration"],"user":h["user"]})
        slug=q.replace(" ","_");sheet.save(f"{outdir}/{slug}.jpg",quality=80);json.dump(info,open(f"{outdir}/{slug}.json","w"))
def frames(path,dur,n,start):
    """Clip as 1080x1920 rgb frames, cropped to fill, slight slow zoom, looped if short."""
    vf=(f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,"
        f"scale=iw*1.08:ih*1.08,crop={W}:{H}:'(iw-ow)/2*(1-t/{dur})':'(ih-oh)/2',eq=brightness=-0.06:saturation=1.08")
    p=subprocess.Popen(["ffmpeg","-loglevel","error","-stream_loop","-1","-ss",f"{start:.2f}","-i",path,"-t",f"{dur:.3f}","-vf",vf,
        "-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
    last=None
    for _ in range(n):
        b=p.stdout.read(W*H*3)
        if len(b)==W*H*3: last=b
        yield Image.frombytes("RGB",(W,H),last)
    p.kill()
def render(item,out):
    key=os.environ.get("PIXABAY_API_KEY")
    if item["kind"]!="f": return cartoon.render(item,out)  # cartoon is kept only for DIY items
    if not key: sys.exit("PIXABAY_API_KEY missing")
    tmp=tempfile.mkdtemp();texts=[item.get("hook") or item["title"],*item["steps"],item["outro"]]
    texts[0]=texts[0] if texts[0][-1] in ".!?" else texts[0]+"."
    parts=voices(texts,tmp)
    durs=[math.ceil(max(3.0,len(x)/SR+.6 if x else len(s.split())/2.5+.8)*30)/30 for x,s in zip(parts,texts)]
    used=set();clips=[]
    pinned=item.get("clips") or []
    for n,(q,d) in enumerate(zip(item.get("queries") or ["tools"]*len(texts),durs)):
        if n<len(pinned) and pinned[n]:
            clips.append(fetch_id(pinned[n],key,tmp)+(0,));used.add(pinned[n]);continue
        for qq in ([q] if clips else [q,"workshop","tool","construction"]):
            try: clips.append(fetch(qq,key,used,tmp,d)+(0,));break
            except RuntimeError: print("no clip for",qq)
        else:
            if not clips: sys.exit("no footage found")
            p,h,_=clips[0];clips.append((p,h,2.5*n))  # reuse the opening clip, later in time
    soundtrack(f"{tmp}/m.wav",parts,durs)
    part_file=out[:-4]+".part.mp4"
    enc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-",
        "-i",f"{tmp}/m.wav","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-shortest",
        "-movflags","+faststart",part_file],stdin=subprocess.PIPE)
    head=headline(item);last=len(texts)-1;badges={j:badge(j,last-1) for j in range(1,last)}
    for i,((path,h,start),part,dur) in enumerate(zip(clips,parts,durs)):
        n=round(dur*30);length=len(part)/SR if part else dur-.6;cards={}
        for k,f in enumerate(frames(path,dur,n,start)):
            line=caption_at(texts[i],k/30-.2,length)
            if line not in cards: cards[line]=card(line)
            for o in (cards[line],head)+((badges[i],) if 0<i<last and item["kind"]!="f" else ())+((follow(k/max(1,n-1)),) if i==last else ()):
                f.paste(o,(0,0),o)
            enc.stdin.write(f.tobytes())
    enc.stdin.close()
    if enc.wait(): sys.exit("ffmpeg failed")
    os.rename(part_file,out)
    names=sorted({h["user"] for _,h,_ in clips})
    print("clips used:",[h["id"] for _,h,_ in clips]);json.dump({"clip_ids":[h["id"] for _,h,_ in clips],"credit":"🎥 Clips: "+", ".join(names)+" via Pixabay"},open(out[:-4]+".json","w"),ensure_ascii=False)
