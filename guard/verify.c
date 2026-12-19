/* SPDX-License-Identifier: AGPL-3.0-only */
#include "guard.h"
uint32_t get32(const uint8_t *p){
 return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|(uint32_t)p[3];
}
void put32(uint8_t *p,uint32_t n){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(n>>(24u-8u*i));}
uint64_t get64(const uint8_t *p){return ((uint64_t)get32(p)<<32)|get32(p+4);}
void put64(uint8_t *p,uint64_t n){put32(p,(uint32_t)(n>>32));put32(p+4,(uint32_t)n);}
enum decision verify(guard_state *s,const uint8_t *p,unsigned size,uint64_t now){
 if(size!=FRAME)return LENGTH;
 if(get32(p)!=MAGIC||get32(p+4)!=1||get32(p+8)!=s->epoch)return FORMAT;
 const uint32_t seq=get32(p+12),id=get32(p+16),value=get32(p+20);
 if(s->last_seq==UINT32_MAX||seq!=s->last_seq+1u||s->used)return REPLAY;
 if(value>LIMIT)return RANGE;
 if(!s->have||id!=s->sample_id||s->reading<30u||s->reading>60u||value!=60u-s->reading)
   return PROOF;
 if(s->require_second){
  if(!s->second_have||s->second_id!=id||s->second_reading!=s->reading)return PROOF;
  if(now<s->second_ns||now-s->second_ns>FRESH_MS*UINT64_C(1000000))return STALE;
 }
 if(now<s->sample_ns||now-s->sample_ns>FRESH_MS*UINT64_C(1000000))return STALE;
 s->last_seq=seq;s->used=true;
 return PASS;
}
