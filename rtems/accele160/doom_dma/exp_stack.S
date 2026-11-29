/* EXPERIMENT (DOOM_EXP_ARENA_STACK): call g0(g1) with the stack pointer set to g2, then
 * restore the caller's stack pointer. The i960 stack grows upward and a call places the
 * callee's frame at the next 64-byte boundary above sp, so the callee and everything it
 * calls run on the new stack while this routine's own frame stays on the old one. On
 * return the processor restores this frame's local registers, including the saved sp
 * copy in r4. The caller keeps interrupts masked across the two stack-pointer changes. */
 .text
 .align 4
 .globl _exp_call_on_stack
_exp_call_on_stack:
 mov sp,r4
 mov g0,r5
 mov g1,g0
 mov g2,sp
 callx (r5)
 mov r4,sp
 ret
