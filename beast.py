"""Wild animal videos for the TikTok account beastclipss21. Modes: search, preview."""
import json,os,sys
from publish import save
HANDLE="@beastclipss21"
def main(mode):
    if mode=="search":
        from stock import contact
        contact(json.load(open("beast_search.json")),os.environ["PIXABAY_API_KEY"],"previews/beast");return save("Beast clip search","previews")
if __name__=="__main__": main(sys.argv[1])
