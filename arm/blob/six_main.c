#include "hooks.h"
int  hook_vt13(void *, int, int, int);
void hook_vt4(void *, int, int, int), hook_vt5(void *, int, int, int), hook_vt6(void *, int, int, int),
     hook_vt7(void *, int, int, int), hook_vt10(void *, int, int, int);
void w_setcount(void *, int), w_monoinit(void *), w_setn(void *, int), w_chain(void *, int), w_portamode(void *),
     w_mono(void *, int, int), w_unison(void *, int, int), w_porta(void *, int, int), w_poly(void *, int, int), w_reset(void *);
void t_reset(int), t_ringinit(void), t_setcount(int), t_poly(int, int), t_porta(int, int), t_mono(int, int),
     t_unison(int, int), t_portamode(void);
void model_load_hook(void *);
/* header at 0x60340000 (read by the build script):
   [0] magic  [1..6] synth vt4, vt5, vt6, vt7, vt10, vt13  [7..16] allocator wrappers  [17..24] test entries */
const u32 hdr[26] __attribute__((section(".hdr"), used)) = {
    0x36584953u /* 'SIX6' */,
    (u32)hook_vt4, (u32)hook_vt5, (u32)hook_vt6, (u32)hook_vt7, (u32)hook_vt10, (u32)hook_vt13,
    (u32)w_setcount, (u32)w_monoinit, (u32)w_setn, (u32)w_chain, (u32)w_portamode,
    (u32)w_mono, (u32)w_unison, (u32)w_porta, (u32)w_poly, (u32)w_reset,
    (u32)t_reset, (u32)t_ringinit, (u32)t_setcount, (u32)t_poly, (u32)t_porta, (u32)t_mono, (u32)t_unison, (u32)t_portamode, (u32)model_load_hook };
