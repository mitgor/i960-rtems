/* Call tracer for the register-cache model. Records enter/exit events for frames [T0,T1). */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
extern unsigned frames;
void old_prof_enter(void*,void*);
static FILE *out; static unsigned t0=600,t1=700; static int init;
static uint32_t buf[1<<16]; static unsigned nb;
__attribute__((no_instrument_function)) static void flush(void){ if(out&&nb){fwrite(buf,4,nb,out);nb=0;} }
__attribute__((no_instrument_function)) static void fin(void){ flush(); if(out) fclose(out); }
__attribute__((no_instrument_function)) static void setup(void){ const char*p=getenv("CALL_TRACE"); init=1; if(p){out=fopen(p,"wb");atexit(fin);} if(getenv("T0"))t0=atoi(getenv("T0")); if(getenv("T1"))t1=atoi(getenv("T1")); }
__attribute__((no_instrument_function)) void __cyg_profile_func_enter(void*f,void*c){ old_prof_enter(f,c); if(!init)setup(); if(out&&frames>=t0&&frames<t1){ buf[nb++]=(uint32_t)(uintptr_t)f|0x80000000u; if(nb==(1<<16))flush(); } }
__attribute__((no_instrument_function)) void __cyg_profile_func_exit(void*f,void*c){ (void)c; if(out&&frames>=t0&&frames<t1){ buf[nb++]=(uint32_t)(uintptr_t)f; if(nb==(1<<16))flush(); } }
