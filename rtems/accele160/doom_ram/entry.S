 .section .entry,"ax"
 .globl _ram_payload_entry
_ram_payload_entry:
 lda _app1_context,g3
 stl pfp,(g3)
 stq g8,8(g3)
 stq g12,24(g3)
 /* i960 call frames advance SP upward; reserve c06e0000..c06effff. */
 lda 0xc06e0000,sp
 call _accele160_app1_main
 mov g0,r4
 lda _app1_context,g3
 ldq 8(g3),g8
 ldq 24(g3),g12
 ldl (g3),pfp
 mov r4,g0
 ret

 .data
 .align 4
_app1_context:
 .space 40
