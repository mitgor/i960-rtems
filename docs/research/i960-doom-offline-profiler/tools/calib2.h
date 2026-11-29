/* Proposed second calibration kernel set for an i960 Jx-core card (not yet run on hardware).
 *
 * Purpose: separate the cost of one operation class per case, so that
 *     cycles(op) = (case_ms - baseline_ms) * f_core / iterations.
 * Every case does `steps` iterations (C2_STEPS by default) of a fixed loop that differs from its baseline case
 * by exactly the operation under test. The loops are written in assembly because GCC's
 * choice of addressing mode would otherwise differ between compiler versions.
 *
 * Same rules as cache_bench/bench.h: bounded work, no cache-control or timing-register
 * writes, interrupts stay enabled, caller owns storage and supplies the clock.
 * `buf` must be word aligned, at least C2_BYTES long, and inside a cacheable region.
 * Case 13 reads on-chip data RAM words 0x380-0x3fc and never writes them.
 * Cases 20-23 compare single-word accesses with the four-word ldq/stq forms, which GCC never
 * emits; if the bus bursts them, copies and clears could use them. Cases 22-25 also show
 * whether a store narrower than the memory data path costs more (as it would if ECC makes
 * it a read-modify-write). ldq/stq need a 16-byte
 * aligned address, so `buf` must be 16-byte aligned.
 * Cases 26-28 show whether ldq/ldl validate all their words in the data cache (if so, one
 * ldq can stand in for four word misses). Cases 29-30 time a four-word against a one-word copy.
 * Cases 31-33 measure the cost of changing SDRAM row (page) within one leaf.
 * Expected instruction counts per case are in calib2-counts.json (from the interpreter).
 */
#ifndef I960_CALIB2_H
#define I960_CALIB2_H
#ifndef C2_STEPS
#define C2_STEPS 1048576u   /* iterations per case; use 4194304u on a card with a 10 ms clock */
#endif
#define C2_BYTES 131072u
#define C2_CASES 34u
#ifdef __i960__
#define C2_LOOP(body) __asm__ volatile( \
    "mov 0,r4\n mov %1,r5\n mov 0,r6\n mov 0,r7\n mov %2,r14\n lda 255,r12\n lda 65535,r13\n" \
    "0:\n" body "\n addo 1,r4,r4\n cmpobl r4,r14,0b\n mov r7,%0" \
    : "=&d"(h) : "d"(buf), "d"(steps) : "r4","r5","r6","r7","r8","r9","r10","r11","r12","r13","r14","g13","cc","memory")
/* r4 counter, r5 buffer base, r6 byte offset within 64 KiB (wrapped with mask r13), r7 sum,
 * r8-r11 quad-word scratch, r12 = 255, r14 = iteration bound. */
__asm__(".text\n.align 4\nc2_leaf:\n ret\n.align 4\nc2_bal:\n bx (g13)\n");
static unsigned c2_run(unsigned kind, unsigned char *buf, unsigned steps)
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
    case 10: C2_LOOP("stob r4,(r5)[r6*1]\n lda 320(r6),r6\n and r6,r13,r6"); break;             /* byte store, 320-byte stride within 64 KiB */
    case 11: C2_LOOP("stob r4,(r5)[r6*1]\n stob r4,1(r5)[r6*1]\n lda 320(r6),r6\n and r6,r13,r6"); break; /* two adjacent byte stores per step */
    case 12: C2_LOOP("stos r4,(r5)[r6*1]\n lda 320(r6),r6\n and r6,r13,r6"); break;             /* one 16-bit store per step */
    case 13: C2_LOOP("and 31,r4,r10\n ld 0x380[r10*4],r9\n addo r7,r9,r7"); break; /* on-chip data RAM read (read-only) */
    case 14: C2_LOOP("call c2_leaf"); break;                                    /* call + ret */
    case 15: C2_LOOP("lda 1f,g13\n b c2_bal\n1:"); break;                           /* branch and return through a register (leaf-style) */
    case 16: C2_LOOP("mulo r4,r4,r9\n addo r7,r9,r7"); break;                   /* 32-bit multiply */
    case 17: C2_LOOP("emul r4,r4,r10\n addo r7,r10,r7"); break;                 /* 32x32->64 multiply (r10,r11) */
    case 18: C2_LOOP("lda 7(r4),r9\n divo r9,r14,r9\n addo r7,r9,r7"); break;   /* 32-bit unsigned divide */
    case 19: C2_LOOP("chkbit 0,r4\n be 1f\n addo r7,r4,r7\n1:"); break;         /* alternating taken/not-taken forward branch */
    case 20: C2_LOOP("ld (r5)[r6*1],r9\n addo r7,r9,r7\n lda 4(r6),r6\n and r6,r13,r6"); break;   /* word loads, sequential over 64 KiB */
    case 21: C2_LOOP("ldq (r5)[r6*1],r8\n addo r7,r8,r7\n lda 16(r6),r6\n and r6,r13,r6"); break; /* four-word loads (ldq), sequential over 64 KiB */
    case 22: C2_LOOP("st r4,(r5)[r6*1]\n lda 4(r6),r6\n and r6,r13,r6"); break;                   /* word stores, sequential over 64 KiB */
    case 23: C2_LOOP("stq r8,(r5)[r6*1]\n lda 16(r6),r6\n and r6,r13,r6"); break;                 /* four-word stores (stq), sequential over 64 KiB */
    case 24: C2_LOOP("stl r8,(r5)[r6*1]\n lda 8(r6),r6\n and r6,r13,r6"); break;                  /* two-word stores (stl), sequential over 64 KiB */
    case 25: C2_LOOP("stob r4,(r5)[r6*1]\n lda 1(r6),r6\n and r6,r13,r6"); break;                 /* byte stores, sequential over 64 KiB */
    /* 26-28: does a multi-word load validate its other words in the data cache? Compare 26 with 21 and 27, and 28 with 20. */
    case 26: C2_LOOP("ldq (r5)[r6*1],r8\n ld 4(r5)[r6*1],r9\n addo r7,r9,r7\n ld 8(r5)[r6*1],r9\n addo r7,r9,r7\n ld 12(r5)[r6*1],r9\n addo r7,r9,r7\n lda 16(r6),r6\n and r6,r13,r6"); break; /* ldq, then the three other words of the line */
    case 27: C2_LOOP("ld (r5)[r6*1],r8\n ld 4(r5)[r6*1],r9\n addo r7,r9,r7\n ld 8(r5)[r6*1],r9\n addo r7,r9,r7\n ld 12(r5)[r6*1],r9\n addo r7,r9,r7\n lda 16(r6),r6\n and r6,r13,r6"); break;  /* the same with a single-word first load */
    case 28: C2_LOOP("ldl (r5)[r6*1],r8\n ld 4(r5)[r6*1],r9\n addo r7,r9,r7\n lda 8(r6),r6\n and r6,r13,r6"); break; /* ldl, then its second word */
    /* 29-30: copy from the lower to the upper 64 KiB with four-word and with single-word accesses. */
    case 29: C2_LOOP("ldq (r5)[r6*1],r8\n lda 0x10000(r5),r10\n stq r8,(r10)[r6*1]\n lda 16(r6),r6\n and r6,r13,r6"); break;
    case 30: C2_LOOP("ld (r5)[r6*1],r8\n lda 0x10000(r5),r10\n st r8,(r10)[r6*1]\n lda 4(r6),r6\n and r6,r13,r6"); break;
    /* 31-33: SDRAM page switching. The memory controller keeps one row (1 KiB with a 32-bit data bus) open
     * per 4 MiB leaf; an access to another row of the same leaf pays precharge and row activate.
     * 31: two word loads per iteration, 64 KiB apart (every bus read changes row). Compare with twice case 20.
     * 32: two word stores per iteration, 64 KiB apart. Compare with twice case 22.
     * 33: word loads at a 1,028-byte stride (new row every load, no second stream). Compare with case 20. */
    case 31: C2_LOOP("ld (r5)[r6*1],r9\n addo r7,r9,r7\n lda 0x10000(r5),r10\n ld (r10)[r6*1],r9\n addo r7,r9,r7\n lda 4(r6),r6\n and r6,r13,r6"); break;
    case 32: C2_LOOP("st r4,(r5)[r6*1]\n lda 0x10000(r5),r10\n st r4,(r10)[r6*1]\n lda 4(r6),r6\n and r6,r13,r6"); break;
    case 33: C2_LOOP("ld (r5)[r6*1],r9\n addo r7,r9,r7\n lda 1028(r6),r6\n and r6,r13,r6"); break;
    }
    return h;
}
#else
/* Host builds: the kernels are i960 assembly; return 0 so native tests still link. */
static unsigned c2_run(unsigned kind, unsigned char *buf, unsigned steps){(void)kind;(void)buf;(void)steps;return 0;}
#endif
#endif
