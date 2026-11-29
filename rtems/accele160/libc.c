#include <stddef.h>
#ifdef ACCELE_EXP_WORD_MEM
/* EXPERIMENT (2026-11-29, opt-in, offline tested only; see doom_dma/EXPERIMENTS.md).
 * Word-at-a-time memset/memcpy. On this card the kernel grant is outside every data-cache
 * template and ECC is on, so each byte of the loops below costs an uncached load and a
 * read-modify-write store; an aligned word costs one of each for four bytes. */
typedef unsigned int accele_word __attribute__((__may_alias__));
typedef char accele_word_is_four_bytes[sizeof(accele_word)==4?1:-1];
void *memset(void *p,int c,size_t n){unsigned char*d=p;
 if(n>=8){unsigned int v=(unsigned char)c;v|=v<<8;v|=v<<16;
  while((size_t)d&3){*d++=c;n--;}
  while(n>=4){*(accele_word*)d=v;d+=4;n-=4;}
 }
 while(n--)*d++=c;
 return p;}
void *memcpy(void *d,const void*s,size_t n){unsigned char*a=d;const unsigned char*b=s;
 if(n>=8&&!(((size_t)a^(size_t)b)&3)){
  while((size_t)a&3){*a++=*b++;n--;}
  while(n>=4){*(accele_word*)a=*(const accele_word*)b;a+=4;b+=4;n-=4;}
 }
 while(n--)*a++=*b++;
 return d;}
#else
void *memset(void *p,int c,size_t n){unsigned char*d=p;while(n--)*d++=c;return p;}
void *memcpy(void *d,const void*s,size_t n){unsigned char*a=d;const unsigned char*b=s;while(n--)*a++=*b++;return d;}
#endif
int memcmp(const void*a,const void*b,size_t n){const unsigned char*x=a,*y=b;while(n--){if(*x!=*y)return *x-*y;x++;y++;}return 0;}
size_t strlen(const char*p){const char*q=p;while(*q)q++;return q-p;}
int strcmp(const char*a,const char*b){while(*a&&*a==*b){a++;b++;}return *(const unsigned char*)a-*(const unsigned char*)b;}
void *memmove(void*d,const void*s,size_t n){unsigned char*a=d;const unsigned char*b=s;if(a<b)return memcpy(d,s,n);while(n){n--;a[n]=b[n];}return d;}
