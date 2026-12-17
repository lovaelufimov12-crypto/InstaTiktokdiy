"""Render the next unposted item and send it to Buffer. Modes: preview, draft, publish."""
import json,os,subprocess,sys,time,urllib.request
from stock import render
REPO=os.environ.get("GITHUB_REPOSITORY","lovaelufimov12-crypto/InstaTiktokdiy")
CHANNELS={"instagram":"6b1fd76ace80d47a49ae7e45","tiktok":"6b1fd7fcce80d47a49ae8312","youtube":"6b1ff7c6ce80d47a49b04c0d"}
QUERY="""mutation P($input: CreatePostInput!){createPost(input:$input){
 ... on PostActionSuccess{post{id status}} ... on MutationError{message}}}"""
def git(*a): return subprocess.run(["git",*a],check=True,capture_output=True,text=True).stdout.strip()
def save(msg,*paths):
    git("add",*paths)
    if git("status","--porcelain",*paths):
        git("commit","-m",msg);git("pull","--rebase");git("push")
def send(service,item,url,draft):
    meta={"instagram":{"instagram":{"type":"reel","shouldShareToFeed":True,"isAiGenerated":True}},
          "tiktok":{"tiktok":{"isAiGenerated":True}},
          "youtube":{"youtube":{"title":item["title"].rstrip(".")[:100],"categoryId":"26","privacy":"public",
                                "madeForKids":False,"isAiGenerated":True}}}[service]
    text=item["caption"]+(" #shorts" if service=="youtube" else "")
    cr=f"media/{item['id']}.json"
    if os.path.exists(cr): text+="\n"+json.load(open(cr))["credit"]
    inp={"channelId":CHANNELS[service],"text":text,"schedulingType":"automatic","mode":"shareNow",
         "metadata":meta,"assets":[{"video":{"url":url,"metadata":{"thumbnailOffset":500}}}]}
    if draft: inp.update(mode="addToQueue",saveToDraft=True)
    req=urllib.request.Request("https://api.buffer.com",
        data=json.dumps({"query":QUERY,"variables":{"input":inp}}).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+os.environ["BUFFER_API_KEY"],"User-Agent":"random-facts-diy"})
    res=json.load(urllib.request.urlopen(req,timeout=120))
    post=((res.get("data") or {}).get("createPost") or {}).get("post")
    if not post or post.get('status')=='error': raise RuntimeError(f"{service}: {json.dumps(res)}")
    print(service,"ok",post)
def main(mode):
    if mode.startswith("search:"):
        from stock import contact
        contact(mode[7:].split("|"),os.environ["PIXABAY_API_KEY"]);return save("Clip search","previews")
    if mode.startswith("test:"):
        item=next(x for x in json.load(open("content.json")) if x["id"]==mode[5:])
        os.makedirs("previews",exist_ok=True);path=f"previews/{item['id']}.mp4";render(item,path)
        return save(f"Preview {item['id']}",path)
    items=json.load(open("content.json"))
    state=json.load(open("state.json")) if os.path.exists("state.json") else {}
    # each channel has its own queue: the first item it has not had yet
    todo={sv:next((x for x in items if sv not in state.get(x["id"],[])),None) for sv in CHANNELS}
    if not any(todo.values()): sys.exit("The content bank is empty. Add more items to content.json.")
    os.makedirs("media",exist_ok=True);errors=[];urls={}
    for item in {x["id"]:x for x in todo.values() if x}.values():
        path=f"media/{item['id']}.mp4"
        if not os.path.exists(path): render(item,path)
        if mode=="preview": continue
        save(f"Add video {item['id']}",path,*[c for c in [path[:-4]+'.json'] if os.path.exists(c)])
        url=f"https://cdn.jsdelivr.net/gh/{REPO}@{git('rev-parse','HEAD')}/{path}"
        for attempt in range(10):
            try:
                urllib.request.urlopen(urllib.request.Request(url,method="HEAD",headers={"User-Agent":"Mozilla/5.0"}),timeout=60);break
            except Exception:
                if attempt==9: raise
                time.sleep(15)
        urls[item["id"]]=url
    if mode=="preview": return
    for service,item in todo.items():
        if not item: continue
        try: send(service,item,urls[item["id"]],mode=="draft")
        except Exception as e: errors.append(str(e));continue
        if mode=="publish":
            state.setdefault(item["id"],[]).append(service)
            json.dump(state,open("state.json","w"),indent=1);save(f"Posted {item['id']} to {service}","state.json")
    if errors: sys.exit("\n".join(errors))
if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "preview")
