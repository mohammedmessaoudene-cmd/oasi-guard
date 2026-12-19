/* SPDX-License-Identifier: AGPL-3.0-only */
#ifndef GUARD_H
#define GUARD_H
#include <stdint.h>
#include <stdbool.h>
enum { FRAME=24, SENSOR=16, ACTION=16, LEASE_MS=60, FRESH_MS=140, LIMIT=30 };
#define MAGIC UINT32_C(0x4f41534c)
typedef struct {
 uint64_t sample_ns,second_ns;
 uint32_t epoch,last_seq,sample_id,reading,second_id,second_reading;
 bool have,used,require_second,second_have;
} guard_state;
enum decision { PASS=0,LENGTH, FORMAT, REPLAY, RANGE, PROOF, STALE };
uint32_t get32(const uint8_t *);
void put32(uint8_t *,uint32_t);
uint64_t get64(const uint8_t *);
void put64(uint8_t *,uint64_t);
enum decision verify(guard_state *,const uint8_t *,unsigned,uint64_t);
#endif
