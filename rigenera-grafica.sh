#!/bin/sh
# Rigenera tutta la grafica e la ROM (richiede Blender: vedi installa-sgdk.sh)
set -e
cd "$(dirname "$0")"
python3 tools/genart.py                                   # oggetti e cielo
blender -b -noaudio --python tools/blender_chars.py       # personaggi
blender -b -noaudio --python tools/blender_level.py       # fondale del livello
python3 tools/pack_level.py                               # tile per lo streaming
./build.sh
