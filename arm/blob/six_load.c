/* six_load.c - model-load hook: in JUNO-60 mode load voice 5 / voice 6 into the empty helper slots (core 0 0x6700,
   core 1 0x6000) and the post program that mixes them in; in JUNO-106 mode clear what we left after Roland's
   0x22-byte helpers (Roland reloads its own post and helpers itself). Queues raised 8 -> 12 by the build. */
#include "hooks.h"
#include "vc_progs.h"
void six_resync(int force);
static const struct row r_v5   = { 0x6700, V5_PROG_WORDS * 4,   v5_prog };
static const struct row r_v6   = { 0x6000, V6_PROG_WORDS * 4,   v6_prog };
static const struct row r_post = { 0x1400, POST6_PROG_WORDS * 4, post6_prog };
static const u32 zeros[1200];
static const struct row z_v5 = { 0x6724, V5_PROG_WORDS * 4 - 0x24, zeros };
static const struct row z_v6 = { 0x6024, V6_PROG_WORDS * 4 - 0x24, zeros };
void model_load_hook(void *obj) {
    model_load_orig(obj);
    if (read_param(1, 0x6B) == 0) { enqueue_core0(&r_v5); enqueue_core0(&r_post); enqueue_core1(&r_v6); six_resync(1); }
    else { enqueue_core0(&z_v5); enqueue_core1(&z_v6); }
}
