#!/usr/bin/env python3
"""Esegue una ROM Mega Drive in Genesis Plus GX (libretro) senza finestra e salva screenshot.

Uso: mdshot.py ROM OUT_PREFIX FRAME[,FRAME...] [--input "frame_da-frame_a:TASTI;..."]
TASTI: U D L R A B C S (start) X Y Z, es. "60-200:R;120-125:A"
Salva OUT_PREFIX_<frame>.png per ogni frame richiesto.
"""
import ctypes as C, sys, struct, zlib, argparse

CORE = "/opt/gpgx/genesis_plus_gx_libretro.so"

class GameInfo(C.Structure):
    _fields_ = [("path", C.c_char_p), ("data", C.c_void_p), ("size", C.c_size_t), ("meta", C.c_char_p)]

class Var(C.Structure):
    _fields_ = [("key", C.c_char_p), ("value", C.c_char_p)]

ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
AUDIO = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
AUDIOB = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL = C.CFUNCTYPE(None)
STATE = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)

# RETRO_DEVICE_ID_JOYPAD_*
KEYS = {"B": 0, "Y": 1, "S": 3, "U": 4, "D": 5, "L": 6, "R": 7, "A": 8, "X": 9, "C": 11, "Z": 10}

def png(path, w, h, rows):
    raw = b"".join(b"\x00" + r for r in rows)
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom"); ap.add_argument("out"); ap.add_argument("frames")
    ap.add_argument("--input", default="")
    ap.add_argument("--ram", default="", help="salva la RAM 68000 (64KB) dopo l'ultimo frame")
    a = ap.parse_args()
    shots = sorted(int(x) for x in a.frames.split(","))
    script = []
    for part in filter(None, a.input.split(";")):
        rng, keys = part.split(":")
        f0, f1 = (rng.split("-") + [rng])[:2]
        script.append((int(f0), int(f1), {KEYS[k] for k in keys}))

    lib = C.CDLL(CORE)
    st = {"fmt": 0, "frame": None, "n": 0}
    sysdir = C.c_char_p(b"/tmp")

    def env(cmd, data):
        cmd &= 0xffff
        if cmd == 10:  # SET_PIXEL_FORMAT
            st["fmt"] = C.cast(data, C.POINTER(C.c_int))[0]; return True
        if cmd in (9, 31):  # SYSTEM/SAVE DIRECTORY
            C.cast(data, C.POINTER(C.c_char_p))[0] = sysdir.value; return True
        if cmd == 15:  # GET_VARIABLE
            v = C.cast(data, C.POINTER(Var))[0]
            return False
        if cmd == 3:  # GET_CAN_DUPE
            C.cast(data, C.POINTER(C.c_bool))[0] = True; return True
        return False

    def video(data, w, h, pitch):
        if not data: return
        buf = C.string_at(data, pitch * h)
        rows = []
        for y in range(h):
            line = buf[y * pitch:y * pitch + w * (4 if st["fmt"] == 1 else 2)]
            out = bytearray()
            if st["fmt"] == 1:  # XRGB8888
                for x in range(w):
                    b, g, r, _ = line[x*4:x*4+4]; out += bytes((r, g, b))
            else:
                for x in range(w):
                    p = line[x*2] | (line[x*2+1] << 8)
                    if st["fmt"] == 2:  # RGB565
                        r, g, b = (p >> 11) & 31, (p >> 5) & 63, p & 31
                        out += bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31))
                    else:  # 0RGB1555
                        r, g, b = (p >> 10) & 31, (p >> 5) & 31, p & 31
                        out += bytes((r * 255 // 31, g * 255 // 31, b * 255 // 31))
            rows.append(bytes(out))
        st["frame"] = (w, h, rows)

    def state(port, dev, idx, kid):
        if port != 0: return 0
        n = st["n"]
        return int(any(f0 <= n <= f1 and kid in ks for f0, f1, ks in script))

    cbs = [ENV(env), VIDEO(video), AUDIO(lambda l, r: None), AUDIOB(lambda d, n: n), POLL(lambda: None), STATE(state)]
    lib.retro_set_environment(cbs[0]); lib.retro_init()
    lib.retro_set_video_refresh(cbs[1]); lib.retro_set_audio_sample(cbs[2])
    lib.retro_set_audio_sample_batch(cbs[3]); lib.retro_set_input_poll(cbs[4]); lib.retro_set_input_state(cbs[5])
    rom = open(a.rom, "rb").read()
    buf = C.create_string_buffer(rom, len(rom))
    gi = GameInfo(a.rom.encode(), C.cast(buf, C.c_void_p), len(rom), None)
    lib.retro_load_game.restype = C.c_bool
    if not lib.retro_load_game(C.byref(gi)):
        sys.exit("retro_load_game fallito")
    lib.retro_set_controller_port_device(0, 1)
    for n in range(1, shots[-1] + 1):
        st["n"] = n
        lib.retro_run()
        if n in shots and st["frame"]:
            w, h, rows = st["frame"]
            png(f"{a.out}_{n}.png", w, h, rows)
            print(f"{a.out}_{n}.png {w}x{h}")
    if a.ram:
        lib.retro_get_memory_data.restype = C.c_void_p
        lib.retro_get_memory_size.restype = C.c_size_t
        ptr, size = lib.retro_get_memory_data(2), lib.retro_get_memory_size(2)
        open(a.ram, "wb").write(C.string_at(ptr, size))

if __name__ == "__main__":
    main()
