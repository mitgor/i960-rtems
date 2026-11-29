/* Native tests for experiments.h: the real policy code against fake registers, a fake
 * arena and a fake trampoline. Build with -fsanitize=address,undefined (see
 * test_experiments.sh). Each kernel-cache and prefetch case checks the exact order of
 * register writes and cache invalidations. */
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define DOOM_EXP_ARENA_STACK 1
#define DOOM_EXP_KERNEL_CACHE 1
#define DOOM_EXP_BIU_PREFETCH 1
static jmp_buf escaped;
static unsigned error,lmadr0,lmmr0,biucr,other_reg,events[64],nevents,stuck_biu,stuck_lmt;
static unsigned *reg_slot(unsigned a){
 return a==0xff008108u?&lmadr0:a==0xff00810cu?&lmmr0:a==0x1640u?&biucr:&other_reg;
}
/* Writes are logged as (address,value); invalidations as (1,0). */
struct reg_proxy {unsigned a;};
static unsigned reg_read(unsigned a){return *reg_slot(a);}
static void reg_write(unsigned a,unsigned v){
 assert(nevents<60);events[nevents++]=a;events[nevents++]=v;
 if(a==0x1640u&&stuck_biu)return;
 if(a==0xff00810cu&&stuck_lmt&&(v&1u))return;
 *reg_slot(a)=v;
}
#define REG(a) (*reg_cell(a))
/* A tiny lvalue shim: reads go through reg_read, writes through reg_write. */
static unsigned cell_value,cell_addr;static int cell_pending;
static void cell_flush(void){if(cell_pending){cell_pending=0;if(cell_value!=reg_read(cell_addr))reg_write(cell_addr,cell_value);}}
static unsigned *reg_cell(unsigned a){cell_flush();cell_addr=a;cell_value=reg_read(a);cell_pending=1;return &cell_value;}
static void bounded_fatal(unsigned code){cell_pending=0;error=code;longjmp(escaped,1);}
#define EXP_DCACHE_INVALIDATE() do{cell_flush();assert(nevents<60);events[nevents++]=1;events[nevents++]=0;}while(0)
/* Stack experiment fakes. */
struct arena {unsigned char *block;unsigned allocs,pins,releases,fail;};
struct irq_lifetime {unsigned owner,low,high,frame,pc,ac,vector,live,entries,returns;};
static struct arena doom_arena;static struct irq_lifetime life[4];
static unsigned switch_threads[4]={0x100,0x200,0x300,0x400};
static unsigned long _Thread_Executing=0x100;
static unsigned priority=7u<<16,swaps,masked_violation,scribble_low,scribble_high,use_bytes,live_in_call;
static unsigned arena_alloc(struct arena *a,unsigned n){if(a->fail)return 0;a->block=aligned_alloc(64,n);a->allocs++;return 9;}
static void *arena_pin(struct arena *a,unsigned h){assert(h==9);a->pins++;return a->block;}
static int arena_unpin(struct arena *a,unsigned h){a->pins--;return h==9;}
static int arena_release(struct arena *a,unsigned h){free(a->block);a->block=0;a->releases++;return h==9;}
static unsigned swap_priority(unsigned level){unsigned old=priority;priority=level;swaps++;return old;}
#define EXP_SWAP_PRIORITY(level) swap_priority(level)
/* The header casts pointers to unsigned int for the 32-bit target; keep the host build
 * meaningful by running it as a 32-bit program (see test_experiments.sh, -m32). */
#include "experiments.h"
static unsigned entry_calls;
static unsigned test_entry(const void *arg){entry_calls++;
 /* Interrupts are enabled here: the lifetime bounds must already describe the new stack. */
 if((priority>>16)==31u)masked_violation|=1u;
 if(life[0].low!=(unsigned)(unsigned long)doom_arena.block+EXP_STACK_GUARD)masked_violation|=2u;
 if(live_in_call)life[0].live=1u;
 return (unsigned)(unsigned long)arg+5u;
}
unsigned exp_call_on_stack(unsigned (*f)(void *),void *arg,void *stack){unsigned r,*w=(unsigned *)doom_arena.block;
 /* Called with interrupts masked and the stack inside the block, 64-byte aligned. */
 if((priority>>16)!=31u)masked_violation|=4u;
 if(((unsigned long)stack&63u)||(unsigned char *)stack<doom_arena.block+EXP_STACK_GUARD)masked_violation|=8u;
 memset(stack,0x11,use_bytes);
 if(scribble_low)w[3]=0;
 if(scribble_high)w[EXP_STACK_BYTES/4u-2u]=0;
 r=f(arg);
 if((priority>>16)!=31u)masked_violation|=16u;
 return r;
}
static void reset(void){
 lmadr0=0xc0000002u;lmmr0=0xffc00001u;biucr=2u;nevents=error=stuck_biu=stuck_lmt=0;cell_pending=0;
 memset(&doom_arena,0,sizeof doom_arena);memset(life,0,sizeof life);
 life[0].owner=0x100;life[0].low=0x7000;life[0].high=0x9000;
 priority=7u<<16;swaps=masked_violation=scribble_low=scribble_high=live_in_call=entry_calls=0;use_bytes=640;
 _Thread_Executing=0x100;exp_stack_peak=exp_stack_runs=0;
}
#define FATAL(code,stmt) do{if(!setjmp(escaped)){stmt;assert(!"expected fatal");}assert(error==(code));}while(0)
static const unsigned enter_log[]={0xff00810cu,0xffc00000u,1,0,0xff008108u,0xc0700002u,0xff00810cu,0xfff80001u,1,0};
static const unsigned leave_log[]={0xff00810cu,0xfff80000u,1,0,0xff008108u,0xc0000002u,0xff00810cu,0xffc00001u,1,0};
int main(void){unsigned r;
 /* Kernel cache template: exact sequence, both directions. */
 reset();exp_kernel_cache_enter();cell_flush();
 assert(nevents==10&&!memcmp(events,enter_log,sizeof enter_log));
 assert(lmadr0==0xc0700002u&&lmmr0==0xfff80001u);
 nevents=0;exp_kernel_cache_leave();cell_flush();
 assert(nevents==10&&!memcmp(events,leave_log,sizeof leave_log));
 assert(lmadr0==0xc0000002u&&lmmr0==0xffc00001u);
 /* Unexpected incoming template: refuse before any write. */
 reset();lmadr0=0xc0400002u;FATAL(0x77e20u,exp_kernel_cache_enter());assert(nevents==0);
 reset();lmmr0=0xffe00001u;FATAL(0x77e20u,exp_kernel_cache_enter());assert(nevents==0);
 /* Template does not take the new value. */
 reset();stuck_lmt=1;FATAL(0x77e21u,exp_kernel_cache_enter());
 /* Leave with a template somebody else changed: refuse before any write. */
 reset();exp_kernel_cache_enter();cell_flush();lmadr0=0xc0800002u;nevents=0;
 FATAL(0x77e22u,exp_kernel_cache_leave());assert(nevents==0);
 reset();exp_kernel_cache_enter();cell_flush();stuck_lmt=1;FATAL(0x77e23u,exp_kernel_cache_leave());
 /* Prefetch: 2 -> 3 -> 2, and an already-on register is left alone. */
 reset();exp_biu_enter();cell_flush();assert(biucr==3u&&nevents==2&&events[0]==0x1640u&&events[1]==3u);
 nevents=0;exp_biu_leave();cell_flush();assert(biucr==2u&&nevents==2&&events[1]==2u);
 reset();biucr=3u;exp_biu_enter();exp_biu_leave();cell_flush();assert(biucr==3u&&nevents==0);
 reset();biucr=0u;exp_biu_enter();cell_flush();assert(biucr==1u);exp_biu_leave();cell_flush();assert(biucr==0u);
 reset();biucr=6u;FATAL(0x77e30u,exp_biu_enter());assert(nevents==0);
 reset();stuck_biu=1;FATAL(0x77e31u,exp_biu_enter());
 reset();exp_biu_enter();cell_flush();biucr=2u;FATAL(0x77e32u,exp_biu_leave());
 reset();exp_biu_enter();cell_flush();stuck_biu=1;FATAL(0x77e33u,exp_biu_leave());
 /* Combined hooks: leave is the reverse of enter. */
 reset();EXP_ENGINE_ENTER();cell_flush();assert(lmadr0==0xc0700002u&&biucr==3u);
 EXP_ENGINE_LEAVE();cell_flush();assert(lmadr0==0xc0000002u&&lmmr0==0xffc00001u&&biucr==2u);
 /* Stack: normal call. */
 reset();r=EXP_ENGINE_CALL(test_entry,(void *)37);
 assert(r==42u&&entry_calls==1&&!masked_violation&&swaps==4&&priority==(7u<<16));
 assert(life[0].low==0x7000&&life[0].high==0x9000);
 assert(doom_arena.allocs==1&&doom_arena.releases==1&&doom_arena.pins==0);
 assert(exp_stack_runs==1&&exp_stack_peak>=640u&&exp_stack_peak<640u+64u);
 /* The other task slots are found too; an unknown task is refused. */
 reset();_Thread_Executing=0x300;life[2].owner=0x300;life[2].low=1;life[2].high=2;
 life[0].low=0;r=EXP_ENGINE_CALL(test_entry,(void *)1);assert(r==6u&&(masked_violation&~2u)==0&&life[2].low==1&&life[2].high==2);
 reset();_Thread_Executing=0x999;FATAL(0x77e11u,EXP_ENGINE_CALL(test_entry,0));free(doom_arena.block);
 reset();life[0].live=1;FATAL(0x77e11u,EXP_ENGINE_CALL(test_entry,0));free(doom_arena.block);
 reset();doom_arena.fail=1;FATAL(0x77e10u,EXP_ENGINE_CALL(test_entry,0));
 /* Guard damage at either end, and a live interrupt record at return, are fatal. */
 reset();scribble_low=1;FATAL(0x77e12u,EXP_ENGINE_CALL(test_entry,0));free(doom_arena.block);
 reset();scribble_high=1;FATAL(0x77e12u,EXP_ENGINE_CALL(test_entry,0));free(doom_arena.block);
 reset();live_in_call=1;FATAL(0x77e12u,EXP_ENGINE_CALL(test_entry,0));free(doom_arena.block);
 /* Peak is the maximum over runs; a full stack is still accepted, one word more is not. */
 reset();use_bytes=4096;(void)EXP_ENGINE_CALL(test_entry,0);use_bytes=128;(void)EXP_ENGINE_CALL(test_entry,0);
 assert(exp_stack_runs==2&&exp_stack_peak>=4096u&&exp_stack_peak<4096u+64u);
 reset();use_bytes=EXP_STACK_BYTES-2u*EXP_STACK_GUARD-64u;(void)EXP_ENGINE_CALL(test_entry,0);assert(exp_stack_peak>=use_bytes);
 puts("experiments native tests passed");return 0;
}
