	.text
	.align 4
	.globl _viabal
_viabal:
	mov 3,g0
	mov 5,g1
	bal leaf.lf
	addo 1,g0,g0
	ret
	.globl _outer
_outer:
	call _viabal
	lda 100(g0),g0
	ret
