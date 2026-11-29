/* Offline target-code test for DOOM_EXP_ARENA_STACK (not part of any kernel build).
 * Compiled for the i960 and linked after the real Doom engine image, it stands in for the
 * kernel around experiments.h: the real exp_engine_on_arena_stack(), exp_stack_thunk()
 * and exp_stack.S run the real engine entry on a block from the runtime's allocator.
 * See docs/research/i960-doom-offline-profiler/tools/doomrun.py --extra-obj/--entry. */
#define DOOM_EXP_ARENA_STACK 1
struct shim_api {unsigned int words[10];unsigned int sha[8];void *(*allocate)(unsigned int);void (*release)(void *);};
struct arena {const struct shim_api *api;void *block;unsigned int released;};
struct irq_lifetime {unsigned int owner,low,high,frame,pc,ac,vector,live,entries,returns;};
static struct arena doom_arena;
static struct irq_lifetime life[4];
static unsigned int switch_threads[4]={0x11111111u,0x22222222u,0x33333333u,0x44444444u};
static unsigned int _Thread_Executing=0x22222222u;
unsigned int shim_fatal,shim_priority=0x00050000u,shim_swaps,shim_low,shim_high,shim_block;
unsigned int shim_bounds_ok=1u,shim_done,shim_result;
static void bounded_fatal(unsigned int code){shim_fatal=code;for(;;){}}
static unsigned int arena_alloc(struct arena *a,unsigned int n){a->block=a->api->allocate(n);return a->block?1u:0u;}
static void *arena_pin(struct arena *a,unsigned int h){(void)h;shim_block=(unsigned int)a->block;return a->block;}
static int arena_unpin(struct arena *a,unsigned int h){(void)a;return h==1u;}
static int arena_release(struct arena *a,unsigned int h){a->released++;return h==1u;}
/* Stand-in for the modpc macro: records order and checks that the lifetime bounds and
 * the stack pointer only disagree while the priority is 31. */
static unsigned int shim_swap(unsigned int level){unsigned int old=shim_priority,sp;
 __asm__ volatile("mov sp,%0":"=r"(sp));
 if((level>>16)!=31u){
  if(sp<life[1].low||sp>=life[1].high)shim_bounds_ok=0u;
 }
 shim_priority=level;shim_swaps++;return old;
}
#define EXP_SWAP_PRIORITY(level) shim_swap(level)
#include "experiments.h"
unsigned int exp_test_entry(const struct shim_api *api){
 extern unsigned int doom_engine_entry(const void *);
 doom_arena.api=api;
 life[1].owner=switch_threads[1];
 __asm__ volatile("mov sp,%0":"=r"(shim_low));
 life[1].low=shim_low-4096u;life[1].high=shim_low+65536u;
 shim_low=life[1].low;shim_high=life[1].high;
 shim_result=exp_engine_on_arena_stack(doom_engine_entry,api);
 if(life[1].low!=shim_low||life[1].high!=shim_high||shim_priority!=0x00050000u||
    doom_arena.released!=1u)shim_fatal=0xbad0001u;
 shim_done=1u;
 return shim_result;
}
unsigned int exp_test_peak(void){return exp_stack_peak;}
unsigned int *exp_test_peak_address(void){return &exp_stack_peak;}

/* Synthetic callees that return, so the wrapper's guard check, peak measurement, bounds
 * restore and release run. `depth` frames of at least 64 bytes each plus a 48-byte array. */
unsigned int shim_min_sp=~0u,shim_max_sp;
static unsigned int shim_recurse(unsigned int depth,unsigned int seed){
 volatile unsigned int local[12];unsigned int i,sp,sum=seed;
 __asm__ volatile("mov sp,%0":"=r"(sp));
 if(sp<shim_min_sp)shim_min_sp=sp;
 if(sp>shim_max_sp)shim_max_sp=sp;
 for(i=0;i<12u;i++)local[i]=seed+i*depth;
 if(depth)sum+=shim_recurse(depth-1u,seed*33u+depth);
 for(i=0;i<12u;i++)sum+=local[i]^i;
 return sum;
}
unsigned int shim_depth;
static unsigned int shim_callee(const void *arg){return shim_recurse(shim_depth,(unsigned int)arg);}
unsigned int exp_test_synthetic(const struct shim_api *api){
 unsigned int sp_before,sp_after,expect;
 doom_arena.api=api;life[1].owner=switch_threads[1];
 __asm__ volatile("mov sp,%0":"=r"(sp_before));
 life[1].low=sp_before-4096u;life[1].high=sp_before+65536u;
 shim_low=life[1].low;shim_high=life[1].high;
 expect=shim_recurse(shim_depth,0x1234u);
 shim_min_sp=~0u;shim_max_sp=0u;
 shim_result=exp_engine_on_arena_stack(shim_callee,(const void *)0x1234u);
 __asm__ volatile("mov sp,%0":"=r"(sp_after));
 if(shim_result!=expect)shim_fatal=0xbad0002u;
 else if(sp_before!=sp_after)shim_fatal=0xbad0003u;
 else if(life[1].low!=shim_low||life[1].high!=shim_high||shim_priority!=0x00050000u||
    doom_arena.released!=1u||shim_swaps!=4u||!shim_bounds_ok)shim_fatal=0xbad0004u;
 else if(shim_min_sp<shim_block+EXP_STACK_GUARD||shim_max_sp>=shim_block+EXP_STACK_BYTES-EXP_STACK_GUARD)
  shim_fatal=0xbad0005u;
 shim_done=1u;
 return shim_result;
}
