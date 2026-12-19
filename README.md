# OASI Guard

A small C11 output guard and a reproducible software-only bench. The
request producer is separated from a simulated output by a single guarded
channel. This project tests that boundary, not a replacement for Linux,
Windows or macOS.

| Observed in the Linux simulation | Refuted, limited or not tested |
|---|---|
| A direct path applied 4/4 bad or replayed requests; a guarded path applied 0/4. Both applied both valid controls. | No demonstrated OASI-specific advantage: an independently implemented classical interlock with the same rules matches all 131,072 predicate cases. |
| In the restart witness, 0 automatic repeats in 8 host-process crash/restart scenarios; an unacknowledged durable intent remains unknown. | This does not prove power-loss persistence, hardware isolation or exactly-once execution against an external recipient. |
| A single Linux C guard executable measured 16,672 bytes on disk, excluding shared libraries. A distinct freestanding Linux witness measured 808 code bytes and 72 bytes of static state. | These are not whole-system RAM, flash or certified hardware bounds; no board was tested. |
| Earlier paired direct/guard simulation, 500 valid trials: 19.4 µs median paired extra delay; 11.5 ms maximum observed guarded-path latency. | Host wall-clock figures, not WCET; the maximum is not maximum overhead. Both sensor channels sharing a false reading fooled both guards unless the simulated output limiter vetoed. |

The isolated producer does not own the simulated output capability. The
guard does not protect against a compromised Linux kernel or an uncontrolled
host peer. This package operates only on a disposable simulated output.
No real actuator, GPIO, vehicle, mains device or safety certification is
supported. Do not deploy this research prototype for physical safety.

Start with [REPRODUCE.md](REPRODUCE.md). The published bench uses public
synthetic fixtures; [history](research-history/README.md) is a separate
summary of experiments whose sealed archives are not redistributed.

## Licensing and commercial use

[LICENSE](LICENSE) maps AGPL-3.0-only to the guard, Apache-2.0 to standalone
benchmarks, and CC BY 4.0 to original public documentation and reported
results. See [COMMERCIAL.md](COMMERCIAL.md) and [NOTICE](NOTICE).
