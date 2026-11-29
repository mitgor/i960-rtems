/* Read-only i960 logical-memory cache-map snapshot via one RAM1 RUN. */
#define REG(a) (*(volatile unsigned int *)(a))
#define CONTROL ((volatile unsigned int *)0xc0805000u)
#define PROBE_WORD 80u
#define PROBE_MAGIC 0x314d4c43u /* CLM1 */
#define PROBE_RETURN 0x9601c001u

unsigned int accele160_cache_probe_main(void)
{
    volatile unsigned int *out = CONTROL + PROBE_WORD;
    unsigned int status = 0u;
    out[0] = 0u;
    out[1] = REG(0xff008100u); /* DLMCON */
    out[2] = REG(0xff008108u); /* LMADR0 */
    out[3] = REG(0xff00810cu); /* LMMR0 */
    out[4] = REG(0xff008110u); /* LMADR1 */
    out[5] = REG(0xff008114u); /* LMMR1 */
    __asm__ volatile("dcctl 4,0,%0" : "=r"(status) :: "memory");
    out[6] = status;
    __asm__ volatile("syncf" ::: "memory");
    out[0] = PROBE_MAGIC; /* publication last */
    __asm__ volatile("syncf" ::: "memory");
    return PROBE_RETURN;
}
