/* SPDX-License-Identifier: AGPL-3.0-only */
#define _GNU_SOURCE
#include "guard.h"
#include <poll.h>
#include <sys/socket.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>
#include <stdlib.h>
#include <errno.h>
#include <string.h>

static uint64_t ns(void) {
 struct timespec t={0};
 if(clock_gettime(CLOCK_MONOTONIC,&t))_exit(9);
 return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;
}
static bool emit(int fd,uint32_t seq,uint32_t value,uint64_t expiry){
 uint8_t frame[ACTION];
 put32(frame,seq);put32(frame+4,value);put64(frame+8,expiry);
 return send(fd,frame,sizeof frame,MSG_NOSIGNAL|MSG_DONTWAIT)==(ssize_t)sizeof frame;
}
int main(int argc,char **argv){
 if(argc!=5&&argc!=6)return 2;
 const int req=atoi(argv[1]),sensor=atoi(argv[2]),out=atoi(argv[3]);
 const int second=argc==6?atoi(argv[5]):-1;
 guard_state state={.epoch=(uint32_t)strtoul(argv[4],NULL,10),.require_second=second>=0};
 struct pollfd fds[3]={{req,POLLIN,0},{sensor,POLLIN,0},{second,POLLIN,0}};
 uint64_t counts[7]={0};uint64_t busy_ns=0;
 for(;;){
  int n=poll(fds,3,-1);
  if(n<0){if(errno==EINTR)continue;return 3;}
  bool sensor_closed=false;
  for(unsigned j=1;j<3;j++)if(fds[j].revents&(POLLIN|POLLHUP)){
   const int fd=fds[j].fd;
   uint8_t s[SENSOR];ssize_t k=recv(fd,s,sizeof s,MSG_TRUNC|MSG_DONTWAIT);
   if(k<=0){if(k==0||errno!=EAGAIN)sensor_closed=true;}
   else if(k==SENSOR){
     const uint32_t id=get32(s);const uint64_t observed=get64(s+8);
     if(j==1&&id>state.sample_id&&observed<=ns()){
      state.sample_id=id;state.reading=get32(s+4);state.sample_ns=observed;
      state.have=true;state.used=false;
     }
     if(j==2&&id>state.second_id&&observed<=ns()){
      state.second_id=id;state.second_reading=get32(s+4);state.second_ns=observed;
      state.second_have=true;
     }
     uint8_t ack[4];put32(ack,id);
     if(send(fd,ack,sizeof ack,MSG_NOSIGNAL|MSG_DONTWAIT)!=(ssize_t)sizeof ack)
         return 5;
     bool unsafe=(state.have&&(state.reading<30u||state.reading>60u));
     if(state.require_second&&state.have&&state.second_have&&state.sample_id==state.second_id)
         unsafe|=state.reading!=state.second_reading;
     if(unsafe&&!emit(out,0,0,ns()+LEASE_MS*UINT64_C(1000000)))return 6;
   }
  }
  if(sensor_closed)break;
  if(fds[0].revents&(POLLIN|POLLHUP)){
   uint8_t buf[FRAME];
   ssize_t k=recv(req,buf,sizeof buf,MSG_TRUNC|MSG_DONTWAIT);
   if(k<0){if(errno==EAGAIN)continue;break;}
   if(k==0){if(fds[0].revents&POLLHUP)break;++counts[LENGTH];continue;}
   const uint64_t begin=ns();
   enum decision d=verify(&state,buf,(unsigned)k,begin);
   busy_ns+=ns()-begin;++counts[d];
   if(d==PASS){
    uint64_t now=ns(),end=now+LEASE_MS*UINT64_C(1000000);
    const uint64_t sample_end=state.sample_ns+FRESH_MS*UINT64_C(1000000);
    if(sample_end<end)end=sample_end;
    if(state.require_second){
     const uint64_t second_end=state.second_ns+FRESH_MS*UINT64_C(1000000);
     if(second_end<end)end=second_end;
    }
    if(!emit(out,get32(buf+12),get32(buf+20),end))return 4;
   }
  }
 }
 fprintf(stderr,"PASS=%" PRIu64 " LENGTH=%" PRIu64 " FORMAT=%" PRIu64 " REPLAY=%" PRIu64
     " RANGE=%" PRIu64 " PROOF=%" PRIu64 " STALE=%" PRIu64 " VERIFY_NS=%" PRIu64 "\n",
     counts[0],counts[1],counts[2],counts[3],counts[4],counts[5],counts[6],busy_ns);
 return 0;
}
