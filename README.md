# InstaTiktokdiy

Runs from Actions -> Video. Content lives in content.json, posted items in state.json.

## Cartoon style (paused)

All new videos are facts with real Pixabay footage (`stock.py`). The cartoon carpenter is kept for later:

- `carpenter.py` draws the carpenter, props (emoji), effects and captions frame by frame. `act()` holds the motions (place, rub, twist, tap, show, thumb).
- DIY items use `"kind": "d"` and an `"acts"` list: one `[action, tool emoji, object emoji]` per scene (hook, each step, outro).
- `cartoon_diy.json` holds 11 finished DIY items that were never posted. To bring them back, move them into `content.json`; any item whose kind is not `f` is rendered as cartoon automatically.

## Choosing clips (rules for next time)

- Search words are matched against Pixabay tags; only real film clips are used, never animations.
- When a word has no good match, try variants before giving up: plural/singular, the -ing form (tape → taping), close synonyms (adhesive tape, tape roll, packing tape), and the action or place (sealing box, repair, garage).
- Watch out for double meanings (tape → cassette/recorder, oil → frying). Prefer two-word searches that pin the meaning.
- To pick by eye: run the workflow with item `search:<word1>|<word2>|...`. Contact sheets land in `previews/search/`. Put the chosen clip ids in the item's `"clips"` list (one per scene, `null` = automatic).
