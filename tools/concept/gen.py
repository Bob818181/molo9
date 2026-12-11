#!/usr/bin/env python3
"""Genera un'immagine di concept per un fondale. Uso: gen.py OUT.png "descrizione" """
import base64, json, sys, urllib.request
out, scene = sys.argv[1], sys.argv[2]
model = sys.argv[3] if len(sys.argv) > 3 else "gemini-3-pro-image"
prompt = (
    "Original 16-bit console pixel art background for a side-scrolling beat 'em up video game, early 1990s style. "
    "Original design, not based on any existing game. Side view with a slightly elevated camera: the building "
    "facades fill the upper ~60% of the image, and a walkable ground area (sidewalk/street/floor seen in gentle top-down "
    "perspective) fills the bottom ~40%. No characters, no people, no text overlays, no UI, no HUD, no letterbox. "
    "Crisp hand-placed pixels, clean dark outlines, limited palette of about 40 colors with careful light-to-dark ramps, "
    "minimal dithering, rich small details, strong lighting and atmosphere. Scene: " + scene)
body = {"contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "21:9"}}}
req = urllib.request.Request(
    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
    data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": "dummy"})
d = json.load(urllib.request.urlopen(req, timeout=300))
for p in d["candidates"][0]["content"]["parts"]:
    if "inlineData" in p:
        open(out, "wb").write(base64.b64decode(p["inlineData"]["data"]))
        print("ok", out); break
else:
    print("nessuna immagine", json.dumps(d)[:500])
