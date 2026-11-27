/* probe 2: model-load hook. JUNO-60 mode: one extra core-1 program at the fresh address 0x6100 made of N
   one-word no-ops (pushes core 1 past its measured budget if, and only if, code at a new address runs).
   JUNO-106 mode: the same range is overwritten with zeros (Roland clears program memory with zeros). */
#include "hooks.h"
#define N_NOP 474
#define ADDR  0x6000
#define NHW   (2 + N_NOP + 4)                 /* prologue + no-ops + epilogue, halfwords (even) */
static u32 prog[NHW / 2];
static const u32 zeros[NHW / 2];
static const struct row row60  = { ADDR, NHW * 2, prog };
static const struct row row106 = { ADDR + 0x24, NHW * 2 - 0x24, zeros };   /* keep JUNO-106 helper 0x6000+0x22 */
static int built;
static void build_prog(void) {
    unsigned short hw[NHW]; int i, n = 0;
    hw[n++] = 0x0a02; hw[n++] = 0xff71;
    for (i = 0; i < N_NOP; i++) hw[n++] = 0x0001;
    hw[n++] = 0x0a02; hw[n++] = 0xff70; hw[n++] = 0x0b02; hw[n++] = 0x00f8;
    for (i = 0; i < NHW / 2; i++) prog[i] = ((u32)hw[2 * i] << 16) | hw[2 * i + 1];   /* upper half runs first */
    built = 1;
}
void model_load_hook(void *obj) {
    model_load_orig(obj);
    if (!built) build_prog();
    enqueue_core1(read_param(1, 0x6B) == 0 ? &row60 : &row106);
}
const u32 hdr[4] __attribute__((section(".hdr"), used)) = { 0x63584953u, (u32)model_load_hook, 0, 0 };
