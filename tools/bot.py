#!/usr/bin/env python3
"""Collaudo automatico: un bot gioca il livello leggendo la RAM (posizioni di eroe e nemici).

Uso: python3 tools/bot.py out/rom.bin OUT_PREFIX [max_frame]
Stampa l'avanzamento (ondata, vite, punti) e salva screenshot ogni 600 frame.
"""
import ctypes as C, subprocess, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mdshot as M

rom, out = sys.argv[1], sys.argv[2]
maxf = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
GOD = "--god" in sys.argv  # vite infinite (solo per il collaudo)
elf = os.path.join(os.path.dirname(rom), "release", "rom.out")
syms = {}
for l in subprocess.run(["m68k-linux-gnu-nm", elf], capture_output=True, text=True).stdout.splitlines():
    p = l.split()
    if len(p) == 3: syms[p[2]] = int(p[0], 16) & 0xFFFF

lib = C.CDLL(M.CORE)
st = {"fmt": 0, "frame": None, "keys": set()}
sysdir = C.c_char_p(b"/tmp")

def env(cmd, data):
    cmd &= 0xffff
    if cmd == 10: st["fmt"] = C.cast(data, C.POINTER(C.c_int))[0]; return True
    if cmd in (9, 31): C.cast(data, C.POINTER(C.c_char_p))[0] = sysdir.value; return True
    if cmd == 3: C.cast(data, C.POINTER(C.c_bool))[0] = True; return True
    return False

def video(data, w, h, pitch):
    if data: st["frame"] = (C.string_at(data, pitch * h), w, h, pitch)

def state(port, dev, idx, kid):
    return int(port == 0 and kid in st["keys"])

cbs = [M.ENV(env), M.VIDEO(video), M.AUDIO(lambda l, r: None), M.AUDIOB(lambda d, n: n), M.POLL(lambda: None), M.STATE(state)]
lib.retro_set_environment(cbs[0]); lib.retro_init()
lib.retro_set_video_refresh(cbs[1]); lib.retro_set_audio_sample(cbs[2])
lib.retro_set_audio_sample_batch(cbs[3]); lib.retro_set_input_poll(cbs[4]); lib.retro_set_input_state(cbs[5])
data = open(rom, "rb").read(); buf = C.create_string_buffer(data, len(data))
gi = M.GameInfo(rom.encode(), C.cast(buf, C.c_void_p), len(data), None)
lib.retro_load_game.restype = C.c_bool
assert lib.retro_load_game(C.byref(gi))
lib.retro_set_controller_port_device(0, 1)
lib.retro_get_memory_data.restype = C.c_void_p
ram_ptr = lib.retro_get_memory_data(2)

def ram():
    return C.string_at(ram_ptr, 65536)

def rd(r, a, n):  # RAM con parole a byte invertiti
    out = bytes(r[(a + i) ^ 1] for i in range(n))
    return int.from_bytes(out, "big", signed=(n > 1))

ENT = 52
def ents(r):
    res = []
    for i in range(4):
        b = syms["ents"] + i * ENT
        res.append(dict(active=r[b ^ 1], type=r[(b + 1) ^ 1], state=r[(b + 2) ^ 1],
                        x=rd(r, b + 4, 4) >> 4, y=rd(r, b + 8, 4) >> 4, z=rd(r, b + 12, 4) >> 4,
                        hp=rd(r, b + 22, 2), facing=rd(r, b + 20, 1)))
    return res

K = M.KEYS
def save_shot(n):
    data, w, h, pitch = st["frame"]
    rows = []
    for y in range(h):
        line = data[y * pitch:y * pitch + w * 2]; o = bytearray()
        for x in range(w):
            p = line[x * 2] | (line[x * 2 + 1] << 8)
            r, g, b = (p >> 11) & 31, (p >> 5) & 63, p & 31
            o += bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31))
        rows.append(bytes(o))
    M.png(f"{out}_{n}.png", w, h, rows)

last = None
for n in range(1, maxf + 1):
    keys = set()
    if n < 200:
        if 100 <= n <= 102: keys.add(K["S"])
    else:
        r = ram()
        E = ents(r)
        hero = E[0]
        foes = [e for e in E[1:] if e["active"] and e["state"] not in (8,)]
        info = (r[syms["waveIdx"] ^ 1], rd(r, syms["lives"], 2), rd(r, syms["score"], 4), r[syms["gameResult"] ^ 1])
        if info[3]:
            print(f"frame {n}: risultato={'VITTORIA' if info[3] == 1 else 'GAME OVER'} ondata={info[0]} vite={info[1]} punti={info[2]}")
            save_shot(n)
            for k in range(150): st["keys"] = set(); lib.retro_run()
            save_shot(n + 150); break
        if info[:2] != last:
            print(f"frame {n}: ondata={info[0]} vite={info[1]} punti={info[2]} eroeHP={hero['hp']}")
            last = info[:2]
        if os.environ.get("DBG") and n % 97 == 0 and n > 3000:
            cam = rd(r, syms["camX"], 4)
            print(n, "cam", cam, "hero", hero["x"] - cam, hero["y"], hero["state"], hero["facing"], "keys", sorted(keys) if False else "",
                  [(e["type"], e["x"] - cam, e["y"], e["state"], e["hp"]) for e in foes])
        if foes:
            # bersaglio fisso finche' non e' sconfitto
            tid = st.get("tid")
            cand = [k for k in range(1, 4) if E[k]["active"] and E[k]["state"] != 8]
            if tid not in cand:
                tid = min(cand, key=lambda k: abs(E[k]["x"] - hero["x"]) + 2 * abs(E[k]["y"] - hero["y"]))
                st["tid"] = tid
            f = E[tid]
            dx, dy = f["x"] - hero["x"], f["y"] - hero["y"]
            reach = 44 if f["type"] != 3 else 54
            if dy > 3: keys.add(K["D"])
            elif dy < -3: keys.add(K["U"])
            if abs(dx) <= reach and abs(dy) <= 7:
                toward = (hero["facing"] > 0) == (dx > 0) or abs(dx) < 5
                if not toward: keys.add(K["R"] if dx > 0 else K["L"])
                elif (n // 5) % 2 == 0: keys.add(K["B"])
            elif abs(dx) > reach - 8:
                keys.add(K["R"] if dx > 0 else K["L"])
        else:
            keys.add(K["R"])
            if hero["y"] < 165: keys.add(K["D"])
            elif hero["y"] > 180: keys.add(K["U"])
    if GOD and n > 200:
        a = syms["lives"]
        C.cast(ram_ptr, C.POINTER(C.c_ubyte * 65536))[0][a ^ 1] = 3
    st["keys"] = keys
    lib.retro_run()
    if n % 600 == 0: save_shot(n)
else:
    print("tempo scaduto")
