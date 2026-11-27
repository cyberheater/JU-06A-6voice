/* Roland firmware entry points (JU-06A System 1.02 Appli), Thumb addresses */
#ifndef HOOKS_H
#define HOOKS_H
typedef unsigned int u32;
#define FN(addr) ((addr) | 1u)
/* parameter DB access as Roland's code does it (0x60021000: model read) */
typedef void (*db_open_t)(void *buf, int group, int zero);          /* 0x6000A37E */
typedef int  (*db_get_t)(void *buf, int id, int *out);              /* 0x6000A3B4 */
#define db_open ((db_open_t)FN(0x6000A37E))
#define db_get  ((db_get_t) FN(0x6000A3B4))
/* DSP program-row queues of the model loader: core 0 / core 1 */
typedef void (*enq_t)(const void *row);
#define enqueue_core0 ((enq_t)FN(0x60020D50))
#define enqueue_core1 ((enq_t)FN(0x60020D5A))
typedef void (*vfn_t)(void *obj);
#define model_load_orig ((vfn_t)FN(0x60020FB0))
struct row { u32 addr, bytes; const void *src; };
static inline int read_param(int group, int id) {
    u32 buf[4]; int v = 0;
    db_open(buf, group, 0);
    db_get(buf, id, &v);
    return v;
}
#endif
