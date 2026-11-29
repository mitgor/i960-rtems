/* One-frame Doom 2 experiment. RAM1 only: no flash, IRQ, DMA or ROM calls. */
#include "app1.h"
#include "engine_stage_identity.h"
#include "../../../game/doom/runtime/startup/checkpoint_api.h"
#include "../../../game/doom/runtime/heap.h"

#ifdef DOOM_ENGINE_CACHED
#define ENGINE_BASE 0xc0810000u
#define ENGINE_LIMIT 0xc08e0000u
#define ARENA_BASE 0xc08e0000u
#define ARENA_BYTES 0x00710000u
#else
#define ENGINE_BASE 0xc0600000u
#define ENGINE_LIMIT 0xc06e0000u
#define ARENA_BASE 0xc0810000u
#define ARENA_BYTES 0x007e0000u
#endif
#define ENGINE_ENTRY ENGINE_ENTRY_ADDRESS
#define ENGINE_RESULT ENGINE_RESULT_ADDRESS
#define WAD_BYTES 14604584u
#define RUN_OK 0x9601b001u
#define RUN_FAIL 0x9601b002u
#define RUN_TIMEOUT 0x9601b003u
extern const unsigned char engine_blob_start[], engine_blob_end[];
extern unsigned char runner_bss_start[], runner_bss_end[];
#if defined(DOOM_CACHE_UPPER) || defined(DOOM_LOWER_APP_PAGES)
/* Host exchange stays below the temporary cached upper bank. */
#define APP_CONTROL_ADDRESS 0xc0705000u
#else
#define APP_CONTROL_ADDRESS 0xc0805000u
#endif
static volatile unsigned int * const ctl = (volatile unsigned int *)APP_CONTROL_ADDRESS;
static volatile unsigned int * const wad = (volatile unsigned int *)(APP_CONTROL_ADDRESS + 4u * WAD1_BASE_WORD);
static volatile unsigned int * const eng = (volatile unsigned int *)(APP_CONTROL_ADDRESS + 4u * ENG1_BASE_WORD);
static struct arena memory;
static struct doom_heap heap;
static struct doom_runtime_checkpoint api;
static unsigned int epoch, wad_seq, running, frames, key_seen;

#ifdef DOOM_SELECT_FRAME_FNV
static unsigned int frame_fnv_interval;
#endif

static void sync(void) { __asm__ volatile("syncf" ::: "memory"); }
static void invalidate(void) {
#if !defined(DOOM_CACHE_UPPER) && !defined(DOOM_LOWER_APP_PAGES)
    unsigned int scratch;
    __asm__ volatile("dcctl 2,0,%0" : "=r"(scratch) :: "memory");
#endif
}
#ifdef DOOM_CACHE_UPPER
#define LMT(a) (*(volatile unsigned int *)(a))
static unsigned int cache_owned;
static void cache_invalidate(void) {
    unsigned int scratch;
    __asm__ volatile("dcctl 2,0,%0" : "=r"(scratch) :: "memory");
}
static int cache_stock(void) {
    unsigned int status;
    __asm__ volatile("dcctl 4,0,%0" : "=r"(status) :: "memory");
    return LMT(0xff008100u) == 0u &&
           LMT(0xff008108u) == 0xc0000002u &&
           LMT(0xff00810cu) == 0xffc00001u &&
           LMT(0xff008110u) == 0xc0400002u &&
           LMT(0xff008114u) == 0xffe00001u && status == 0x8221u;
}
static int cache_restore(void) {
    if (!cache_owned) return cache_stock();
    sync();
    LMT(0xff008114u) = 0xff800000u;
    cache_invalidate();
    LMT(0xff008110u) = 0xc0400002u;
    LMT(0xff008114u) = 0xffe00001u;
    cache_invalidate();
    cache_owned = 0u;
    return cache_stock();
}
static int cache_enable(void) {
    if (!cache_stock()) return 0;
    sync();
    cache_owned = 1u;
    LMT(0xff008114u) = 0xffe00000u;
    cache_invalidate();
    LMT(0xff008110u) = 0xc0800002u;
    LMT(0xff008114u) = 0xff800001u;
    cache_invalidate();
    if (LMT(0xff008110u) != 0xc0800002u ||
        LMT(0xff008114u) != 0xff800001u) {
        if (!cache_restore()) __builtin_trap();
        return 0;
    }
    return 1;
}
#endif
static unsigned int hash(const volatile unsigned char *p, unsigned int n) {
    unsigned int i, h = 2166136261u;
    for (i = 0; i < n; ++i) h = (h ^ p[i]) * 16777619u;
    return h;
}
static int owner(void) { return running && !heap.fault; }
static int stopping(void) { invalidate(); return eng[ENG1_W_HOST_STOP] == ENG1_STOP; }
static int enter(void *unused) { (void)unused; return owner(); }
static void leave(void *unused) { (void)unused; }
static int progress(void *unused) { (void)unused; return owner() && !stopping(); }
static void *allocate(unsigned int n) { return owner() && !stopping() ? doom_heap_malloc(&heap, n) : 0; }
static void release(void *p) {
    if (!owner() || !doom_heap_free(&heap, p)) eng[ENG1_W_ERROR] = 0x10u;
}
static unsigned int clock_ms(void) { invalidate(); return eng[ENG1_W_HOST_MS]; }
static int wait_ms(unsigned int n) {
    unsigned int start, i;
    if (n > 1000u || stopping()) return -1;
    start = clock_ms();
    for (i = 0u; i < 100000000u; ++i) {
        if (stopping()) return -1;
        if (clock_ms() - start >= n) return 0;
    }
    eng[ENG1_W_ERROR] = 0x11u;
    return -1;
}
static int read_wad(unsigned int file, unsigned int off, void *dst, unsigned int n) {
    unsigned int token, i, seq, spins;
    volatile unsigned char *reply = (volatile unsigned char *)WAD1_DATA_ADDRESS;
    unsigned char *output = (unsigned char *)dst;
    if (!owner() || stopping() || file != 1u || !dst || !n || n > WAD1_BYTES ||
        off >= WAD_BYTES || n > WAD_BYTES - off || wad_seq == 0xffffffffu) return -1;
    token = doom_heap_borrow(&heap, dst, n);
    if (!token) { eng[ENG1_W_ERROR] = 0x12u; return -1; }
    seq = ++wad_seq;
    wad[WAD1_W_MAGIC] = WAD1_MAGIC;
    wad[WAD1_W_VERSION] = WAD1_VERSION;
    wad[WAD1_W_EPOCH] = epoch;
    wad[WAD1_W_OFFSET] = off;
    wad[WAD1_W_LENGTH] = n;
    wad[WAD1_W_STATE] = WAD1_PENDING;
    sync(); wad[WAD1_W_REQUEST_SEQ] = seq; sync();
    for (spins = 0u; spins < 100000000u; ++spins) {
        invalidate();
        if (stopping()) break;
        if (wad[WAD1_W_REPLY_SEQ] == seq) {
            unsigned int h;
            if (wad[WAD1_W_EPOCH] != epoch || wad[WAD1_W_REPLY_LENGTH] != n ||
                wad[WAD1_W_ERROR] || wad[WAD1_W_STATE] != WAD1_DONE) break;
            h = hash(reply, n);
            if (h != wad[WAD1_W_REPLY_FNV]) break;
            for (i = 0u; i < n; ++i) output[i] = reply[i];
            if (!doom_heap_return(&heap, dst, token)) break;
            eng[ENG1_W_READS] = seq;
            return (int)n;
        }
    }
    doom_heap_return(&heap, dst, token);
    eng[ENG1_W_ERROR] = 0x13u;
    return -1;
}
static int mark(unsigned int stage, unsigned int x, unsigned int y, unsigned int z) {
    unsigned int i, j, frame_hash = 2166136261u;
    if (!owner() || stopping()) return -1;
    if (stage == 101u) {
#ifdef DOOM_CONTINUOUS
        volatile unsigned int *key = ctl + ENG1_KEY_WORD;
        unsigned int seq = key[0];
        invalidate(); seq = key[0];
        if (seq == key_seen) return 1;
        if (seq != key_seen + 1u || key[2] != key_seen || key[1] > 0x1ffu) {
            eng[ENG1_W_ERROR] = 0x18u; return -1;
        }
        key_seen = seq;
        key[2] = seq; sync();
        return (int)(key[1] + 2u);
#else
        return 1;
#endif
    }
    if (stage == 102u) return 0;
    if (stage != 100u) return 1;
    if (z != frames + 1u || z >= 0xfffffffeu || y != 65536u ||
        x < ENGINE_BASE || x > ENGINE_BASE + ENGINE_SPAN_BYTES - y) {
        eng[ENG1_W_ERROR] = 0x14u;
        return -1;
    }
    frames = z;
#ifdef DOOM_SELECT_FRAME_FNV
    unsigned int checked = frame_fnv_interval == 1u || z == 1u || !(z % ENG1_FNV_PERIOD);
    if (!checked) frame_hash = 0u;
#endif
#ifdef DOOM_HOIST_FRAME_FNV
    unsigned int prime = 16777619u, byte_mask = 255u;
    /* GCC 3.3.6 otherwise materializes both constants on every word.
     * Tied register operands keep their values opaque across this point. */
    __asm__ volatile("" : "+r"(prime), "+r"(byte_mask));
#else
#define prime 16777619u
#define byte_mask 255u
#endif
    /* PIATVR exposes only odd 4 KiB pages. Copy to 16 odd pages in the
     * unused tail of the RAM1 window before publishing the frame. */
    for (i = 0u; i < 16u; ++i) {
        volatile unsigned int *to =
            (volatile unsigned int *)(ENG1_STAGE_ADDRESS + i * ENG1_STAGE_STRIDE);
        const volatile unsigned int *from = (const volatile unsigned int *)(x + i * 4096u);
#ifdef DOOM_SELECT_FRAME_FNV
        if (!checked) {
            for (j = 0u; j < 1024u; ++j) to[j] = from[j];
            continue;
        }
#endif
        for (j = 0u; j < 1024u; ++j) {
            unsigned int value = from[j];
            to[j] = value;
            frame_hash = (frame_hash ^ (value & byte_mask)) * prime;
            frame_hash = (frame_hash ^ ((value >> 8) & byte_mask)) * prime;
            frame_hash = (frame_hash ^ ((value >> 16) & byte_mask)) * prime;
            frame_hash = (frame_hash ^ (value >> 24)) * prime;
        }
    }
#ifndef DOOM_HOIST_FRAME_FNV
#undef prime
#undef byte_mask
#endif
    sync();
    eng[ENG1_W_FRAME_ADDRESS] = ENG1_STAGE_ADDRESS;
    eng[ENG1_W_FRAME_FNV] = frame_hash;
    eng[ENG1_W_STATE] = ENG1_FRAME;
    sync(); eng[ENG1_W_FRAME_SEQ] = z; sync();
    for (i = 0u; i < 1000000000u; ++i) {
        invalidate();
        /* STOP can race the host's ACK of this frame. It is an expected
         * bounded exit, not a frame-transfer timeout. */
        if (stopping()) return -1;
        if (eng[ENG1_W_FRAME_ACK] == z) {
#ifdef DOOM_CONTINUOUS
            return 1;
#else
            return -1; /* bounded stop after first checked frame */
#endif
        }
    }
    eng[ENG1_W_ERROR] = 0x15u;
    return -1;
}
static void bind(void) {
    unsigned int i;
    volatile unsigned char *p = (volatile unsigned char *)&api;
    static const unsigned char sha[32] = {
        0x10,0xd6,0x78,0x24,0xb1,0x10,0x25,0xdd,0xd9,0x19,0x8e,0x8c,0xfc,0x87,0xca,0x33,
        0x5e,0xe6,0xe2,0xd3,0xe6,0x3a,0xf4,0x18,0x0f,0xa9,0xb8,0xa4,0x71,0x89,0x32,0x55};
    for (i = 0u; i < sizeof(api); ++i) p[i] = 0u;
    api.base.io.magic = DOOM_API_MAGIC;
    api.base.io.version = DOOM_API_BATCH_VERSION;
    api.base.io.bytes = sizeof(api.base.io);
    api.base.io.features = DOOM_API_BATCH_FEATURES;
    api.base.io.pointer_bytes = 4u;
    api.base.io.little_endian = 1u;
    api.base.io.arena_bytes = ARENA_BYTES;
    api.base.io.max_read = 4096u;
    api.base.io.file_id = 1u;
    api.base.io.file_bytes = WAD_BYTES;
    for (i = 0u; i < 8u; ++i)
        api.base.io.sha256[i] = (unsigned int)sha[4u*i] | ((unsigned int)sha[4u*i+1u]<<8) |
            ((unsigned int)sha[4u*i+2u]<<16) | ((unsigned int)sha[4u*i+3u]<<24);
    api.base.io.allocate = allocate;
    api.base.io.release = release;
    api.base.io.ticks_ms = clock_ms;
    api.base.io.read = read_wad;
    api.base.magic = DOOM_OWNED_MAGIC;
    api.base.version = DOOM_CHECKPOINT_VERSION;
    api.base.bytes = sizeof(api);
    api.base.features = DOOM_CHECKPOINT_FEATURES;
    api.base.owner = (unsigned int (*)(void))owner;
    api.base.wait_ms = wait_ms;
    api.base.stopping = (unsigned int (*)(void))stopping;
    api.mark = mark;
}
unsigned int accele160_doom2_main(void) {
    unsigned int i, result, sp, h;
    struct doom_heap_hooks hooks;
    unsigned int (*entry)(const struct doom_runtime_owned *) =
        (unsigned int (*)(const struct doom_runtime_owned *))ENGINE_ENTRY;
    /* RAM1 copies only file bytes; zero the runner's NOLOAD region here. */
    for (i = 0u; i < (unsigned int)(runner_bss_end - runner_bss_start); ++i)
        runner_bss_start[i] = 0u;
    epoch = eng[ENG1_W_EPOCH];
    if (!epoch || eng[ENG1_W_MAGIC] || eng[ENG1_W_FRAME_ACK] ||
        engine_blob_end - engine_blob_start != ENGINE_FILE_BYTES ||
        ENGINE_BASE + ENGINE_SPAN_BYTES >= ENGINE_LIMIT) return RUN_FAIL;
    __asm__ volatile("mov sp,%0" : "=r"(sp));
    eng[ENG1_W_STACK_SP] = sp;
    eng[ENG1_W_ENGINE_RESULT_ADDRESS] = ENGINE_RESULT;
#ifdef DOOM_SELECT_FRAME_FNV
    frame_fnv_interval = eng[ENG1_W_FNV_REQUEST];
    if (frame_fnv_interval != 1u && frame_fnv_interval != ENG1_FNV_PERIOD) return RUN_FAIL;
    eng[ENG1_W_FNV_INTERVAL] = frame_fnv_interval;
#endif
    eng[ENG1_W_VERSION] = ENG1_VERSION;
    eng[ENG1_W_STATE] = ENG1_READY;
    sync(); eng[ENG1_W_MAGIC] = ENG1_MAGIC; sync();
    for (i = 0u; i < ENGINE_FILE_BYTES; ++i)
        ((volatile unsigned char *)ENGINE_BASE)[i] = engine_blob_start[i];
    for (; i < ENGINE_SPAN_BYTES; ++i)
        ((volatile unsigned char *)ENGINE_BASE)[i] = 0u;
    sync(); invalidate();
    h = hash((volatile unsigned char *)ENGINE_BASE, ENGINE_FILE_BYTES);
    eng[ENG1_W_ENGINE_FILE_FNV] = h;
    if (h != ENGINE_FILE_FNV ||
        !arena_init(&memory, (void *)ARENA_BASE, ARENA_BYTES)) {
        eng[ENG1_W_ERROR] = 0x16u; eng[ENG1_W_STATE] = ENG1_FAULT; return RUN_FAIL;
    }
    hooks.enter = enter; hooks.leave = leave; hooks.progress = progress; hooks.cookie = 0;
    running = 1u;
    if (!doom_heap_init(&heap, &memory, &hooks)) {
        eng[ENG1_W_ERROR] = 0x17u; eng[ENG1_W_STATE] = ENG1_FAULT; return RUN_FAIL;
    }
    bind();
    eng[ENG1_W_STATE] = ENG1_RUNNING;
#ifdef DOOM_CACHE_UPPER
    if (!cache_enable()) {
        eng[ENG1_W_ERROR] = 0x19u;
        eng[ENG1_W_STATE] = ENG1_FAULT;
        return RUN_FAIL;
    }
#endif
    result = entry(&api.base);
#ifdef DOOM_CACHE_UPPER
    if (!cache_restore()) {
        eng[ENG1_W_ERROR] = 0x1au;
        eng[ENG1_W_STATE] = ENG1_FAULT;
        __builtin_trap(); /* Never return to native ROM with a changed map. */
    }
#endif
    eng[ENG1_W_ENGINE_RETURN] = result;
    for (i = 0u; i < 12u; ++i)
        ctl[ENG1_RESULT_WORD + i] = ((volatile unsigned int *)ENGINE_RESULT)[i];
    running = 0u;
    eng[ENG1_W_STATE] = eng[ENG1_W_ERROR] ? ENG1_FAULT : ENG1_FINISHED;
    sync();
    return frames && !eng[ENG1_W_ERROR] ? RUN_OK : RUN_FAIL;
}
