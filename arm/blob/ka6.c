/* ka6.c - voice allocator for N voices (6 in JUNO-60 mode), a port of Roland's key_asgn.cpp (0x60004C4C-0x60006330).
 *
 * Roland's allocator (object K = 0x600C45B4) stays in charge in JUNO-106 mode and whenever CHAIN mode is on.
 * In JUNO-60 mode with chain off ("six mode") this one runs instead, with its own state. The casgn layer's calls
 * into key_asgn are redirected to the w_* wrappers below. Outputs are the same parameter writes Roland uses:
 * CTRL NOTE 0x113+v, CTRL GATE 0x11B+v, MUTE 0x123+v (v = 0..N-1; the parameter DB has 8 of each).
 * Poly, poly-with-portamento and solo are line-by-line ports with 4 -> N (checked against Roland at N = 4 in the
 * emulator). Unison follows Roland exactly at N = 4; at N = 6 it stacks all six on one note, 3+3 on two notes,
 * 2+2+2 on three, then one voice per note. */
#include "hooks.h"

#define K        ((void *)0x600C45B4)
#define KB(off)  (*(volatile unsigned char *)((unsigned char *)K + (off)))
#define KI(off)  (*(volatile int *)((unsigned char *)K + (off)))
#define SYNTH_MODEL (*(volatile int *)(0x60108990 + 0xD4))
#define MAXV 8
#ifndef NVOICES
#define NVOICES 6
#endif

typedef void (*f_ki)(void *, int);
typedef void (*f_k)(void *);
typedef void (*f_kii)(void *, int, int);
typedef void (*f_param)(void *, int, int, int);
typedef u32  (*f_time)(void);
#define r_setcount  ((f_ki) FN(0x600056F8))
#define r_monoinit  ((f_k)  FN(0x60004ED6))
#define r_setn      ((f_ki) FN(0x60004ED2))
#define r_chain     ((f_ki) FN(0x60006284))
#define r_portamode ((f_k)  FN(0x600057F0))
#define r_mono      ((f_kii)FN(0x6000517C))
#define r_unison    ((f_kii)FN(0x600054C0))
#define r_porta     ((f_kii)FN(0x60006070))
#define r_poly      ((f_kii)FN(0x60005EEA))
#define r_reset     ((f_k)  FN(0x60004F02))
#define r_param     ((f_param)FN(0x60004C4C))
#define r_time      ((f_time)FN(0x60004C40))

struct ka {
    unsigned char next, lastNote, lastVel, any, n, mono;   /* Roland +3, +1, +2, +5, +6, +0 */
    int vnote[MAXV];                                         /* +0x008 note per voice, -1 free */
    int lastv[MAXV];                                         /* +0x428 last note given to each voice */
    u32 ontime[MAXV];                                        /* +0x438 note-on time (porta chord sorting) */
    int ring[MAXV], ringIdx;                                 /* +0x64C, +0x65C recent allocations */
    int key[128];                                            /* +0x018 velocity per held key */
};
static struct ka S;
static int last_six = -1;

int hook_vt13(void *, int, int, int);
static void param(int id, int v) {
    r_param(K, 2, id, v);
    /* voices 5-6: also hand the value to the synth directly (the parameter store's dispatcher may only
       deliver voices 1-4) */
    if (id >= 0x113 && id <= 0x12A && ((id - 0x113) & 7) >= 4) hook_vt13((void *)0x60108990, id, 1, v);
}
#define BIT(i) (1u << (i))
#define ALL    ((1u << S.n) - 1)
static void gateOff(u32 m)                { int i; for (i = 0; i < S.n; i++) if (m & BIT(i)) param(0x11B + i, 0); }
static void noteGate(u32 m, int nt, int v){ int i; for (i = 0; i < S.n; i++) if (m & BIT(i)) { param(0x113 + i, nt); param(0x11B + i, v); } }
static void noteOnly(u32 m, int nt)       { int i; for (i = 0; i < S.n; i++) if (m & BIT(i)) param(0x113 + i, nt); }
static void muteOn(u32 m)                 { int i; for (i = 0; i < S.n; i++) if (m & BIT(i)) param(0x123 + i, 1); }
static void muteOff(u32 m)                { int i; for (i = 0; i < S.n; i++) if (m & BIT(i)) param(0x123 + i, 0); }
static void setV(u32 m, int v)            { int i; for (i = 0; i < S.n; i++) if (m & BIT(i)) S.vnote[i] = v; }
static u32  voicesOf(int note)            { u32 m = 0; int i; for (i = 0; i < S.n; i++) if (S.vnote[i] == note) m |= BIT(i); return m; }

/* 0x600056F8 / 0x60004E24: set the voice count, mute the free voices if nothing was played yet */
static void k_setcount(int n) {
    int i, busy = 0; u32 freem = 0;
    S.n = n;
    for (i = 0; i < n; i++) if (S.vnote[i] != -1) busy = 1;
    if (!busy) { if (!S.any) muteOn(ALL & ~BIT(S.next)); return; }
    for (i = 0; i < n; i++) if (S.vnote[i] == -1) freem |= BIT(i);
    if (!S.any) muteOn(freem);
}
/* 0x60004F02 */
static void k_reset(int n) {
    int i;
    S.lastNote = S.lastVel = S.next = 0; S.mono = 1;
    for (i = 0; i < 128; i++) S.key[i] = 0;
    for (i = 0; i < MAXV; i++) { S.vnote[i] = -1; S.lastv[i] = -1; }
    S.n = n; muteOff(ALL);
    S.mono = 1u << S.next;                                     /* 0x60004ED6 */
    k_setcount(n);
}
/* 0x6000630A static init of the ring */
static void k_ringinit(void) { int i; for (i = 0; i < MAXV; i++) S.ring[i] = -1; S.ringIdx = 0; }

/* 0x60005EEA: POLY (portamento off) */
static void k_poly(int note, int vel) {
    int i, n = S.n, found = -1, fr = -1, start; u32 m;
    S.any = 1;
    if (!vel) { m = voicesOf(note); gateOff(m); setV(m, -1); S.key[note] = 0; return; }
    S.lastVel = vel; S.lastNote = note;
    start = (S.next + 1) % n; S.next = start;
    for (i = 0; i < n; i++) {
        if (S.lastv[i] == note) found = i;
        if (fr == -1 && S.vnote[(start + i) % n] == -1) fr = (start + i) % n;
    }
    if (found == -1) found = fr != -1 ? fr : S.ring[(S.ringIdx + n - 1) % n];
    if (found < 0) found = 0;
    S.ring[S.ringIdx] = found; if (--S.ringIdx < 0) S.ringIdx = n - 1;
    S.next = found; S.lastv[found] = note; m = BIT(found);
    gateOff(m); noteGate(m, note, vel); setV(m, note); muteOff(m);
    S.key[note] = vel;
}
/* 0x60006070: POLY with portamento: chords played within 100 ticks get their notes sorted across the voices */
static void k_porta(int note, int vel) {
    int i, j, n = S.n, found = -1, cnt = 0, notes[MAXV]; u32 m, chord = 0, t;
    S.any = 1;
    if (!vel) { m = voicesOf(note); gateOff(m); setV(m, -1); S.key[note] = 0; return; }
    S.lastVel = vel; S.lastNote = note;
    for (i = 0; i < n; i++) if (S.vnote[i] == note || S.vnote[i] == -1) { found = i; break; }
    if (found == -1) { found = (S.next + 1) % n; gateOff(BIT(found)); setV(BIT(found), -1); S.key[note] = 0; }
    S.next = found; S.lastv[found] = note; m = BIT(found);
    noteGate(m, note, vel); setV(m, note); muteOff(m);
    S.key[note] = vel;
    t = r_time(); S.ontime[found] = t;
    for (i = 0; i < n; i++)
        if (S.vnote[i] != -1 && (u32)(t - S.ontime[i]) <= 100) { chord |= BIT(i); notes[cnt++] = S.vnote[i]; }
    for (i = 0; i < cnt; i++)
        for (j = cnt - 1; j > i; j--)
            if (notes[j - 1] > notes[j]) { int x = notes[j]; notes[j] = notes[j - 1]; notes[j - 1] = x; }
    for (i = 0, j = 0; i < n; i++)
        if (chord & BIT(i)) { int nt = notes[j++]; noteGate(BIT(i), nt, S.key[nt] & 0xFF); setV(BIT(i), nt); }
}
/* 0x6000517C: SOLO, lowest held key wins on release, legato pitch change while keys are held */
static void k_mono(int note, int vel) {
    int i, held = 0;
    S.mono = 1; S.any = 1;
    gateOff(ALL & ~1u); setV(~S.mono & 0xFF, -1);
    if (vel) {
        for (i = 0; i < 128; i++) if (S.key[i]) { held = 1; break; }
        S.key[note] = vel;
        if (held) noteOnly(S.mono, note); else noteGate(S.mono, note, vel);
        setV(S.mono, note); S.lastNote = note; S.lastVel = vel;
        return;
    }
    S.key[note] = 0;
    for (i = 0; i < 128; i++)
        if (S.key[i]) {
            if (S.lastNote != note) return;
            noteOnly(S.mono, i); setV(S.mono, i); S.lastNote = i;
            return;
        }
    gateOff(S.mono); setV(S.mono, -1);
}
/* 0x600054C0: UNISON (Roland exact at N = 4) */
static void k_unison(int note, int vel) {
    int i, n = S.n, h = n / 2; u32 lo = (1u << h) - 1, hi = ALL & ~lo, m;
    int loUni = 1, hiUni = 1, allFree = 1, lov = S.vnote[0], hiv = S.vnote[h];
    if (!vel) { m = voicesOf(note); gateOff(m); setV(m, -1); S.key[note] = 0; return; }
    S.key[note] = vel;
    for (i = 0; i < n; i++) { if (S.vnote[i] != -1) allFree = 0; }
    for (i = 1; i < h; i++) if (S.vnote[i] != lov) loUni = 0;
    for (i = h + 1; i < n; i++) if (S.vnote[i] != hiv) hiUni = 0;
    if (allFree) { noteGate(ALL, note, vel); setV(ALL, note); return; }
    if (loUni && hiUni) {
        if (lov == hiv) { gateOff(hi); noteGate(hi, note, vel); setV(hi, note); return; }   /* one note -> split */
        if (lov == -1)  { noteGate(lo, note, vel); setV(lo, note); return; }
        if (hiv == -1)  { noteGate(hi, note, vel); setV(hi, note); return; }
        if (n == 4) {                                                                       /* Roland: 3rd note */
            gateOff(8); noteGate(8, note, vel); setV(8, note); gateOff(1); setV(1, -1); S.next = 3; return;
        }
        m = BIT(h - 1) | BIT(n - 1);                                                         /* N = 6: 2+2+2 */
        gateOff(m); noteGate(m, note, vel); setV(m, note); S.next = n - 1; return;
    }
    for (i = 0; i < n; i++)
        if (S.vnote[i] == -1) { noteGate(BIT(i), note, vel); setV(BIT(i), note); S.next = i; return; }
    S.next = (S.next + 1) % n; m = BIT(S.next);
    gateOff(m); noteGate(m, note, vel); setV(m, note);
}
/* 0x600057F0: portamento mode switched on in poly: free voices get the last active note */
static void k_portamode(void) {
    int i, last = 0; u32 freem = 0;
    int busy = 0;
    for (i = 0; i < S.n; i++) if (S.vnote[i] != -1) busy = 1;
    if (!busy) {
        u32 nm = BIT(S.next);
        if (!S.any) { muteOff(nm); muteOn(ALL & ~nm); }
        return;
    }
    for (i = 0; i < S.n; i++) if (S.vnote[i] == -1) freem |= BIT(i);
    muteOn(freem);
    for (i = 0; i < S.n; i++) if (S.vnote[i] != -1) last = S.vnote[i] & 0xFF;
    for (i = S.n - 1; i >= 0; i--) if (S.vnote[i] == -1) S.next = i;
    noteGate(freem, last, S.lastVel);
}

/* ---- dispatch ---- */
static int six(void) { return SYNTH_MODEL == 0 && KB(0x648) == 0; }
static void all_off(void) {
    int i;
    for (i = 0; i < 8; i++) param(0x11B + i, 0);
    for (i = 0; i < 4; i++) KI(0x08 + 4 * i) = -1;
    for (i = 0; i < 128; i++) KI(0x18 + 4 * i) = 0;
    for (i = 0; i < MAXV; i++) S.vnote[i] = -1;
    for (i = 0; i < 128; i++) S.key[i] = 0;
}
static int inited;
static int check(void) {
    int s = six();
    if (!inited) { k_ringinit(); S.n = NVOICES; for (inited = 0; inited < MAXV; inited++) { S.vnote[inited] = -1; S.lastv[inited] = -1; } inited = 1; }
    if (s != last_six) { if (last_six != -1) all_off(); last_six = s; if (s) k_setcount(NVOICES); }
    return s;
}
void w_setcount(void *k, int n) { r_setcount(k, n); if (check()) k_setcount(NVOICES); }
void w_monoinit(void *k)        { r_monoinit(k);    if (check()) { int i; S.mono = BIT(S.next); (void)i; } }
void w_setn(void *k, int n)     { r_setn(k, n);     if (check()) S.n = NVOICES; }
void w_chain(void *k, int on)   { r_chain(k, on);   check(); }
void w_portamode(void *k)       { if (check()) k_portamode(); else r_portamode(k); }
void w_mono(void *k, int nt, int v)   { if (check()) k_mono(nt, v);   else r_mono(k, nt, v); }
void w_unison(void *k, int nt, int v) { if (check()) k_unison(nt, v); else r_unison(k, nt, v); }
void w_porta(void *k, int nt, int v)  { if (check()) k_porta(nt, v);  else r_porta(k, nt, v); }
void w_poly(void *k, int nt, int v)   { if (check()) k_poly(nt, v);   else r_poly(k, nt, v); }
void w_reset(void *k)                 { r_reset(k); check(); if (six()) k_reset(NVOICES); }

/* test entry points (emulator only): run this allocator with any N */
void t_reset(int n)            { if (!inited) { k_ringinit(); inited = 1; } k_reset(n); }
void t_ringinit(void)          { k_ringinit(); S.any = 0; }   /* = power-on state */
void t_setcount(int n)         { k_setcount(n); }
void t_poly(int nt, int v)     { k_poly(nt, v); }
void t_porta(int nt, int v)    { k_porta(nt, v); }
void t_mono(int nt, int v)     { k_mono(nt, v); }
void t_unison(int nt, int v)   { k_unison(nt, v); }
void t_portamode(void)         { k_portamode(); }
