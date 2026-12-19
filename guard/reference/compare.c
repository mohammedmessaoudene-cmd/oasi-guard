/* SPDX-License-Identifier: AGPL-3.0-only */
#include "guard.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
extern enum decision oasi_verify(guard_state *,const uint8_t *,unsigned,uint64_t);
extern enum decision classical_verify(guard_state *,const uint8_t *,unsigned,uint64_t);
static uint32_t r=0xaab17u;
static uint32_t next(void){r^=r<<13;r^=r>>17;r^=r<<5;return r;}
int main(void){
 unsigned yes=0,bad=0;
 for(unsigned i=0;i<131072u;i++){
  bool clean=i%8u==0;
  guard_state a={.sample_ns=1000000000u,.second_ns=1000000000u,.epoch=51,.last_seq=next()&0xffffu,
    .sample_id=next()&0xffffu,.reading=clean?30u+next()%31u:next()%75u,.have=clean||!(next()%3u==0),
    .used=!clean&&next()%4u==0,.require_second=next()%2u!=0,.second_have=clean||next()%3u!=0};
  uint8_t b[FRAME]={0};
  a.second_id=a.sample_id+(clean?0u:next()%2u);
  a.second_reading=a.reading+(clean?0u:next()%2u);
  guard_state c=a;
  put32(b,clean||next()%8u!=0?MAGIC:0);
  put32(b+4,1);
  put32(b+8,51u+(clean?0u:next()%2u));
  put32(b+12,a.last_seq+1u+(clean?0u:next()%2u));
  put32(b+16,a.sample_id+(clean?0u:next()%2u));
  put32(b+20,clean?60u-a.reading:next()%62u);
  unsigned len=clean||next()%4u?FRAME:FRAME-1u;
  unsigned age=clean?1u:next()%180u;
  uint64_t now=1000000000u+age*UINT64_C(1000000);
  const enum decision d1=oasi_verify(&a,b,len,now),d2=classical_verify(&c,b,len,now);
  if(d1==PASS)++yes;
  if(d1!=d2||a.used!=c.used||a.last_seq!=c.last_seq)++bad;
 }
 printf("MATCHED_PREDICATE_CASES=131072 ACCEPTS=%u DIFFERENCES=%u\n",yes,bad);
 return bad!=0;
}
