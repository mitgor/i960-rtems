/* Frame-trailer recorder for the calib2.h kernel set: one case per frame, cycling through
 * all C2_CASES. Same ownership, guard and reporting rules as record.h. Read-only towards
 * the card's configuration: no cache-control or memory-controller writes. */
#include "../cache_bench/bench.h"
#include "../cache_bench/calib2.h"
static void calib2_record(unsigned char *frame,unsigned generation){
 unsigned *r=(unsigned*)(frame+65024),i,k=(generation-1)%C2_CASES;
 unsigned start,elapsed,result,before,after;unsigned char *raw,*buf;unsigned *w;
 if(!owned||!owned->owner()||owned->stopping())fatal(210);
 raw=malloc(C2_BYTES+96);if(!raw)fatal(216);
 buf=(unsigned char*)(((unsigned long)raw+32+15)&~15ul);w=(unsigned*)buf;
 for(i=0;i<4;i++){((unsigned*)(buf-16))[i]=0xa55ac33cu;((unsigned*)(buf+C2_BYTES))[i]=0xa55ac33cu;}
 for(i=0;i<C2_BYTES/4;i++)w[i]=i;
 before=cb_status();start=io->ticks_ms();result=c2_run(k,buf,C2_STEPS);
 elapsed=io->ticks_ms()-start;after=cb_status();
 if(before!=after)fatal(217);
 for(i=0;i<4;i++)if(((unsigned*)(buf-16))[i]!=0xa55ac33cu||((unsigned*)(buf+C2_BYTES))[i]!=0xa55ac33cu)fatal(218);
 for(i=0;i<128;i++)r[i]=0;
 r[0]=0x31423243u;r[1]=1;r[2]=generation;r[3]=k;r[4]=C2_STEPS;
 r[5]=elapsed;r[6]=result;r[7]=before;r[8]=after;r[9]=(unsigned long)buf;
 r[10]=C2_BYTES;r[11]=C2_CASES;
#ifdef __i960__
 r[12]=*(volatile unsigned*)0xff008100u;
 r[13]=*(volatile unsigned*)0xff008108u;
 r[14]=*(volatile unsigned*)0xff00810cu;
 r[15]=*(volatile unsigned*)0xff008110u;
 r[16]=*(volatile unsigned*)0xff008114u;
#ifdef C2_READ_ECC_CONTROL
 /* Memory-controller and bus-interface configuration, read only (manual 273158: ECCR, SDCR,
  * SBR0, SBR1 and BIUCR are plain read/write registers; none is read-clear). */
 r[17]=*(volatile unsigned*)0x1534u;r[18]=2;r[19]=*(volatile unsigned*)0x1504u;
 r[20]=*(volatile unsigned*)0x150cu;r[21]=*(volatile unsigned*)0x1510u;r[22]=*(volatile unsigned*)0x1640u;
#endif
#endif
 free(raw);if(!owned->owner()||owned->stopping())fatal(210);
}
