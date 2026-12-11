/*
 * MOLO 9 - livello 1 "Il porto"
 * Beat'em up a scorrimento per Sega Mega Drive (SGDK).
 *
 * Comandi: croce = muoversi, B = pugno/combo, C = salto (C+B = calcio volante),
 *          A = attacco speciale (costa energia), START = pausa.
 */
#include <genesis.h>
#include "resources.h"
#include "level_data.h"

/* ------------------------------------------------------------------ costanti */
#define FP            4                 /* virgola fissa: 1 pixel = 16 unita */
#define PX(v)         ((v) >> FP)
#define TOFP(v)       ((s32)(v) << FP)

#define SCREEN_W      320
#define LEVEL_W       2560
#define Y_MIN         132
#define Y_MAX         216
#define GRAVITY       6
#define MAX_ENEMIES   3
#define MAX_ENTS      (1 + MAX_ENEMIES)
#define HERO_HP       96
#define START_LIVES   3

enum { T_HERO, T_THUG, T_BRUTE, T_BOSS };
enum { ST_IDLE, ST_WALK, ST_ATTACK, ST_HURT, ST_FALL, ST_DOWN, ST_RISE, ST_JUMP, ST_DEAD, ST_CHARGE_PREP, ST_CHARGE };
enum { AN_IDLE, AN_WALK, AN_JAB, AN_CROSS, AN_KICK, AN_HURT, AN_FALL, AN_JUMP, AN_JKICK, AN_SPECIAL };

/* attacchi: anim, frame in cui passa al 2o fotogramma, frame attivo, durata, danno, atterra, portata min/max, entrambi i lati */
typedef struct { u8 anim, f1, active, total, dmg, kd; s8 rmin, rmax; u8 both; } Atk;
enum { A_JAB, A_JAB2, A_CROSS, A_KICK, A_SPECIAL, A_JKICK, A_EPUNCH, A_EKICK, A_BPUNCH, A_CHARGE };
static const Atk ATK[] = {
    { AN_JAB,      4,  5, 13,  4, 0,  -8, 46, 0 },
    { AN_JAB,      3,  4, 12,  4, 0,  -8, 46, 0 },
    { AN_CROSS,    5,  6, 15,  6, 0,  -8, 48, 0 },
    { AN_KICK,     6,  8, 22, 10, 1,  -8, 50, 0 },
    { AN_SPECIAL,  0,  6, 26, 12, 1, -48, 48, 1 },
    { AN_JKICK,    0,  0,  0, 10, 1,   2, 48, 0 },
    { AN_JAB,     14, 16, 32,  8, 0,  -8, 44, 0 },
    { AN_KICK,    16, 18, 36, 12, 1,  -8, 46, 0 },
    { AN_CROSS,   12, 14, 28, 14, 0,  -8, 58, 0 },
    { AN_SPECIAL,  0,  0,  0, 18, 1, -10, 50, 0 },
};

typedef struct {
    const SpriteDefinition* spr;
    u16 pal;
    s16 ox, oy;          /* punto dei piedi nel fotogramma */
    s16 hp;
    s16 spdx, spdy;      /* velocita in unita FP */
    s16 halfw;           /* mezza larghezza del corpo (per essere colpiti) */
    u16 score;
    const char* name;
} Def;

static const Def DEFS[] = {
    { &spr_hero,  PAL2, 40, 94, HERO_HP, 26, 16, 12,    0, "RICO   " },
    { &spr_thug,  PAL3, 40, 94,      30, 18, 12, 11,  100, "SPILLO " },
    { &spr_brute, PAL3, 40, 94,      50, 13,  9, 13,  200, "MASTINO" },
    { &spr_boss,  PAL3, 48, 110,    150, 17, 12, 17, 2000, "BARONE " },
};

typedef struct {
    u8 active, type, state;
    s32 x, y, z;          /* x,y = pavimento (y = profondita), z = altezza; in FP */
    s16 vx, vz;
    s8 facing;
    s16 hp;
    u16 t;                /* tempo nello stato */
    u8 atk, hitDone, hitSomething;
    u8 combo, queued, comboTimer;
    u8 anim, frame;
    u16 invul;
    s16 aiTimer, offX, offY;
    u8 engage, entered;
    Sprite* spr;
    Sprite* shadow;
} Ent;

typedef struct { u8 active, broken, food; s32 x, y; Sprite* spr; } Prop;

/* ondate: posizione telecamera in cui scattano e nemici */
typedef struct { u16 camX; u8 n; u8 types[6]; } Wave;
static const Wave WAVES[] = {
    {    0, 2, { T_THUG, T_THUG } },
    {  480, 3, { T_THUG, T_THUG, T_BRUTE } },
    {  960, 4, { T_THUG, T_BRUTE, T_THUG, T_THUG } },
    { 1480, 5, { T_BRUTE, T_THUG, T_BRUTE, T_THUG, T_THUG } },
    { 2240, 3, { T_BOSS, T_THUG, T_THUG } },
};
#define NUM_WAVES (sizeof(WAVES) / sizeof(WAVES[0]))

/* ------------------------------------------------------------------ stato */
static Ent ents[MAX_ENTS];
#define hero (ents[0])
static Prop props[3];
static s32 camX;
static u8 waveIdx, waveActive, spawnIdx;
static u16 spawnDelay;
static u16 lives;
static u32 score;
static u8 hitstop;
static u16 goTimer;
static u16 frameCount;
static u16 pad, padOld;
static s16 enemyHudIdx = -1;
static u16 enemyHudTimer;
static u16 tileHud;
static u8 gameResult;       /* 0 in corso, 1 vinto, 2 perso */

/* ------------------------------------------------------------------ audio (PSG) */
static u8 sfxVol[4], sfxLen[4];
static u16 sfxFreq[4];
static s16 sfxSlide[4];

static void sfx(u8 ch, u16 freq, s16 slide, u8 len)
{
    sfxFreq[ch] = freq; sfxSlide[ch] = slide; sfxLen[ch] = len; sfxVol[ch] = 0;
    if (ch == 3) PSG_setNoise(PSG_NOISE_TYPE_WHITE, freq);
    else PSG_setFrequency(ch, freq);
    PSG_setEnvelope(ch, 0);
}
#define SFX_SWING()  sfx(0, 900, -60, 5)
#define SFX_HIT()    sfx(3, PSG_NOISE_FREQ_CLOCK2, 0, 8)
#define SFX_HEAVY()  sfx(3, PSG_NOISE_FREQ_CLOCK8, 0, 16)
#define SFX_PICK()   sfx(1, 660, 40, 14)
#define SFX_JUMP()   sfx(0, 300, 30, 8)

static void sfxUpdate(void)
{
    for (u8 ch = 0; ch < 4; ch++) {
        if (!sfxLen[ch]) continue;
        sfxLen[ch]--;
        u8 step = (ch == 3) ? 2 : 3;
        sfxVol[ch] = (sfxVol[ch] + step > 15) ? 15 : sfxVol[ch] + step;
        if (sfxLen[ch] == 0) sfxVol[ch] = 15;
        PSG_setEnvelope(ch, sfxVol[ch]);
        if (ch < 3 && sfxSlide[ch]) {
            sfxFreq[ch] += sfxSlide[ch];
            PSG_setFrequency(ch, sfxFreq[ch]);
        }
    }
}


/* ------------------------------------------------------------------ streaming dei tile del livello
 * Il fondale ha troppi tile unici per stare tutti in VRAM: si tengono caricati solo quelli delle
 * colonne visibili (conteggio dei riferimenti), riusando gli slot liberati da quelle uscite. */
static u16 lvBase;                      /* primo indice VRAM del pool */
static u16 lvSlot[LV_NUM_TILES];
static u16 lvRef[LV_NUM_TILES];
static u16 lvFree[LV_POOL];
static u16 lvFreeN;
static s16 lvC0, lvC1;                  /* colonne caricate [lvC0, lvC1) */
static u16 lvCol[LV_H];

static void lvAddCol(s16 c, TransferMethod tm)
{
    const u16* m = (const u16*)lv_map + c;
    for (u16 r = 0; r < LV_H; r++, m += LV_W) {
        u16 e = *m, t = e & 0x0FFF;
        if (lvRef[t]++ == 0) {
            u16 slot = lvFree[--lvFreeN];
            lvSlot[t] = slot;
            VDP_loadTileData((const u32*)lv_tiles + t * 8, slot, 1, tm);
        }
        lvCol[r] = TILE_ATTR_FULL((e & 0x1000) ? PAL1 : PAL0, FALSE, FALSE, (e & 0x2000) != 0, lvSlot[t]);
    }
    VDP_setTileMapDataColumnFast(BG_A, lvCol, c & 63, 0, LV_H, tm == DMA_QUEUE ? DMA_QUEUE_COPY : tm);
}

static void lvRemoveCol(s16 c)
{
    const u16* m = (const u16*)lv_map + c;
    for (u16 r = 0; r < LV_H; r++, m += LV_W) {
        u16 t = *m & 0x0FFF;
        if (--lvRef[t] == 0) lvFree[lvFreeN++] = lvSlot[t];
    }
}

static void lvInit(void)
{
    memset(lvRef, 0, sizeof(lvRef));
    for (u16 i = 0; i < LV_POOL; i++) lvFree[i] = lvBase + LV_POOL - 1 - i;
    lvFreeN = LV_POOL;
    lvC0 = 0; lvC1 = 0;
    while (lvC1 < (SCREEN_W >> 3) + 1) lvAddCol(lvC1++, DMA);
    VDP_setHorizontalScroll(BG_A, 0);
}

static void lvScroll(s32 x)
{
    s16 n0 = x >> 3, n1 = ((x + SCREEN_W - 1) >> 3) + 1;
    if (n1 > LV_W) n1 = LV_W;
    while (lvC0 < n0) lvRemoveCol(lvC0++);
    while (lvC1 > n1) lvRemoveCol(--lvC1);
    while (lvC0 > n0) lvAddCol(--lvC0, DMA_QUEUE);
    while (lvC1 < n1) lvAddCol(lvC1++, DMA_QUEUE);
    VDP_setHorizontalScrollVSync(BG_A, -(s16)x);
}

/* ------------------------------------------------------------------ HUD (piano window) */
#include "hudtiles.h"

static void drawBar(u16 x, u16 y, s16 hp, s16 maxhp, u16 cells, u16 fullTile)
{
    s16 filled = (hp <= 0) ? 0 : (s16)(((s32)hp * cells + maxhp - 1) / maxhp);
    for (u16 i = 0; i < cells; i++)
        VDP_setTileMapXY(WINDOW, TILE_ATTR_FULL(PAL0, TRUE, FALSE, FALSE, tileHud + ((s16)i < filled ? fullTile : 2)), x + i, y);
}

static void hudInit(void)
{
    VDP_setWindowVPos(FALSE, 3);
    VDP_fillTileMapRect(WINDOW, TILE_ATTR_FULL(PAL0, TRUE, FALSE, FALSE, tileHud), 0, 0, 64, 3);
    VDP_drawTextBG(WINDOW, "RICO", 1, 1);
}

static void hudUpdate(void)
{
    char buf[16];
    drawBar(1, 2, hero.hp, HERO_HP, 12, 1);
    buf[0] = 'x'; buf[1] = '0' + (lives > 9 ? 9 : lives); buf[2] = 0;
    VDP_drawTextBG(WINDOW, buf, 14, 2);
    uintToStr(score, buf, 6);
    VDP_drawTextBG(WINDOW, buf, 33, 1);
    if (enemyHudTimer) {
        enemyHudTimer--;
        Ent* e = &ents[enemyHudIdx];
        VDP_drawTextBG(WINDOW, DEFS[e->type].name, 20, 1);
        drawBar(20, 2, e->hp, DEFS[e->type].hp, 10, 3);
        if (!enemyHudTimer) {
            VDP_fillTileMapRect(WINDOW, TILE_ATTR_FULL(PAL0, TRUE, FALSE, FALSE, tileHud), 20, 1, 10, 2);
        }
    }
    if (goTimer) {
        goTimer--;
        if ((goTimer >> 4) & 1) VDP_drawTextBG(WINDOW, "GO >>", 33, 2);
        else VDP_fillTileMapRect(WINDOW, TILE_ATTR_FULL(PAL0, TRUE, FALSE, FALSE, tileHud), 33, 2, 5, 1);
    }
}

/* ------------------------------------------------------------------ entita */
static void setAnim(Ent* e, u8 anim, u8 frame)
{
    e->anim = anim; e->frame = frame;
}

static void setState(Ent* e, u8 st)
{
    e->state = st; e->t = 0;
}

static Ent* spawn(u8 type, s32 xpx, s32 ypx)
{
    for (u16 i = (type == T_HERO ? 0 : 1); i < MAX_ENTS; i++) {
        Ent* e = &ents[i];
        if (e->active) continue;
        memset(e, 0, sizeof(Ent));
        const Def* d = &DEFS[type];
        e->active = 1; e->type = type;
        e->x = TOFP(xpx); e->y = TOFP(ypx); e->z = 0;
        e->hp = d->hp; e->facing = 1;
        e->spr = SPR_addSprite(d->spr, -64, -96, TILE_ATTR(d->pal, FALSE, FALSE, FALSE));
        e->shadow = SPR_addSprite(&spr_items, -64, -96, TILE_ATTR(PAL3, FALSE, FALSE, FALSE));
        SPR_setAnimAndFrame(e->shadow, 0, 0);
        SPR_setDepth(e->shadow, SPR_MAX_DEPTH);
        e->aiTimer = 30 + (random() & 31);
        setState(e, ST_IDLE);
        return e;
    }
    return NULL;
}

static void despawn(Ent* e)
{
    if (e->spr) SPR_releaseSprite(e->spr);
    if (e->shadow) SPR_releaseSprite(e->shadow);
    e->spr = e->shadow = NULL;
    e->active = 0;
}

static u16 enemiesAlive(void)
{
    u16 n = 0;
    for (u16 i = 1; i < MAX_ENTS; i++) if (ents[i].active) n++;
    return n;
}

static void startAttack(Ent* e, u8 atk)
{
    setState(e, ST_ATTACK);
    e->atk = atk; e->hitDone = 0; e->hitSomething = 0;
    if (atk != A_EPUNCH && atk != A_EKICK && atk != A_BPUNCH) SFX_SWING();
}

static void knockDown(Ent* t, s8 dir, s16 power)
{
    setState(t, ST_FALL);
    t->vz = 48 + power;
    t->vx = dir * 22;
    t->facing = -dir;
    if (t->z <= 0) t->z = 1;
}

/* colpisce t con l'attacco di a: ritorna 1 se colpito */
static u8 applyHit(Ent* a, Ent* t, const Atk* k)
{
    if (!t->active || t->invul) return 0;
    if (t->state == ST_FALL || t->state == ST_DOWN || t->state == ST_RISE || t->state == ST_DEAD) return 0;
    s16 dx = (s16)PX(t->x - a->x);
    s16 dy = (s16)PX(t->y - a->y);
    s16 dz = (s16)PX(t->z - a->z);
    s16 fdx = dx * a->facing;
    s16 hw = DEFS[t->type].halfw - 12;
    if (dy < -10 || dy > 10) return 0;
    if (dz < -36 || dz > 36) return 0;
    if (k->both) { if (dx < -k->rmax - hw || dx > k->rmax + hw) return 0; }
    else if (fdx < k->rmin || fdx > k->rmax + hw) return 0;

    s8 dir = (dx >= 0) ? 1 : -1;
    t->hp -= k->dmg;
    hitstop = k->kd ? 5 : 3;
    if (a->type == T_HERO) {
        score += 10;
        enemyHudIdx = t - ents; enemyHudTimer = 120;
    }
    /* il boss va a terra solo con gli attacchi pesanti e quando ha subito parecchio */
    u8 kd = k->kd || t->hp <= 0;
    if (kd && t->type == T_BOSS && t->hp > 0 && (random() & 1)) kd = 0;
    if (kd) {
        knockDown(t, dir, t->hp <= 0 ? 16 : 0);
        SFX_HEAVY();
    } else {
        setState(t, ST_HURT);
        t->facing = -dir;
        t->x += dir * TOFP(2);
        SFX_HIT();
    }
    return 1;
}

static void doHits(Ent* a)
{
    const Atk* k = &ATK[a->atk];
    if (a->type == T_HERO) {
        for (u16 i = 1; i < MAX_ENTS; i++)
            if (applyHit(a, &ents[i], k)) a->hitSomething = 1;
        /* casse */
        for (u16 i = 0; i < 3; i++) {
            Prop* p = &props[i];
            if (!p->active || p->broken) continue;
            s16 dx = (s16)PX(p->x - a->x) * a->facing, dy = (s16)PX(p->y - a->y);
            if (dy > -10 && dy < 10 && dx > 0 && dx < 40) {
                p->broken = 1; p->food = 1;
                SPR_setFrame(p->spr, 2);
                SFX_HEAVY();
                score += 50;
            }
        }
    } else {
        applyHit(a, &hero, k);
    }
}

static void clampToScreen(Ent* e)
{
    s32 minx = TOFP(camX + 12), maxx = TOFP(camX + SCREEN_W - 12);
    if (e->x < minx) e->x = minx;
    if (e->x > maxx) e->x = maxx;
    if (e->y < TOFP(Y_MIN)) e->y = TOFP(Y_MIN);
    if (e->y > TOFP(Y_MAX)) e->y = TOFP(Y_MAX);
}

/* stati comuni (colpito, a terra, ...). Ritorna 1 se ha gestito lo stato */
static u8 commonStates(Ent* e)
{
    switch (e->state) {
    case ST_HURT:
        setAnim(e, AN_HURT, 0);
        if (e->t >= 16) setState(e, ST_IDLE);
        return 1;
    case ST_FALL:
        setAnim(e, AN_FALL, 0);
        e->x += e->vx;
        e->z += e->vz;
        e->vz -= GRAVITY;
        if (e->z <= 0 && e->vz < 0) {
            e->z = 0;
            setState(e, ST_DOWN);
            SFX_HEAVY();
        }
        return 1;
    case ST_DOWN:
        setAnim(e, AN_FALL, 1);
        if (e->hp <= 0) { setState(e, ST_DEAD); return 1; }
        if (e->t >= 40) setState(e, ST_RISE);
        return 1;
    case ST_RISE:
        setAnim(e, AN_FALL, 2);
        if (e->t >= 14) { setState(e, ST_IDLE); if (e->invul < 40) e->invul = 40; }
        return 1;
    case ST_DEAD:
        setAnim(e, AN_FALL, 1);
        return 1;
    }
    return 0;
}

/* ------------------------------------------------------------------ giocatore */
static void heroUpdate(void)
{
    Ent* e = &hero;
    u16 press = pad & ~padOld;
    if (e->invul) e->invul--;
    if (e->comboTimer) { e->comboTimer--; if (!e->comboTimer) e->combo = 0; }

    if (e->state == ST_DEAD) {
        if (e->t > 60) {
            if (lives > 0) {
                lives--;
                e->hp = HERO_HP; e->invul = 150;
                setState(e, ST_RISE);
                /* respinge i nemici vicini */
                for (u16 i = 1; i < MAX_ENTS; i++) {
                    Ent* n = &ents[i];
                    if (n->active && n->state != ST_DEAD && n->type != T_BOSS)
                        knockDown(n, (n->x >= e->x) ? 1 : -1, 0);
                }
            } else gameResult = 2;
        }
        setAnim(e, AN_FALL, 1);
        return;
    }
    if (commonStates(e)) {
        if (e->state == ST_DOWN && e->hp <= 0) setState(e, ST_DEAD);
        clampToScreen(e);
        return;
    }

    s16 mx = 0, my = 0;
    if (pad & BUTTON_LEFT) mx = -1;
    if (pad & BUTTON_RIGHT) mx = 1;
    if (pad & BUTTON_UP) my = -1;
    if (pad & BUTTON_DOWN) my = 1;

    switch (e->state) {
    case ST_IDLE:
    case ST_WALK:
        if ((press & BUTTON_A) && e->hp > 8) {
            e->hp -= 8;
            startAttack(e, A_SPECIAL);
            e->invul = 26;
            break;
        }
        if (press & BUTTON_B) {
            static const u8 chain[4] = { A_JAB, A_JAB2, A_CROSS, A_KICK };
            startAttack(e, chain[e->combo]);
            break;
        }
        if (press & BUTTON_C) {
            setState(e, ST_JUMP);
            e->vz = 84; e->vx = mx * 24; e->hitDone = 1;
            SFX_JUMP();
            break;
        }
        if (mx) e->facing = mx;
        e->x += mx * DEFS[T_HERO].spdx;
        e->y += my * DEFS[T_HERO].spdy;
        if (mx || my) {
            if (e->state != ST_WALK) setState(e, ST_WALK);
            setAnim(e, AN_WALK, (e->t >> 3) & 3);
        } else {
            if (e->state != ST_IDLE) setState(e, ST_IDLE);
            setAnim(e, AN_IDLE, (e->t >> 5) & 1);
        }
        break;

    case ST_ATTACK: {
        const Atk* k = &ATK[e->atk];
        if (e->atk == A_SPECIAL) {
            setAnim(e, AN_SPECIAL, (e->t >> 2) & 1);
            if (((e->t >> 2) & 1) != (((e->t - 1) >> 2) & 1)) e->facing = -e->facing;
            if (e->t == k->active || e->t == k->active + 8) doHits(e);
        } else {
            setAnim(e, k->anim, e->t >= k->f1 ? 1 : 0);
            if (e->t == k->active) doHits(e);
            if (e->t > k->active && (press & BUTTON_B)) e->queued = 1;
        }
        if (e->t >= k->total) {
            if (e->atk != A_SPECIAL && e->hitSomething && e->combo < 3) {
                e->combo++; e->comboTimer = 24;
            } else {
                e->combo = 0;
            }
            if (e->atk == A_KICK) e->combo = 0;
            setState(e, ST_IDLE);
            if (e->queued) {
                static const u8 chain[4] = { A_JAB, A_JAB2, A_CROSS, A_KICK };
                e->queued = 0;
                startAttack(e, chain[e->combo]);
            }
        }
        break;
    }

    case ST_JUMP:
        e->x += e->vx;
        e->z += e->vz;
        e->vz -= GRAVITY;
        if ((press & BUTTON_B) && e->hitDone) { e->hitDone = 0; e->atk = A_JKICK; SFX_SWING(); }
        if (!e->hitDone && e->atk == A_JKICK) {
            setAnim(e, AN_JKICK, 0);
            u8 hit = 0;
            for (u16 i = 1; i < MAX_ENTS; i++) hit |= applyHit(e, &ents[i], &ATK[A_JKICK]);
            if (hit) e->hitDone = 2;
        } else if (e->hitDone == 2) setAnim(e, AN_JKICK, 0);
        else setAnim(e, AN_JUMP, 0);
        if (e->z <= 0 && e->vz < 0) {
            e->z = 0; e->atk = 0; e->hitDone = 0;
            setState(e, ST_IDLE);
        }
        break;
    }
    clampToScreen(e);
}

/* ------------------------------------------------------------------ nemici */
static u16 countEngaged(void)
{
    u16 n = 0;
    for (u16 i = 1; i < MAX_ENTS; i++) if (ents[i].active && ents[i].engage) n++;
    return n;
}

static void enemyThink(Ent* e)
{
    /* sceglie il ruolo: attaccante (vicino) o in attesa (a distanza) */
    if (--e->aiTimer <= 0) {
        e->aiTimer = 60 + (random() & 63);
        if (e->type == T_BOSS) e->engage = 1;
        else if (!e->engage && countEngaged() < 2) e->engage = 1;
        else if (e->engage && (random() & 3) == 0) e->engage = 0;
        e->offY = (s16)(random() % 40) - 20;
    }
}

static void enemyUpdate(Ent* e)
{
    const Def* d = &DEFS[e->type];
    if (e->invul) e->invul--;

    if (e->state == ST_DEAD) {
        if (e->t > 50) {
            score += d->score;
            if (e - ents == enemyHudIdx) enemyHudTimer = 1;
            despawn(e);
        }
        return;
    }
    if (commonStates(e)) {
        if (e->entered) clampToScreen(e);
        return;
    }

    s16 dx = (s16)PX(hero.x - e->x);
    s16 dy = (s16)PX(hero.y - e->y);
    u8 heroOk = hero.state != ST_DEAD && hero.state != ST_DOWN && hero.state != ST_FALL;

    switch (e->state) {
    case ST_IDLE:
    case ST_WALK: {
        enemyThink(e);
        s16 side = (dx >= 0) ? -1 : 1;  /* da che lato del giocatore mi trovo */
        /* se quel lato e' contro il bordo dello schermo, gira dall'altra parte */
        if (side < 0 && hero.x < TOFP(camX + 56)) side = 1;
        if (side > 0 && hero.x > TOFP(camX + SCREEN_W - 56)) side = -1;
        s16 dist = e->engage ? (e->type == T_BOSS ? 48 : 36) : 100;
        s32 tx = hero.x + TOFP(side * dist);
        if (tx < TOFP(camX + 20)) tx = TOFP(camX + 20);
        if (tx > TOFP(camX + SCREEN_W - 20)) tx = TOFP(camX + SCREEN_W - 20);
        s32 ty = hero.y + (e->engage ? 0 : TOFP(e->offY));
        s16 ex = (s16)PX(tx - e->x), ey = (s16)PX(ty - e->y);
        s16 mx = 0, my = 0;
        if (ex > 3) mx = 1; else if (ex < -3) mx = -1;
        if (ey > 2) my = 1; else if (ey < -2) my = -1;
        if (!heroOk) { mx = 0; my = 0; }
        e->x += mx * d->spdx;
        e->y += my * d->spdy;
        for (u16 j = 1; j < MAX_ENTS; j++) {
            Ent* o = &ents[j];
            if (o == e || !o->active || o->state == ST_DEAD) continue;
            s16 ox = (s16)PX(e->x - o->x), oy = (s16)PX(e->y - o->y);
            if (ox > -18 && ox < 18 && oy > -8 && oy < 8) {
                e->y += (oy >= 0 ? 1 : -1) * 8;
                e->x += (ox >= 0 ? 1 : -1) * 8;
            }
        }
        e->facing = (dx >= 0) ? 1 : -1;
        if (mx || my) { if (e->state != ST_WALK) setState(e, ST_WALK); setAnim(e, AN_WALK, (e->t >> 3) & 3); }
        else { if (e->state != ST_IDLE) setState(e, ST_IDLE); setAnim(e, AN_IDLE, (e->t >> 5) & 1); }

        s16 adx = dx < 0 ? -dx : dx, ady = dy < 0 ? -dy : dy;
        if (heroOk && e->engage && ady <= 6 && adx <= (e->type == T_BOSS ? 58 : 46) && e->t > 16 && (random() & 15) == 0) {
            if (e->type == T_THUG) startAttack(e, A_EPUNCH);
            else if (e->type == T_BRUTE) startAttack(e, (random() & 1) ? A_EKICK : A_EPUNCH);
            else startAttack(e, A_BPUNCH);
        } else if (heroOk && e->type == T_BOSS && adx > 90 && ady <= 10 && (random() & 63) == 0) {
            setState(e, ST_CHARGE_PREP);
        }
        break;
    }
    case ST_ATTACK: {
        const Atk* k = &ATK[e->atk];
        setAnim(e, k->anim, e->t >= k->f1 ? 1 : 0);
        if (e->t == k->active) doHits(e);
        if (e->t >= k->total) {
            setState(e, ST_IDLE);
            e->t = 0;
            /* pausa dopo l'attacco: il boss a volte fa un secondo colpo */
            if (e->type == T_BOSS && (random() & 1)) startAttack(e, A_BPUNCH);
        }
        break;
    }
    case ST_CHARGE_PREP:
        setAnim(e, AN_IDLE, (e->t >> 1) & 1);  /* trema: avviso della carica */
        e->facing = (dx >= 0) ? 1 : -1;
        if (e->t >= 24) { setState(e, ST_CHARGE); e->hitDone = 0; SFX_HEAVY(); }
        break;
    case ST_CHARGE:
        setAnim(e, AN_SPECIAL, 0);
        e->x += e->facing * TOFP(4);
        if (!e->hitDone && applyHit(e, &hero, &ATK[A_CHARGE])) e->hitDone = 1;
        if (e->t > 60 || (e->facing < 0 && e->x <= TOFP(camX + 20)) || (e->facing > 0 && e->x >= TOFP(camX + SCREEN_W - 20))) setState(e, ST_IDLE);
        break;
    }

    if (!e->entered && e->x > TOFP(camX + 16) && e->x < TOFP(camX + SCREEN_W - 16)) e->entered = 1;
    if (e->entered) clampToScreen(e);
}

/* ------------------------------------------------------------------ ondate e telecamera */
static void waveUpdate(void)
{
    if (waveIdx >= NUM_WAVES) return;
    const Wave* w = &WAVES[waveIdx];
    if (!waveActive) {
        if (camX >= w->camX) {
            camX = w->camX;
            waveActive = 1; spawnIdx = 0; spawnDelay = 0;
        }
        return;
    }
    if (spawnDelay) spawnDelay--;
    if (spawnIdx < w->n && !spawnDelay && enemiesAlive() < MAX_ENEMIES) {
        u8 left = (spawnIdx & 1) && camX > 0;
        s32 sx = left ? camX - 36 : camX + SCREEN_W + 36;
        s32 sy = Y_MIN + 8 + (random() % (Y_MAX - Y_MIN - 16));
        if (spawn(w->types[spawnIdx], sx, sy)) { spawnIdx++; spawnDelay = 50; }
    }
    if (spawnIdx >= w->n && enemiesAlive() == 0) {
        waveActive = 0;
        waveIdx++;
        if (waveIdx >= NUM_WAVES) gameResult = 1;
        else goTimer = 160;
    }
}

static void cameraUpdate(void)
{
    s32 maxCam = LEVEL_W - SCREEN_W;
    if (waveIdx < NUM_WAVES && WAVES[waveIdx].camX < maxCam) maxCam = WAVES[waveIdx].camX;
    if (waveActive) maxCam = camX;
    s32 target = PX(hero.x) - 150;
    if (target > camX) camX += (target - camX > 3) ? 3 : target - camX;
    if (camX > maxCam) camX = maxCam;
    if (camX < 0) camX = 0;
}

/* ------------------------------------------------------------------ oggetti (casse e cibo) */
static void propsInit(void)
{
    static const s16 pos[3][2] = { { 720, 140 }, { 1640, 150 }, { 2060, 146 } };
    for (u16 i = 0; i < 3; i++) {
        Prop* p = &props[i];
        p->active = 1; p->broken = 0; p->food = 0;
        p->x = TOFP(pos[i][0]); p->y = TOFP(pos[i][1]);
        p->spr = SPR_addSprite(&spr_items, -64, -64, TILE_ATTR(PAL3, FALSE, FALSE, FALSE));
        SPR_setAnimAndFrame(p->spr, 0, 1);
    }
}

static void propsUpdate(void)
{
    for (u16 i = 0; i < 3; i++) {
        Prop* p = &props[i];
        if (!p->active) continue;
        s16 sx = (s16)(PX(p->x) - camX) - 16, sy = (s16)PX(p->y) - 31;
        if (p->food == 1 && p->broken) {
            /* dopo un attimo al posto dei rottami compare il cibo */
            p->food = 2;
            SPR_setFrame(p->spr, 3);
        }
        if (p->food == 2) {
            s16 dx = (s16)PX(hero.x - p->x), dy = (s16)PX(hero.y - p->y);
            if (dx > -16 && dx < 16 && dy > -10 && dy < 10 && hero.state <= ST_WALK) {
                hero.hp += 48; if (hero.hp > HERO_HP) hero.hp = HERO_HP;
                score += 100;
                SFX_PICK();
                SPR_releaseSprite(p->spr); p->spr = NULL; p->active = 0;
                continue;
            }
        }
        if (sx < -40 || sx > SCREEN_W + 8) { SPR_setVisibility(p->spr, HIDDEN); continue; }
        SPR_setVisibility(p->spr, VISIBLE);
        SPR_setPosition(p->spr, sx, sy);
        SPR_setDepth(p->spr, -(s16)PX(p->y));
    }
}

/* ------------------------------------------------------------------ disegno */
static void drawEnt(Ent* e)
{
    if (!e->active) return;
    const Def* d = &DEFS[e->type];
    s16 sx = (s16)(PX(e->x) - camX), sy = (s16)PX(e->y), sz = (s16)PX(e->z);
    SPR_setAnimAndFrame(e->spr, e->anim, e->frame);
    SPR_setHFlip(e->spr, e->facing < 0);
    SPR_setPosition(e->spr, sx - d->ox, sy - sz - d->oy);
    SPR_setDepth(e->spr, -sy);
    u8 visible = 1;
    if (e->state == ST_DEAD && (e->t & 4)) visible = 0;
    if (e->invul && e->state != ST_ATTACK && (e->invul & 2)) visible = 0;
    u8 onScreen = (sx > -48 && sx < SCREEN_W + 48);
    SPR_setVisibility(e->spr, (visible && onScreen) ? VISIBLE : HIDDEN);
    SPR_setVisibility(e->shadow, onScreen ? VISIBLE : HIDDEN);
    SPR_setPosition(e->shadow, sx - 16, sy - 28);
}

/* ------------------------------------------------------------------ schermate */
static void waitStart(void)
{
    u16 old = JOY_readJoypad(JOY_1);
    while (1) {
        u16 p = JOY_readJoypad(JOY_1);
        if ((p & ~old) & (BUTTON_START | BUTTON_A | BUTTON_B | BUTTON_C)) break;
        old = p;
        sfxUpdate();
        SYS_doVBlankProcess();
    }
}

static void centerTextOn(VDPPlane plane, const char* s, u16 y)
{
    VDP_drawTextBG(plane, s, (40 - strlen(s)) / 2, y);
}
#define centerText(s, y) centerTextOn(WINDOW, s, y)

static void fullWindowMessage(const char* l1, const char* l2)
{
    SPR_reset();
    SPR_update();
    VDP_setWindowVPos(FALSE, 28);
    VDP_fillTileMapRect(WINDOW, TILE_ATTR_FULL(PAL0, TRUE, FALSE, FALSE, tileHud), 0, 0, 40, 28);
    centerText(l1, 11);
    centerText(l2, 14);
}

static void titleScreen(void)
{
    SPR_reset();
    VDP_setHorizontalScroll(BG_A, 0);
    VDP_setHorizontalScroll(BG_B, 0);
    VDP_clearPlane(BG_A, TRUE);
    VDP_setWindowVPos(FALSE, 0);
    centerTextOn(BG_A, "M O L O   9", 6);
    centerTextOn(BG_A, "LIVELLO 1 - IL PORTO", 8);
    centerTextOn(BG_A, "B PUGNO   C SALTO   A SPECIALE", 24);
    Sprite* s = SPR_addSprite(&spr_hero, 120, 104, TILE_ATTR(PAL2, FALSE, FALSE, FALSE));
    SPR_setAnimAndFrame(s, AN_IDLE, 0);
    u16 old = JOY_readJoypad(JOY_1), t = 0;
    while (1) {
        u16 p = JOY_readJoypad(JOY_1);
        if ((p & ~old) & (BUTTON_START | BUTTON_A | BUTTON_B | BUTTON_C)) break;
        old = p;
        t++;
        SPR_setAnimAndFrame(s, AN_IDLE, (t >> 5) & 1);
        VDP_setHorizontalScroll(BG_B, -(t >> 1));
        if ((t & 31) == 0) {
            if (t & 32) VDP_clearTextBG(BG_A, 14, 21, 12);
            else centerTextOn(BG_A, "PREMI START", 21);
        }
        SPR_update();
        SYS_doVBlankProcess();
    }
    SPR_releaseSprite(s);
    VDP_clearPlane(BG_A, TRUE);
}

static void playLevel(void)
{
    memset(ents, 0, sizeof(ents));
    SPR_reset();
    camX = 0; waveIdx = 0; waveActive = 0; spawnIdx = 0;
    score = 0; lives = START_LIVES; hitstop = 0; goTimer = 0;
    enemyHudTimer = 0; gameResult = 0; frameCount = 0;

    lvInit();
    VDP_setHorizontalScroll(BG_B, 0);
    hudInit();

    spawn(T_HERO, 60, 170);
    hero.invul = 60;
    propsInit();
    padOld = 0xFFFF;

    while (!gameResult) {
        pad = JOY_readJoypad(JOY_1);
        if ((pad & ~padOld) & BUTTON_START) {
            /* pausa */
            VDP_drawTextBG(WINDOW, "PAUSA", 17, 0);
            padOld = pad;
            while (1) {
                u16 p = JOY_readJoypad(JOY_1);
                if ((p & ~padOld) & BUTTON_START) break;
                padOld = p;
                SYS_doVBlankProcess();
            }
            VDP_fillTileMapRect(WINDOW, TILE_ATTR_FULL(PAL0, TRUE, FALSE, FALSE, tileHud), 17, 0, 5, 1);
            pad = JOY_readJoypad(JOY_1);
        }

        if (hitstop) hitstop--;
        else {
            frameCount++;
            for (u16 i = 0; i < MAX_ENTS; i++) if (ents[i].active) ents[i].t++;
            heroUpdate();
            for (u16 i = 1; i < MAX_ENTS; i++) if (ents[i].active) enemyUpdate(&ents[i]);
            cameraUpdate();
            waveUpdate();
        }
        padOld = pad;

        for (u16 i = 0; i < MAX_ENTS; i++) drawEnt(&ents[i]);
        propsUpdate();
        hudUpdate();
        sfxUpdate();

        lvScroll(camX);
        VDP_setHorizontalScrollVSync(BG_B, -(s16)(camX >> 2));
        SPR_update();
        SYS_doVBlankProcess();
    }

    for (u16 i = 0; i < 60; i++) { sfxUpdate(); SPR_update(); SYS_doVBlankProcess(); }
    {
        char buf[24] = "PUNTI ";
        uintToStr(score, buf + 6, 6);
        if (gameResult == 1) fullWindowMessage("LIVELLO COMPLETATO!", buf);
        else fullWindowMessage("GAME OVER", buf);
    }
    waitStart();
}

/* ------------------------------------------------------------------ main */
int main(bool hardReset)
{
    if (!hardReset) SYS_hardReset();

    VDP_setScreenWidth320();
    SPR_initEx(400);
    DMA_initEx(160, 0, 0);
    JOY_init();
    PSG_reset();

    /* VRAM: cielo, HUD, poi il pool dei tile del livello fino all'area degli sprite */
    u16 idx = TILE_USER_INDEX;
    VDP_drawImageEx(BG_B, &img_sky, TILE_ATTR_FULL(PAL1, FALSE, FALSE, FALSE, idx), 0, 0, FALSE, TRUE);
    idx += img_sky.tileset->numTile;
    tileHud = idx;
    VDP_loadTileData(hudTiles, tileHud, 4, DMA);
    lvBase = tileHud + 4;
    if (lvBase + LV_POOL > TILE_SPRITE_INDEX) SYS_die("VRAM: pool del livello troppo grande");

    PAL_setPalette(PAL0, levelPal, DMA);
    PAL_setPalette(PAL1, img_sky.palette->data, DMA);
    PAL_setPalette(PAL2, spr_hero.palette->data, DMA);
    PAL_setPalette(PAL3, spr_thug.palette->data, DMA);
    VDP_setTextPalette(PAL0);
    VDP_setTextPriority(TRUE);

    while (1) {
        titleScreen();
        setRandomSeed(GET_VCOUNTER ^ (u16)vtimer);
        playLevel();
    }
    return 0;
}
