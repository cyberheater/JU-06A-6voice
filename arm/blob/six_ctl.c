/* six_ctl.c - JUNO-60 voices 5 and 6: ARM-side control (DSP parameter writes).
 *
 * Roland's synth object O (0x60108990) drives voices 1-4 through 4 sub-objects per class. A shadow copy O2
 * gets its own sub-objects: slot 0 = voice 5 (core 0), slot 1 = voice 6 (core 1), slots 2-3 = dummies that
 * write to a spare DSP word. Roland's own handlers then run on O2 unchanged.
 *   voice 5: core 0, A0A0.., C0C0..C0E3 (= voice 2's C078.. + 0x48), DCO param C0BA
 *   voice 6: core 1, A0C0.., C0C0..C0E3 (= voice 4's C071.. + 0x4F), DCO param C0B3
 * Hooks (synth vtable 0x6008A5CC): vt[4] init, vt[5..7], vt[10] resend-all, vt[13] parameter change.
 * Everything only in JUNO-60 mode (O+0xD4 == 0); JUNO-106 mode runs Roland's code alone. */
#include "hooks.h"

#define O        ((unsigned char *)0x60108990)
#define OSIZE    0x1E4
#define MODEL    (*(volatile int *)(O + 0xD4))
#define PTR(o, off) (*(void **)((unsigned char *)(o) + (off)))

typedef int  (*vt13_t)(void *, int, int, int);
typedef void (*vt4_t)(void *, int, int, int);
#define orig_vt4  ((vt4_t) FN(0x6001E69C))
#define orig_vt5  ((vt4_t) FN(0x6001E86C))
#define orig_vt6  ((vt4_t) FN(0x6001E8E0))
#define orig_vt7  ((vt4_t) FN(0x6001E950))
#define orig_vt10 ((vt4_t) FN(0x6001E9C4))
#define orig_vt13 ((vt13_t)FN(0x60020610))

typedef void (*m1_t)(void *);
typedef void (*m3_t)(void *, int, int);
typedef void (*m4_t)(void *, int, int, int);
#define M1(a) ((m1_t)FN(a))
#define M3(a) ((m3_t)FN(a))
#define M4(a) ((m4_t)FN(a))

/* JUNO-60 per-voice classes: offset in O, size, A-descriptor fields, C-index fields */
struct cls { unsigned short off, size; unsigned char na, nc; unsigned char a[5], c[14]; };
static const struct cls CL[5] = {
    { 0x64, 0x20, 4, 3,  {4, 8, 0xc, 0x10},          {0x14, 0x18, 0x1c} },                              /* ctrl */
    { 0x74, 0x1c, 0, 5,  {0},                        {8, 0xc, 0x10, 0x14, 0x18} },                      /* env  */
    { 0x90, 0x60, 5, 14, {0x10, 0x14, 0x18, 0x1c, 0x20},
                         {0x24,0x28,0x2c,0x30,0x34,0x38,0x3c,0x40,0x44,0x48,0x4c,0x50,0x54,0x58} },   /* dco (+0x5c DCO param) */
    { 0xA0, 0x1c, 1, 5,  {4},                        {8, 0xc, 0x10, 0x14, 0x18} },                      /* vca/hpf */
    { 0xB0, 0x90, 1, 9,  {0x68},                     {0x6c,0x70,0x74,0x78,0x7c,0x80,0x84,0x88,0x8c} },  /* vcf  */
};
/* new voices: source slot in O, core, A-index delta, C-index delta, DCO param */
struct nv { int src, core, ad, cd, dco; };
static const struct nv NV[2] = { { 1, 0, -0x20, 0x48, 0xBA }, { 3, 1, +0x20, 0x4F, 0xB3 } };
#define SPARE 0xFF                              /* A0FF / C0FF: written by the dummies, read by nobody */

/* per-voice "analog" values (Roland's per-slot tables 0x6005CD5C / 0x6005CD8C), chosen for voices 5-6 */
static const int   VCF_A[2] = { 7, -6 }, VCF_B[2] = { 5, -8 };
static const u32   DCO_C[2] = { 0x3C9374BC /* 0.018 */, 0x3C449BA6 /* 0.012 */ };
static const int   UNISON_DET[2] = { 10, -2 }; /* Roland's voices 1-4: 0, -10, -5, +5 */

static unsigned char o2[OSIZE] __attribute__((aligned(8)));
static unsigned char objs[4][5][0x90] __attribute__((aligned(8)));     /* [voice5, voice6, dummy0, dummy1][class] */
static u32 descs[4][11][6];
static int ready;

static void cpy(void *d, const void *s, int n) { unsigned char *a = d; const unsigned char *b = s; while (n--) *a++ = *b++; }
static void *ext(int v, int k) { return objs[v][k]; }

static void ensure_init(void) {
    int v, k, i, nd;
    if (ready) return;
    for (v = 0; v < 4; v++) {
        const struct nv *n = &NV[v & 1];
        nd = 0;
        for (k = 0; k < 5; k++) {
            const struct cls *c = &CL[k];
            u32 *o = (u32 *)objs[v][k];
            cpy(o, PTR(O, c->off + 4 * n->src), c->size);
            o[0] = n->core;
            for (i = 0; i < c->na; i++) {
                u32 *d = descs[v][nd++];
                cpy(d, (void *)o[c->a[i] / 4], 24);
                d[2] = v < 2 ? d[2] + n->ad : SPARE;
                o[c->a[i] / 4] = (u32)d;
            }
            for (i = 0; i < c->nc; i++) o[c->c[i] / 4] = v < 2 ? o[c->c[i] / 4] + n->cd : SPARE;
            if (k == 2) o[0x5c / 4] = v < 2 ? (u32)n->dco : SPARE;
            if (k == 1) o[1] = 4 + (v & 1);                 /* env: voice number */
        }
    }
    cpy(o2, O, OSIZE);
    for (k = 0; k < 5; k++)
        for (i = 0; i < 4; i++) PTR(o2, CL[k].off + 4 * i) = ext(i < 2 ? i : i, k);
    ready = 1;
}

/* copy O's global caches into O2, keep O2's per-voice ones (notes e0-ec, gates f0-fc, mutes 100-10c, 1c0-1cc) */
static void sync(void) {
    int i;
    for (i = 0xC8; i < OSIZE; i += 4)
        if (!((i >= 0xE0 && i < 0x110) || (i >= 0x1C0 && i < 0x1D0))) *(u32 *)(o2 + i) = *(u32 *)(O + i);
    *(int *)(o2 + 0xD4) = 0;                      /* O2 only ever drives the JUNO-60 objects */
}

static int per_voice(int id) {          /* parameters whose JUNO-60 handler touches the per-voice objects */
    return id == 0x00F || id == 0x149 || id == 0x14A || (id >= 0x26F && id <= 0x277) || (id >= 0x27C && id <= 0x282) ||
           id == 0x288 || id == 0x289 || (id >= 0x28F && id <= 0x292) || (id >= 0x2A2 && id <= 0x2A5);
}


/* push every per-voice parameter (from the parameter store) and the init constants to voices 5-6 */
static const unsigned short PV_IDS[] = { 0x00F, 0x149, 0x14A, 0x26F, 0x270, 0x271, 0x272, 0x273, 0x274, 0x275, 0x276, 0x277,
    0x27C, 0x27D, 0x27E, 0x27F, 0x280, 0x281, 0x282, 0x288, 0x289, 0x28F, 0x290, 0x291, 0x292, 0x2A2, 0x2A3, 0x2A4, 0x2A5 };
static int group_of(int id) { return id < 0x68 ? 0 : id < 0x105 ? 1 : id < 0x1A1 ? 2 : id < 0x268 ? 3 : 4; }
static void ext_init_consts(void);
void six_resync(int force) {
    unsigned i;
    if (!force && MODEL != 0) return;
    ensure_init(); sync();
    ext_init_consts();
    for (i = 0; i < sizeof PV_IDS / sizeof PV_IDS[0]; i++) {
        int id = PV_IDS[i], v = read_param(group_of(id), id);
        sync(); orig_vt13(o2, id, 1, v);
        if (id == 0x2A5) { int k; for (k = 0; k < 2; k++) M3(0x60026856)(ext(k, 0), 1, 0x80 + (v == 3 ? UNISON_DET[k] : 0)); }
    }
}

int hook_vt13(void *obj, int id, int flag, int val) {
    int r;
    if (obj != (void *)O || MODEL != 0) return orig_vt13(obj, id, flag, val);
    ensure_init();
    if (id >= 0x113 && id <= 0x12A) {                     /* CTRL NOTE / CTRL GATE / MUTE 1..8 */
        int k = (id - 0x113) & 7, base = id - k;
        if (k < 4) return orig_vt13(obj, id, flag, val);
        if (k > 5) return 0;
        sync();
        return orig_vt13(o2, base + (k - 4), flag, val);
    }
    r = orig_vt13(obj, id, flag, val);
    if (per_voice(id)) {
        sync();
        orig_vt13(o2, id, flag, val);
        if (id == 0x2A5) {                                 /* ASSIGN MODE: unison detune for voices 5-6 */
            int v;
            for (v = 0; v < 2; v++)
                M3(0x60026856)(ext(v, 0), flag, 0x80 + (val == 3 ? UNISON_DET[v] : 0));
        }
    }
    return r;
}

void hook_vt10(void *obj, int a, int b, int c) {
    static const short ids[6] = { 0x117, 0x118, 0x11F, 0x120, 0x127, 0x128 };
    int i;
    orig_vt10(obj, a, b, c);
    if (obj != (void *)O || MODEL != 0 || !a) return;
    for (i = 0; i < 6; i++) hook_vt13(obj, ids[i], 1, read_param(2, ids[i]));
    six_resync(0);
}

void hook_vt4(void *obj, int a, int b, int c) {
    orig_vt4(obj, a, b, c);
    if (obj != (void *)O || MODEL != 0) return;
    six_resync(0);
}
static void ext_init_consts(void) {                             /* init constants, as Roland's per-voice loop */
    int v;
    for (v = 0; v < 2; v++) {
        void *ctl = ext(v, 0), *dco = ext(v, 2), *vca = ext(v, 3), *vcf = ext(v, 4);
        M3(0x60026856)(ctl, 1, 0x80);
        M3(0x6002718C)(dco, 1, 1);    M3(0x600271F8)(dco, 1, 0x80); M3(0x600274CA)(dco, 1, 0);
        M3(0x600274CC)(dco, 1, 1);    M3(0x60027504)(dco, 1, 0);    M3(0x6002753C)(dco, 1, 0xFF);
        M3(0x6002764A)(dco, 1, 0);    M3(0x6002764C)(dco, 1, 0);    M3(0x60027652)(dco, 1, 0);
        M3(0x600272F6)(dco, 1, 0xA);  M3(0x60027654)(dco, 1, (int)DCO_C[v]);
        M3(0x60027BD2)(vcf, 1, 0x80 + VCF_A[v]);  M3(0x60027C0C)(vcf, 1, 0x80 + VCF_B[v]);
        M4(0x60027AAC)(vcf, 1, 0, 0); M3(0x60027AF2)(vcf, 1, 0);
        M3(0x600277D2)(vca, 1, 0);
    }
}
static void ext_pair(void *obj, vt4_t f, int a, int b, int c, u32 mctl, u32 menv) {
    int v;
    f(obj, a, b, c);
    if (obj != (void *)O || MODEL != 0) return;
    ensure_init();
    for (v = 0; v < 2; v++) { M1(mctl)(ext(v, 0)); M1(menv)(ext(v, 1)); }
}
void hook_vt5(void *o, int a, int b, int c) { ext_pair(o, orig_vt5, a, b, c, 0x6002679A, 0x600269E0); }
void hook_vt6(void *o, int a, int b, int c) { ext_pair(o, orig_vt6, a, b, c, 0x6002679C, 0x600269F8); }
void hook_vt7(void *o, int a, int b, int c) { ext_pair(o, orig_vt7, a, b, c, 0x6002679E, 0x60026A06); }
