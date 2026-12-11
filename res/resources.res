# Personaggi: tools/blender_chars.py (Blender) - oggetti e cielo: tools/genart.py
SPRITE  spr_hero    "gfx/hero.png"   10 12  NONE 0
SPRITE  spr_thug    "gfx/thug.png"   10 12  NONE 0
SPRITE  spr_brute   "gfx/brute.png"  10 12  NONE 0
SPRITE  spr_boss    "gfx/boss.png"   12 14 NONE 0
SPRITE  spr_items   "gfx/items.png"  4 4   NONE 0

# livello: tools/blender_level.py + tools/pack_level.py (tile caricati a colonne durante lo scorrimento)
BIN     lv_tiles    "gfx/level_tiles.bin" 2 2 0 NONE FALSE
BIN     lv_map      "gfx/level_map.bin"   2 2 0 NONE FALSE
PALETTE pal_level   "gfx/level.png"
IMAGE   img_sky     "gfx/sky.png"    BEST ALL
