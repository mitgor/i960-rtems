/* Copy an admitted, already-relocated engine to lower RAM without executing it. */
#include "engine_stage_identity.h"

#define STAGE_TARGET 0xc0600000u
#define STAGE_MAGIC 0x31475453u /* STG1 */
#define STAGE_RETURN_OK 0x9601a101u
#define STAGE_RETURN_FAIL 0x9601a102u
extern const unsigned char engine_blob_start[], engine_blob_end[];

static unsigned int fnv32(const volatile unsigned char *data, unsigned int n)
{
    unsigned int i, value = 2166136261u;
    for (i = 0u; i < n; ++i) value = (value ^ data[i]) * 16777619u;
    return value;
}

unsigned int accele160_engine_stage_main(volatile unsigned int *control)
{
    volatile unsigned char *target = (volatile unsigned char *)STAGE_TARGET;
    unsigned int i, hash, scratch = 0u;
    if (!control || engine_blob_end - engine_blob_start != ENGINE_FILE_BYTES ||
        ENGINE_SPAN_BYTES < ENGINE_FILE_BYTES ||
        STAGE_TARGET + ENGINE_SPAN_BYTES >= 0xc0710000u)
        return STAGE_RETURN_FAIL;
    control[13] = 0u;
    control[14] = 0u;
    control[15] = 0u;
    control[16] = 0u;
    /* A read-only precheck catches the obvious alias: target already mirrors
     * the source page. Full physical alias qualification remains separate. */
    if (fnv32(target, 4096u) == fnv32(engine_blob_start, 4096u))
        return STAGE_RETURN_FAIL;
    for (i = 0u; i < ENGINE_FILE_BYTES; ++i) target[i] = engine_blob_start[i];
    for (; i < ENGINE_SPAN_BYTES; ++i) target[i] = 0u;
    __asm__ volatile("syncf" ::: "memory");
    __asm__ volatile("dcctl 2,0,%0" : "=r"(scratch) :: "memory");
    hash = fnv32(target, ENGINE_FILE_BYTES);
    if (hash != ENGINE_FILE_FNV ||
        hash != fnv32(engine_blob_start, ENGINE_FILE_BYTES))
        return STAGE_RETURN_FAIL;
    for (i = ENGINE_FILE_BYTES; i < ENGINE_SPAN_BYTES; ++i)
        if (target[i] != 0u) return STAGE_RETURN_FAIL;
    control[14] = hash;
    control[15] = ENGINE_FILE_BYTES;
    control[16] = ENGINE_SPAN_BYTES;
    __asm__ volatile("syncf" ::: "memory");
    control[13] = STAGE_MAGIC;
    __asm__ volatile("syncf" ::: "memory");
    return STAGE_RETURN_OK;
}
