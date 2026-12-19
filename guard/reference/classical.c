/* SPDX-License-Identifier: AGPL-3.0-only */
/* Independent conventional interlock. No OASI-specific names/state machine. */
#include "guard.h"

static bool fresh(uint64_t arrival,uint64_t now){
 if(now<arrival)return false;
 return (now-arrival)<=UINT64_C(1000000)*FRESH_MS;
}
static enum decision decide(const guard_state *s,const uint32_t f[6],uint64_t now){
 if(f[0]!=MAGIC||f[1]!=1u||f[2]!=s->epoch)return FORMAT;
 if(s->used||s->last_seq==UINT32_MAX||s->last_seq+1u!=f[3])return REPLAY;
 if(f[5]>LIMIT)return RANGE;
 if(!s->have||f[4]!=s->sample_id||s->reading<30u||s->reading>60u)return PROOF;
 if(s->reading+f[5]!=60u)return PROOF;
 if(s->require_second){
  if(!s->second_have||s->second_id!=f[4]||s->second_reading!=s->reading)return PROOF;
  if(!fresh(s->second_ns,now))return STALE;
 }
 return fresh(s->sample_ns,now)?PASS:STALE;
}
enum decision verify(guard_state *s,const uint8_t *p,unsigned n,uint64_t now){
 if(n!=FRAME)return LENGTH;
 uint32_t f[6];
 for(unsigned i=0;i<6;i++)f[i]=get32(p+4u*i);
 enum decision d=decide(s,f,now);
 if(d==PASS){s->last_seq=f[3];s->used=true;}
 return d;
}
