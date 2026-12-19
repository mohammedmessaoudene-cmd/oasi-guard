/* SPDX-License-Identifier: Apache-2.0 */
#define _GNU_SOURCE
#include <unistd.h>
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <errno.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <sys/prctl.h>
#include <sys/syscall.h>

static int install(unsigned request){
 const struct sock_filter rules[]={
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,arch)),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_X86_64,1,0),
  BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_exit,12,0),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_exit_group,11,0),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_read,2,0),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_write,4,0),
  BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[0])),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,STDIN_FILENO,6,0),
  BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
  BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[0])),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,request,3,0),
  BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,STDOUT_FILENO,2,0),
  BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
  BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
  BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW),
 };
 const struct sock_fprog prog={(unsigned short)(sizeof rules/sizeof rules[0]),(struct sock_filter *)rules};
 return prctl(PR_SET_NO_NEW_PRIVS,1L,0L,0L,0L)||prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&prog);
}
static int read_full(void *ptr,size_t n){
 uint8_t *p=ptr;
 while(n){
  ssize_t k=read(STDIN_FILENO,p,n);
  if(k==0)return 0;
  if(k<0){if(errno==EINTR)continue;return -1;}
  p+=k;n-=(size_t)k;
 }
 return 1;
}
int main(int argc,char **argv){
 if(argc!=3)return 2;
 int tx=atoi(argv[1]),denied=atoi(argv[2]);
 if(tx<3||denied<3||tx==denied||install((unsigned)tx))return 3;
 /* Safe access-control witness only: second pipe is a benign stand-in
    with no relationship to the actual actuator, which isn't inherited. */
 uint8_t mark=1;
 if(write(denied,&mark,1)!=-1||errno!=EPERM)return 4;
 if(write(STDOUT_FILENO,"READY\n",6)!=6)return 5;
 uint8_t packet[4096];
 for(;;){
   uint8_t len[2];int s=read_full(len,2);
   if(!s)return 0;
   if(s<0)return 6;
   unsigned n=((unsigned)len[0]<<8)|len[1];
   if(n>sizeof packet)return 7;
   if(n&&read_full(packet,n)!=1)return 8;
   if(write(tx,packet,n)!=(ssize_t)n)return 9;
 }
}
