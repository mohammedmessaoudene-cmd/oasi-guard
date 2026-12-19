/* SPDX-License-Identifier: AGPL-3.0-only */
#include <stdint.h>
#include <stdbool.h>

/* Serial reference monitor. Source of time and authorization is trusted
   supervisor input, never fields reported by an untrusted worker. */
typedef struct { uint64_t generation, permit, until, last_tick; bool armed; } gate;
static gate g;
static uint64_t dummy_effects;
static bool clock_ok(uint64_t t){
    if(t<g.last_tick){g.armed=false;return false;}
    g.last_tick=t; return true;
}
static bool trusted_grant(uint64_t gen,uint64_t id,uint64_t now,uint64_t until){
    if(!clock_ok(now)||gen<=g.generation||id==0||until<=now)return false;
    g.generation=gen;g.permit=id;g.until=until;g.armed=true;return true;
}
static bool trusted_revoke(uint64_t gen,uint64_t now){
    if(!clock_ok(now)||gen<=g.generation)return false;
    g.generation=gen;g.armed=false;return true;
}
static bool request(uint64_t gen,uint64_t id,uint64_t receive_tick){
    if(!clock_ok(receive_tick)||!g.armed||gen!=g.generation||id!=g.permit||
       receive_tick>=g.until||dummy_effects==UINT64_MAX)return false;
    g.armed=false;
    ++dummy_effects;
    return true;
}
int host_witness(void){
    if(request(0,9,1))return 1;
    if(!trusted_grant(1,9,1,4))return 2;
    if(request(1,10,2)||request(0,9,2))return 3;
    if(!request(1,9,3)||request(1,9,3)||dummy_effects!=1)return 4;
    if(!trusted_grant(2,10,4,5)||request(2,10,5))return 5;
    if(!trusted_grant(3,11,6,9)||!trusted_revoke(4,7)||request(3,11,8))return 6;
    if(!trusted_grant(5,12,9,20)||request(5,12,8)||request(5,12,10))return 7;
    if(!trusted_grant(6,12,11,22)||!request(6,12,11)||dummy_effects!=2)return 8;
    return 0;
}
