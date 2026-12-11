# MOLO 9

Picchiaduro a scorrimento per Sega Mega Drive (SGDK). Livello 1: "Il porto".

- `molo9.bin`: ROM pronta (testata con Genesis Plus GX)
- Comandi: croce = muoversi, B = pugno/combo, C = salto (C+B = calcio volante), A = speciale, START = pausa

## Compilare
- `./installa-sgdk.sh`: installa SGDK, compilatore m68k, Blender
- `./build.sh`: compila in `out/rom.bin`
- `./rigenera-grafica.sh`: rigenera sprite e fondali con Blender, poi compila

## Struttura
- `src/main.c`: gioco
- `tools/blender_chars.py`, `tools/blender_level.py`: grafica renderizzata in Blender
- `tools/pack_level.py`: prepara i tile del livello per lo streaming in VRAM
- `tools/genart.py`: oggetti e cielo
- `mdshot.py`, `tools/bot.py`: emulatore headless e tester automatico
