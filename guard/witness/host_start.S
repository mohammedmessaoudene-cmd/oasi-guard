/* SPDX-License-Identifier: AGPL-3.0-only */
.section .text
.global _start
.type _start,@function
_start:
    xorl %ebp,%ebp
    andq $-16,%rsp
    call host_witness
    movl %eax,%edi
    movl $60,%eax
    syscall
    ud2
.size _start, .-_start
.section .note.GNU-stack,"",@progbits
