# InstaTiktokdiy

Runs from Actions -> Video. Content lives in content.json, posted items in state.json.

## Cartoon style (paused)

All new videos are facts with real Pixabay footage (`stock.py`). The cartoon carpenter is kept for later:

- `carpenter.py` draws the carpenter, props (emoji), effects and captions frame by frame. `act()` holds the motions (place, rub, twist, tap, show, thumb).
- DIY items use `"kind": "d"` and an `"acts"` list: one `[action, tool emoji, object emoji]` per scene (hook, each step, outro).
- `cartoon_diy.json` holds 11 finished DIY items that were never posted. To bring them back, move them into `content.json`; any item whose kind is not `f` is rendered as cartoon automatically.
