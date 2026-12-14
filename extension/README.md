# Gözcü for Chrome

A browser extension that checks the text you paste into an AI chat for hidden instructions
(indirect prompt injection), before the AI reads it.

- **ChatGPT, Gemini, Copilot:** text pasted into the chat box is scanned as you paste it. A card
  shows the verdict, the attack probability, the most suspicious part and the words behind the
  decision. The paste is never blocked: you decide.
- **Any other page:** select text, right-click, *Scan with Gözcü*.
- **The popup:** paste any text and scan it by hand; switch paste checks off; local counters.

**Privacy.** The model (`model.json`, the service's first stage exported by
`service/export_browser.py`) ships inside the extension and runs on your device. The extension makes
no network request at all; texts are neither sent nor stored. Permissions: `storage` (the on/off
switch and two counters), `contextMenus` and `activeTab` + `scripting` (to show the card for selected
text on the page you right-clicked), and the three chat sites for the paste check. Full policy: [PRIVACY.md](PRIVACY.md).

**What it is not.** It runs the first stage only (TF-IDF + linear SVM over segments, D-018), not the
service's MiniLM second stage, so borderline texts are marked as such rather than decided.

## Install (developer mode)

1. Download `gozcu-extension.zip` from the site, or use this folder.
2. Open `chrome://extensions`, switch on *Developer mode*.
3. *Load unpacked* and pick the folder (unzip first).

## Keep it in step with the model

`gozcu.js` and `model.json` are copies of `web/study/gozcu.js` and `web/study/model.json`;
`tests/test_extension.py` fails when they drift. After `python -m service.export_browser`:

```bash
cp web/study/gozcu.js web/study/model.json extension/
```
