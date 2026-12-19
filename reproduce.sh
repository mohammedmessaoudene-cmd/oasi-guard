#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-only
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build/public-results
flags=(-std=c11 -O2 -Wall -Wextra -Werror -Wvla -Iguard)
san=(-fsanitize=address,undefined -fno-sanitize-recover=all -no-pie)
gcc "${flags[@]}" guard/{guard,verify}.c -o build/guard
gcc "${flags[@]}" benchmarks/tools/producer.c -o build/producer
gcc "${flags[@]}" -ffunction-sections -Dverify=oasi_verify -c guard/verify.c -o build/wire.o
gcc "${flags[@]}" -Wl,--gc-sections guard/guard.c guard/reference/classical.c build/wire.o -o build/classical
gcc "${flags[@]}" "${san[@]}" -Dverify=oasi_verify -c guard/verify.c -o build/oasi_san.o
gcc "${flags[@]}" "${san[@]}" -Dverify=classical_verify -c guard/reference/classical.c -o build/classic_san.o
gcc "${flags[@]}" "${san[@]}" guard/reference/compare.c build/oasi_san.o build/classic_san.o -o build/differential
gcc "${flags[@]}" "${san[@]}" guard/{verify,reference/verify_test}.c -o build/typed
ASAN_OPTIONS=detect_leaks=0 build/differential | tee build/public-results/differential.txt
ASAN_OPTIONS=detect_leaks=0 build/typed | tee build/public-results/typed.txt
for arm in guard classical; do
 GUARD_BIN=build/$arm python3 -u benchmarks/test_system.py >build/public-results/${arm}.txt
 cp build/public-results/PAIRED_LATENCY_NS.csv build/public-results/${arm}-paired-ns.csv
 cp build/public-results/LATENCY_SUMMARY.json build/public-results/${arm}-latency.json
 grep -E '^(MATCHED_SIX|INDEPENDENT_ESTOP_LATCH|GUARD_ABSENT)' "build/public-results/${arm}.txt"
done
diff -u <(sed -nE "s/^MATRIX.*'(PASS=.* STALE=[0-9]+) VERIFY_NS=.*/\1/p" build/public-results/guard.txt) \
        <(sed -nE "s/^MATRIX.*'(PASS=.* STALE=[0-9]+) VERIFY_NS=.*/\1/p" build/public-results/classical.txt)
python3 -u benchmarks/test_restart_live.py | tee build/public-results/restart-live.txt
python3 -u benchmarks/test_plant_limit.py | tee build/public-results/plant-limit.txt
python3 benchmarks/restart/witness.py | tee build/public-results/restart-windows.txt
gcc "${flags[@]}" -ffreestanding -fno-builtin -fno-stack-protector -fno-pie \
 -fno-inline -fno-optimize-sibling-calls -mno-red-zone -fstack-usage -c guard/witness/guardian_core.c -o build/witness.o
gcc -c guard/witness/host_start.S -o build/start.o
gcc -nostdlib -static -no-pie -Wl,--build-id=none build/{start,witness}.o -o build/guardian.elf
test -z "$(nm -u build/guardian.elf)"
size -A build/guardian.elf | tee build/public-results/elf-sections.txt
build/guardian.elf
echo 'PASS complete public software test suite; no real device'
