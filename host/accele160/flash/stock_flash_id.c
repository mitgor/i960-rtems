/* Additional read-only observations around the reused Intel-ID payload. */
extern unsigned int accele160_flash_identify_main(volatile unsigned int *);

unsigned int stock_flash_id_main(volatile unsigned int *report)
{
    volatile unsigned char *const flash =
        (volatile unsigned char *)(unsigned long)0xfef00000u;
    volatile unsigned char *const gate =
        (volatile unsigned char *)(unsigned long)0xe0500000u;
    unsigned int result;
    report[20] = *gate;
    result = accele160_flash_identify_main(report);
    report[18] = flash[0]; /* stock full image begins with 0x50 in array mode */
    report[19] = result;
    report[21] = *gate;
    return result;
}
