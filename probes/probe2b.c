/* probe 2b: same hook as probe 2, but the no-ops go into an EXISTING slot: core-1 voice B (0x2500), reloaded
   after Roland's own row with 474 no-ops added before its end marker (JUNO-60 mode only). */
#include "hooks.h"
#include "vb_probe.h"
static const struct row rowvb = { 0x2500, VB_WORDS * 4, vb_prog };
void model_load_hook(void *obj) {
    model_load_orig(obj);
    if (read_param(1, 0x6B) == 0) enqueue_core1(&rowvb);
}
const u32 hdr[4] __attribute__((section(".hdr"), used)) = { 0x62584953u, (u32)model_load_hook, 0, 0 };
