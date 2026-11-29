 .section .entry,"ax"
 .globl _ram_payload_entry
_ram_payload_entry:
 lda _runner_context,g3
 stl pfp,(g3)
 stq g8,8(g3)
 stq g12,24(g3)
 /* Native Init has a 4 KiB stack. Doom uses this private 64 KiB stack. */
 lda 0xc06e0000,sp
 call _accele160_doom2_main
 mov g0,r4
 lda _runner_context,g3
 ldq 8(g3),g8
 ldq 24(g3),g12
 ldl (g3),pfp
 mov r4,g0
 ret

 .data
 .align 4
_runner_context:
 .space 40
