/* EXPERIMENTS (2026-11-29). Opt-in kernel changes for exclusive AcceleRAID Doom.
 *
 * Every switch defaults to 0. With all switches at 0 this header defines three empty
 * hooks and the kernel image is byte-identical to the build without it. Nothing here has
 * run on a card; see EXPERIMENTS.md for what was tested offline and what must be checked
 * in the emulator and on hardware.
 *
 *   DOOM_EXP_ARENA_STACK   run the engine on a stack allocated from the data-cached arena
 *                          instead of the RTEMS task stack (which no cache template covers)
 *   DOOM_EXP_KERNEL_CACHE  while the engine runs, point logical memory template 0 at the
 *                          kernel grant c0700000-c077ffff so kernel data, interrupt stacks
 *                          and task stacks are data-cached; stock value restored on exit
 *   DOOM_EXP_BIU_PREFETCH  while the engine runs, turn on the bus interface unit's
 *                          instruction prefetch (BIUCR bit 0) if it is off; restored on exit
 *
 * The includer provides REG(), bounded_fatal(), EXP_DCACHE_INVALIDATE() and, for the
 * stack experiment, EXP_SWAP_PRIORITY(), the arena, life[] and switch_threads[].
 * Fatal codes 0x77e10-0x77e3f belong to this file. */
#ifndef DOOM_EXPERIMENTS_H
#define DOOM_EXPERIMENTS_H
#ifndef DOOM_EXP_ARENA_STACK
#define DOOM_EXP_ARENA_STACK 0
#endif
#ifndef DOOM_EXP_KERNEL_CACHE
#define DOOM_EXP_KERNEL_CACHE 0
#endif
#ifndef DOOM_EXP_BIU_PREFETCH
#define DOOM_EXP_BIU_PREFETCH 0
#endif
#if (DOOM_EXP_ARENA_STACK|DOOM_EXP_KERNEL_CACHE|DOOM_EXP_BIU_PREFETCH)&~1
#error "experiment switches are 0 or 1"
#endif

#if DOOM_EXP_KERNEL_CACHE
/* Jx logical memory template 0: address register (bit 1 = data cache enable) and mask
 * register (bit 0 = template enable). Stock: c0000000, 4 MiB, cached. In exclusive Doom
 * that range holds only parked firmware and the uncached-by-need host control page. */
#define EXP_LMADR0 0xff008108u
#define EXP_LMMR0 0xff00810cu
#define EXP_LMT0_STOCK_ADDR 0xc0000002u
#define EXP_LMT0_STOCK_MASK 0xffc00001u
#define EXP_LMT0_KERNEL_ADDR 0xc0700002u
#define EXP_LMT0_KERNEL_MASK 0xfff80001u   /* 512 KiB: c0700000-c077ffff */
static void exp_kernel_cache_enter(void){
 if(REG(EXP_LMADR0)!=EXP_LMT0_STOCK_ADDR||REG(EXP_LMMR0)!=EXP_LMT0_STOCK_MASK)
  bounded_fatal(0x77e20u);
 REG(EXP_LMMR0)=EXP_LMT0_STOCK_MASK&~1u;
 EXP_DCACHE_INVALIDATE();
 REG(EXP_LMADR0)=EXP_LMT0_KERNEL_ADDR;
 REG(EXP_LMMR0)=EXP_LMT0_KERNEL_MASK;
 EXP_DCACHE_INVALIDATE();
 if(REG(EXP_LMADR0)!=EXP_LMT0_KERNEL_ADDR||REG(EXP_LMMR0)!=EXP_LMT0_KERNEL_MASK)
  bounded_fatal(0x77e21u);
}
static void exp_kernel_cache_leave(void){
 if(REG(EXP_LMADR0)!=EXP_LMT0_KERNEL_ADDR||REG(EXP_LMMR0)!=EXP_LMT0_KERNEL_MASK)
  bounded_fatal(0x77e22u);
 REG(EXP_LMMR0)=EXP_LMT0_KERNEL_MASK&~1u;
 EXP_DCACHE_INVALIDATE();
 REG(EXP_LMADR0)=EXP_LMT0_STOCK_ADDR;
 REG(EXP_LMMR0)=EXP_LMT0_STOCK_MASK;
 EXP_DCACHE_INVALIDATE();
 if(REG(EXP_LMADR0)!=EXP_LMT0_STOCK_ADDR||REG(EXP_LMMR0)!=EXP_LMT0_STOCK_MASK)
  bounded_fatal(0x77e23u);
}
#endif

#if DOOM_EXP_BIU_PREFETCH
/* BIU control register (manual 273158, 12.4.6.1): bit 1 write merging, bit 0 instruction
 * prefetch, other bits reserved zero. The stock boot block writes 2. */
#define EXP_BIUCR 0x1640u
static unsigned int exp_biucr_saved,exp_biucr_changed;
static void exp_biu_enter(void){unsigned int v=REG(EXP_BIUCR);
 if(v&~3u)bounded_fatal(0x77e30u);
 exp_biucr_saved=v;exp_biucr_changed=0u;
 if(!(v&1u)){
  REG(EXP_BIUCR)=v|1u;
  if(REG(EXP_BIUCR)!=(v|1u))bounded_fatal(0x77e31u);
  exp_biucr_changed=1u;
 }
}
static void exp_biu_leave(void){
 if(REG(EXP_BIUCR)!=(exp_biucr_saved|1u))bounded_fatal(0x77e32u);
 if(exp_biucr_changed){
  REG(EXP_BIUCR)=exp_biucr_saved;
  if(REG(EXP_BIUCR)!=exp_biucr_saved)bounded_fatal(0x77e33u);
  exp_biucr_changed=0u;
 }
}
#endif

#if DOOM_EXP_ARENA_STACK
/* The i960 stack grows upward. The block is [guard | stack ... | guard]; both guards
 * and the unused part keep a fill pattern so overflow and peak use can be checked. */
#define EXP_STACK_BYTES 65536u
#define EXP_STACK_GUARD 1024u
#define EXP_STACK_FILL 0x5aa55aa5u
struct exp_stack_call {unsigned int (*entry)(const void *);const void *arg;
                       unsigned int priority,ret;};
static struct exp_stack_call exp_call;
static unsigned int exp_stack_peak,exp_stack_runs;
/* exp_stack.S: call f(arg) with the stack pointer at `stack`, then restore it. */
extern unsigned int exp_call_on_stack(unsigned int (*f)(void *),void *arg,void *stack);
static void exp_stack_fill(unsigned int *w,unsigned int words){unsigned int i;
 for(i=0;i<words;i++)w[i]=EXP_STACK_FILL;
}
/* Returns 0 when a guard was touched, otherwise the number of used bytes plus one. */
static unsigned int exp_stack_check(const unsigned int *w,unsigned int words){
 unsigned int i,guard=EXP_STACK_GUARD/4u,top;
 for(i=0;i<guard;i++)if(w[i]!=EXP_STACK_FILL||w[words-1u-i]!=EXP_STACK_FILL)return 0u;
 for(top=words-guard;top>guard&&w[top-1u]==EXP_STACK_FILL;top--){}
 return (top-guard)*4u+1u;
}
/* Runs on the arena stack with interrupts still masked by the caller. */
static unsigned int exp_stack_thunk(void *p){struct exp_stack_call *c=p;
 (void)EXP_SWAP_PRIORITY(c->priority);
 c->ret=c->entry(c->arg);
 (void)EXP_SWAP_PRIORITY(31u<<16);
 return c->ret;
}
static unsigned int exp_engine_on_arena_stack(unsigned int (*entry)(const void *),
                                              const void *arg){
 unsigned int handle,slot,old_low,old_high,used,ret,*words;
 unsigned char *block;
 handle=arena_alloc(&doom_arena,EXP_STACK_BYTES);
 block=handle?arena_pin(&doom_arena,handle):0;
 if(!block||((unsigned int)block&3u))bounded_fatal(0x77e10u);
 words=(unsigned int *)block;
 exp_stack_fill(words,EXP_STACK_BYTES/4u);
 for(slot=0;slot<4u;slot++)
  if(switch_threads[slot]==(unsigned int)_Thread_Executing)break;
 if(slot==4u||life[slot].live)bounded_fatal(0x77e11u);
 exp_call.entry=entry;exp_call.arg=arg;
 /* No interrupt may see the stack pointer and the lifetime bounds disagree. */
 exp_call.priority=EXP_SWAP_PRIORITY(31u<<16)&(31u<<16);
 old_low=life[slot].low;old_high=life[slot].high;
 life[slot].low=(unsigned int)block+EXP_STACK_GUARD;
 life[slot].high=(unsigned int)block+EXP_STACK_BYTES-EXP_STACK_GUARD;
 ret=exp_call_on_stack(exp_stack_thunk,&exp_call,
                       (void *)(((unsigned int)block+EXP_STACK_GUARD+63u)&~63u));
 life[slot].low=old_low;life[slot].high=old_high;
 (void)EXP_SWAP_PRIORITY(exp_call.priority);
 used=exp_stack_check(words,EXP_STACK_BYTES/4u);
 if(!used||ret!=exp_call.ret||life[slot].live)bounded_fatal(0x77e12u);
 if(used-1u>exp_stack_peak)exp_stack_peak=used-1u;
 exp_stack_runs++;
 if(!arena_unpin(&doom_arena,handle)||!arena_release(&doom_arena,handle))
  bounded_fatal(0x77e13u);
 return ret;
}
#define EXP_ENGINE_CALL(f,a) exp_engine_on_arena_stack((unsigned int(*)(const void *))(f),(a))
#else
#define EXP_ENGINE_CALL(f,a) ((f)(a))
#endif

/* Order: templates first, then prefetch; leave in reverse, before the includer restores
 * and verifies its own template 1. */
#if DOOM_EXP_KERNEL_CACHE && DOOM_EXP_BIU_PREFETCH
#define EXP_ENGINE_ENTER() do{exp_kernel_cache_enter();exp_biu_enter();}while(0)
#define EXP_ENGINE_LEAVE() do{exp_biu_leave();exp_kernel_cache_leave();}while(0)
#elif DOOM_EXP_KERNEL_CACHE
#define EXP_ENGINE_ENTER() exp_kernel_cache_enter()
#define EXP_ENGINE_LEAVE() exp_kernel_cache_leave()
#elif DOOM_EXP_BIU_PREFETCH
#define EXP_ENGINE_ENTER() exp_biu_enter()
#define EXP_ENGINE_LEAVE() exp_biu_leave()
#else
#define EXP_ENGINE_ENTER() do{}while(0)
#define EXP_ENGINE_LEAVE() do{}while(0)
#endif
#endif
