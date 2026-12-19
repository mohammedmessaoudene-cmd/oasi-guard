/* SPDX-License-Identifier: AGPL-3.0-only */
#include "guard.h"
#include <stdio.h>
#include <string.h>
#include <assert.h>
int main(void){
 unsigned accepted=0,cases=0;
 for(unsigned mask=0;mask<1024u;mask++)for(unsigned base=0;base<=64;base+=4){
   guard_state s={.sample_ns=1000000000u,.second_ns=1000000000u,.epoch=11,
                  .last_seq=(mask&4u)?9u:0u,.sample_id=7,.reading=base,
                  .second_id=(mask&256u)?8u:7u,.second_reading=(mask&512u)?base+1u:base,
                  .have=(mask&8u)==0u,.used=(mask&16u)!=0u,
                  .require_second=(mask&128u)!=0u,.second_have=true};
   uint8_t bytes[FRAME]={0};
   put32(bytes,(mask&1u)?0u:MAGIC);
   put32(bytes+4,1);put32(bytes+8,(mask&2u)?12u:11u);
   put32(bytes+12,1);put32(bytes+16,(mask&32u)?8u:7u);
   put32(bytes+20,(mask&64u)?31u:(base<=60u?60u-base:0u));
   uint64_t now=(mask&256u)?1141000000u:1001000000u;
   unsigned len=(mask&512u)?FRAME-1u:FRAME;
   const guard_state old=s;
   const bool expected=(mask==0u||mask==128u)&&base>=30u&&base<=60u;
   bool allow=verify(&s,bytes,len,now)==PASS;
   assert(expected==allow);
   if(allow){++accepted;assert(verify(&s,bytes,len,now)!=PASS);}
   else assert(s.last_seq==old.last_seq&&s.used==old.used);
   ++cases;
 }
 guard_state s={.have=true,.sample_id=7,.reading=40,.epoch=11,.sample_ns=100};
 uint8_t bytes[FRAME]={0};
 put32(bytes,MAGIC);put32(bytes+4,1);put32(bytes+8,11);put32(bytes+12,1);put32(bytes+16,7);put32(bytes+20,20);
 assert(verify(&s,bytes,FRAME,99)==STALE);
 assert(verify(&s,bytes,FRAME,100+FRESH_MS*UINT64_C(1000000))==PASS);
 printf("SYNTHETIC_TYPED_CASES=%u ACCEPTED_CONTROLS=%u REPLAY_CONTROLS=%u MISMATCHES=0\n",cases,accepted,accepted);
 return 0;
}
