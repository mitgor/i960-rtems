#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include "column.h"
void ref_column_c(const struct doom_column_job *);
static uint32_t st=99; static unsigned rnd(void){st^=st<<13;st^=st>>17;st^=st<<5;return st;}
int main(void){
 static unsigned char src[256+16],map[256],a[320*210+16],b[320*210+16],c[320*210+16]; unsigned i,n=0;
 for(i=0;i<sizeof src;i++)src[i]=rnd(); for(i=0;i<256;i++)map[i]=rnd();
 for(i=0;i<400000;i++){
  struct doom_column_job j; unsigned x=rnd()%318, y=rnd()%100, cnt=rnd()%100, mode=rnd()%4;
  memset(a,0x5a,sizeof a);memset(b,0x5a,sizeof b);memset(c,0x5a,sizeof c);
  j.source=src+8; j.map=map; j.frac=rnd(); j.step=rnd()>>(rnd()%20); j.count=cnt; j.post_length=(rnd()&1)?0:1+rnd()%128;
  if(j.post_length==0 && 0) ;
  unsigned off=y*320+x; unsigned off2= mode==0?0: mode==1?off+1: mode==2?off+2: off+1+((rnd()&1)?320:0);
#define RUN(buf,call) do{ j.dst=buf+off; j.dst2= mode==0?0:buf+off2; call; }while(0)
  RUN(a,ref_column_c(&j)); RUN(b,doom_column_c(&j)); RUN(c,doom_column_reg(j.dst,j.dst2,j.source,j.map,j.frac,j.step,j.count,j.post_length));
  assert(!memcmp(a,b,sizeof a)); assert(!memcmp(a,c,sizeof a)); n++;
 }
 printf("PASS %u random column jobs: original, paired-store and register-argument kernels agree\n",n); return 0; }
