# InstaTiktokdiy

Makes and posts two videos a day to TikTok and one to YouTube (YouTube's daily limit). Instagram is paused, see `CHANNELS` in `publish.py`. Runs from Actions -> Video, every day at 12:07 and 16:07 UTC (often up to an hour late).

| File | Job |
|---|---|
| `content.json` | The videos: words, clips and post text, in posting order |
| `state.json` | What has been posted where |
| `voice.py` | Voice, exact time of every word, music and sound level |
| `stock.py` | Gets film and photos from Pixabay and builds the video |
| `publish.py` | Picks the next video per channel and sends it to Buffer |

## Writing a video

```json
{"id": "padlock-hole", "kind": "f",
 "title": "Why your padlock has a tiny hole",
 "caption": "Text for the post\nA question 👇\n#tags",
 "shots": [["There's a tiny hole under your padlock.", "v217070@2/40"], ["And it's not a mistake.", "p123"]]}
```

- `shots`: what is said, and the clip that is on screen while it is said. The cut lands on the first word of the shot.
- `v` = film, `p` = photo. `@2` = start 2 seconds into the film. `/40` = crop position, 0 left, 50 middle, 100 right.
- Title: at most about 40 characters. It is shown during the first sentence only, and it is the cover.

Rules for the words:

1. First sentence: the surprise itself, at most 10 words. No "did you know".
2. Then why or how, one step per sentence. Short words. Say it the way you would tell a friend.
3. Save one good point for the last sentence. No "follow for more" in the voice, the button does that.
4. 45 to 65 words in all (16 to 22 seconds), 8 to 10 shots, 1 to 3 seconds each.
5. Only facts that can be checked. If it is a story people tell, say "the story goes".

Rules for the clips:

1. The clip shows the thing that is named in that shot. Always choose by eye, never by search word alone ("tape" finds tape recorders).
2. The first shot shows the main object, large and clear.
3. Film when it fits, otherwise a real photo. AI-made pictures are filtered out.

## Tools (Actions -> Video -> Run workflow, field "item")

- `search:duct tape|air duct` makes contact sheets in `previews/search/`. Ids are in `index.json`.
- `check:padlock-hole|velcro` or `check:all` makes one picture per shot in `previews/check/`.
- `test:padlock-hole` makes the whole video in `previews/`. None of these post anything.

Raise `VERSION` in `stock.py` when the look changes: videos made with an older version are then rebuilt before they are posted.

## Cartoon style (paused)

`carpenter.py` draws the cartoon carpenter. `cartoon_diy.json` holds 11 finished items that were never posted. Items whose kind is not `f` are drawn as cartoon.
