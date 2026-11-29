/* Proposed second calibration kernel set for an i960 Jx-core card (not yet run on hardware).
 *
 * Purpose: separate the cost of one operation class per case, so that
 *     cycles(op) = (case_ms - baseline_ms) * f_core / iterations.
 * Every case does C2_STEPS iterations of a fixed loop that differs from its baseline case
 * by exactly the operation under test. The loops are written in assembly because GCC's
 * choice of addressing mode would otherwise differ between compiler versions.
 *
 * Same rules as cache_bench/bench.h: bounded work, no cache-control or timing-register
 * writes, interrupts stay enabled, caller owns storage and supplies the clock.
 * `buf` must be word aligned, at least C2_BYTES long, and inside a cacheable region.
 * Case 13 reads on-chip data RAM words 0x380-0x3fc and never writes them.
 * Expected instruction counts per case are in calib2-counts.json (from the interpreter).
 */
#ifndef I960_CALIB2_H
#define I960_CALIB2_H
#define C2_STEPS 1048576u
#define C2_BYTES 131072u
#define C2_CASES 20u
#ifdef __i960__
#define C2_LOOP(body) __asm__ volatile( \
    "mov 0,r4\n mov %1,r5\n mov %1,r6\n mov 0,r7\n lda 1048576,r8\n lda 255,r12\n" \
    "0:\n" body "\n addo 1,r4,r4\n cmpobl r4,r8,0b\n mov r7,%0" \
    : "=&d"(h) : "d"(buf) : "r4","r5","r6","r7","r8","r9","r10","r11","r12","g13","cc","memory")
__asm__(".text\n.align 4\nc2_leaf:\n ret\n.align 4\nc2_bal:\n bx (g13)\n");
static unsigned c2_run(unsigned kind, unsigned char *buf)
{
    unsigned h = 0;
    switch (kind) {
    case 0:  C2_LOOP("addo r7,r4,r7"); break;                                  /* baseline: 1 reg op + loop */
    case 1:  C2_LOOP("addo r7,r4,r7\n addo r7,r4,r7\n addo r7,r4,r7\n addo r7,r4,r7"); break; /* +3 reg ops */
    case 2:  C2_LOOP("ld (r5),r9\n addo r7,r9,r7"); break;                     /* load, register indirect, same word */
    case 3:  C2_LOOP("ld 64(r5),r9\n addo r7,r9,r7"); break;                   /* load, MEMA offset(reg) */
    case 4:  C2_LOOP("and r12,r4,r10\n ld (r5)[r10*4],r9\n addo r7,r9,r7"); break; /* load, scaled index, 1 KiB warm */
    case 5:  C2_LOOP("and r12,r4,r10\n shlo 2,r10,r10\n addo r5,r10,r10\n ld (r10),r9\n addo r7,r9,r7"); break; /* same data, address computed in registers */
    case 6:  C2_LOOP("ldob (r5),r9\n addo r7,r9,r7"); break;                   /* byte load */
    case 7:  C2_LOOP("st r4,(r5)"); break;                                      /* word store, same word */
    case 8:  C2_LOOP("stob r4,(r5)"); break;                                    /* byte store, same byte */
    case 9:  C2_LOOP("stos r4,(r5)"); break;                                    /* 16-bit store, same place */
    case 10: C2_LOOP("stob r4,(r6)\n lda 320(r6),r6\n clrbit 16,r6,r10\n cmpo r6,r10\n bne 1f\n mov r5,r6\n1:"); break; /* byte stores, 320-byte stride in 64 KiB */
    case 11: C2_LOOP("stob r4,(r6)\n stob r4,1(r6)\n lda 320(r6),r6\n clrbit 16,r6,r10\n cmpo r6,r10\n bne 1f\n mov r5,r6\n1:"); break; /* two adjacent byte stores per step */
    case 12: C2_LOOP("stos r4,(r6)\n lda 320(r6),r6\n clrbit 16,r6,r10\n cmpo r6,r10\n bne 1f\n mov r5,r6\n1:"); break; /* one 16-bit store per step */
    case 13: C2_LOOP("and 31,r4,r10\n ld 0x380[r10*4],r9\n addo r7,r9,r7"); break; /* on-chip data RAM read (read-only) */
    case 14: C2_LOOP("call c2_leaf"); break;                                    /* call + ret */
    case 15: C2_LOOP("lda 1f,g13\n b c2_bal\n1:"); break;                           /* branch and return through a register (leaf-style) */
    case 16: C2_LOOP("mulo r4,r4,r9\n addo r7,r9,r7"); break;                   /* 32-bit multiply */
    case 17: C2_LOOP("emul r4,r4,r10\n addo r7,r10,r7"); break;                 /* 32x32->64 multiply (r10,r11) */
    case 18: C2_LOOP("lda 7(r4),r9\n divo r9,r8,r9\n addo r7,r9,r7"); break;    /* 32-bit unsigned divide */
    case 19: C2_LOOP("chkbit 0,r4\n be 1f\n addo r7,r4,r7\n1:"); break;         /* alternating taken/not-taken forward branch */
    }
    return h;
}
#endif
#endif
