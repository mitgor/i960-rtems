/* RAM1 APP1 liveness probe. No flash access, DMA, IRQ, or ROM RTEMS calls. */
#include "app1.h"

static unsigned int fnv32(const volatile unsigned char *data, unsigned int length)
{
    unsigned int i, value = 2166136261u;
    for (i = 0u; i < length; ++i) value = (value ^ data[i]) * 16777619u;
    return value;
}

static unsigned int le32(const volatile unsigned char *p)
{
    return (unsigned int)p[0] | ((unsigned int)p[1] << 8) |
           ((unsigned int)p[2] << 16) | ((unsigned int)p[3] << 24);
}

static unsigned int wad_probe(volatile unsigned int *control,
                              unsigned int epoch, unsigned int file_bytes)
{
    volatile unsigned int *wad = control + WAD1_BASE_WORD;
    const volatile unsigned char *data =
        (const volatile unsigned char *)WAD1_DATA_ADDRESS;
    unsigned int i, scratch = 0u, hash, count, directory;
    if (file_bytes < WAD1_BYTES) return 0u;
    for (i = 0; i < 11u; ++i) wad[i] = 0u;
    wad[WAD1_W_MAGIC] = WAD1_MAGIC;
    wad[WAD1_W_VERSION] = WAD1_VERSION;
    wad[WAD1_W_EPOCH] = epoch;
    wad[WAD1_W_OFFSET] = 0u;
    wad[WAD1_W_LENGTH] = WAD1_BYTES;
    wad[WAD1_W_STATE] = WAD1_PENDING;
    __asm__ volatile("syncf" ::: "memory");
    wad[WAD1_W_REQUEST_SEQ] = 1u; /* publish request last */
    __asm__ volatile("syncf" ::: "memory");
    for (i = 0u; i < 100000000u; ++i) {
        __asm__ volatile("dcctl 2,0,%0" : "=r"(scratch) :: "memory");
        if (wad[WAD1_W_REPLY_SEQ] == 1u) {
            if (wad[WAD1_W_EPOCH] != epoch ||
                wad[WAD1_W_REPLY_LENGTH] != WAD1_BYTES ||
                wad[WAD1_W_ERROR] || wad[WAD1_W_STATE] != WAD1_DONE)
                return 0u;
            hash = fnv32(data, WAD1_BYTES);
            if (hash != wad[WAD1_W_REPLY_FNV] ||
                data[0] != 'I' || data[1] != 'W' ||
                data[2] != 'A' || data[3] != 'D') return 0u;
            count = le32(data + 4u);
            directory = le32(data + 8u);
            if (!count || directory > file_bytes ||
                count > (file_bytes - directory) / 16u) return 0u;
            return hash;
        }
    }
    return 0u;
}

unsigned int accele160_app1_main(volatile unsigned int *control)
{
    volatile unsigned int *app;
    unsigned int epoch, seq = 0u, spin, scratch = 0u, stack_sp;
    if (!control) return APP1_RETURN_ORDER;
    app = control + APP1_BASE_WORD;
    epoch = app[APP1_W_EPOCH];
    if (!epoch || app[APP1_W_MAGIC] || app[APP1_W_HOST_SEQ])
        return APP1_RETURN_ORDER;
    app[APP1_W_VERSION] = APP1_VERSION;
    app[APP1_W_ACK] = 0u;
    app[APP1_W_RESULT] = 0u;
    app[APP1_W_HEARTBEAT] = 0u;
    app[APP1_W_ERROR] = 0u;
    __asm__ volatile("mov sp,%0" : "=r"(stack_sp));
    app[APP1_W_STACK_SP] = stack_sp;
    app[APP1_W_STATE] = APP1_READY;
    __asm__ volatile("syncf" ::: "memory");
    app[APP1_W_MAGIC] = APP1_MAGIC; /* publish ready last */
    __asm__ volatile("syncf" ::: "memory");
    for (spin = 0u; spin < 100000000u; ++spin) {
        unsigned int incoming;
        /* PCI writes do not snoop the i960 data cache on this board. */
        __asm__ volatile("dcctl 2,0,%0" : "=r"(scratch) :: "memory");
        incoming = app[APP1_W_HOST_SEQ];
        if (incoming != seq) {
            unsigned int command, argument;
            if (incoming != seq + 1u) {
                app[APP1_W_ERROR] = APP1_RETURN_ORDER;
                app[APP1_W_STATE] = APP1_FAULT;
                __asm__ volatile("syncf" ::: "memory");
                return APP1_RETURN_ORDER;
            }
            command = app[APP1_W_COMMAND];
            argument = app[APP1_W_ARGUMENT];
            if (command == APP1_PING) {
                app[APP1_W_RESULT] = argument ^ APP1_PING_XOR;
            } else if (command == APP1_WAD_PROBE) {
                unsigned int hash = wad_probe(control, epoch, argument);
                if (hash) app[APP1_W_RESULT] = hash;
                else {
                    app[APP1_W_ERROR] = APP1_RETURN_ORDER;
                    app[APP1_W_STATE] = APP1_FAULT;
                }
            } else if (command == APP1_STOP) {
                app[APP1_W_RESULT] = 0u;
                app[APP1_W_STATE] = APP1_STOPPED;
            } else {
                app[APP1_W_ERROR] = APP1_RETURN_ORDER;
                app[APP1_W_STATE] = APP1_FAULT;
            }
            __asm__ volatile("syncf" ::: "memory");
            app[APP1_W_ACK] = incoming; /* reply publish last */
            __asm__ volatile("syncf" ::: "memory");
            seq = incoming;
            if (command == APP1_STOP && app[APP1_W_STATE] == APP1_STOPPED)
                return APP1_RETURN_OK;
            if (app[APP1_W_STATE] == APP1_FAULT)
                return APP1_RETURN_ORDER;
        }
        if ((spin & 0xffffu) == 0u) app[APP1_W_HEARTBEAT]++;
    }
    app[APP1_W_ERROR] = APP1_RETURN_TIMEOUT;
    app[APP1_W_STATE] = APP1_FAULT;
    __asm__ volatile("syncf" ::: "memory");
    return APP1_RETURN_TIMEOUT;
}
