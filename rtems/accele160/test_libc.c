/* Checks libc.c's memset/memcpy/memmove against byte-at-a-time references for every
 * destination alignment, source alignment and length up to 70, with guard bytes on both
 * sides. Used twice: natively under sanitizers (test_libc.sh) and compiled for the i960
 * and run in the offline interpreter (docs/research/i960-doom-offline-profiler/tools/
 * kernel_exp_target_tests.sh). libc.c is compiled separately so the functions under test
 * are the real objects, with or without -DACCELE_EXP_WORD_MEM. */
#include <stddef.h>
void *memset(void *,int,size_t);
void *memcpy(void *,const void *,size_t);
void *memmove(void *,const void *,size_t);
#define SPAN 96
static unsigned char dst[SPAN+16],ref[SPAN+16],src[SPAN+16];
static unsigned int seed=1u;
static unsigned char next_byte(void){seed=seed*1103515245u+12345u;return (unsigned char)(seed>>16);}
unsigned int libc_failures,libc_cases;
static void fill(void){unsigned int i;
 for(i=0;i<sizeof dst;i++){unsigned char v=next_byte();dst[i]=v;ref[i]=v;src[i]=next_byte();}
}
static void compare(void *got,void *want){unsigned int i;
 libc_cases++;
 if(got!=want){libc_failures++;return;}
 for(i=0;i<sizeof dst;i++)if(dst[i]!=ref[i]){libc_failures++;return;}
}
unsigned int libc_test(void){unsigned int da,sa,n,i;
 libc_failures=libc_cases=0;
 for(da=0;da<8;da++)for(n=0;n<=70;n++){
  fill();for(i=0;i<n;i++)ref[8+da+i]=(unsigned char)(0xa0+n);
  compare(memset(dst+8+da,0x1a0+n,n),dst+8+da);
 }
 for(da=0;da<8;da++)for(sa=0;sa<8;sa++)for(n=0;n<=70;n++){
  fill();for(i=0;i<n;i++)ref[8+da+i]=src[8+sa+i];
  compare(memcpy(dst+8+da,src+8+sa,n),dst+8+da);
 }
 /* Overlapping moves inside one buffer, both directions, distances 0..9. */
 for(da=0;da<10;da++)for(sa=0;sa<10;sa++)for(n=0;n<=60;n++){
  unsigned char copy[sizeof dst];
  fill();for(i=0;i<sizeof dst;i++)copy[i]=dst[i];
  for(i=0;i<n;i++)ref[8+da+i]=copy[8+sa+i];
  compare(memmove(dst+8+da,dst+8+sa,n),dst+8+da);
 }
 return libc_failures;
}
#ifndef __i960__
#include <stdio.h>
int main(void){unsigned int f=libc_test();printf("%u cases, %u failures\n",libc_cases,f);return f!=0;}
#else
unsigned int entry(void){return libc_test();}
#endif
